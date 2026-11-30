-- Bots must never reach the model input.
select m.user_id
from {{ ref('user_artist_matrix') }} as m
inner join {{ ref('int_users') }} as u
    on m.user_id = u.user_id
where u.is_bot
