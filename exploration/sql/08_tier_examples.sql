-- A deterministic pseudo-random handful of artists per tier, as a sanity check.
WITH tiered AS (
  SELECT
    a.*,
    CASE
      WHEN listeners >= 1000 THEN '4 mainstream'
      WHEN listeners >= 200 THEN '3 less_known'
      WHEN listeners >= 50 THEN '2 niche'
      ELSE '1 hidden_gems'
    END AS tier
  FROM artist_stats AS a
  WHERE listeners >= 20
)
SELECT
  tier,
  m.name,
  listeners,
  COALESCE(m.genres[SAFE_OFFSET(0)].name, m.tags[SAFE_OFFSET(0)].name) AS top_genre_or_tag,
  m.country
FROM tiered
JOIN artist_metadata AS m USING (artist_mbid)
QUALIFY ROW_NUMBER() OVER (PARTITION BY tier ORDER BY FARM_FINGERPRINT(artist_mbid)) <= 8
ORDER BY tier, listeners DESC
