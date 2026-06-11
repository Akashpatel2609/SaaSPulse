with source as (
    select * from {{ source('raw_saas', 'support_tickets') }}
),

cleaned as (
    select
        ticket_id,
        customer_id,
        nullif(subject, '') as subject,
        nullif(description, '') as description,
        cast(created_at as timestamp) as created_at_timestamp,
        upper(status) as ticket_status,
        upper(sentiment) as ticket_sentiment
    from source
)

select * from cleaned
