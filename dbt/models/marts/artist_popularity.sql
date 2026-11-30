-- One row per artist: non-bot popularity, tier and display metadata (gold).
select
    a.artist_mbid,
    m.name,
    a.listeners,
    a.plays,
    {{ popularity_tier('a.listeners') }} as tier,
    a.listeners >= {{ var('min_listeners') }}
        and a.listeners < {{ var('tier_mainstream_min') }} as is_recommendable,
    m.top_genre,
    m.top_tag,
    m.country,
    m.area,
    m.artist_type,
    m.begin_year,
    a.listeners_incl_bots,
    a.plays_incl_bots,
    a.first_listen,
    a.last_listen
from {{ ref('int_artist_listeners') }} as a
left join {{ ref('stg_artist_metadata') }} as m
    on a.artist_mbid = m.artist_mbid
