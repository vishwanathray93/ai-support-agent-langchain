"""
app.py — FastAPI entry point.

Endpoints:
  GET  /              → API info
  GET  /health        → health check
  GET  /chat          → chat widget HTML page
  WS   /ws/{store_id}/{session_id}  → WebSocket chat
  GET  /api/stores/{store_id}       → store info (admin)
"""
import os
import json
import uuid
import asyncio
from datetime import datetime

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Query
from fastapi.templating import Jinja2Templates
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

from router import get_store_config
from agent.agent import build_agent
from db.database import engine
from db.models import Base

load_dotenv()

# ── Auto-create DB tables on startup ─────────────────────────────────────────
# (idempotent — safe to run on every start)
Base.metadata.create_all(bind=engine)

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Multi-Store AI Support Agent",
    description="AI-powered customer support for BigCommerce stores",
    version="1.0.0",
    docs_url="/docs",
)

templates = Jinja2Templates(directory="templates")


# ─────────────────────────────────────────────────────────────────────────────
# HTTP routes
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {
        "service": "AI Support Agent",
        "status":  "running",
        "chat":    "/chat?store_id=demo_store",
        "docs":    "/docs",
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/chat")
async def chat_page(request: Request, store_id: str):
    session_id = str(uuid.uuid4())
    context = {"request": request, "store_id": store_id, "session_id": session_id}
    return templates.TemplateResponse(request=request, name="chat.html", context=context)


@app.get("/api/stores/{store_id}")
async def get_store_info(store_id: str):
    """Return public store config (no secrets)."""
    config = await get_store_config(store_id)
    if not config:
        return JSONResponse({"error": f"Store '{store_id}' not found"}, status_code=404)

    # Strip sensitive credentials before returning
    safe = {k: v for k, v in config.items()
            if k not in ("api_key", "api_secret", "access_token", "client_id")}
    return safe


# ─────────────────────────────────────────────────────────────────────────────
# WebSocket — main chat endpoint
# ─────────────────────────────────────────────────────────────────────────────

@app.websocket("/ws/{store_id}/{session_id}")
async def websocket_chat(
    websocket:  WebSocket,
    store_id:   str,
    session_id: str,
):
    """
    Full message flow per connection:

    1.  Client opens WS  →  server accepts
    2.  Load store config from PostgreSQL via router.py
    3.  Build LangChain agent (Groq LLM + tools + memory)
    4.  Send welcome message
    5.  Loop:
          a. Receive user message (JSON)
          b. Send "typing" indicator
          c. Run agent (synchronous → asyncio.to_thread)
          d. Stream response back
    """
    await websocket.accept()

    # ── Load store ────────────────────────────────────────────────────────────
    store_config = await get_store_config(store_id)

    if not store_config:
        await websocket.send_text(json.dumps({
            "type":    "error",
            "message": f"Store '{store_id}' not found. Check your store ID.",
        }))
        await websocket.close()
        return

    # ── Build agent ───────────────────────────────────────────────────────────
    agent = build_agent(store_config, session_id)

    # ── Time-Aware Welcome ────────────────────────────────────────────────────
    hour = datetime.now().hour
    if hour < 12:
        greeting = "Good morning"
    elif 12 <= hour < 17:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"

    await websocket.send_text(json.dumps({
        "type":    "welcome",
        "message": f"👋 {greeting}! I'm your AI support assistant. How can I help you today?",
    }))

    # ── Message loop ──────────────────────────────────────────────────────────
    try:
        while True:
            raw = await websocket.receive_text()

            # Parse message
            try:
                payload      = json.loads(raw)
                user_message = payload.get("message", "").strip()
            except json.JSONDecodeError:
                user_message = raw.strip()

            if not user_message:
                continue

            # Typing indicator
            await websocket.send_text(json.dumps({"type": "typing"}))

            # Run agent in thread (LangChain is sync)
            response = None
            try:
                result   = await asyncio.to_thread(agent.invoke, {"input": user_message})
                response = result.get("output", "Sorry, I couldn't process that. Please try again.")
            except Exception as exc:
                import traceback
                tb = traceback.format_exc()
                print(f"\n[Agent error] session={session_id}\n{tb}")
                # Send full traceback to browser for easy debugging
                await websocket.send_text(json.dumps({
                    "type":    "error",
                    "message": f"DEBUG ERROR:\n\n{tb}",
                }))

            if response is not None:
                # Send response
                await websocket.send_text(json.dumps({
                    "type":    "message",
                    "message": response,
                    "sender":  "agent",
                }))

    except WebSocketDisconnect:
        print(f"[WS disconnected] store={store_id} session={session_id}")


# ─────────────────────────────────────────────────────────────────────────────
# Dev runner
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app:app",
        host=os.getenv("APP_HOST", "0.0.0.0"),
        port=int(os.getenv("APP_PORT", 8000)),
        reload=True,
    )