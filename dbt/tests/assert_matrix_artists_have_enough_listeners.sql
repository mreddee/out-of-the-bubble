-- Every artist in the model input has at least min_listeners non-bot listeners.
select m.artist_mbid
from {{ ref('user_artist_matrix') }} as m
inner join {{ ref('artist_popularity') }} as a
    on m.artist_mbid = a.artist_mbid
where a.listeners < {{ var('min_listeners') }}
