with tickets as (
    select * from {{ ref('stg_support_tickets') }}
),

sentiment_aggregates as (
    select
        customer_id,
        count(ticket_id) as total_tickets_created,
        sum(case when ticket_status = 'OPEN' then 1 else 0 end) as open_tickets_count,
        sum(case when ticket_sentiment = 'NEGATIVE' then 1 else 0 end) as negative_tickets_count,
        sum(case when ticket_sentiment = 'POSITIVE' then 1 else 0 end) as positive_tickets_count,
        sum(case when ticket_sentiment = 'NEUTRAL' then 1 else 0 end) as neutral_tickets_count
    from tickets
    group by customer_id
)

select * from sentiment_aggregates
