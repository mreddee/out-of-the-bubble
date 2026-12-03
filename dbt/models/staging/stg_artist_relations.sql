-- Artist-artist relationships as listed in each artist's MusicBrainz document.
select
    artist_mbid,
    related_mbid,
    relation_type,
    direction,
    ended
from {{ source('bronze', 'artist_relations') }}
where artist_mbid != related_mbid
