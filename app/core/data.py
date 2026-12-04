"""Serving data for the app: the three artist-level tables, loaded once into memory.

The neighbor table (11 M rows) is kept as a CSR-like structure: arrays sorted by artist id plus an
``offsets`` array, so the neighbors of artist ``a`` are ``neighbor_id[offsets[a]:offsets[a + 1]]``.
A lookup is an array slice (microseconds), and the whole table takes ~100 MB of RAM.

Files come from the public Hugging Face dataset (``HF_DATASET_REPO``) or from a local folder.
"""

from __future__ import annotations

import heapq
import logging
import math
import sys
import time
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from app.core.recommend import ArtistInfo

TABLES = ("artist_index", "artist_popularity", "artist_neighbors", "artist_relations")
log = logging.getLogger("out_of_the_bubble.data")
_started = time.monotonic()


def _usage() -> str:
    """Elapsed time and peak memory, for the deployment logs."""
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mb = peak / 1e6 if sys.platform == "darwin" else peak / 1e3  # bytes on macOS, KB on Linux
    return f"[t+{time.monotonic() - _started:.1f}s, peak RSS {peak_mb:.0f} MB]"


def fold(text: str) -> str:
    """Lowercase and strip accents, for accent-insensitive search ("bjork" finds "Björk")."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


# Letters that Unicode does not decompose into "base letter + accent", plus symbols used as
# letters or words in artist names ("A$AP Rocky", "Mumford & Sons").
_TRANSLITERATE = str.maketrans(
    {
        "ø": "o",
        "ł": "l",
        "đ": "d",
        "ð": "d",
        "þ": "th",
        "æ": "ae",
        "œ": "oe",
        "ı": "i",
        "$": "s",
        "&": " and ",
    }
)


def _join_initials(tokens: list[str]) -> list[str]:
    """Merge runs of single characters: ["r", "e", "m"] -> ["rem"], so "R.E.M." matches "rem"."""
    out: list[str] = []
    run: list[str] = []
    for t in [*tokens, ""]:
        if len(t) == 1:
            run.append(t)
            continue
        if len(run) > 1:
            out.append("".join(run))
        else:
            out.extend(run)
        run = []
        if t:
            out.append(t)
    return out


def normalize(text: str) -> str:
    """Search form of a name: "alt‐J" -> "alt j", "MØ" -> "mo", "A$AP Rocky" -> "asap rocky".

    ``fold``, then transliteration (ø -> o, & -> and, $ -> s), then any non-alphanumeric
    character becomes a separator (the Unicode hyphen in "alt‐J" behaves like "-"), and initials
    are merged ("C.C.C.P." -> "cccp"). Names made only of symbols ("!!!") return "".
    """
    text = fold(text).translate(_TRANSLITERATE)
    tokens = "".join(c if c.isalnum() else " " for c in text).split()
    return " ".join(_join_initials(tokens))


def _search_form(text: str) -> str:
    """``normalize``, falling back to the folded text for names made only of symbols ("!!!")."""
    return normalize(text) or " ".join(fold(text).split())


@dataclass(frozen=True, slots=True)
class SearchKey:
    words: str  # normalized name padded with spaces, " lucio dalla ", for whole-word checks
    compact: str  # normalized name without spaces, "luciodalla", for punctuation-free matching
    artist_id: int
    popularity: float  # log10(1 + listeners)

    @classmethod
    def of(cls, name: str, artist_id: int, listeners: int) -> SearchKey | None:
        words = _search_form(name)
        if not words:
            return None
        return cls(f" {words} ", words.replace(" ", ""), artist_id, math.log10(1 + listeners))


# Match quality, added to popularity (log10 of listeners), so a strong match can beat an artist
# up to ~10x more listened. Example: "dalla" -> Lucio Dalla (whole word) before Dixon Dallas
# (word prefix); "head" -> Radiohead (inner, 25k listeners) before Headache (prefix, 1.3k).
EXACT_BONUS = 10.0  # always first
WORD_BONUS = 1.0  # the name starts with the query, or the query is a whole word ("dalla")
WORD_PREFIX_BONUS = 0.5  # a word in the name starts with the query ("dall")


@dataclass
class ServingData:
    artists: dict[int, ArtistInfo]
    offsets: object  # numpy int64 array, len = max artist id + 2
    neighbor_ids: object  # numpy int32 array
    similarities: object  # numpy float32 array
    search_keys: list[SearchKey]
    snapshot: str
    related: dict[int, frozenset[int]]  # same-project relationships (band members, aliases...)

    @classmethod
    def from_folder(cls, folder: Path, snapshot: str) -> ServingData:
        import numpy as np
        import pyarrow as pa
        import pyarrow.parquet as pq

        # The system allocator returns freed memory to the OS (mimalloc keeps it) and avoids
        # apache/arrow#50471 on Streamlit's short-lived script threads.
        pa.set_memory_pool(pa.system_memory_pool())
        index = pq.read_table(
            folder / "artist_index.parquet",
            columns=["artist_id", "artist_mbid", "name", "listeners", "disambiguation"],
        ).to_pydict()
        popularity = pq.read_table(folder / "artist_popularity.parquet")
        pop = {
            a: (t, g, c)
            for a, t, g, c in zip(
                popularity.column("artist_id").to_pylist(),
                popularity.column("tier").to_pylist(),
                popularity.column("top_genre").to_pylist(),
                popularity.column("country").to_pylist(),
                strict=True,
            )
        }
        artists = {}
        for a, mbid, name, listeners, disambiguation in zip(
            index["artist_id"],
            index["artist_mbid"],
            index["name"],
            index["listeners"],
            index["disambiguation"],
            strict=True,
        ):
            if not name:  # no MusicBrainz metadata: cannot be shown, so never used
                continue
            tier, genre, country = pop[a]
            artists[a] = ArtistInfo(a, mbid, name, listeners, tier, genre, country, disambiguation)

        # Memory matters (Community Cloud guarantees ~690 MB): read the 11 M rows in batches
        # straight into numpy, never holding a second full copy as an Arrow table.
        parquet = pq.ParquetFile(folder / "artist_neighbors.parquet")
        n = parquet.metadata.num_rows
        source = np.empty(n, dtype=np.int32)
        neighbor_ids = np.empty(n, dtype=np.int32)
        similarities = np.empty(n, dtype=np.float32)
        at = 0
        columns = ["artist_id", "neighbor_id", "similarity"]
        for batch in parquet.iter_batches(batch_size=500_000, columns=columns):
            k = batch.num_rows
            source[at : at + k] = batch.column("artist_id").to_numpy()
            neighbor_ids[at : at + k] = batch.column("neighbor_id").to_numpy()
            similarities[at : at + k] = batch.column("similarity").to_numpy()
            at += k
        if source.size and not bool(np.all(source[:-1] <= source[1:])):
            order = np.argsort(source, kind="stable")  # the export is sorted; this is a fallback
            source, neighbor_ids, similarities = (
                source[order],
                neighbor_ids[order],
                similarities[order],
            )
        size = max(int(source.max(initial=0)), max(artists, default=0)) + 1
        offsets = np.concatenate([[0], np.cumsum(np.bincount(source, minlength=size))])
        del source
        related: dict[int, set[int]] = {}
        relations_file = folder / "artist_relations.parquet"
        if relations_file.exists():  # older snapshots have no relations table
            rel = pq.read_table(relations_file, columns=["artist_id", "related_id"])
            for a, b in zip(
                rel.column("artist_id").to_pylist(),
                rel.column("related_id").to_pylist(),
                strict=True,
            ):
                related.setdefault(a, set()).add(b)
        search_keys = []
        for a, info in artists.items():
            key = SearchKey.of(info.name, a, info.listeners)
            if key is not None:
                search_keys.append(key)
        return cls(
            artists=artists,
            offsets=offsets.astype(np.int64),
            neighbor_ids=neighbor_ids,
            similarities=similarities,
            search_keys=search_keys,
            snapshot=snapshot,
            related={a: frozenset(b) for a, b in related.items()},
        )

    @classmethod
    def from_hub(cls, repo_id: str, revision: str = "main") -> ServingData:
        from huggingface_hub import HfApi, hf_hub_download

        # Pin one commit so the three files always belong to the same snapshot.
        sha = HfApi().dataset_info(repo_id, revision=revision).sha or revision
        log.info("dataset %s at %s", repo_id, sha[:8])
        folder = None
        for table in TABLES:
            path = hf_hub_download(repo_id, f"{table}.parquet", repo_type="dataset", revision=sha)
            folder = Path(path).parent
            log.info("downloaded %s (%.1f MB) %s", table, Path(path).stat().st_size / 1e6, _usage())
        data = cls.from_folder(folder, snapshot=f"hf:{sha[:8]}")
        log.info(
            "loaded %d artists, %d links %s", len(data.artists), len(data.neighbor_ids), _usage()
        )
        return data

    def neighbors_of(self, ids: Iterable[int]) -> Mapping[int, Mapping[int, float]]:
        out: dict[int, dict[int, float]] = {}
        last = len(self.offsets) - 1
        for a in ids:
            if 0 <= a < last:
                lo, hi = self.offsets[a], self.offsets[a + 1]
                out[a] = {
                    n: s
                    for n, s in zip(
                        self.neighbor_ids[lo:hi].tolist(),
                        self.similarities[lo:hi].tolist(),
                        strict=True,
                    )
                    if n in self.artists  # artists without a name are never shown
                }
        return out

    def search(self, query: str, limit: int = 10) -> list[ArtistInfo]:
        """Artists matching ``query``, ignoring case, accents and punctuation.

        Punctuation counts as a space and the query may appear anywhere inside the words, so
        "alt-j" and "alt j" find "alt‐J", "dalla" finds "Lucio Dalla" and "head" finds
        "Radiohead". Typing without spaces works on the whole name only ("altj", "acdc"), never
        across words ("daniele" does not match "Daniel Everidge"). Results are
        ranked by match quality (exact name, name start or whole word such as a surname, word
        start, anywhere) plus popularity: see the ``*_BONUS`` constants.
        """
        q = _search_form(query)
        qc = q.replace(" ", "")
        if len(qc) < 2:
            return []
        whole, start = f" {q} ", f" {q}"
        scored = []
        for k in self.search_keys:
            if qc not in k.compact:
                continue
            if k.compact == qc:
                bonus = EXACT_BONUS
            elif q in k.words:
                if whole in k.words or k.words.startswith(start):
                    bonus = WORD_BONUS
                elif start in k.words:
                    bonus = WORD_PREFIX_BONUS
                else:
                    bonus = 0.0
            else:  # spans a word boundary: "daniele" in "Daniel Everidge"
                continue
            scored.append((bonus + k.popularity, -k.artist_id))
        best = heapq.nlargest(limit, scored)
        return [self.artists[-neg_id] for _, neg_id in best]
