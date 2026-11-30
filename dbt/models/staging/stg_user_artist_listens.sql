-- One row per user x artist: the extractor's aggregate without the bronze lineage columns.
select
    user_id,
    artist_mbid,
    plays,
    first_listen,
    last_listen
from {{ source('bronze', 'user_artist_listens') }}
