-- Per-artist listeners and plays, with and without bots. Popularity uses the non-bot numbers.
select
    l.artist_mbid,
    count_if(not u.is_bot) as listeners,
    coalesce(sum(case when not u.is_bot then l.plays end), 0) as plays,
    count(*) as listeners_incl_bots,
    sum(l.plays) as plays_incl_bots,
    min(case when not u.is_bot then l.first_listen end) as first_listen,
    max(case when not u.is_bot then l.last_listen end) as last_listen
from {{ ref('stg_user_artist_listens') }} as l
inner join {{ ref('int_users') }} as u
    on l.user_id = u.user_id
group by l.artist_mbid
