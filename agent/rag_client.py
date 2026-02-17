import logging
import os

import httpx

logger = logging.getLogger("agent.rag")

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")


async def fetch_system_prompt() -> str:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(f"{BACKEND_URL}/api/prompt")
            r.raise_for_status()
            data = r.json()
            return data.get("prompt", "").strip() or "You are a helpful voice assistant."
    except Exception as e:
        logger.warning("Failed to fetch system prompt from backend: %s", e)
        return "You are a helpful voice assistant. Answer using the conversation context."


async def retrieve_context(query: str, top_k: int = 5) -> str:
    """Call backend RAG retrieval and return concatenated context string."""
    if not query or not query.strip():
        return ""
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(
                f"{BACKEND_URL}/api/retrieve",
                params={"query": query.strip(), "top_k": top_k},
            )
            r.raise_for_status()
            data = r.json()
            return data.get("context", "").strip()
    except Exception as e:
        logger.warning("RAG retrieve failed: %s", e)
        return ""
