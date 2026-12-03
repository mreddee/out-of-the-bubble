-- Unordered pairs of artists linked by a "same project" relationship (band member, alias,
-- collaboration, ...) or co-members of the same band, in both directions so lookups need a
-- single equality join.
with pairs as (
    select distinct
        least(artist_mbid, related_mbid) as artist_a,
        greatest(artist_mbid, related_mbid) as artist_b,
        relation_type
    from {{ ref('stg_artist_relations') }}
    where relation_type in (
        {%- for t in var('same_project_relations') %}
        '{{ t }}'{{ "," if not loop.last }}
        {%- endfor %}
    )
),

-- MusicBrainz links each member to the band, not members to each other: add co-members of
-- the same band (bands up to max_band_size_for_comembers, to skip orchestras and collectives).
membership as (
    select distinct
        -- "member of band" is listed on both documents; the band is the side that is not the
        -- person, i.e. related_mbid when the direction is forward
        case when direction = 'backward' then artist_mbid else related_mbid end as band,
        case when direction = 'backward' then related_mbid else artist_mbid end as member
    from {{ ref('stg_artist_relations') }}
    where relation_type = 'member of band'
),

small_bands as (
    select band
    from membership
    group by band
    having count(*) <= {{ var('max_band_size_for_comembers') }}
),

comembers as (
    select distinct
        least(m1.member, m2.member) as artist_a,
        greatest(m1.member, m2.member) as artist_b,
        'co-member of band' as relation_type
    from membership as m1
    inner join membership as m2
        on m1.band = m2.band and m1.member < m2.member
    inner join small_bands as b
        on m1.band = b.band
),

unordered as (
    select
        artist_a,
        artist_b,
        array_sort(collect_set(relation_type)) as relation_types
    from (
        select * from pairs
        union all
        select * from comembers
    )
    group by artist_a, artist_b
)

select artist_a as artist_mbid, artist_b as related_mbid, relation_types from unordered
union all
select artist_b as artist_mbid, artist_a as related_mbid, relation_types from unordered
