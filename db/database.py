import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:pass123@localhost:5432/ai_support"
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,     # Verify connections before use
    pool_size=5,            # Connection pool size
    max_overflow=10,
    echo=False              # Set True to see SQL queries in console
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False
)

Base = declarative_base()


def get_db():
    """Dependency for FastAPI routes that need a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
