-- MusicBrainz metadata; genres and tags are arrays of {name, count}, most-voted first.
select
    artist_mbid,
    name,
    sort_name,
    type as artist_type,
    gender,
    country,
    area,
    disambiguation,
    begin_year,
    ended,
    genres,
    tags,
    get(genres, 0).name as top_genre,
    get(tags, 0).name as top_tag
from {{ source('bronze', 'artist_metadata') }}
