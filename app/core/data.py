"""Serving data for the app: the three artist-level tables, loaded once into memory.

The neighbor table (11 M rows) is kept as a CSR-like structure: arrays sorted by artist id plus an
``offsets`` array, so the neighbors of artist ``a`` are ``neighbor_id[offsets[a]:offsets[a + 1]]``.
A lookup is an array slice (microseconds), and the whole table takes ~100 MB of RAM.

Files come from the public Hugging Face dataset (``HF_DATASET_REPO``) or from a local folder.
"""

from __future__ import annotations

import bisect
import functools
import heapq
import itertools
import logging
import math
import re
import sys
import time
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from app.core.recommend import REVERSE_MIN_CO_LISTENERS, ArtistInfo

TABLES = ("artist_index", "artist_popularity", "artist_neighbors")
OPTIONAL_TABLES = ("artist_relations", "artist_aliases")  # missing in older snapshots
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
    return "".join(
        c
        for c in decomposed
        # accents, and invisible format characters such as zero-width spaces and tag characters
        if not unicodedata.combining(c) and unicodedata.category(c) != "Cf"
    )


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


# MusicBrainz special purpose artists: placeholders, not musicians, yet they collect listens
# ("[traditional]" carols, "[unknown]" classical pieces, "Various Artists" compilations), so
# they turned up as suggestions ([anonymous] is "less known") and as shared audiences.
# https://musicbrainz.org/doc/Style/Unknown_and_untitled/Special_purpose_artist
SPECIAL_PURPOSE_ARTISTS = frozenset(
    {
        "f731ccc4-e22a-43af-a747-64213329e088",  # [anonymous]
        "33cf029c-63b0-41a0-9855-be2a3665fb3b",  # [data]
        "314e1c25-dde7-4e4d-b2f4-0a7b9f7c56dc",  # [dialogue]
        "eec63d3c-3b81-4ad4-b1e4-7c147d4d2b61",  # [no artist]
        "9be7f096-97ec-4615-8957-8d40b5dcbc41",  # [traditional]
        "125ec42a-7229-4250-afc5-e057484327fe",  # [unknown]
        "89ad4ac3-39f7-470e-963a-56509c546377",  # Various Artists
        "7e84f845-ac16-41fe-9ff8-df12eb32af55",  # MusicBrainz Test Artist
        "66ea0139-149f-4a0c-8fbf-5ea9ec4a6e49",  # [Disney]
        "a0ef7e1d-44ff-4039-9435-7d5fefdeecc9",  # [theatre]
        "90068d37-bae7-4292-be4a-704c145bd616",  # [church chimes]
        "80a8851f-444c-4539-892b-ad2a49292aa9",  # [language instruction]
    }
)

# Invisible characters inside a name: Unicode tag characters (U+E0000-E007F) and bidi
# embedding controls. MusicBrainz has entries such as "Ca\U000e0031roline Po\U000e0031lachek"
# (disambiguation "C\U000e0031aroline..."): uploads that imitate a real artist and look
# identical to it on screen, so a "niche Caroline Polachek" could be suggested. Zero-width
# joiners stay (emoji sequences, Indic scripts).
_HIDDEN_CHARS = re.compile("[\U000e0000-\U000e007f\u202a-\u202e\u2066-\u2069]")


def disguised(name: str) -> bool:
    """A name with invisible characters that make it look like another (see above)."""
    return bool(_HIDDEN_CHARS.search(name))


def _mostly_latin(text: str) -> bool:
    """True if most letters are Latin ("Israel Kamakawiwoʻole" too; modifier letters such
    as ʻ do not count)."""
    letters = [c for c in text if c.isalpha() and unicodedata.category(c) != "Lm"]
    latin = sum("LATIN" in unicodedata.name(c, "") for c in letters)
    return latin * 2 > len(letters)


def latin_name(name: str, sort_name: str | None) -> str | None:
    """The Latin-script name of an artist whose name is in another script, from MusicBrainz's
    sort name: "Aoba, Ichiko" -> "Ichiko Aoba" for 青葉市子, "Seatbelts, The" -> "The
    Seatbelts", "Molchat Doma" for Молчат Дома. None when the name is already Latin, or the
    sort name is not Latin or has more than one comma ("Uehara, Hiromi, Trio Project, The").
    The sort name is the one official romanization; aliases also hold typos meant as search
    hints ("Ryuichi Sakamamoto")."""
    if not name or not sort_name or _mostly_latin(name) or not _mostly_latin(sort_name):
        return None
    parts = [p.strip() for p in sort_name.strip().rstrip(",").split(",")]
    if len(parts) > 2 or not all(parts):
        return None
    out = " ".join(reversed(parts))
    return None if out.casefold() == name.casefold() else out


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
    popularity: float  # log10(1 + listeners), minus ALIAS_PENALTY for aliases

    @classmethod
    def of(cls, name: str, artist_id: int, listeners: int, alias: bool = False) -> SearchKey | None:
        words = _search_form(name)
        if not words:
            return None
        popularity = math.log10(1 + listeners) - (ALIAS_PENALTY if alias else 0.0)
        return cls(f" {words} ", words.replace(" ", ""), artist_id, popularity)


# Match quality, added to popularity (log10 of listeners), so a strong match can beat an artist
# up to ~10x more listened. Example: "dalla" -> Lucio Dalla (whole word) before Dixon Dallas
# (word prefix); "head" -> Radiohead (inner, 25k listeners) before Headache (prefix, 1.3k).
EXACT_BONUS = 10.0  # always first
WORD_BONUS = 1.0  # the name starts with the query, or the query is a whole word ("dalla")
WORD_PREFIX_BONUS = 0.5  # a word in the name starts with the query ("dall")
# An alias match counts as an artist with 100x fewer listeners, so aliases fill gaps but never
# push out real names: "queen" stays Queen, Queens of the Stone Age... not Lana Del Rey ("Queen
# of Coney Island"); an exact alias ("방탄소년단" -> BTS) still comes first thanks to EXACT_BONUS.
ALIAS_PENALTY = 2.0
# Typo tolerance: words shorter than this are never corrected (too many false friends); words
# this long or longer may have 2 typos; a corrected match counts as an artist with ~3x fewer
# listeners; candidates kept per word; respelled queries tried at most (each costs a scan).
MIN_TYPO_WORD = 4
TWO_TYPOS_WORD = 7
TYPO_PENALTY = 0.5
CANDIDATES_PER_WORD = 5
MAX_CORRECTIONS = 10


@dataclass
class ServingData:
    artists: dict[int, ArtistInfo]
    offsets: object  # numpy int64 array, len = max artist id + 2
    neighbor_ids: object  # numpy int32 array
    similarities: object  # numpy float32 array
    search_keys: list[SearchKey]
    snapshot: str
    related: dict[int, frozenset[int]]  # same-project relationships (band members, aliases...)
    # numpy uint8 array, co-listeners per link capped at 255 (~11 MB): only reverse links use it
    co_listeners: object = None

    @classmethod
    def from_folder(cls, folder: Path, snapshot: str) -> ServingData:
        import numpy as np
        import pyarrow as pa
        import pyarrow.parquet as pq

        # The system allocator returns freed memory to the OS (mimalloc keeps it) and avoids
        # apache/arrow#50471 on Streamlit's short-lived script threads.
        pa.set_memory_pool(pa.system_memory_pool())
        index_file = folder / "artist_index.parquet"
        columns = ["artist_id", "artist_mbid", "name", "listeners", "disambiguation"]
        if "sort_name" in pq.read_schema(index_file).names:
            columns.append("sort_name")
        index = pq.read_table(index_file, columns=columns).to_pydict()
        sort_names = index.get("sort_name") or [None] * len(index["artist_id"])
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
        for a, mbid, name, listeners, disambiguation, sort_name in zip(
            index["artist_id"],
            index["artist_mbid"],
            index["name"],
            index["listeners"],
            index["disambiguation"],
            sort_names,
            strict=True,
        ):
            if not name or mbid in SPECIAL_PURPOSE_ARTISTS or disguised(name):
                continue  # no metadata, a placeholder or a look-alike: never shown nor a step
            tier, genre, country = pop[a]
            artists[a] = ArtistInfo(
                a,
                mbid,
                name,
                listeners,
                tier,
                genre,
                country,
                # "Black Party (Black Party)" in the menu says nothing: 50 artists have that
                None if (disambiguation or "").casefold() == name.casefold() else disambiguation,
                latin_name(name, sort_name),
            )

        # Memory matters (Community Cloud guarantees ~690 MB): read the 11 M rows in batches
        # straight into numpy, never holding a second full copy as an Arrow table.
        parquet = pq.ParquetFile(folder / "artist_neighbors.parquet")
        n = parquet.metadata.num_rows
        source = np.empty(n, dtype=np.int32)
        neighbor_ids = np.empty(n, dtype=np.int32)
        similarities = np.empty(n, dtype=np.float32)
        has_co = "co_listeners" in parquet.schema_arrow.names
        co_listeners = np.full(n, 255, dtype=np.uint8)  # older snapshots: no filter
        at = 0
        columns = ["artist_id", "neighbor_id", "similarity"] + (["co_listeners"] if has_co else [])
        for batch in parquet.iter_batches(batch_size=500_000, columns=columns):
            k = batch.num_rows
            source[at : at + k] = batch.column("artist_id").to_numpy()
            neighbor_ids[at : at + k] = batch.column("neighbor_id").to_numpy()
            similarities[at : at + k] = batch.column("similarity").to_numpy()
            if has_co:
                co = batch.column("co_listeners").to_numpy()
                co_listeners[at : at + k] = np.minimum(co, 255).astype(np.uint8)
            at += k
        if source.size and not bool(np.all(source[:-1] <= source[1:])):
            order = np.argsort(source, kind="stable")  # the export is sorted; this is a fallback
            source, neighbor_ids, similarities, co_listeners = (
                source[order],
                neighbor_ids[order],
                similarities[order],
                co_listeners[order],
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
        seen: set[tuple[str, int]] = set()  # (compact form, artist): one key per distinct form
        names = ((a, info.name, False) for a, info in artists.items())
        # the Latin form shown next to a name in another script is searched as a name, not as
        # an alias: "molchat" -> Молчат Дома, "sakamoto" -> 坂本龍一 before its collaborations
        latin = ((a, info.latin_name, False) for a, info in artists.items() if info.latin_name)
        names = itertools.chain(names, latin)
        aliases_file = folder / "artist_aliases.parquet"
        if aliases_file.exists():  # other names: "방탄소년단" for BTS, "Saint Vincent"...
            al = pq.read_table(aliases_file, columns=["artist_id", "alias"])
            pairs = zip(
                al.column("artist_id").to_pylist(), al.column("alias").to_pylist(), strict=True
            )
            names = itertools.chain(names, ((a, n, True) for a, n in pairs if a in artists))
        for a, name, is_alias in names:
            key = SearchKey.of(name, a, artists[a].listeners, alias=is_alias)
            if key is not None and (key.compact, a) not in seen:
                seen.add((key.compact, a))
                search_keys.append(key)
        del seen
        data = cls(
            artists=artists,
            offsets=offsets.astype(np.int64),
            neighbor_ids=neighbor_ids,
            similarities=similarities,
            co_listeners=co_listeners,
            search_keys=search_keys,
            snapshot=snapshot,
            related={a: frozenset(b) for a, b in related.items()},
        )
        _ = data._vocabulary  # build the typo index now, not on the first user's search
        return data

    @classmethod
    def from_hub(cls, repo_id: str, revision: str = "main") -> ServingData:
        from huggingface_hub import HfApi, hf_hub_download
        from huggingface_hub.errors import EntryNotFoundError

        # Pin one commit so the three files always belong to the same snapshot.
        sha = HfApi().dataset_info(repo_id, revision=revision).sha or revision
        log.info("dataset %s at %s", repo_id, sha[:8])
        folder = None
        for table in TABLES + OPTIONAL_TABLES:
            try:
                path = hf_hub_download(
                    repo_id, f"{table}.parquet", repo_type="dataset", revision=sha
                )
            except EntryNotFoundError:
                if table in OPTIONAL_TABLES:
                    log.info("no %s in this snapshot", table)
                    continue
                raise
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

    def reverse_neighbors_of(self, ids: Iterable[int]) -> Mapping[int, Mapping[int, float]]:
        """The artists that have each of ``ids`` among *their* top neighbors. NPMI is
        symmetric, but each artist keeps only its top 100: thousands of niche artists list Bob
        Dylan, while Bob Dylan's 100 are all better known. Only links with at least
        REVERSE_MIN_CO_LISTENERS shared listeners (by the tier of the artist keeping the link).
        A scan of the neighbor array (about 10 ms per
        artist), so it costs no memory; used by ``recommend(reverse_of=...)``."""
        import numpy as np

        out: dict[int, dict[int, float]] = {}
        for a in ids:
            rows = np.flatnonzero(self.neighbor_ids == a)
            sources = np.searchsorted(self.offsets, rows, side="right") - 1
            co = (
                self.co_listeners[rows].tolist()
                if self.co_listeners is not None
                else [255] * len(rows)  # no counts: no filter
            )
            out[a] = {
                int(src): float(sim)
                for src, sim, c in zip(
                    sources.tolist(), self.similarities[rows].tolist(), co, strict=True
                )
                # links from too few shared fans are noise
                if src in self.artists and c >= REVERSE_MIN_CO_LISTENERS[self.artists[src].tier]
            }
        return out

    def search(self, query: str, limit: int = 10) -> list[ArtistInfo]:
        """Artists matching ``query``, ignoring case, accents and punctuation.

        Punctuation counts as a space and the query may appear anywhere inside the words, so
        "alt-j" and "alt j" find "alt‐J", "dalla" finds "Lucio Dalla" and "head" finds
        "Radiohead". Typing without spaces works on the whole name only ("altj", "acdc"), never
        across words ("daniele" does not match "Daniel Everidge"). Results are
        ranked by match quality (exact name, name start or whole word such as a surname, word
        start, anywhere) plus popularity: see the ``*_BONUS`` constants. MusicBrainz aliases
        count like names ("방탄소년단" finds BTS); each artist appears once, with its best match.

        With fewer than ``limit`` results, words found in no name are corrected for typos
        ("luccio dalla" -> "lucio dalla"), see ``_corrections``; those results rank lower.
        """
        q = _search_form(query)
        if not q:
            return []
        if len(q.replace(" ", "")) < 2:
            # one character matches inside thousands of names: only names of one character
            # ("X", "V", "+", "嵐"), never a part of a word nor a typo correction
            exact = {}
            for k in self.search_keys:
                if k.compact == q and k.popularity > exact.get(k.artist_id, -math.inf):
                    exact[k.artist_id] = k.popularity
            top = heapq.nlargest(limit, ((score, -a) for a, score in exact.items()))
            return [self.artists[-neg_id] for _, neg_id in top]
        best = self._scores(q)
        exact_name = any(score >= EXACT_BONUS - ALIAS_PENALTY for score in best.values())
        if len(best) < limit and not exact_name:
            found = 0
            for corrected in self._corrections(q):
                # a respelling is a guess: it never counts as an exact name, so "molchat" ->
                # "mocha" cannot outrank a real whole-word match (Molchat Doma)
                scores = self._scores(corrected, exact_bonus=WORD_BONUS)
                for a, score in scores.items():
                    score -= TYPO_PENALTY
                    if score > best.get(a, -math.inf):
                        best[a] = score
                found += len(scores)
                if found >= limit:  # closest spellings first: stop once the list is full
                    break
        top = heapq.nlargest(limit, ((score, -a) for a, score in best.items()))
        return [self.artists[-neg_id] for _, neg_id in top]

    def _scores(self, q: str, exact_bonus: float = EXACT_BONUS) -> dict[int, float]:
        """Best score of each artist whose name or alias matches the search form ``q``."""
        qc = q.replace(" ", "")
        whole, start = f" {q} ", f" {q}"
        best: dict[int, float] = {}  # artist -> best score over its name and aliases
        for k in self.search_keys:
            if qc not in k.compact:
                continue
            if k.compact == qc:
                bonus = exact_bonus
            elif q in k.words:
                if whole in k.words or k.words.startswith(start):
                    bonus = WORD_BONUS
                elif start in k.words:
                    bonus = WORD_PREFIX_BONUS
                else:
                    bonus = 0.0
            else:  # spans a word boundary: "daniele" in "Daniel Everidge"
                continue
            score = bonus + k.popularity
            if score > best.get(k.artist_id, -1.0):
                best[k.artist_id] = score
        return best

    @functools.cached_property
    def _vocabulary(self) -> tuple[list[str], dict[str, float]]:
        """Sorted distinct words of all names and aliases, and the best popularity of each."""
        popularity: dict[str, float] = {}
        for k in self.search_keys:
            for word in k.words.split():
                if k.popularity > popularity.get(word, -math.inf):
                    popularity[word] = k.popularity
        return sorted(popularity), popularity

    def _corrections(self, q: str) -> list[str]:
        """Up to ``MAX_CORRECTIONS`` other spellings of ``q``, most plausible first.

        Every word of 4+ characters may be respelled, even a real one ("danielle" is a word,
        but "pino danielle" means Pino Daniele): 1 typo for 4-6 characters, 2 for longer words.
        A typo is one letter added, removed, changed or two letters swapped (OSA distance).

        Short words have dozens of neighbors ("dala": daya, gala, data... dalla is 14th by
        popularity), so the other words of the query act as anchors: spellings found in names
        that also contain another query word ("lucio" -> Lucio Dalla, Lucio Battisti) come
        first, then the closest and most listened. A word kept as typed counts as a candidate
        too, so a word still being typed ("dall") is not forced into a correction. When every
        word is real but misspelled ("luccio dala"), a second round anchors on the respellings.
        """
        vocabulary, popularity = self._vocabulary
        words = q.split()
        # Two rounds: a word anchors the others with its spelling as typed and, in the second
        # round, with its candidate respellings too. Both words of "luccio dala" are real
        # (Natalie Di Luccio, Dala), so only "lucio" (a respelling) leads "dala" to "dalla".
        groups = [{w} & popularity.keys() for w in words]
        for _ in range(2):
            options = self._options(words, self._cooccurring(groups))
            groups = [g | {w for w, d, _ in o if d} for g, o in zip(groups, options, strict=True)]
        combos = sorted(
            (c for c in itertools.product(*options) if any(d for _, d, _ in c)),
            key=lambda c: (
                sum(d for _, d, _ in c) - sum(a for _, _, a in c),
                -sum(popularity.get(w, 0.0) for w, _, _ in c),
            ),
        )
        return [" ".join(w for w, _, _ in c) for c in combos[:MAX_CORRECTIONS]]

    def _options(
        self, words: list[str], anchored: list[set[str]]
    ) -> list[list[tuple[str, int, int]]]:
        """Per query word: (spelling, typos, anchored) candidates, best first."""
        from rapidfuzz import process
        from rapidfuzz.distance import OSA

        vocabulary, popularity = self._vocabulary
        options: list[list[tuple[str, int, int]]] = []
        for i, word in enumerate(words):
            if len(word) < MIN_TYPO_WORD:
                options.append([(word, 0, 0)])
                continue
            cutoff = 1 if len(word) < TWO_TYPOS_WORD else 2
            near = set().union(*(anchored[j] for j in range(len(words)) if j != i))
            local = {
                w: int(d)
                for w, d, _ in process.extract(
                    word, list(near), scorer=OSA.distance, score_cutoff=cutoff, limit=None
                )
            }
            found = [
                (w, int(d), 0)
                for w, d, _ in process.extract(
                    word, vocabulary, scorer=OSA.distance, score_cutoff=cutoff, limit=None
                )
                if w not in local
            ]
            ranked = sorted(
                [(w, d, 1) for w, d in local.items()] + found,
                key=lambda m: (-m[2], m[1], -popularity[m[0]]),
            )
            ranked = [m for m in ranked if m[0] != word][:CANDIDATES_PER_WORD]
            j = bisect.bisect_left(vocabulary, word)
            as_typed = j < len(vocabulary) and vocabulary[j].startswith(word)
            options.append(([(word, 0, 0)] if as_typed else []) + ranked)
        return options

    def _cooccurring(self, groups: list[set[str]]) -> list[set[str]]:
        """For each query word, the words of the names containing one of its spellings."""
        out: list[set[str]] = [set() for _ in groups]
        anchors = set().union(*groups)
        if len(groups) < 2 or not anchors:
            return out
        for k in self.search_keys:
            names = k.words.split()
            if anchors.isdisjoint(names):
                continue
            for i, group in enumerate(groups):
                if not group.isdisjoint(names):
                    out[i].update(names)
        return out
        for k in self.search_keys:
            for i, padded in anchors:
                if padded in k.words:
                    out[i].update(k.words.split())
        return out
