-- Removing bots can only lower an artist's numbers.
select artist_mbid
from {{ ref('artist_popularity') }}
where listeners > listeners_incl_bots or plays > plays_incl_bots
