"""Serving data for the app: the three artist-level tables, loaded once into memory.

The neighbor table (11 M rows) is kept as a CSR-like structure: arrays sorted by artist id plus an
``offsets`` array, so the neighbors of artist ``a`` are ``neighbor_id[offsets[a]:offsets[a + 1]]``.
A lookup is an array slice (microseconds), and the whole table takes ~100 MB of RAM.

Files come from the public Hugging Face dataset (``HF_DATASET_REPO``) or from a local folder.
"""

from __future__ import annotations

import logging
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


@dataclass
class ServingData:
    artists: dict[int, ArtistInfo]
    offsets: object  # numpy int64 array, len = max artist id + 2
    neighbor_ids: object  # numpy int32 array
    similarities: object  # numpy float32 array
    search_keys: list[tuple[str, int]]  # (folded name, artist id), most listened first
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
        search_keys = sorted(
            ((fold(info.name), a) for a, info in artists.items()),
            key=lambda kv: (-artists[kv[1]].listeners, kv[1]),
        )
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
        """Artists whose name contains ``query`` (accent-insensitive).

        Exact matches first, then names starting with the query, then the rest; within each
        group the most listened first.
        """
        q = fold(query.strip())
        if len(q) < 2:
            return []
        exact, prefix, inner = [], [], []
        for key, a in self.search_keys:
            if key == q:
                exact.append(a)
            elif key.startswith(q):
                prefix.append(a)
            elif q in key:
                inner.append(a)
        return [self.artists[a] for a in (exact + prefix + inner)[:limit]]
