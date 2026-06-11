import os
import pandas as pd
from dotenv import load_dotenv
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas
import requests
import time

# Load environment variables from .env file
load_dotenv()

# Configure NVIDIA API if key is present
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")
API_SUSPENDED = False

if NVIDIA_API_KEY:
    print("NVIDIA API configured successfully.")
else:
    print("WARNING: NVIDIA_API_KEY not found in environment variables. Falling back to rule-based sentiment classifier.")

def classify_sentiment_llm(text):
    """Classifies sentiment using NVIDIA API with retry logic for rate limits."""
    global API_SUSPENDED
    if API_SUSPENDED:
        return None
        
    max_retries = 3
    base_delay = 5  # seconds
    
    prompt = f"""
    Analyze the sentiment of the following customer support ticket.
    Respond with exactly one of these words: POSITIVE, NEUTRAL, or NEGATIVE.
    Do not include any other text, explanation, or punctuation.
    
    Ticket: "{text}"
    """
    
    invoke_url = "https://integrate.api.nvidia.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {NVIDIA_API_KEY}",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "moonshotai/kimi-k2.6",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 1.00,
        "top_p": 1.00,
        "max_tokens": 100
    }
    
    for attempt in range(max_retries):
        try:
            response = requests.post(invoke_url, headers=headers, json=payload)
            
            if response.status_code == 429:
                if attempt == max_retries - 1:
                    print("  NVIDIA API KEY IS EXHAUSTED (Rate limit reached). Skipping remaining LLM calls.")
                    API_SUSPENDED = True
                    return None
                delay = base_delay * (2 ** attempt)
                print(f"  Rate limit hit. Waiting {delay}s before retrying (Attempt {attempt+1}/{max_retries})...")
                time.sleep(delay)
                continue
                
            response.raise_for_status()
            res_json = response.json()
            sentiment = res_json['choices'][0]['message']['content'].strip().upper()
            
            # Clean up any unexpected markdown formatting
            sentiment = sentiment.replace("*", "").replace("`", "")
            
            if sentiment in ["POSITIVE", "NEUTRAL", "NEGATIVE"]:
                return sentiment
            # Fallback if model returned extra words
            if "NEGATIVE" in sentiment: return "NEGATIVE"
            if "POSITIVE" in sentiment: return "POSITIVE"
            return "NEUTRAL"
        except Exception as e:
            print(f"Error calling NVIDIA API: {e}. Falling back to NEUTRAL.")
            return "NEUTRAL"
    return "NEUTRAL"

def classify_sentiment_rules(text):
    """Fallback rule-based classifier if Gemini API key is missing or limit reached."""
    text_lower = text.lower()
    negative_words = ["cancel", "refund", "worst", "broken", "terrible", "slow", "crash", "bug", "failing", "double charged", "error 500"]
    positive_words = ["love", "thank", "great", "helpful", "amazing", "fast", "kudos", "awesome", "shoutout"]
    
    if any(word in text_lower for word in negative_words):
        return "NEGATIVE"
    elif any(word in text_lower for word in positive_words):
        return "POSITIVE"
    return "NEUTRAL"

def get_snowflake_connection():
    """Establishes connection to Snowflake and sets up databases/schemas if they don't exist."""
    # Connect without database context first
    conn = snowflake.connector.connect(
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        account=os.getenv("SNOWFLAKE_ACCOUNT")
    )
    
    warehouse = os.getenv("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH").upper()
    database = os.getenv("SNOWFLAKE_DATABASE", "DEMO_DB").upper()
    schema = os.getenv("SNOWFLAKE_SCHEMA", "RAW").upper()
    analytics_schema = "ANALYTICS"
    
    cursor = conn.cursor()
    # Create Warehouse
    cursor.execute(f"CREATE WAREHOUSE IF NOT EXISTS {warehouse} WITH WAREHOUSE_SIZE = 'XSMALL' AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE")
    cursor.execute(f"USE WAREHOUSE {warehouse}")
    
    # Create Database
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {database}")
    cursor.execute(f"USE DATABASE {database}")
    
    # Create Schemas
    cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {analytics_schema}")
    cursor.execute(f"USE SCHEMA {schema}")
    
    cursor.close()
    return conn

def run_pipeline():
    print("--- Starting SaaS Churn & Sentiment ETL Pipeline ---")
    
    # 1. Load Local Data
    print("Loading raw CSV files...")
    customers_df = pd.read_csv("data/customers.csv")
    subscriptions_df = pd.read_csv("data/stripe_subscriptions.csv")
    logins_df = pd.read_csv("data/user_logins.csv")
    tickets_df = pd.read_csv("data/support_tickets.csv")
    
    # 2. AI Integration: Perform Sentiment Analysis on Support Tickets
    print("Analyzing sentiment of support tickets...")
    sentiments = []
    for idx, row in tickets_df.iterrows():
        desc = row["description"]
        # To avoid hitting free tier limits (5 RPM), we process the first 5 tickets with LLM
        # and sleep 13 seconds between calls. The rest are classified by the fast rule fallback.
        sentiment = None
        if NVIDIA_API_KEY and idx < 5:
            sentiment = classify_sentiment_llm(desc)
            if sentiment is not None:
                # Sleep 13 seconds to keep rate under 5 requests per minute
                time.sleep(13.0) 
            
        if sentiment is None:
            sentiment = classify_sentiment_rules(desc)
            
        sentiments.append(sentiment)
        if (idx + 1) % 20 == 0 or (idx + 1) == len(tickets_df):
            print(f"  Processed {idx + 1}/{len(tickets_df)} tickets...")
            
    tickets_df["sentiment"] = sentiments
    
    # Standardize column headers to UPPERCASE for Snowflake compatibility
    customers_df.columns = [c.upper() for c in customers_df.columns]
    subscriptions_df.columns = [c.upper() for c in subscriptions_df.columns]
    logins_df.columns = [c.upper() for c in logins_df.columns]
    tickets_df.columns = [c.upper() for c in tickets_df.columns]
    
    # 3. Connect to Snowflake and Load Data
    print("Connecting to Snowflake...")
    try:
        conn = get_snowflake_connection()
        
        # Write tables to Snowflake RAW schema
        print("Writing CUSTOMERS table to Snowflake...")
        success, nchunks, nrows, _ = write_pandas(
            conn=conn,
            df=customers_df,
            table_name="CUSTOMERS",
            auto_create_table=True,
            overwrite=True
        )
        print(f"  Successfully loaded {nrows} rows.")
        
        print("Writing STRIPE_SUBSCRIPTIONS table to Snowflake...")
        success, nchunks, nrows, _ = write_pandas(
            conn=conn,
            df=subscriptions_df,
            table_name="STRIPE_SUBSCRIPTIONS",
            auto_create_table=True,
            overwrite=True
        )
        print(f"  Successfully loaded {nrows} rows.")
        
        print("Writing USER_LOGINS table to Snowflake...")
        success, nchunks, nrows, _ = write_pandas(
            conn=conn,
            df=logins_df,
            table_name="USER_LOGINS",
            auto_create_table=True,
            overwrite=True
        )
        print(f"  Successfully loaded {nrows} rows.")
        
        print("Writing SUPPORT_TICKETS table to Snowflake...")
        success, nchunks, nrows, _ = write_pandas(
            conn=conn,
            df=tickets_df,
            table_name="SUPPORT_TICKETS",
            auto_create_table=True,
            overwrite=True
        )
        print(f"  Successfully loaded {nrows} rows.")
        
        conn.close()
        print("--- Pipeline completed successfully! ---")
        
    except Exception as e:
        print(f"Error during Snowflake upload: {e}")
        print("\nFix details in your `.env` file and verify Snowflake is running.")

if __name__ == "__main__":
    run_pipeline()
