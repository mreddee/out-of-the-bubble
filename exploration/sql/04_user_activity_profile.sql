-- One row per user with the two bot signals and the proposed rule:
--   avg listens per active day > 300   (~17 h of music on *every* active day)
--   OR more than half of the listens < 30 s after the previous one (with >= 100 listens).
SELECT
  user_id,
  listens,
  active_days,
  max_listens_per_day,
  listens / active_days AS avg_listens_per_day,
  share_rapid,
  (listens / active_days > 300 OR (share_rapid > 0.5 AND listens >= 100)) AS is_bot
FROM user_activity
