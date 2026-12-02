-- Out of the Bubble: feedback on suggestions (Neon Postgres).
-- Privacy (GDPR): no personal data. session_id is a random UUID created per browser session;
-- no IP address, user agent, username or account is stored.
CREATE TABLE IF NOT EXISTS feedback (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_id    uuid        NOT NULL,
    artist_mbid   uuid        NOT NULL,
    feedback      text        NOT NULL CHECK (feedback IN ('like', 'not_for_me', 'already_knew')),
    distance      text        NOT NULL CHECK (distance IN ('near', 'sideways', 'far')),
    tier          text        NOT NULL CHECK (tier IN ('less_known', 'niche', 'hidden_gems')),
    position      smallint    NOT NULL CHECK (position BETWEEN 1 AND 100),
    data_snapshot text        NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    -- one answer per artist per session: changing it updates the row
    UNIQUE (session_id, artist_mbid)
);

CREATE INDEX IF NOT EXISTS feedback_created_at_idx ON feedback (created_at);
