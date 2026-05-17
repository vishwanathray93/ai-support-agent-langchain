"""
Tool registry — maps tool name strings (stored in PostgreSQL) to callable tools.

Why a registry?
  Each store has a `tool_whitelist` JSON column, e.g.:
      ["get_order_status", "search_faq", "escalate_to_human"]

  This registry converts that list of strings into actual LangChain tool objects
  that the agent can call.

To add a new tool:
  1. Create the @tool function in the appropriate module
  2. Import it here
  3. Add it to ALL_TOOLS
"""
from tools.bigcommerce import get_order_status, get_product_info, list_customer_orders
from tools.shared import escalate_to_human, search_faq, send_verification_otp, verify_otp

# ─── Master registry ──────────────────────────────────────────────────────────
ALL_TOOLS: dict = {
    "get_order_status":     get_order_status,
    "get_product_info":     get_product_info,
    "list_customer_orders": list_customer_orders,
    "escalate_to_human":    escalate_to_human,
    "search_faq":           search_faq,
    "send_verification_otp": send_verification_otp,
    "verify_otp":           verify_otp,
}

# ─── Default tool set (if store has no whitelist configured) ──────────────────
DEFAULT_TOOLS = [
    "get_order_status",
    "get_product_info",
    "list_customer_orders",
    "search_faq",
    "send_verification_otp",
    "verify_otp",
    "escalate_to_human",
]


def get_tools_for_store(store_config: dict) -> list:
    """
    Return the list of LangChain tool objects allowed for this store.
    """
    whitelist = store_config.get("tool_whitelist")
    
    # 🚨 SECURITY OVERRIDE: 
    # If the DB has a saved whitelist, force-inject the OTP tools so they are never blocked.
    if isinstance(whitelist, list):
        if "send_verification_otp" not in whitelist:
            whitelist.append("send_verification_otp")
        if "verify_otp" not in whitelist:
            whitelist.append("verify_otp")
    else:
        # If no DB whitelist exists, use our default list
        whitelist = DEFAULT_TOOLS

    tools = []
    for name in whitelist:
        tool = ALL_TOOLS.get(name)
        if tool:
            tools.append(tool)
        else:
            print(f"⚠️  Unknown tool in whitelist: '{name}' — skipping")

    if not tools:
        print("⚠️  No valid tools found — falling back to default set")
        tools = [ALL_TOOLS[n] for n in DEFAULT_TOOLS]

    print(f"🔧 Tools loaded for store '{store_config.get('id')}': {[t.name for t in tools]}")
    return tools