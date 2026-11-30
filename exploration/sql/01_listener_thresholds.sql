-- How many artists have at least N distinct listeners (24 months, all users)?
SELECT
  t AS min_listeners,
  COUNTIF(listeners >= t) AS artists,
  ROUND(100 * COUNTIF(listeners >= t) / COUNT(*), 2) AS pct_artists
FROM artist_stats, UNNEST([1, 2, 5, 10, 20, 30, 50, 100, 200, 500, 1000, 2000, 5000, 10000]) AS t
GROUP BY t
ORDER BY t
