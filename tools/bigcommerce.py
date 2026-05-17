"""
BigCommerce tools — THE most important file to understand.

Each function decorated with @tool becomes a "skill" the AI can call.
The LLM reads the docstring to decide WHEN and HOW to call each tool.

Real API calls happen when BC_ACCESS_TOKEN is set in .env.
Mock data is returned automatically during demo/dev if credentials are missing.
"""
import httpx
from langchain.tools import tool

# ─── Store context (set once per request by agent.py) ─────────────────────────
_store_ctx: dict = {}

def set_store_context(ctx: dict) -> None:
    """Inject store credentials before building the agent."""
    global _store_ctx
    _store_ctx = ctx

def _headers() -> dict:
    return {
        "X-Auth-Token":  _store_ctx.get("access_token", ""),
        "Content-Type":  "application/json",
        "Accept":        "application/json",
    }

def _base_url() -> str:
    store_hash = _store_ctx.get("store_hash", "")
    return f"https://api.bigcommerce.com/stores/{store_hash}"

def _has_credentials() -> bool:
    token = _store_ctx.get("access_token", "")
    return bool(token and token != "REPLACE_ME")


# ─── Strict Status Map to Prevent AI Hallucinations ──────────────────────────
STATUS_MAP = {
    0: "Incomplete", 1: "Pending", 2: "Shipped", 3: "Partially Shipped",
    4: "Refunded", 5: "Cancelled", 6: "Declined", 7: "Awaiting Payment",
    8: "Awaiting Pickup", 9: "Awaiting Shipment", 10: "Completed",
    11: "Awaiting Fulfillment", 12: "Manual Verification Required",
    13: "Disputed", 14: "Partially Refunded"
}


# ─────────────────────────────────────────────────────────────────────────────
# TOOL 1 — get_order_status
# ─────────────────────────────────────────────────────────────────────────────

@tool
def get_order_status(order_id: str) -> str:
    """
    Get the current status, tracking number, and estimated delivery for an order.

    Use this when a customer asks:
      - "Where is my order?"
      - "What is the status of order #1021?"
      - "Has my order shipped yet?"
      - "When will my package arrive?"

    Args:
        order_id: The numeric order ID. Strip any leading '#' before passing.
                  Example: "1021" not "#1021"
    """
    order_id = order_id.strip().lstrip("#")

    if not _has_credentials():
        return _mock_order_status(order_id)

    try:
        with httpx.Client(timeout=10) as client:
            # ── Fetch order ─────────────────────────────────────────────────
            r = client.get(f"{_base_url()}/v2/orders/{order_id}", headers=_headers())

            if r.status_code == 404:
                return (
                    f"❌ Order #{order_id} was not found.\n"
                    "Please double-check the order number and try again."
                )
            if r.status_code == 401:
                return "⚠️ Authentication error. Please contact store admin."
            if r.status_code != 200:
                return f"⚠️ Could not retrieve order #{order_id} (HTTP {r.status_code})."

            order = r.json()

            # ── Fetch shipments ──────────────────────────────────────────────
            sr = client.get(
                f"{_base_url()}/v2/orders/{order_id}/shipments",
                headers=_headers()
            )
            shipments = sr.json() if sr.status_code == 200 else []

        # Use the exact mapped status to prevent hallucination
        actual_status = STATUS_MAP.get(order.get("status_id"), order.get("status", "Unknown"))
        return _format_order(order, shipments, actual_status)

    except httpx.TimeoutException:
        return "⚠️ The request timed out. Please try again in a moment."
    except Exception as e:
        return f"⚠️ Unexpected error: {str(e)[:120]}"


# ─────────────────────────────────────────────────────────────────────────────
# TOOL 2 — get_product_info
# ─────────────────────────────────────────────────────────────────────────────

@tool
def get_product_info(product_query: str) -> str:
    """
    Search for a product and return its price, stock status, and variants.
    """
    if not _has_credentials():
        return _mock_product_info(product_query)

    try:
        with httpx.Client(timeout=10) as client:
            r = client.get(
                f"{_base_url()}/v3/catalog/products",
                headers=_headers(),
                params={"keyword": product_query, "include": "variants", "limit": 3},
            )

            if r.status_code != 200:
                return f"⚠️ Product search failed (HTTP {r.status_code})."

            products = r.json().get("data", [])

        if not products:
            return (
                f"No products found matching '{product_query}'.\n"
                "Try a different search term or check the product name."
            )

        return "\n\n---\n\n".join(_format_product(p) for p in products[:2])

    except Exception as e:
        return f"⚠️ Error fetching product info: {str(e)[:120]}"


# ─────────────────────────────────────────────────────────────────────────────
# TOOL 3 — list_customer_orders
# ─────────────────────────────────────────────────────────────────────────────

@tool
def list_customer_orders(customer_email: str) -> str:
    """
    List the 5 most recent orders for a customer identified by their email.
    """
    if not _has_credentials():
        return _mock_customer_orders(customer_email)

    try:
        with httpx.Client(timeout=10) as client:
            r = client.get(
                f"{_base_url()}/v2/orders",
                headers=_headers(),
                params={
                    "email": customer_email,
                    "limit": 5,
                    "sort": "date_created:desc",
                },
            )

            if r.status_code != 200:
                return f"⚠️ Could not retrieve orders for {customer_email} (HTTP {r.status_code})."

            orders = r.json()

        if not orders:
            return f"No orders found for **{customer_email}**."

        lines = [f"📋 **Recent Orders for {customer_email}:**\n"]
        for o in orders:
            actual_status = STATUS_MAP.get(o.get("status_id"), o.get("status", "Unknown"))
            status_icon = _status_icon(actual_status)
            
            # THE MAGIC FIX: This generates the clickable buttons in the UI!
            lines.append(
                f"{status_icon} Order **#{o['id']}** — {actual_status} — ${o.get('total_inc_tax', '0.00')}\n"
                f"[[Check order #{o['id']}]]\n"
            )

        return "\n".join(lines)

    except Exception as e:
        return f"⚠️ Error fetching order history: {str(e)[:120]}"


# ─────────────────────────────────────────────────────────────────────────────
# Formatting helpers
# ─────────────────────────────────────────────────────────────────────────────

def _status_icon(status: str) -> str:
    icons = {
        "Pending":              "⏳",
        "Awaiting Payment":     "💳",
        "Awaiting Fulfillment": "📦",
        "Awaiting Shipment":    "🏭",
        "Partially Shipped":    "🚚",
        "Shipped":              "✈️",
        "Completed":            "✅",
        "Cancelled":            "❌",
        "Refunded":             "💰",
        "Declined":             "🚫",
    }
    return icons.get(status, "📦")


def _format_order(order: dict, shipments: list, actual_status: str) -> str:
    """Formats the order output to force the AI to use a friendly, accurate tone."""
    # Simplified output since app.py handles the greeting now!
    lines = [
        f"Here are the latest details for your order **#{order['id']}**:",
        f"\n**Status:** {_status_icon(actual_status)} {actual_status}",
        f"**Total:** ${order.get('total_inc_tax', '0.00')}",
        f"**Placed:** {order.get('date_created', '')[:10]}",
    ]

    if shipments:
        lines.append("\n📦 **Shipment info:**")
        for s in shipments[:2]:
            tracking  = s.get("tracking_number") or "Not yet assigned"
            carrier   = s.get("shipping_provider", "")
            lines.append(f"  Tracking : {tracking}" + (f"  ({carrier})" if carrier else ""))
            tracking_url = s.get("tracking_link", "")
            if tracking_url:
                lines.append(f"  Track    : [Click Here]({tracking_url})")
    elif actual_status in ("Awaiting Shipment", "Awaiting Fulfillment", "Pending"):
        lines.append("\n📦 Your order is currently being prepared by our team. Tracking will be available once it ships!")

    # Append a strict instruction for the AI so it doesn't try to change our wording
    lines.append("\n*(AI INSTRUCTION: Relay this exact formatted message to the user without altering the status.)*")

    return "\n".join(lines)


def _format_product(p: dict) -> str:
    avail = "✅ In Stock" if p.get("availability") == "available" else "⚠️ Limited / Check availability"
    lines = [
        f"🛍️ **{p.get('name', 'Product')}**",
        f"Price  : ${p.get('price', '0.00')}",
        f"SKU    : {p.get('sku', 'N/A')}",
        f"Status : {avail}",
    ]
    variants = p.get("variants", {}).get("data", [])
    if len(variants) > 1:
        lines.append(f"Options: {len(variants)} variants available")
    desc = p.get("description", "")
    if desc:
        import re
        clean = re.sub(r"<[^>]+>", "", desc)[:200].strip()
        if clean:
            lines.append(f"\n{clean}...")
    return "\n".join(lines)

# ─────────────────────────────────────────────────────────────────────────────
# Mock data (used when BC credentials are not configured)
# ─────────────────────────────────────────────────────────────────────────────
# (Mock logic remains the same)

def _mock_order_status(order_id: str) -> str:
    mocks = {
        "1021": (
            "✈️ **Order #1021**\n"
            "Status : **Shipped**\n"
            "Total  : $89.99\n"
            "Placed : 2025-05-10\n\n"
            "📦 **Shipment info:**\n"
            "  Tracking : 1Z999AA10123456784  (UPS)\n"
            "  Expected : May 16, 2025"
        ),
        "1022": (
            "🏭 **Order #1022**\n"
            "Status : **Awaiting Shipment**\n"
            "Total  : $45.00\n"
            "Placed : 2025-05-13\n\n"
            "📦 Your order is being prepared — tracking will be available soon."
        ),
        "1023": (
            "⏳ **Order #1023**\n"
            "Status : **Processing**\n"
            "Total  : $120.50\n"
            "Placed : 2025-05-14"
        ),
    }
    if order_id in mocks:
        return mocks[order_id] + "\n\n_ℹ️ Demo data — add BC credentials in .env for live orders._"
    return (
        f"❌ Order #{order_id} not found in demo data.\n"
        "Try: 1021, 1022, or 1023\n\n"
        "_Add BigCommerce credentials in .env to query real orders._"
    )

def _mock_product_info(query: str) -> str:
    return (
        f"🛍️ **Demo Product — '{query}'**\n"
        "Price  : $49.99\n"
        "SKU    : DEMO-001\n"
        "Status : ✅ In Stock\n\n"
        "_ℹ️ This is demo data. Add BC credentials in .env to see real products._"
    )

def _mock_customer_orders(email: str) -> str:
    return (
        f"📋 **Orders for {email}:** _(demo data)_\n\n"
        "✈️  Order **#1021** — Shipped    — $89.99 — 2025-05-10\n"
        "✅  Order **#1020** — Completed  — $34.50 — 2025-04-28\n"
        "✅  Order **#1019** — Completed  — $156.00 — 2025-04-15\n\n"
        "_Add BigCommerce credentials in .env to see real order history._"
    )