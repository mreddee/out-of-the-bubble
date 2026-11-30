-- On the 5% user sample: which share of each artist band's listeners are bots?
-- Tells us whether bots distort the listener counts used for the popularity tiers.
WITH bots AS (
  SELECT user_id
  FROM user_activity
  WHERE listens / active_days > 300 OR (share_rapid > 0.5 AND listens >= 100)
),
pairs AS (
  SELECT s.artist_mbid, b.user_id IS NOT NULL AS is_bot
  FROM user_artist_sample AS s
  LEFT JOIN bots AS b USING (user_id)
)
SELECT
  CASE
    WHEN a.listeners < 5 THEN '1: < 5'
    WHEN a.listeners < 20 THEN '2: 5-19'
    WHEN a.listeners < 50 THEN '3: 20-49'
    WHEN a.listeners < 200 THEN '4: 50-199'
    WHEN a.listeners < 1000 THEN '5: 200-999'
    WHEN a.listeners < 5000 THEN '6: 1000-4999'
    ELSE '7: 5000+'
  END AS listener_band,
  COUNT(*) AS sample_pairs,
  ROUND(100 * COUNTIF(is_bot) / COUNT(*), 1) AS pct_bot_listeners
FROM pairs
JOIN artist_stats AS a USING (artist_mbid)
GROUP BY listener_band
ORDER BY listener_band
