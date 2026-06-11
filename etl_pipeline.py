import os
import pandas as pd
from dotenv import load_dotenv
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas
import requests
import time

# Load environment variables from .env file
load_dotenv()

# Configure NVIDIA API keys (primary and backup)
NVIDIA_API_KEY_PRIMARY = os.getenv("NVIDIA_API_KEY_PRIMARY")
NVIDIA_API_KEY_BACKUP = os.getenv("NVIDIA_API_KEY_BACKUP")

NVIDIA_KEYS = []
if NVIDIA_API_KEY_PRIMARY:
    NVIDIA_KEYS.append({
        "key": NVIDIA_API_KEY_PRIMARY,
        "model": "minimaxai/minimax-m2.7" if "TCpX4" in NVIDIA_API_KEY_PRIMARY else "moonshotai/kimi-k2.6",
        "name": "PRIMARY"
    })
if NVIDIA_API_KEY_BACKUP:
    NVIDIA_KEYS.append({
        "key": NVIDIA_API_KEY_BACKUP,
        "model": "minimaxai/minimax-m2.7" if "TCpX4" in NVIDIA_API_KEY_BACKUP else "moonshotai/kimi-k2.6",
        "name": "BACKUP"
    })

# Fallback to legacy key name if primary and backup are not defined
if not NVIDIA_KEYS:
    legacy_key = os.getenv("NVIDIA_API_KEY")
    if legacy_key:
        NVIDIA_KEYS.append({
            "key": legacy_key,
            "model": "minimaxai/minimax-m2.7" if "TCpX4" in legacy_key else "moonshotai/kimi-k2.6",
            "name": "LEGACY"
        })

CURRENT_KEY_INDEX = 0
API_SUSPENDED = False

if NVIDIA_KEYS:
    print(f"NVIDIA API configured with {len(NVIDIA_KEYS)} key(s).")
    for key_info in NVIDIA_KEYS:
        print(f"  - {key_info['name']} key using model '{key_info['model']}'")
else:
    print("WARNING: No NVIDIA API keys found in environment variables. Falling back to rule-based sentiment classifier.")

def classify_sentiment_llm(text):
    """Classifies sentiment using NVIDIA API with failover support for primary/backup keys and retry logic."""
    global CURRENT_KEY_INDEX, API_SUSPENDED
    
    if not NVIDIA_KEYS or API_SUSPENDED:
        return None
        
    prompt = f"""
    Analyze the sentiment of the following customer support ticket.
    Respond with exactly one of these words: POSITIVE, NEUTRAL, or NEGATIVE.
    Do not include any other text, explanation, or punctuation.
    
    Ticket: "{text}"
    """
    
    max_retries = 2
    base_delay = 5  # seconds
    
    while CURRENT_KEY_INDEX < len(NVIDIA_KEYS):
        key_info = NVIDIA_KEYS[CURRENT_KEY_INDEX]
        api_key = key_info["key"]
        model_name = key_info["model"]
        key_name = key_info["name"]
        
        print(f"  Attempting sentiment classification using {key_name} key and model '{model_name}'...")
        
        for attempt in range(max_retries):
            try:
                from openai import OpenAI
                client = OpenAI(base_url="https://integrate.api.nvidia.com/v1", api_key=api_key)
                response = client.chat.completions.create(
                    model=model_name,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=1.0,
                    top_p=0.95,
                    max_tokens=100
                )
                
                sentiment = response.choices[0].message.content.strip().upper()
                
                # Clean up any unexpected markdown formatting
                sentiment = sentiment.replace("*", "").replace("`", "")
                
                if sentiment in ["POSITIVE", "NEUTRAL", "NEGATIVE"]:
                    return sentiment
                # Fallback if model returned extra words
                if "NEGATIVE" in sentiment: return "NEGATIVE"
                if "POSITIVE" in sentiment: return "POSITIVE"
                return "NEUTRAL"
            except Exception as e:
                error_msg = str(e)
                print(f"  Error with {key_name} key (Attempt {attempt+1}/{max_retries}): {error_msg}")
                
                is_rate_limit = "429" in error_msg or "rate limit" in error_msg.lower() or "too many requests" in error_msg.lower()
                is_auth_error = "401" in error_msg or "unauthorized" in error_msg.lower() or "invalid api key" in error_msg.lower()
                
                if is_rate_limit:
                    if attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt)
                        print(f"  Rate limit hit for {key_name} key. Waiting {delay}s before retrying...")
                        time.sleep(delay)
                        continue
                    else:
                        print(f"  {key_name} key rate limit/quota exhausted. Failing over to next key...")
                        break
                elif is_auth_error:
                    print(f"  {key_name} key authentication failed. Failing over to next key...")
                    break
                else:
                    if attempt < max_retries - 1:
                        time.sleep(1)
                        continue
                    else:
                        print(f"  {key_name} key failed consistently. Failing over to next key...")
                        break
                        
        # Move to next key if current key failed or got exhausted
        CURRENT_KEY_INDEX += 1
        
    print("  ALL NVIDIA API KEYS EXHAUSTED OR FAILED. Falling back to rule-based classifier.")
    API_SUSPENDED = True
    return None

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
        if NVIDIA_KEYS and idx < 5:
            sentiment = classify_sentiment_llm(desc)
            if sentiment is not None:
                # Sleep 1 second between calls to keep rate under limits
                time.sleep(1.0) 
            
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
