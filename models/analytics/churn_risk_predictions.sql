with customers as (
    select * from {{ ref('dim_customers') }}
),

engagement as (
    select * from {{ ref('fct_customer_engagement') }}
),

sentiment as (
    select * from {{ ref('fct_support_sentiment') }}
),

enriched as (
    select
        c.customer_id,
        c.email,
        c.country_code,
        c.current_plan,
        c.subscription_status,
        c.monthly_recurring_revenue,
        c.is_active_subscriber,
        
        coalesce(e.total_logins, 0) as total_logins,
        e.days_since_last_login,
        coalesce(s.total_tickets_created, 0) as total_tickets_created,
        coalesce(s.negative_tickets_count, 0) as negative_tickets_count,
        coalesce(s.open_tickets_count, 0) as open_tickets_count,
        
        -- Business Logic: Compute Churn Risk Score points
        (
            -- Inactivity points
            case 
                when e.days_since_last_login is null then 40 -- Registered but never logged in
                when e.days_since_last_login > 30 then 40    -- Inactive for over a month
                when e.days_since_last_login >= 14 then 20   -- Inactive for 2-4 weeks
                else 0
            end +
            -- Negative sentiment points
            case 
                when s.negative_tickets_count > 0 then 30    -- Has negative tickets
                else 0
            end +
            -- Billing issue points
            case 
                when c.subscription_status = 'past_due' then 30 -- Billing failure
                else 0
            end
        ) as churn_risk_score
    from customers c
    left join engagement e on c.customer_id = e.customer_id
    left join sentiment s on c.customer_id = s.customer_id
),

classified as (
    select
        *,
        case
            when not is_active_subscriber then 'CHURNED'
            when churn_risk_score >= 60 then 'HIGH RISK'
            when churn_risk_score >= 30 then 'MEDIUM RISK'
            else 'LOW RISK'
        end as churn_risk_category
    from enriched
)

select * from classified
