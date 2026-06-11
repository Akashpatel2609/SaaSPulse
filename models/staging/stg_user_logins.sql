with source as (
    select * from {{ source('raw_saas', 'user_logins') }}
),

cleaned as (
    select
        login_id,
        user_id as customer_id,
        
        -- Parse mixed date-time formats in Snowflake
        case 
            when login_timestamp like '%/%' then try_to_timestamp(login_timestamp, 'DD/MM/YYYY HH24:MI')
            else try_to_timestamp(login_timestamp)
        end as login_timestamp,
        
        -- Clean invalid or empty IP addresses
        case 
            when ip_address = 'invalid_ip_addr' or ip_address = '' then null 
            else ip_address 
        end as ip_address,
        
        coalesce(nullif(device_type, ''), 'UNKNOWN') as device_type
    from source
)

select * from cleaned
