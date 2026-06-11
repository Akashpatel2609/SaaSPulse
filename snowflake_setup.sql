-- ==========================================
-- SNOWFLAKE INITIAL ENVIRONMENT SETUP
-- Run this in a Snowflake worksheet (as SYSADMIN or ACCOUNTADMIN role)
-- ==========================================

-- 1. Create a virtual warehouse for computing resources
CREATE OR REPLACE WAREHOUSE COMPUTE_WH 
WITH WAREHOUSE_SIZE = 'XSMALL' 
AUTO_SUSPEND = 60 
AUTO_RESUME = TRUE 
INITIALLY_SUSPENDED = TRUE;

-- 2. Create the main database
CREATE OR REPLACE DATABASE DEMO_DB;

-- 3. Create schemas
-- RAW is where our Python ETL script will load the raw CSV files
CREATE OR REPLACE SCHEMA DEMO_DB.RAW;

-- ANALYTICS is where dbt will write the transformed clean models
CREATE OR REPLACE SCHEMA DEMO_DB.ANALYTICS;

-- 4. Verify everything is created
SHOW DATABASES;
SHOW SCHEMAS IN DATABASE DEMO_DB;
SHOW WAREHOUSES;
