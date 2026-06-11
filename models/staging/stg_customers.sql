with source as (
    select * from {{ source('raw_saas', 'customers') }}
),

cleaned as (
    select
        customer_id,
        nullif(email, '') as email,
        coalesce(nullif(country, ''), 'UNKNOWN') as country_code
    from source
)

select * from cleaned
