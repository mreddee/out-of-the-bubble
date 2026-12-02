"""Privacy guards: what gets published to Hugging Face and what gets stored in Neon."""

import uuid

import pyarrow as pa
import pytest

from app.db import Feedback, new_session_id
from jobs.publish_hf import SCHEMAS, validate

MBID = "260b6184-8828-48eb-945c-bc4cb6fc34ca"


def schema_of(columns: dict[str, str]) -> pa.Schema:
    types = {
        "int16": pa.int16(),
        "int32": pa.int32(),
        "string": pa.string(),
        "bool": pa.bool_(),
        "float": pa.float32(),
    }
    return pa.schema([(name, types[t]) for name, t in columns.items()])


def test_expected_schemas_are_accepted() -> None:
    for name, columns in SCHEMAS.items():
        validate(name, schema_of(columns))


def test_user_columns_are_never_published() -> None:
    columns = {**SCHEMAS["artist_neighbors"], "user_id": "int32"}
    with pytest.raises(ValueError, match="user-level"):
        validate("artist_neighbors", schema_of(columns))


def test_unexpected_columns_are_rejected() -> None:
    columns = {**SCHEMAS["artist_index"], "email": "string"}
    with pytest.raises(ValueError, match="unexpected schema"):
        validate("artist_index", schema_of(columns))


def test_session_ids_are_random_uuids() -> None:
    a, b = new_session_id(), new_session_id()
    assert a != b and uuid.UUID(a).version == 4


def test_feedback_is_validated() -> None:
    ok = Feedback(new_session_id(), MBID, "like", "near", "niche", 1, "hf:abc")
    assert ok.feedback == "like"
    for bad in (
        dict(feedback="love"),
        dict(distance="nearby"),
        dict(tier="mainstream"),
        dict(position=0),
        dict(session_id="not-a-uuid"),
    ):
        fields = {**ok.__dict__, **bad}
        with pytest.raises(ValueError):
            Feedback(**fields)
