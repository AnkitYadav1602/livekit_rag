import io
import logging
import uuid
from pathlib import Path

import aiofiles
from fastapi import Body, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pypdf import PdfReader

from app.config import (
    DATA_DIR,
    DEFAULT_SYSTEM_PROMPT,
    LIVEKIT_API_KEY,
    LIVEKIT_API_SECRET,
    LIVEKIT_URL,
    UPLOADS_DIR,
    get_system_prompt,
    set_system_prompt,
)
from app.rag import delete_document, ingest_document, list_documents, retrieve

logger = logging.getLogger("backend")

app = FastAPI(title="Voice RAG API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/prompt")
def prompt_get():
    return {"prompt": get_system_prompt()}


@app.put("/api/prompt")
def prompt_put(body: dict):
    prompt = body.get("prompt", "").strip()
    if not prompt:
        prompt = DEFAULT_SYSTEM_PROMPT
    set_system_prompt(prompt)
    return {"prompt": get_system_prompt()}


@app.post("/api/token")
def create_token(body: dict | None = Body(None)):
    """Create a LiveKit token for the frontend. Body: { \"identity\": \"user-1\", \"room\": \"room-1\" } (optional)."""
    try:
        from livekit.api import AccessToken, VideoGrants
    except ImportError as e:
        raise HTTPException(status_code=500, detail=f"livekit-api not installed: {e}")

    if not LIVEKIT_URL or not LIVEKIT_API_KEY or not LIVEKIT_API_SECRET:
        raise HTTPException(
            status_code=500,
            detail="LiveKit credentials not configured (LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET)",
        )

    identity = (body or {}).get("identity") or f"user-{uuid.uuid4().hex[:8]}"
    room = (body or {}).get("room") or f"room-{uuid.uuid4().hex[:8]}"

    try:
        token = AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
        token.with_identity(identity)
        token.with_grants(VideoGrants(room_join=True, room=room))
        jwt = token.to_jwt()
    except Exception as e:
        logger.exception("Token creation failed")
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "token": jwt,
        "url": LIVEKIT_URL,
        "room": room,
        "identity": identity,
    }


@app.get("/api/retrieve")
def retrieve_context(query: str, top_k: int = 5):
    """Retrieve RAG context for a query (used by the agent)."""
    if not query.strip():
        return {"chunks": [], "context": ""}
    chunks = retrieve(query.strip(), top_k=top_k)
    context = "\n\n".join(
        f"[{c.get('metadata', {}).get('filename', 'doc')}]: {c['content']}"
        for c in chunks
    )
    return {"chunks": chunks, "context": context}


@app.post("/api/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    """Upload a document (PDF or TXT) to the knowledge base."""
    doc_id = str(uuid.uuid4())
    filename = file.filename or "document"
    ext = Path(filename).suffix.lower()

    if ext == ".pdf":
        contents = await file.read()
        reader = PdfReader(io.BytesIO(contents))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif ext in (".txt", ".md", ""):
        contents = await file.read()
        text = contents.decode("utf-8", errors="replace")
    else:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and TXT/MD files are supported",
        )

    if not text.strip():
        raise HTTPException(status_code=400, detail="Document has no extractable text")

    filepath = UPLOADS_DIR / f"{doc_id}{ext}"
    async with aiofiles.open(filepath, "wb") as f:
        await f.write(contents if isinstance(contents, bytes) else contents.encode())

    try:
        count = ingest_document(doc_id, filename, text)
    except Exception as e:
        logger.exception("Ingestion failed")
        if filepath.exists():
            filepath.unlink()
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "doc_id": doc_id,
        "filename": filename,
        "chunks": count,
    }


@app.get("/api/documents")
def documents_list():
    return {"documents": list_documents()}


@app.delete("/api/documents/{doc_id}")
def documents_delete(doc_id: str):
    removed = delete_document(doc_id)
    return {"doc_id": doc_id, "chunks_removed": removed}
