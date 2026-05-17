![AI Agent](https://github.com/vishwanathray93/ai-support-agent-langchain/blob/main/AI-Support.png)
# Multi-Store AI Support Agent
**Groq + LangChain + FastAPI + BigCommerce — 100% Free Stack**

> Build a production-grade AI agent that calls real APIs using tool calling.
> This is NOT a chatbot. This is an AI agent that DECIDES which tool to call.

---

## What This Project Teaches You

| Skill | Importance |
|---|---|
| LangChain agents | VERY HIGH |
| Tool calling | VERY HIGH |
| FastAPI + WebSocket | HIGH |
| BigCommerce API | HIGH |
| PostgreSQL | HIGH |
| Memory (conversation history) | HIGH |
| RAG with ChromaDB | Phase 5 |

---

## Architecture

```
Browser (HTML + WebSocket)
        ↓
FastAPI  (app.py)
        ↓
router.py  →  PostgreSQL  (store config)
        ↓
agent/agent.py  (LangChain AgentExecutor)
        ↓
Groq LLM  llama3-70b-8192  (free)
        ↓
Tool calling → tools/bigcommerce.py → BigCommerce REST API
```

---

## 5-Phase Build Roadmap

| Phase | When | What you build | What you learn |
|---|---|---|---|
| 1 | Day 1 | Chat UI + one mock tool | FastAPI WebSocket, LangChain agent basics |
| 2 | Day 2 | Multi-store routing | PostgreSQL stores table, router.py |
| 3 | Day 3 | Memory + all tools | Conversation history, all BC tools |
| 4 | Week 2 | Live BigCommerce API | Real API calls, escalation |
| 5 | Week 3 | RAG (FAQ search) | ChromaDB, embeddings, vector search |

---

## Quick Start (Phase 1 — Run in 10 Minutes)

### Step 1 — Clone and install

```bash
git clone <your-repo>
cd ai-support-agent

# Copy env file
cp .env.example .env
# Edit .env — add your GROQ_API_KEY

pip install -r requirements.txt
```

### Step 2 — Start PostgreSQL

**Option A — Docker (recommended):**
```bash
docker run --name ai-pg \
  -e POSTGRES_PASSWORD=pass123 \
  -e POSTGRES_DB=ai_support \
  -p 5432:5432 -d postgres:16
```

**Option B — Local install:**
Download from https://postgresql.org/download/windows (Windows 10/11)

### Step 3 — Initialise database

```bash
python db/init_db.py
```
Output:
```
✅ Tables created (stores)
✅ Demo store seeded (id=demo_store)
```

### Step 4 — Get free Groq API key

1. Go to https://console.groq.com
2. Sign up (no credit card needed)
3. Create API key
4. Add to `.env`:  `GROQ_API_KEY=gsk_...`

### Step 5 — Run

```bash
uvicorn app:app --reload --port 8000
```

### Step 6 — Open chat

```
http://localhost:8000/chat?store_id=demo_store
```

Try:
- "Where is my order #1021?"
- "What is your return policy?"
- "Show me order 1022"

---

## Connect Real BigCommerce API

1. Log in to BigCommerce admin
2. Go to **Advanced Settings → API Accounts → Create V2/V3 API Token**
3. Grant: Orders (read), Products (read), Customers (read)
4. Add to `.env`:
```
BC_STORE_HASH=abc123          # from your store URL
BC_CLIENT_ID=your_client_id
BC_ACCESS_TOKEN=your_token
```
5. Update `demo_store` in database:
```sql
UPDATE stores
SET store_hash='abc123', client_id='...', access_token='...'
WHERE id='demo_store';
```

---

## File Structure

```
ai-support-agent/
├── app.py                  ← FastAPI entry point + WebSocket handler
├── router.py               ← store_id → PostgreSQL config lookup
│
├── agent/
│   ├── agent.py            ← LangChain AgentExecutor + memory wrapper
│   ├── memory.py           ← In-memory history (Phase 4: PostgresSaver)
│   └── prompts.py          ← Per-store system prompts
│
├── tools/
│   ├── bigcommerce.py      ← @tool functions: get_order_status etc.
│   ├── shared.py           ← escalate_to_human, search_faq
│   └── registry.py         ← Maps tool names → callables
│
├── db/
│   ├── database.py         ← SQLAlchemy engine + session
│   ├── models.py           ← Store model (PostgreSQL table)
│   └── init_db.py          ← Run once to create tables + seed data
│
├── vector/
│   └── ingest.py           ← Phase 5: ChromaDB ingestion + search
│
├── templates/
│   └── chat.html           ← Embeddable chat widget (plain HTML/JS)
│
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── .env.example
└── README.md
```

---

## The Key Concept — Tool Calling

This is the MOST IMPORTANT thing to understand:

```python
# 1. You define a tool with @tool decorator
@tool
def get_order_status(order_id: str) -> str:
    """Get order status for a customer."""
    # calls BigCommerce API
    return order_data

# 2. LangChain agent + Groq LLM AUTOMATICALLY decides to call it
agent = create_tool_calling_agent(llm, tools=[get_order_status], prompt)

# 3. When user says "Where is order 1021?"
# → LLM reads docstrings → decides to call get_order_status("1021")
# → Gets real data → generates natural response
```

The LLM reads your **docstring** to decide when and how to call the tool.
This is why docstrings must be clear and specific.

---

## Phase 4 — Persistent Memory (PostgresSaver)

Replace `agent/memory.py` with:

```python
from langgraph.checkpoint.postgres import PostgresSaver

DB_URI = "postgresql://postgres:pass123@localhost:5432/ai_support"

checkpointer = PostgresSaver.from_conn_string(DB_URI)
checkpointer.setup()  # creates langgraph tables
```

---

## Phase 5 — RAG (FAQ Search)

```bash
# Ingest your FAQ document
python vector/ingest.py --store demo_store --file docs/faq.txt
```

Then in `tools/shared.py`, replace the keyword dict with:
```python
from vector.ingest import search_chroma
results = search_chroma(question, store_id=_store_ctx["id"])
```

---

## Total Cost: $0.00

| Tool | Cost |
|---|---|
| Groq API (6000 req/day free) | $0 |
| FastAPI | $0 |
| LangChain | $0 |
| PostgreSQL | $0 |
| ChromaDB (local) | $0 |
| BigCommerce (30-day trial) | $0 |
