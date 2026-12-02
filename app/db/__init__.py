"""Feedback storage on Neon Postgres (``DATABASE_URL``). See ``schema.sql``.

Kept outside ``app/core`` on purpose: the recommendation logic stays pure, and only this module
talks to the database.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")
FEEDBACK_VALUES = ("like", "not_for_me", "already_knew")
DISTANCES = ("near", "sideways", "far")
TIERS = ("less_known", "niche", "hidden_gems")


@dataclass(frozen=True)
class Feedback:
    session_id: str
    artist_mbid: str
    feedback: str
    distance: str
    tier: str
    position: int
    data_snapshot: str

    def __post_init__(self) -> None:
        uuid.UUID(self.session_id)
        uuid.UUID(self.artist_mbid)
        if self.feedback not in FEEDBACK_VALUES:
            raise ValueError(f"feedback must be one of {FEEDBACK_VALUES}")
        if self.distance not in DISTANCES:
            raise ValueError(f"distance must be one of {DISTANCES}")
        if self.tier not in TIERS:
            raise ValueError(f"tier must be one of {TIERS}")
        if not 1 <= self.position <= 100:
            raise ValueError("position must be between 1 and 100")


def new_session_id() -> str:
    """A random, anonymous session id (UUID4): it identifies nothing outside the session."""
    return str(uuid.uuid4())


UPSERT = """
INSERT INTO feedback (session_id, artist_mbid, feedback, distance, tier, position, data_snapshot)
VALUES (%(session_id)s, %(artist_mbid)s, %(feedback)s, %(distance)s, %(tier)s, %(position)s,
        %(data_snapshot)s)
ON CONFLICT (session_id, artist_mbid)
DO UPDATE SET feedback = EXCLUDED.feedback, updated_at = now()
"""


def init_schema(database_url: str) -> None:
    import psycopg

    with psycopg.connect(database_url) as conn:
        conn.execute(SCHEMA.read_text())


def save_feedback(database_url: str, item: Feedback) -> None:
    import psycopg

    with psycopg.connect(database_url, connect_timeout=10) as conn:
        conn.execute(UPSERT, item.__dict__)
