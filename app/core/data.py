"""Serving data for the app: the three artist-level tables, loaded once into memory.

The neighbor table (11 M rows) is kept as a CSR-like structure: arrays sorted by artist id plus an
``offsets`` array, so the neighbors of artist ``a`` are ``neighbor_id[offsets[a]:offsets[a + 1]]``.
A lookup is an array slice (microseconds), and the whole table takes ~100 MB of RAM.

Files come from the public Hugging Face dataset (``HF_DATASET_REPO``) or from a local folder.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from app.core.recommend import ArtistInfo

TABLES = ("artist_index", "artist_popularity", "artist_neighbors")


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

    @classmethod
    def from_folder(cls, folder: Path, snapshot: str) -> ServingData:
        import numpy as np
        import pyarrow as pa
        import pyarrow.compute as pc
        import pyarrow.parquet as pq

        index = pq.read_table(folder / "artist_index.parquet").to_pydict()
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

        neighbors = pq.read_table(
            folder / "artist_neighbors.parquet", columns=["artist_id", "neighbor_id", "similarity"]
        )
        known = pa.array(sorted(artists), pa.int32())
        neighbors = neighbors.filter(
            pc.and_(
                pc.is_in(neighbors.column("artist_id"), value_set=known),
                pc.is_in(neighbors.column("neighbor_id"), value_set=known),
            )
        )
        order = pc.sort_indices(
            neighbors, sort_keys=[("artist_id", "ascending"), ("similarity", "descending")]
        )
        neighbors = neighbors.take(order)
        source = neighbors.column("artist_id").to_numpy()
        counts = np.bincount(source, minlength=max(artists) + 1)
        offsets = np.concatenate([[0], np.cumsum(counts)]).astype(np.int64)
        search_keys = sorted(
            ((fold(info.name), a) for a, info in artists.items()),
            key=lambda kv: (-artists[kv[1]].listeners, kv[1]),
        )
        return cls(
            artists=artists,
            offsets=offsets,
            neighbor_ids=neighbors.column("neighbor_id").to_numpy(),
            similarities=neighbors.column("similarity").to_numpy(),
            search_keys=search_keys,
            snapshot=snapshot,
        )

    @classmethod
    def from_hub(cls, repo_id: str, revision: str = "main") -> ServingData:
        from huggingface_hub import HfApi, hf_hub_download

        folder = None
        for table in TABLES:
            path = hf_hub_download(
                repo_id, f"{table}.parquet", repo_type="dataset", revision=revision
            )
            folder = Path(path).parent
        sha = HfApi().dataset_info(repo_id, revision=revision).sha or revision
        return cls.from_folder(folder, snapshot=f"hf:{sha[:8]}")

    def neighbors_of(self, ids: Iterable[int]) -> Mapping[int, Mapping[int, float]]:
        out: dict[int, dict[int, float]] = {}
        last = len(self.offsets) - 1
        for a in ids:
            if 0 <= a < last:
                lo, hi = self.offsets[a], self.offsets[a + 1]
                out[a] = dict(
                    zip(
                        self.neighbor_ids[lo:hi].tolist(),
                        self.similarities[lo:hi].tolist(),
                        strict=True,
                    )
                )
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
