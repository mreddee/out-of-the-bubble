-- One row per user with the activity signals used by the bot rule.
select
    user_id,
    listens,
    active_days,
    max_listens_per_day,
    rapid_listens,
    share_rapid,
    first_day,
    last_day
from {{ source('bronze', 'user_activity') }}
