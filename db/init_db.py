"""
Run this ONCE to:
  1. Create all PostgreSQL tables
  2. Seed a demo BigCommerce store

Usage:
    python db/init_db.py
"""
import os
from sqlalchemy.orm import Session
from db.database import engine, Base
from db.models import Store
from dotenv import load_dotenv

load_dotenv()


def init_database():
    print("🚀 Initialising database...")

    # 1. Create all tables
    Base.metadata.create_all(bind=engine)
    print("✅ Tables created (stores)")

    # 2. Seed demo store
    with Session(engine) as session:
        existing = session.get(Store, "demo_store")
        if not existing:
            demo_store = Store(
                id="demo_store",
                platform="bigcommerce",

                # ← Replace these with your real BigCommerce credentials
                store_hash=os.getenv("BC_STORE_HASH", "REPLACE_ME"),
                client_id=os.getenv("BC_CLIENT_ID", "REPLACE_ME"),
                access_token=os.getenv("BC_ACCESS_TOKEN", "REPLACE_ME"),
                store_domain="store-demo.mybigcommerce.com",

                system_prompt=(
                    "You are a friendly and professional customer support agent for Demo Store. "
                    "You help customers with their orders, products, and general questions. "
                    "Always be polite, concise, and helpful. "
                    "Use available tools to look up real data — never make up order details. "
                    "If you cannot resolve an issue, offer to escalate to a human agent."
                ),
                escalate_email="support@demostore.com",
                tool_whitelist=[
                    "get_order_status",
                    "get_product_info",
                    "list_customer_orders",
                    "search_faq",
                    "escalate_to_human",
                ],
            )
            session.add(demo_store)
            session.commit()
            print("✅ Demo store seeded (id=demo_store)")
        else:
            print("ℹ️  Demo store already exists — skipping seed")

    print("\n🎉 Database ready. Run: uvicorn app:app --reload --port 8000")
    print("   Then open: http://localhost:8000/chat?store_id=demo_store")


if __name__ == "__main__":
    init_database()
