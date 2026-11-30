-- Artists with the most plays, and how much of their plays come from bots (5% user sample).
-- Plays are far more skewed than listeners: fan "streaming farms" loop one artist all day.
WITH bots AS (
  SELECT user_id
  FROM user_activity
  WHERE listens / active_days > 300 OR (share_rapid > 0.5 AND listens >= 100)
),
top_artists AS (
  SELECT artist_mbid, listeners, plays
  FROM artist_stats
  ORDER BY plays DESC
  LIMIT 10
),
sample AS (
  SELECT
    s.artist_mbid,
    SUM(s.plays) AS sample_plays,
    SUM(IF(b.user_id IS NOT NULL, s.plays, 0)) AS sample_bot_plays
  FROM user_artist_sample AS s
  JOIN top_artists USING (artist_mbid)
  LEFT JOIN bots AS b USING (user_id)
  GROUP BY s.artist_mbid
)
SELECT
  m.name,
  t.listeners,
  t.plays,
  ROUND(100 * t.plays / (SELECT SUM(plays) FROM artist_stats), 2) AS pct_all_plays,
  ROUND(t.plays / t.listeners) AS plays_per_listener,
  ROUND(100 * s.sample_bot_plays / s.sample_plays, 1) AS pct_bot_plays_in_sample
FROM top_artists AS t
LEFT JOIN sample AS s USING (artist_mbid)
LEFT JOIN artist_metadata AS m USING (artist_mbid)
ORDER BY t.plays DESC
