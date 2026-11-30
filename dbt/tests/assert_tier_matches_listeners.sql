-- Tier boundaries follow the vars, and recommendable means "between the floor and mainstream".
select artist_mbid, listeners, tier, is_recommendable
from {{ ref('artist_popularity') }}
where (tier = 'mainstream' and listeners < {{ var('tier_mainstream_min') }})
    or (tier = 'less_known' and (listeners < {{ var('tier_less_known_min') }}
        or listeners >= {{ var('tier_mainstream_min') }}))
    or (tier = 'niche' and (listeners < {{ var('tier_niche_min') }}
        or listeners >= {{ var('tier_less_known_min') }}))
    or (tier = 'hidden_gems' and (listeners < {{ var('min_listeners') }}
        or listeners >= {{ var('tier_niche_min') }}))
    or (tier = 'too_few_listeners' and listeners >= {{ var('min_listeners') }})
    or is_recommendable != (tier in ('less_known', 'niche', 'hidden_gems'))
