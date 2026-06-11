with logins as (
    select * from {{ ref('stg_user_logins') }}
),

aggregates as (
    select
        customer_id,
        count(login_id) as total_logins,
        min(login_timestamp) as first_login_at,
        max(login_timestamp) as last_login_at,
        count(distinct device_type) as unique_devices_count,
        
        -- Calculate inactivity days relative to the dataset max date (June 10, 2026)
        datediff('day', max(login_timestamp), cast('2026-06-10 19:00:00' as timestamp)) as days_since_last_login
    from logins
    group by customer_id
)

select * from aggregates
