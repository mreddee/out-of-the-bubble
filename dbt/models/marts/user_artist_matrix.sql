-- Training input for the model (gold): non-bot users x artists with enough listeners.
-- weight = ln(1 + plays) damps heavy loopers (CLAUDE.md, ALS implicit feedback).
select
    l.user_id,
    l.artist_mbid,
    l.plays,
    ln(1 + l.plays) as weight,
    l.first_listen,
    l.last_listen
from {{ ref('stg_user_artist_listens') }} as l
inner join {{ ref('int_users') }} as u
    on l.user_id = u.user_id
inner join {{ ref('artist_popularity') }} as a
    on l.artist_mbid = a.artist_mbid
where not u.is_bot
    and a.listeners >= {{ var('min_listeners') }}
