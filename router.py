"""
Router — resolves a store_id to its full configuration from PostgreSQL.

Every incoming WebSocket connection carries a store_id.
This module fetches the matching Store row and returns it as a dict.
"""
from sqlalchemy.orm import Session
from db.database import SessionLocal
from db.models import Store


async def get_store_config(store_id: str) -> dict | None:
    """
    Look up store configuration by ID.

    Returns:
        dict with all store fields, or None if not found.
    """
    db: Session = SessionLocal()
    try:
        store: Store | None = db.query(Store).filter(Store.id == store_id).first()
        return store.to_dict() if store else None
    finally:
        db.close()
