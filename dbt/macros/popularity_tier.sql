{# Popularity tier from distinct (non-bot) listeners; thresholds in dbt_project.yml vars. #}
{% macro popularity_tier(listeners) %}
    case
        when {{ listeners }} >= {{ var('tier_mainstream_min') }} then 'mainstream'
        when {{ listeners }} >= {{ var('tier_less_known_min') }} then 'less_known'
        when {{ listeners }} >= {{ var('tier_niche_min') }} then 'niche'
        when {{ listeners }} >= {{ var('min_listeners') }} then 'hidden_gems'
        else 'too_few_listeners'
    end
{% endmacro %}
