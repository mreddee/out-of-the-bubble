-- Every pair appears exactly once in each direction.
select p.artist_mbid, p.related_mbid
from {{ ref('int_same_project_pairs') }} as p
left join {{ ref('int_same_project_pairs') }} as q
    on p.artist_mbid = q.related_mbid and p.related_mbid = q.artist_mbid
group by p.artist_mbid, p.related_mbid
having count(q.artist_mbid) != 1 or count(*) != 1
