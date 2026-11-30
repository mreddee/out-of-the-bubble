-- Proposed popularity tiers (distinct listeners over 24 months):
--   mainstream >= 1000 | less_known 200-999 | niche 50-199 | hidden_gems 20-49 | < 20 excluded
-- with their share of plays / pairs and MusicBrainz metadata coverage.
WITH tiered AS (
  SELECT
    a.*,
    CASE
      WHEN listeners >= 1000 THEN '4 mainstream'
      WHEN listeners >= 200 THEN '3 less_known'
      WHEN listeners >= 50 THEN '2 niche'
      WHEN listeners >= 20 THEN '1 hidden_gems'
      ELSE '0 too_few_listeners'
    END AS tier
  FROM artist_stats AS a
)
SELECT
  tier,
  COUNT(*) AS artists,
  MIN(listeners) AS min_listeners,
  MAX(listeners) AS max_listeners,
  ROUND(100 * SUM(plays) / SUM(SUM(plays)) OVER (), 1) AS pct_plays,
  ROUND(100 * SUM(listeners) / SUM(SUM(listeners)) OVER (), 1) AS pct_pairs,
  ROUND(100 * COUNTIF(ARRAY_LENGTH(m.genres) > 0) / COUNT(*), 1) AS pct_with_genres,
  ROUND(100 * COUNTIF(ARRAY_LENGTH(m.tags) > 0) / COUNT(*), 1) AS pct_with_tags,
  ROUND(100 * COUNTIF(m.country IS NOT NULL OR m.area IS NOT NULL) / COUNT(*), 1) AS pct_with_place
FROM tiered
LEFT JOIN artist_metadata AS m USING (artist_mbid)
GROUP BY tier
ORDER BY tier
