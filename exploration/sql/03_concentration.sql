-- Popularity concentration: cumulative share of plays and of user-artist pairs held by the
-- top-k artists, sampled on a log grid of k (about 300 rows instead of ~940k).
WITH ranked AS (
  SELECT
    ROW_NUMBER() OVER (ORDER BY listeners DESC, artist_mbid) AS artist_rank,
    listeners,
    SUM(plays) OVER (ORDER BY listeners DESC, artist_mbid) / SUM(plays) OVER () AS cum_share_plays,
    SUM(listeners) OVER (ORDER BY listeners DESC, artist_mbid)
      / SUM(listeners) OVER () AS cum_share_pairs
  FROM artist_stats
),
grid AS (
  SELECT DISTINCT CAST(ROUND(POW(10, x / 50)) AS INT64) AS artist_rank
  FROM UNNEST(GENERATE_ARRAY(0, 300)) AS x
)
SELECT ranked.*
FROM ranked JOIN grid USING (artist_rank)
ORDER BY artist_rank
