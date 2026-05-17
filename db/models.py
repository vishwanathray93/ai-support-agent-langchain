from sqlalchemy import Column, String, Text, DateTime, JSON
from sqlalchemy.sql import func
from db.database import Base


class Store(Base):
    """
    Stores table — one row per merchant store.
    Supports both BigCommerce and Shopify platforms.
    """
    __tablename__ = "stores"

    # Core identity
    id           = Column(String(50), primary_key=True)       # e.g. "shop_abc" or "bc_xyz"
    platform     = Column(String(20), nullable=False)          # "bigcommerce" | "shopify"

    # Shopify credentials
    api_key      = Column(Text, nullable=True)
    api_secret   = Column(Text, nullable=True)
    store_domain = Column(Text, nullable=True)                 # mystore.myshopify.com

    # BigCommerce credentials
    store_hash   = Column(Text, nullable=True)                 # e.g. "abc123"
    client_id    = Column(Text, nullable=True)
    access_token = Column(Text, nullable=True)

    # Agent configuration
    system_prompt   = Column(Text, nullable=True)             # Custom persona per store
    locale          = Column(String(10), default="en")
    escalate_email  = Column(Text, nullable=True)
    tool_whitelist  = Column(JSON, nullable=True)             # PostgreSQL JSONB

    created_at = Column(DateTime, server_default=func.now())

    def to_dict(self) -> dict:
        return {
            "id":            self.id,
            "platform":      self.platform,
            "api_key":       self.api_key,
            "api_secret":    self.api_secret,
            "store_domain":  self.store_domain,
            "store_hash":    self.store_hash,
            "client_id":     self.client_id,
            "access_token":  self.access_token,
            "system_prompt": self.system_prompt,
            "locale":        self.locale,
            "escalate_email":self.escalate_email,
            "tool_whitelist":self.tool_whitelist,
        }

    def __repr__(self):
        return f"<Store id={self.id} platform={self.platform}>"
