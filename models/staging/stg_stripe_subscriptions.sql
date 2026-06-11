with source as (
    select * from {{ source('raw_saas', 'stripe_subscriptions') }}
),

deduped as (
    select
        subscription_id,
        customer_id,
        upper(plan_name) as plan_name,
        status,
        -- Fix messy negative amounts and nulls
        coalesce(
            case 
                when amount < 0 then amount * -1 
                else amount 
            end, 
            0.00
        ) as subscription_amount,
        cast(created_at as timestamp) as created_at_timestamp,
        cast(nullif(canceled_at, '') as timestamp) as canceled_at_timestamp,
        row_number() over (
            partition by subscription_id 
            order by created_at desc
        ) as row_num
    from source
)

select
    subscription_id,
    customer_id,
    plan_name,
    status,
    subscription_amount,
    created_at_timestamp,
    canceled_at_timestamp,
    case 
        when status = 'canceled' or canceled_at_timestamp is not null then true 
        else false 
    end as is_canceled
from deduped
where row_num = 1
