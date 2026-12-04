-- Other names of each artist (aliases, legal names, search hints), used by the app's search.
select
    artist_mbid,
    alias,
    alias_type,
    locale,
    coalesce(ended, false) as ended
from {{ source('bronze', 'artist_aliases') }}
where alias is not null and trim(alias) != ''
