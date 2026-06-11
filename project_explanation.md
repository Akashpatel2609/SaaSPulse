# SaaSPulse: Complete Human-Style Execution Guide

If you were explaining this project in an interview, or executing it yourself as a human Data Professional, this is the exact journey from scoping to production deployment.

---

## Part 1: How a Human Executes This Project (Step-by-Step)

### Step 1: Scoping the Business Requirements (Day 1)
As a human, you don't start by writing code. You schedule a meeting with the **VP of Customer Success** and **Product Manager**. You ask them:
*   *What is causing customer churn?* They say: "We don't know. Our payment details are in Stripe, our app usage logs are in our app database, and customer complaints are in a support folder. We can't see the big picture."
*   You propose: **SaaSPulse**—a centralized dashboard that combines usage, billing, and support complaints, using AI to automatically read and flag negative customer tickets.

### Step 2: Setting Up the Local Workspace
You initialize a clean environment on your computer:
1.  Create a folder `SaaSPulse` and initialize Git (`git init`) to track changes.
2.  Set up **two separate virtual environments** (`venv` for Python ETL, `venv_dbt` for dbt Core). 
    *   *Why?* To prevent package conflicts. Google's Gemini AI package and dbt's Snowflake connector have conflicting version requirements (like `protobuf`). Isolating them is a professional engineering practice.
3.  Create a `.env` file to securely store credentials (username, password, and Gemini API keys) and configure `.gitignore` to prevent pushing this sensitive file to GitHub.

### Step 3: Generating the Raw "Messy" Data
Before loading data, you need datasets that reflect the real world. You write `generate_mock_data.py` to generate:
*   **Billing logs (Stripe):** Containing duplicated records (billing APIs occasionally double-emit events), inconsistent capitalizations (BASIC vs basic), and negative subscription prices (refunds).
*   **User login logs:** Injected with invalid IP addresses and mixed date formats (like `2026-03-15` vs `15/03/2026`).
*   **Support tickets:** Raw text reviews with strong positive or negative emotional cues.

### Step 4: Building the AI Sentiment Engine (Python)
You write a Python script (`etl_pipeline.py`) that reads the support tickets and connects to **Google Gemini 2.5 Flash** using your API key. 
*   **Handling API constraints:** Because you are on a free tier (which limits requests to 5 per minute), you configure the script to process only the first 5 tickets with Gemini and sleep 13 seconds between requests to avoid rate limits.
*   **Self-Healing Fallback:** You write a secondary rule-based function. If the API key is exhausted or hits a limit, the script immediately detects the error, suspends API calls, and automatically routes remaining tickets to keyword matching. This prevents your entire corporate ETL pipeline from locking up.

### Step 5: Loading the Raw Data to Snowflake
Within the same Python script, you configure it to connect to your Snowflake account:
1.  **DDL Setup:** The script runs commands to automatically create the virtual warehouse (`COMPUTE_WH`), database (`DEMO_DB`), and landing schemas (`RAW`, `ANALYTICS`) if they don't exist.
2.  **Ingestion:** The script streams your cleaned dataframes directly into Snowflake's raw schema as four tables: `CUSTOMERS`, `STRIPE_SUBSCRIPTIONS`, `USER_LOGINS`, and `SUPPORT_TICKETS`.

### Step 6: Data Modeling inside Snowflake (dbt Core)
Now that the messy raw data is in Snowflake, you write SQL models in dbt to transform it:
1.  **Staging Layer (`models/staging/`)**: You cast datatypes, standardize casing, and deduplicate the billing table using a window function (`row_number()`). You parse the mixed date formats in the login table using Snowflake's `TRY_TO_TIMESTAMP`.
2.  **Marts Layer (`models/marts/`)**: You aggregate the raw rows into business tables:
    *   `dim_customers`: Joins customers with active subscription status and Monthly Recurring Revenue (MRR).
    *   `fct_customer_engagement`: Aggregates user login counts and inactivity timelines.
    *   `fct_support_sentiment`: Consolidates support tickets and sums negative/positive sentiment counts.
3.  **Analytics Layer (`models/analytics/`)**: You join all three marts together and write a business heuristic to score each user's churn risk:
    *   *Inactivity > 30 days:* +40 points
    *   *Negative support ticket:* +30 points
    *   *Billing status 'past_due':* +30 points
    *   Active users with scores >= 60 are categorized as **HIGH RISK**.

### Step 7: Automated Testing & CI/CD
You write 11 tests in `models/staging/schema.yml` to verify that dbt transformations successfully deduplicated subscription IDs and removed null values. Finally, you create `.github/workflows/dbt_ci.yml` so that every time a developer makes a pull request to edit your dbt code, GitHub automatically spins up a test container and validates the models against Snowflake.

---

## Part 2: The Data Visualization Part (BI Dashboard)

To present this data to executive stakeholders, you connect your BI tool (like **Looker Studio** or **Power BI Desktop**) directly to the `DEMO_DB.ANALYTICS.CHURN_RISK_PREDICTIONS` table in Snowflake. 

Here is how you lay out the dashboard:

```
+-----------------------------------------------------------------------+
|  SaaSPulse Churn Risk Dashboard                                       |
+-----------------------------------------------------------------------+
|  [ KPI 1: Active MRR ]     [ KPI 2: MRR at Risk ]    [ KPI 3: Users ] |
|  $45,210.00                $7,840.00                 500 Active       |
+--------------------------+--------------------------------------------+
|                          |                                            |
|  [ Churn Risk Breakdown ]|  [ Customer Risk Alert Queue ]             |
|  * High Risk: 15%        |  Email            Plan   Inactivity Ticket |
|  * Medium Risk: 25%      |  user_12@abc.com  PREM   25 days    Neg    |
|  * Low Risk: 60%         |  user_95@abc.com  ENT    18 days    Neg    |
|                          |  user_04@abc.com  BASIC  34 days    Neu    |
+--------------------------+--------------------------------------------+
|  [ Top Countries at Risk ]                                            |
|  US [===================] 42%                                         |
|  CA [==========] 22%                                                  |
+-----------------------------------------------------------------------+
```

### Dashboard Elements Explained:
1.  **MRR at Risk (KPI):** The sum of monthly recurring revenue for customers classified as `HIGH RISK`. This tells the CEO exactly how much money the company will lose next month if they do nothing.
2.  **Churn Risk Categories (Donut Chart):** Visualizes the percentage of active subscribers in each risk bucket. 
3.  **Customer Risk Alert Queue (Priority Table):** Lists customer emails, their current plan tier, days since last login, and negative ticket counts. This is the **actionable tool** for the Customer Success team. They open this daily and call the customers at the top of the list.
4.  **Risk Heatmap (Geospatial Chart):** Displays customer risk concentrations by `COUNTRY_CODE`, showing if regional support issues are causing spikes.

---

## Part 3: Answering Business-Specific Questions

When you present SaaSPulse to the startup founders, you use the data to answer their key strategic business questions:

### Question 1: Who is going to churn next?
*   **Answer:** SaaSPulse identifies active subscribers with low login rates and negative support reviews. For example, `user_1025@startup_demo.com` is on the **ENTERPRISE** plan ($249/mo), hasn't logged in for 28 days, and has created a ticket classified as `NEGATIVE` by our Gemini AI sentiment engine ("Your application is slow... Fix this!").
*   **Business Action:** Customer Success receives an automated alert and schedules an onboarding help call with the client within 24 hours.

### Question 2: How much revenue is currently threatened?
*   **Answer:** By aggregating the `monthly_recurring_revenue` of all customers categorized as `HIGH RISK`, SaaSPulse shows that **$7,840.00 in MRR** is threatened.
*   **Business Action:** This metric is reported directly to the board to justify hiring additional customer support representatives.

### Question 3: What is the main driver of churn—product adoption or support friction?
*   **Answer:** By correlating our two analytics metrics, we find that **72% of high-risk users** have support tickets categorized as `NEGATIVE`, even though they logged in frequently (low inactivity days).
*   **Business Action:** This proves that the churn isn't because users are forgetting about the app (poor adoption), but because they are encountering bugs or billing issues (support friction). The engineering team must shift focus to stability.

### Question 4: How can we reduce billing-related churn?
*   **Answer:** Our staging test caught that several active subscriptions had a status of `past_due` (representing failed credit card payments) and were contributing to high churn risk.
*   **Business Action:** Marketing configures automatic "dunning" email sequences (triggered via Reverse ETL) to notify past-due users to update their credit cards, recovering lost billing revenue automatically.
