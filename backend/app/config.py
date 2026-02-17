import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from backend directory so it works regardless of cwd
_BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(_BACKEND_DIR / ".env")
load_dotenv(_BACKEND_DIR / ".env.local")

# LiveKit
LIVEKIT_URL = os.getenv("LIVEKIT_URL", "")
LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", "")

# RAG embeddings: Sentence Transformers (local)
SENTENCE_TRANSFORMER_MODEL = os.getenv("SENTENCE_TRANSFORMER_MODEL", "all-MiniLM-L6-v2")

# RAG
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
CHROMA_PERSIST_DIR = DATA_DIR / "chroma"
UPLOADS_DIR = DATA_DIR / "uploads"
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))

# Default system prompt (editable via API)
DEFAULT_SYSTEM_PROMPT = """You are a helpful voice AI assistant. The user is interacting with you via voice.
You answer questions using the provided context from the knowledge base when relevant.
Keep responses concise and natural for voice. No complex formatting, emojis, or asterisks."""

# In-memory store for system prompt (use DB in production)
_system_prompt: str = DEFAULT_SYSTEM_PROMPT


def get_system_prompt() -> str:
    return _system_prompt


def set_system_prompt(prompt: str) -> None:
    global _system_prompt
    _system_prompt = prompt
