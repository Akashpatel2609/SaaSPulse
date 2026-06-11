import os
import random
import csv
from datetime import datetime, timedelta

# Define target directory for data
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)

# Configuration
NUM_CUSTOMERS = 500
START_DATE = datetime(2026, 1, 1)
END_DATE = datetime(2026, 6, 10)

def generate_customers():
    customers = []
    for i in range(1, NUM_CUSTOMERS + 1):
        customers.append({
            "customer_id": f"cust_{1000 + i}",
            "email": f"user_{1000 + i}@startup_demo.com" if random.random() > 0.05 else "", # 5% missing emails
            "country": random.choice(["US", "CA", "GB", "DE", "FR", "IN", "AU", None]) # Some null countries
        })
    return customers

def generate_subscriptions(customers):
    subscriptions = []
    plans = [
        {"name": "Basic", "price": 29.00},
        {"name": "Premium", "price": 79.00},
        {"name": "Enterprise", "price": 249.00}
    ]
    
    for cust in customers:
        cust_id = cust["customer_id"]
        # Some customers don't have subscriptions (free tier / signed up but didn't buy)
        if random.random() < 0.15:
            continue
            
        # Create subscription
        sub_id = f"sub_{random.randint(10000, 99999)}"
        plan = random.choice(plans)
        created_at = START_DATE + timedelta(days=random.randint(0, 100))
        
        status = random.choice(["active", "active", "active", "past_due", "canceled"])
        
        canceled_at = None
        if status == "canceled":
            canceled_at = created_at + timedelta(days=random.randint(5, 50))
            
        # Messy data injection: duplicate a subscription record occasionally
        duplicate = random.random() < 0.02
        
        sub_record = {
            "subscription_id": sub_id,
            "customer_id": cust_id,
            "plan_name": plan["name"].upper() if random.random() > 0.05 else plan["name"].lower(), # Messy casing
            "status": status,
            "amount": plan["price"] if random.random() > 0.03 else (plan["price"] * -1 if random.random() > 0.5 else None), # Messy/negative prices
            "created_at": created_at.strftime("%Y-%m-%d %H:%M:%S"),
            "canceled_at": canceled_at.strftime("%Y-%m-%d %H:%M:%S") if canceled_at else ""
        }
        
        subscriptions.append(sub_record)
        if duplicate:
            subscriptions.append(sub_record) # Insert exact duplicate to test dbt deduplication
            
    return subscriptions

def generate_logins(customers):
    logins = []
    devices = ["desktop", "mobile", "tablet", "smart_tv", None]
    
    # Generate logins over time
    login_id_counter = 100000
    for cust in customers:
        cust_id = cust["customer_id"]
        # Highly engaged vs low engaged
        engagement_factor = random.choice([5, 15, 30, 0]) # Number of logins
        
        for _ in range(engagement_factor):
            login_id_counter += 1
            login_time = START_DATE + timedelta(days=random.randint(0, 160), hours=random.randint(0, 23), minutes=random.randint(0, 59))
            
            # Messy data injection: missing/malformed IP addresses
            ip = f"192.168.1.{random.randint(1, 254)}"
            if random.random() < 0.08:
                ip = ""
            elif random.random() < 0.02:
                ip = "invalid_ip_addr"
                
            logins.append({
                "login_id": f"log_{login_id_counter}",
                "user_id": cust_id,
                "login_timestamp": login_time.strftime("%Y-%m-%d %H:%M:%S") if random.random() > 0.05 else login_time.strftime("%d/%m/%Y %H:%M"), # Messy date format mix
                "ip_address": ip,
                "device_type": random.choice(devices)
            })
            
    return logins

def generate_support_tickets(customers):
    tickets = []
    
    # Predefined complaints/praises for sentiment analysis
    negative_tickets = [
        ("Billing issue", "I was charged twice this month! Refund my money immediately or I am canceling my plan."),
        ("App slow/crashing", "Your application is incredibly slow. It crashes every time I try to load the dashboard. Fix this!"),
        ("Terrible service", "This is the worst customer service ever. No one answers my questions and the product is broken."),
        ("Cancellation request", "I want to cancel my subscription. The tool does not work as advertised."),
        ("Bug report", "The export feature is failing with error 500. This is blocking my work.")
    ]
    
    neutral_tickets = [
        ("Password reset", "Can you please help me reset my password? I am locked out of my account."),
        ("Invoice request", "Hi, I need a PDF copy of my invoice for May 2026. Thanks."),
        ("Feature question", "Does your API support webhook notifications for payment events?"),
        ("Account setup", "How do I invite my team members to the dashboard?"),
        ("Plan upgrade", "I would like to upgrade my plan from Basic to Premium. What is the process?")
    ]
    
    positive_tickets = [
        ("Thank you!", "Just wanted to say thank you for the quick help yesterday. Your support agent was amazing!"),
        ("Great product", "We just launched our new dashboard and the team loves it. Kudos to your developers!"),
        ("Feature request", "I love using the filter feature. It would be even better if we could save custom filters."),
        ("Love the speed", "The recent performance update made page loads so much faster. Awesome job!"),
        ("Shoutout", "Special shoutout to the support team for resolving my billing issue in under 5 minutes.")
    ]
    
    ticket_counter = 5000
    for cust in customers:
        cust_id = cust["customer_id"]
        # 25% of customers create tickets, some create multiple
        if random.random() < 0.25:
            num_tickets = random.choice([1, 1, 2])
            for _ in range(num_tickets):
                ticket_counter += 1
                ticket_type = random.choices(["neg", "neu", "pos"], weights=[0.4, 0.4, 0.2])[0]
                
                if ticket_type == "neg":
                    subject, desc = random.choice(negative_tickets)
                elif ticket_type == "neu":
                    subject, desc = random.choice(neutral_tickets)
                else:
                    subject, desc = random.choice(positive_tickets)
                    
                created_at = START_DATE + timedelta(days=random.randint(10, 150))
                
                tickets.append({
                    "ticket_id": f"tkt_{ticket_counter}",
                    "customer_id": cust_id,
                    "subject": subject,
                    "description": desc,
                    "created_at": created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "status": random.choice(["open", "closed"])
                })
                
    return tickets

def write_to_csv(filename, data, headers):
    filepath = os.path.join(DATA_DIR, filename)
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(data)
    print(f"Wrote {len(data)} records to {filepath}")

def main():
    print("Generating mock datasets...")
    customers = generate_customers()
    subscriptions = generate_subscriptions(customers)
    logins = generate_logins(customers)
    tickets = generate_support_tickets(customers)
    
    write_to_csv("customers.csv", customers, ["customer_id", "email", "country"])
    write_to_csv("stripe_subscriptions.csv", subscriptions, ["subscription_id", "customer_id", "plan_name", "status", "amount", "created_at", "canceled_at"])
    write_to_csv("user_logins.csv", logins, ["login_id", "user_id", "login_timestamp", "ip_address", "device_type"])
    write_to_csv("support_tickets.csv", tickets, ["ticket_id", "customer_id", "subject", "description", "created_at", "status"])
    print("Dataset generation completed!")

if __name__ == "__main__":
    main()
