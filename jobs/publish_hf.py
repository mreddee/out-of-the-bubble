"""Publish the artist-level serving tables to a public Hugging Face dataset.

1. Downloads the tables in ``SCHEMAS`` from the Databricks
   ``serving`` Volume (written by ``pipelines/export_serving.py``) to ``data/serving/<snapshot>/``.
2. Validates them: exactly the expected columns, nothing user-level (privacy), sane row counts.
3. Writes the dataset card (license and attribution) and uploads everything to
   ``HF_DATASET_REPO`` as a **public** dataset.

Usage::

    uv run --env-file .env --extra pipeline --extra app python -m jobs.publish_hf \\
        --snapshot 20261115_24m [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path

log = logging.getLogger("publish_hf")

VOLUME_ROOT = "/Volumes/workspace/out_of_the_bubble/serving"
ROW_GROUP_ROWS = 500_000
SCHEMAS: dict[str, dict[str, str]] = {
    "artist_index": {
        "artist_id": "int32",
        "artist_mbid": "string",
        "name": "string",
        "sort_name": "string",
        "disambiguation": "string",
        "listeners": "int32",
    },
    "artist_popularity": {
        "artist_id": "int32",
        "listeners": "int32",
        "tier": "string",
        "is_recommendable": "bool",
        "top_genre": "string",
        "country": "string",
        "artist_type": "string",
        "begin_year": "int32",
    },
    "artist_neighbors": {
        "artist_id": "int32",
        "neighbor_id": "int32",
        "rank": "int16",
        "similarity": "float",
        "co_listeners": "int32",
    },
    "artist_relations": {
        "artist_id": "int32",
        "related_id": "int32",
        "relation_types": "string",
    },
    "artist_aliases": {
        "artist_id": "int32",
        "alias": "string",
    },
}


def validate(name: str, schema) -> None:
    """Raise if a table's Arrow schema is not exactly the expected, artist-level one."""
    got = {field.name: str(field.type) for field in schema}
    user_columns = [c for c in got if "user" in c.lower()]
    if user_columns:
        raise ValueError(f"{name}: user-level columns are never published: {user_columns}")
    if got != SCHEMAS[name]:
        raise ValueError(f"{name}: unexpected schema {got}, expected {SCHEMAS[name]}")


def download(snapshot: str, out_dir: Path) -> dict[str, Path]:
    from databricks.sdk import WorkspaceClient

    w = WorkspaceClient()
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name in SCHEMAS:
        folder = f"{VOLUME_ROOT}/{snapshot}/{name}"
        parts = [
            e.path
            for e in w.files.list_directory_contents(folder)
            if e.name.startswith("part-") and e.name.endswith(".parquet")
        ]
        if len(parts) != 1:
            raise RuntimeError(f"{folder}: expected one part file, found {len(parts)}")
        target = out_dir / f"{name}.parquet"
        with w.files.download(parts[0]).contents as src, target.open("wb") as dst:
            while chunk := src.read(8 << 20):
                dst.write(chunk)
        paths[name] = target
        log.info("Downloaded %s (%.1f MB)", target, target.stat().st_size / 1e6)
    return paths


def dataset_card(snapshot: str, rows: dict[str, int]) -> str:
    configs = "\n".join(
        f"  - config_name: {name}\n    data_files: {name}.parquet" for name in SCHEMAS
    )
    return f"""---
license: cc-by-nc-sa-3.0
pretty_name: Out of the Bubble — artist neighbors and popularity
tags:
  - music
  - recommendation
  - listenbrainz
  - musicbrainz
size_categories:
  - 10M<n<100M
configs:
{configs}
---

# Out of the Bubble — artist-level serving data

Artist similarity and popularity tables behind
[Out of the Bubble](https://github.com/mreddee/out-of-the-bubble), an app that helps people
discover lesser-known artists related to their taste, with an explained "bridge" for every
suggestion.

**Snapshot:** ListenBrainz full dump of {snapshot[:4]}-{snapshot[4:6]}-{snapshot[6:8]}, last
{snapshot.split("_")[1].rstrip("m")} months of listens.

## Tables

* `artist_index` ({rows["artist_index"]:,} rows): `artist_id` (compact integer key),
  `artist_mbid`, `name`, `sort_name`, `disambiguation`, `listeners`.
* `artist_popularity` ({rows["artist_popularity"]:,} rows): `artist_id`, `listeners`,
  popularity `tier`, `is_recommendable`, `top_genre`, `country`, `artist_type`, `begin_year`.
* `artist_neighbors` ({rows["artist_neighbors"]:,} rows): top-100 neighbors per artist,
  `artist_id`, `neighbor_id`, `rank`, `similarity` (NPMI of co-listening, in [-1, 1]),
  `co_listeners`.
* `artist_relations` ({rows["artist_relations"]:,} rows): `artist_id`, `related_id`,
  `relation_types` — MusicBrainz "same project" relationships (band member, alias,
  collaboration, supporting musician), in both directions.
* `artist_aliases` ({rows["artist_aliases"]:,} rows): `artist_id`, `alias` — other MusicBrainz
  names of the artist (names in other scripts, legal names, search hints), used for search.

* `listeners`: distinct ListenBrainz users who played the artist in the window, **bots
  excluded**. Tiers: `mainstream` ≥ 2,000; `less_known` 200–1,999; `niche` 50–199;
  `hidden_gems` 20–49; `too_few_listeners` < 20.
* Neighbors: normalized pointwise mutual information over users (each user's top 250 artists by
  plays, pairs with ≥ 3 co-listeners). Chosen over implicit ALS in an offline backtest; see the
  repository's `exploration/02_phase3_model_comparison.ipynb`. Pairs linked by a "same project"
  relationship are removed before ranking: their co-listening comes from shared credits.

## Privacy

Only **artist-level aggregates** are published: no user ids, no per-user rows. Pair counts
(`co_listeners`) are at least 3.

## Sources and license

* Listening data: [ListenBrainz](https://listenbrainz.org) dumps, **CC0**.
* Artist names and aliases, MBIDs, country, type, begin year and artist relationships:
  [MusicBrainz](https://musicbrainz.org) core data, **CC0**.
* `top_genre`: derived from MusicBrainz genre/tag associations, which are MusicBrainz
  *supplementary* data licensed **CC BY-NC-SA 3.0** — data © MusicBrainz contributors.

Because of `top_genre`, this dataset as a whole is released under
**CC BY-NC-SA 3.0** (non-commercial, attribution, share-alike). All other columns derive only
from CC0 sources.
"""


# Seeds the app must serve well: 8 suggestions, coming from every seed artist.
SMOKE_SEEDS = (
    ("ennio morricone", "enya", "einaudi"),
    ("bob dylan", "queen", "the strokes"),
    ("bob dylan", "bruce springsteen", "radiohead"),
    ("charli xcx", "caroline polachek", "sophie"),
)
NEAR_MIN = 6  # near · less_known for the groups above
SMOKE_SEARCHES = {"radiohead": "Radiohead", "alt-j": "alt‐J", "luccio dalla": "Lucio Dalla"}


def smoke_test(folder: Path) -> list[str]:
    """Load the files as the app does and check search and recommendations; return problems."""
    from app.core.data import ServingData
    from app.core.recommend import HOPS, recommend

    data = ServingData.from_folder(folder, snapshot="smoke")
    problems = []
    for query, expected in SMOKE_SEARCHES.items():
        found = [a.name for a in data.search(query, limit=3)]
        if expected not in found:
            problems.append(f"search {query!r} -> {found}, expected {expected!r}")
    for group in SMOKE_SEEDS:
        hits = [data.search(q, limit=1) for q in group]
        if not all(hits):
            problems.append(f"seed not found in {group}")
            continue
        seeds = [h[0].artist_id for h in hits]
        for distance in HOPS:
            got = recommend(
                seeds,
                distance,
                "less_known",
                data.neighbors_of,
                data.artists,
                related=data.related,
                reverse_of=data.reverse_neighbors_of,
            )
            sources = {s.path[0] for s in got}
            if any(len(s.path) - 1 != HOPS[distance] for s in got):
                problems.append(
                    f"{group} {distance}: a suggestion is not {HOPS[distance]} hops away"
                )
            # with reverse links (12/12/2026) these popular groups get a full near list even with
            # less_known up to 1,999 listeners (1 artist before both changes); a little slack
            # for future dumps
            if distance == "near" and len(got) < NEAR_MIN:
                problems.append(f"{group} near: {len(got)} suggestions, fewer than {NEAR_MIN}")
            if distance != "near" and (len(got) != 8 or sources != set(seeds)):
                problems.append(
                    f"{group} {distance}: {len(got)} suggestions from "
                    f"{len(sources)}/{len(seeds)} seeds"
                )
    return problems


def publish(snapshot: str, data_dir: Path, dry_run: bool, dump: str = "") -> None:
    import pyarrow.parquet as pq
    from huggingface_hub import HfApi

    repo = os.environ["HF_DATASET_REPO"]
    paths = download(snapshot, data_dir / "serving" / snapshot)
    rows = {}
    for name, path in paths.items():
        # Spark writes one huge row group; small row groups let the app read in batches.
        table = pq.read_table(path)
        pq.write_table(table, path, compression="zstd", row_group_size=ROW_GROUP_ROWS)
        del table
        validate(name, pq.read_schema(path))
        rows[name] = pq.ParquetFile(path).metadata.num_rows
        log.info("%s: %s rows, schema OK", name, f"{rows[name]:,}")
    problems = smoke_test(paths["artist_index"].parent)
    if problems:
        raise SystemExit("Smoke test failed, nothing published:\n- " + "\n- ".join(problems))
    log.info("Smoke test passed (search and 8 suggestions from every seed)")
    card = paths["artist_index"].parent / "README.md"
    card.write_text(dataset_card(snapshot, rows))
    # what is online: read by `jobs.refresh discover` to know if a dump is new
    (card.parent / "snapshot.json").write_text(
        json.dumps({"snapshot": snapshot, "dump": dump, "rows": rows}, indent=2)
    )
    if dry_run:
        log.info("Dry run: nothing uploaded. Card written to %s", card)
        return
    api = HfApi(token=os.environ["HF_TOKEN"])
    # A token scoped to this one dataset may not create repos: only create it when missing.
    if not api.repo_exists(repo, repo_type="dataset"):
        api.create_repo(repo, repo_type="dataset", private=False)
    api.upload_folder(
        repo_id=repo,
        repo_type="dataset",
        folder_path=str(card.parent),
        allow_patterns=["README.md", "snapshot.json", *[f"{n}.parquet" for n in SCHEMAS]],
        commit_message=f"Serving tables for snapshot {snapshot}",
    )
    info = api.dataset_info(repo)
    log.info("Published %s (private=%s, sha=%s)", repo, info.private, info.sha[:8])


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish serving tables to Hugging Face")
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--dump", default="", help="ListenBrainz dump name, for snapshot.json")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    publish(args.snapshot, args.data_dir, args.dry_run, args.dump)


if __name__ == "__main__":
    main()
