-- One row per (user, artist).
select user_id, artist_mbid
from {{ ref('user_artist_matrix') }}
group by user_id, artist_mbid
having count(*) > 1
