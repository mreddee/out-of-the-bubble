"""Extract compact artist metadata from the MusicBrainz JSON dump (``artist.tar.xz``).

The dump (CC0, ~2 GB compressed, ~18 GB of JSON lines) is streamed: decompressed and parsed
line by line, never written to disk uncompressed. One output row per artist:

``artist_mbid, name, sort_name, type, gender, country, area, disambiguation, begin_year, ended,
tags, genres`` where ``tags`` / ``genres`` are lists of ``{name, count}`` sorted by count.

In the same pass it writes ``artist_relations``: one row per artist-artist relationship listed in
an artist's document (``artist_mbid, related_mbid, relation_type, direction, ended``), e.g.
"member of band", "is person", "collaboration". Relationships are MusicBrainz core data (CC0).

Usage::

    uv run python -m jobs.extract_artist_metadata data/raw/mb_json_20261128/artist.tar.xz
"""

from __future__ import annotations

import argparse
import json
import logging
import tarfile
from collections.abc import Iterable, Iterator
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

log = logging.getLogger("extract_artist_metadata")

TAG = pa.struct([("name", pa.string()), ("count", pa.int64())])
SCHEMA = pa.schema(
    [
        ("artist_mbid", pa.string()),
        ("name", pa.string()),
        ("sort_name", pa.string()),
        ("type", pa.string()),
        ("gender", pa.string()),
        ("country", pa.string()),
        ("area", pa.string()),
        ("disambiguation", pa.string()),
        ("begin_year", pa.int64()),
        ("ended", pa.bool_()),
        ("tags", pa.list_(TAG)),
        ("genres", pa.list_(TAG)),
    ]
)
RELATION_SCHEMA = pa.schema(
    [
        ("artist_mbid", pa.string()),
        ("related_mbid", pa.string()),
        ("relation_type", pa.string()),
        ("direction", pa.string()),
        ("ended", pa.bool_()),
    ]
)
BATCH_ROWS = 100_000


def _counted(items: Iterable[dict] | None) -> list[dict]:
    """Keep name and count; most-voted first, ties by name; drop non-positive counts."""
    out = [
        {"name": item["name"], "count": int(item.get("count") or 0)}
        for item in items or []
        if item.get("name")
    ]
    return sorted((t for t in out if t["count"] > 0), key=lambda t: (-t["count"], t["name"]))


def _begin_year(life_span: dict | None) -> int | None:
    begin = (life_span or {}).get("begin") or ""
    return int(begin[:4]) if len(begin) >= 4 and begin[:4].isdigit() else None


def artist_record(doc: dict) -> dict:
    """Map one MusicBrainz artist JSON document to an output row."""
    area = doc.get("area") or {}
    return {
        "artist_mbid": doc["id"],
        "name": doc.get("name"),
        "sort_name": doc.get("sort-name"),
        "type": doc.get("type"),
        "gender": doc.get("gender"),
        "country": doc.get("country"),
        "area": area.get("name"),
        "disambiguation": doc.get("disambiguation") or None,
        "begin_year": _begin_year(doc.get("life-span")),
        "ended": (doc.get("life-span") or {}).get("ended"),
        "tags": _counted(doc.get("tags")),
        "genres": _counted(doc.get("genres")),
    }


def artist_relations(doc: dict) -> list[dict]:
    """Artist-artist relationships of one MusicBrainz artist document."""
    out = []
    for rel in doc.get("relations") or []:
        target = rel.get("artist") or {}
        if rel.get("target-type") != "artist" or not target.get("id") or not rel.get("type"):
            continue
        out.append(
            {
                "artist_mbid": doc["id"],
                "related_mbid": target["id"],
                "relation_type": rel["type"],
                "direction": rel.get("direction"),
                "ended": rel.get("ended"),
            }
        )
    return out


def iter_artist_lines(dump: Path) -> Iterator[bytes]:
    """Stream the lines of ``mbdump/artist`` from the .tar.xz without extracting it."""
    with tarfile.open(dump, mode="r|xz") as tar:
        for member in tar:
            if member.name == "mbdump/artist":
                stream = tar.extractfile(member)
                if stream is None:
                    break
                yield from stream
                return
    raise ValueError(f"{dump} has no mbdump/artist member")


def extract(dump: Path, output: Path, relations_output: Path | None = None) -> int:
    """Write artist metadata (and, if requested, artist relations) in one pass over the dump."""
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix(".parquet.tmp")
    rel_tmp = relations_output.with_suffix(".parquet.tmp") if relations_output else None
    rows, relations, batch, rel_batch = 0, 0, [], []
    rel_writer = pq.ParquetWriter(rel_tmp, RELATION_SCHEMA, compression="zstd") if rel_tmp else None
    try:
        with pq.ParquetWriter(tmp, SCHEMA, compression="zstd") as writer:
            for line in iter_artist_lines(dump):
                doc = json.loads(line)
                batch.append(artist_record(doc))
                if rel_writer is not None:
                    rel_batch.extend(artist_relations(doc))
                if len(batch) == BATCH_ROWS:
                    writer.write_table(pa.Table.from_pylist(batch, schema=SCHEMA))
                    rows += len(batch)
                    batch = []
                    if rel_writer is not None and rel_batch:
                        rel_writer.write_table(
                            pa.Table.from_pylist(rel_batch, schema=RELATION_SCHEMA)
                        )
                        relations += len(rel_batch)
                        rel_batch = []
                    if rows % 500_000 == 0:
                        log.info("%d artists, %d relations", rows, relations)
            if batch:
                writer.write_table(pa.Table.from_pylist(batch, schema=SCHEMA))
                rows += len(batch)
            if rel_writer is not None and rel_batch:
                rel_writer.write_table(pa.Table.from_pylist(rel_batch, schema=RELATION_SCHEMA))
                relations += len(rel_batch)
    finally:
        if rel_writer is not None:
            rel_writer.close()
    tmp.replace(output)  # only a complete file gets the final name
    if rel_tmp is not None:
        rel_tmp.replace(relations_output)
        log.info("Wrote %d relations to %s", relations, relations_output)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract artist metadata from the MB JSON dump")
    parser.add_argument("dump", type=Path, help="path to artist.tar.xz")
    parser.add_argument("--output", type=Path, default=Path("data/meta/artist_metadata.parquet"))
    parser.add_argument(
        "--relations-output", type=Path, default=Path("data/meta/artist_relations.parquet")
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    rows = extract(args.dump, args.output, args.relations_output)
    log.info("Wrote %d artists to %s", rows, args.output)


if __name__ == "__main__":
    main()
