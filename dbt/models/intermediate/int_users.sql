-- Users with the bot flag (rule from the Phase 1 EDA). Bots are flagged, never deleted:
-- they are excluded downstream from the model and from listener counts.
with activity as (
    select
        *,
        listens / active_days as avg_listens_per_day
    from {{ ref('stg_user_activity') }}
),

flagged as (
    select
        *,
        avg_listens_per_day > {{ var('bot_max_avg_listens_per_day') }} as is_heavy_average,
        share_rapid > {{ var('bot_max_share_rapid') }}
            and listens >= {{ var('bot_min_listens_for_rapid') }} as is_mostly_rapid
    from activity
)

select
    *,
    is_heavy_average or is_mostly_rapid as is_bot
from flagged
