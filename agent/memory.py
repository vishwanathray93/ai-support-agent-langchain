"""
Conversation memory module.

Phase 1–3:  In-memory dict  (no persistence; resets on server restart)
Phase 4:    Swap _store / _get / _clear implementations for PostgresSaver.

PostgresSaver upgrade (Phase 4):
    from langgraph.checkpoint.postgres import PostgresSaver
    checkpointer = PostgresSaver.from_conn_string(DATABASE_URL)
    checkpointer.setup()
    # then compile your LangGraph graph with checkpointer=checkpointer
"""
from langchain_core.messages import HumanMessage, AIMessage

# session_id → list[BaseMessage]
_history: dict[str, list] = {}

MAX_MESSAGES = 20  # Keep last 10 exchanges


def get_history(session_id: str) -> list:
    """Return conversation history for this session."""
    return _history.get(session_id, [])


def add_exchange(session_id: str, human_msg: str, ai_msg: str) -> None:
    """Append a human→AI exchange and trim to MAX_MESSAGES."""
    if session_id not in _history:
        _history[session_id] = []

    _history[session_id].append(HumanMessage(content=human_msg))
    _history[session_id].append(AIMessage(content=ai_msg))

    # Keep only the most recent messages
    if len(_history[session_id]) > MAX_MESSAGES:
        _history[session_id] = _history[session_id][-MAX_MESSAGES:]


def clear_history(session_id: str) -> None:
    """Clear conversation history for a session."""
    _history.pop(session_id, None)
