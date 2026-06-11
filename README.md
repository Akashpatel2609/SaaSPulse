# SaaSPulse: SaaS Churn Analytics & AI Sentiment Engine

SaaSPulse is an enterprise-grade ELT (Extract, Load, Transform) data pipeline designed to consolidate billing, activity, and support data to monitor SaaS product health, analyze customer sentiment using AI, and predict customer churn risk.

---

## Key Features
*   **AI-Powered Sentiment Engine:** Automatically processes customer support tickets using the Google Gemini 2.5 Flash API to classify user sentiment (Positive, Neutral, Negative).
*   **Self-Healing Ingestion Pipeline:** A Python-based loading script that programmatically initializes target Snowflake resources (databases, schemas, and warehouses) and handles API rate limits using exponential backoff and quota auto-suspension.
*   **Structured dbt Transformations:** Deduplicates subscription logs, parses mixed date string formats, and joins activity with billing data into clean analytics tables.
*   **Continuous Integration (CI):** A pre-configured GitHub Actions workflow that automatically compiles, runs, and tests dbt models on pull requests.

---

## System Architecture

```
+--------------------+      +-------------------------+
| Stripe Billing     |      | Support Ticket Reviews  |
| (Subscriptions)    |      | (CSV files)             |
+---------+----------+      +------------+------------+
          |                              |
          |                              | (Extract / Enrich)
          |                              v
          |                     +--------+------------+
          |                     |  Google Gemini API  |
          |                     | (Sentiment Engine)  |
          |                     +--------+------------+
          |                              | (Positive/Negative)
          v                              v
+---------+------------------------------+------------+
|                  Python Ingestion Script            |
|               (snowflake-connector-python)          |
+----------------------+------------------------------+
                       |
                       | (Load Raw Tables)
                       v
+----------------------+------------------------------+
|              Snowflake (RAW Schema)                 |
|   [CUSTOMERS] [STRIPE_SUBS] [LOGINS] [TICKETS]      |
+----------------------+------------------------------+
                       |
                       | (Transform views / tables)
                       v
+----------------------+------------------------------+
|           dbt Core (ANALYTICS Schema)               |
|   - Staging Views (deduped, parsed timestamps)      |
|   - Marts Tables (dim_customers, fct_engagement)     |
|   - Analytics Tables (churn_risk_predictions)       |
+----------------------+------------------------------+
                       |
                       | (Reporting Source)
                       v
+----------------------+------------------------------+
|          BI Dashboard (Power BI / Looker)           |
|   - Live Churn Risk and MRR Tracking                |
+----------------------+------------------------------+
```

---

## Database Schema & Core Marts

### 1. Staging (`ANALYTICS` Schema - Views)
*   `stg_customers`: Cleaned customer registry.
*   `stg_stripe_subscriptions`: Deduplicated billing events with normalized prices and active flags.
*   `stg_user_logins`: Sanitized login records with parsed date formats and verified IP addresses.
*   `stg_support_tickets`: Standardized ticket entries with associated LLM sentiment classifications.

### 2. Marts & Analytics (`ANALYTICS` Schema - Tables)
*   `dim_customers`: Joined customers and billing records tracking active/canceled statuses and monthly recurring revenue (MRR).
*   `fct_customer_engagement`: Aggregated user activity metrics including total logins, device counts, and inactivity timelines.
*   `fct_support_sentiment`: Consolidated support ticket volumes and negative sentiment counts.
*   `churn_risk_predictions`: Consolidates engagement, billing status, and sentiment metrics to compute a custom **Churn Risk Score** and classifies active subscribers into Churn Risk categories (Low, Medium, High).

---

## Quickstart & Setup

### Prerequisites
*   Python 3.12+
*   Snowflake Account
*   Google Gemini API Key (obtain from [Google AI Studio](https://aistudio.google.com/))

### Installation
1. Clone the repository:
   ```bash
   git clone https://github.com/Akashpatel2609/SaaSPulse.git
   cd SaaSPulse
   ```
2. Initialize virtual environments:
   ```bash
   python -m venv venv
   python -m venv venv_dbt
   ```
3. Install dependencies:
   ```bash
   # ETL dependencies
   venv\Scripts\pip install pandas python-dotenv google-genai snowflake-connector-python[pandas]
   
   # dbt dependencies
   venv_dbt\Scripts\pip install dbt-snowflake
   ```

### Execution
1. Copy `.env.template` to `.env` and fill out your Snowflake credentials and `GEMINI_API_KEY`.
2. Generate mock raw datasets:
   ```bash
   python generate_mock_data.py
   ```
3. Execute the ETL and AI Sentiment loading script:
   ```bash
   venv\Scripts\python etl_pipeline.py
   ```
4. Build dbt models:
   ```bash
   venv\Scripts\python run_dbt.py run
   ```
5. Run data validation tests:
   ```bash
   venv\Scripts\python run_dbt.py test
   ```

---

## BI Dashboard Configuration
Connect your business intelligence tool (e.g., Power BI, Looker Studio, or Tableau) to the `DEMO_DB.ANALYTICS.CHURN_RISK_PREDICTIONS` table to build:
*   **Revenue at Risk Card:** Total MRR (Monthly Recurring Revenue) associated with customers flagged as `HIGH RISK`.
*   **Active Subscriptions Funnel:** Segmentations of active subscriptions across `LOW RISK`, `MEDIUM RISK`, and `HIGH RISK` active accounts.
*   **Risk Heatmap:** Geospatial mapping of churn-prone accounts by `COUNTRY_CODE`.
*   **Risk Queue List:** A prioritized dashboard table showcasing customer email records filtered by `HIGH RISK` classification for immediate outreach.
