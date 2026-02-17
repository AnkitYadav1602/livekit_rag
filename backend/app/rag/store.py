from pathlib import Path

import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import (
    CHROMA_PERSIST_DIR,
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    SENTENCE_TRANSFORMER_MODEL,
)

COLLECTION_NAME = "kb_docs"


def _get_embedding_function():
    return SentenceTransformerEmbeddingFunction(
        model_name=SENTENCE_TRANSFORMER_MODEL,
        device="cpu",
        normalize_embeddings=True,
    )


def get_chroma_client():
    CHROMA_PERSIST_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(
        path=str(CHROMA_PERSIST_DIR),
        settings=Settings(anonymized_telemetry=False),
    )


def get_or_create_collection():
    client = get_chroma_client()
    ef = _get_embedding_function()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=ef,
        metadata={"description": "Knowledge base documents"},
    )


def get_text_splitter():
    return RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""],
    )


def ingest_document(doc_id: str, filename: str, text: str) -> int:
    """Chunk text, embed with Sentence Transformers, and store in Chroma. Returns number of chunks added."""
    collection = get_or_create_collection()
    splitter = get_text_splitter()

    chunks = splitter.split_text(text)
    if not chunks:
        return 0

    ids = [f"{doc_id}_{i}" for i in range(len(chunks))]
    metadatas = [
        {"doc_id": doc_id, "filename": filename, "chunk_index": i}
        for i in range(len(chunks))
    ]

    collection.upsert(ids=ids, documents=chunks, metadatas=metadatas)
    return len(chunks)


def retrieve(query: str, top_k: int = 5) -> list[dict]:
    """Retrieve relevant chunks for a query using Sentence Transformer embeddings. Returns list of {content, metadata}."""
    collection = get_or_create_collection()

    results = collection.query(
        query_texts=[query.strip()],
        n_results=min(top_k, 20),
        include=["documents", "metadatas"],
    )

    out = []
    if results["documents"] and results["documents"][0]:
        for doc, meta in zip(
            results["documents"][0],
            results["metadatas"][0] or [],
        ):
            out.append({"content": doc, "metadata": meta or {}})
    return out


def list_documents() -> list[dict]:
    """List unique documents in the collection by doc_id and filename."""
    collection = get_or_create_collection()
    all_meta = collection.get(include=["metadatas"])["metadatas"] or []
    seen = set()
    docs = []
    for m in all_meta:
        if not m:
            continue
        doc_id = m.get("doc_id") or ""
        filename = m.get("filename") or doc_id
        key = (doc_id, filename)
        if key not in seen:
            seen.add(key)
            docs.append({"doc_id": doc_id, "filename": filename})
    return docs


def delete_document(doc_id: str) -> int:
    """Remove all chunks for a document. Returns count removed."""
    collection = get_or_create_collection()
    existing = collection.get(where={"doc_id": doc_id}, include=[])
    ids = existing["ids"]
    if ids:
        collection.delete(ids=ids)
    return len(ids)
