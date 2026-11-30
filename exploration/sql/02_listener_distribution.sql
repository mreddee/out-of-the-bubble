-- Complementary cumulative distribution: share of artists with >= x listeners, for every x.
SELECT
  listeners,
  SUM(COUNT(*)) OVER (ORDER BY listeners DESC) AS artists_at_least,
  SUM(COUNT(*)) OVER (ORDER BY listeners DESC) / SUM(COUNT(*)) OVER () AS share_at_least
FROM artist_stats
GROUP BY listeners
ORDER BY listeners
