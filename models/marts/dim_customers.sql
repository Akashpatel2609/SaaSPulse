with customers as (
    select * from {{ ref('stg_customers') }}
),

subscriptions as (
    select * from {{ ref('stg_stripe_subscriptions') }}
),

final as (
    select
        c.customer_id,
        c.email,
        c.country_code,
        s.subscription_id,
        coalesce(s.plan_name, 'FREE') as current_plan,
        coalesce(s.status, 'inactive') as subscription_status,
        coalesce(s.subscription_amount, 0.00) as monthly_recurring_revenue,
        s.created_at_timestamp as subscription_created_at,
        s.canceled_at_timestamp as subscription_canceled_at,
        case 
            when s.status = 'active' then true 
            else false 
        end as is_active_subscriber
    from customers c
    left join subscriptions s on c.customer_id = s.customer_id
)

select * from final
