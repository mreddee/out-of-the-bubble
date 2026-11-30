-- Users and listens removed by each part of the bot rule, plus "spike-only" users
-- (one day > 1000 listens but a human average), who are kept: likely history imports.
WITH u AS (
  SELECT
    *,
    listens / active_days > 300 AS heavy_average,
    share_rapid > 0.5 AND listens >= 100 AS mostly_rapid
  FROM user_activity
)
SELECT
  CASE
    WHEN heavy_average AND mostly_rapid THEN 'bot: both signals'
    WHEN heavy_average THEN 'bot: avg > 300/day'
    WHEN mostly_rapid THEN 'bot: > 50% rapid'
    WHEN max_listens_per_day > 1000 THEN 'kept: spike day only'
    ELSE 'kept: normal'
  END AS segment,
  COUNT(*) AS users,
  ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_users,
  SUM(listens) AS listens,
  ROUND(100 * SUM(listens) / SUM(SUM(listens)) OVER (), 1) AS pct_listens,
  ROUND(APPROX_QUANTILES(listens / active_days, 100)[OFFSET(50)]) AS median_avg_per_day,
  APPROX_QUANTILES(max_listens_per_day, 100)[OFFSET(50)] AS median_max_day
FROM u
GROUP BY segment
ORDER BY segment
