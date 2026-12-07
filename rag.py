"""Small, explicit RAG building blocks for CareOps Navigator."""
from __future__ import annotations
import hashlib, json, os, re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO
from urllib.request import Request, urlopen
from pypdf import PdfReader
from pypdf.errors import PdfReadError

CHUNK_SIZE = int(os.getenv("RAG_CHUNK_SIZE", "900"))
CHUNK_OVERLAP = int(os.getenv("RAG_CHUNK_OVERLAP", "120"))
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIMENSION", "1536"))

@dataclass
class Chunk:
    page: int | None
    content: str
    chunk_id: str

def extract_text(filename: str, data: bytes) -> list[tuple[int | None, str]]:
    ext = filename.lower().rsplit(".", 1)[-1]
    if ext == "txt": return [(None, data.decode("utf-8", errors="replace"))]
    if ext != "pdf": raise ValueError("Only text-based PDF and TXT files are supported.")
    pages = []
    try:
        pdf_pages = PdfReader(BytesIO(data)).pages
        for page_number, page in enumerate(pdf_pages, 1):
            text = (page.extract_text() or "").strip()
            if text: pages.append((page_number, text))
    except (PdfReadError, OSError) as exc:
        raise ValueError("This PDF could not be read. It may be scanned or malformed and needs OCR.") from exc
    if not pages: raise ValueError("This PDF contains no extractable text. It may be scanned and needs OCR.")
    return pages

def chunk_pages(pages: list[tuple[int | None, str]], document_id: str) -> list[Chunk]:
    chunks = []
    for page, text in pages:
        start = 0
        while start < len(text):
            content = re.sub(r"\s+", " ", text[start:start + CHUNK_SIZE]).strip()
            if content:
                chunk_id = hashlib.sha256(f"{document_id}:{page}:{start}:{content}".encode()).hexdigest()[:24]
                chunks.append(Chunk(page, content, chunk_id))
            if start + CHUNK_SIZE >= len(text): break
            start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks

def embed_texts(texts: list[str]) -> list[list[float]]:
    key = os.getenv("EMBEDDING_API_KEY") or os.getenv("LLM_API_KEY")
    if not key:
        # Clearly labeled local mock for tests and setup without credentials.
        return [[0.0] * EMBEDDING_DIMENSION for _ in texts]
    payload = json.dumps({"model": EMBEDDING_MODEL, "input": texts}).encode()
    req = Request(os.getenv("EMBEDDING_BASE_URL", "https://api.openai.com/v1/embeddings"), data=payload, headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"}, method="POST")
    with urlopen(req, timeout=20) as response:
        values = json.load(response)["data"]
    vectors = [item["embedding"] for item in sorted(values, key=lambda item: item["index"])]
    if any(len(vector) != EMBEDDING_DIMENSION for vector in vectors): raise ValueError("Embedding dimension does not match EMBEDDING_DIMENSION; reindex documents after changing models.")
    return vectors

def content_hash(data: bytes) -> str: return hashlib.sha256(data).hexdigest()

def db_connection():
    import psycopg
    return psycopg.connect(os.environ["DATABASE_URL"])

def ingest_document(filename: str, data: bytes) -> dict:
    """Extract, embed, and store one document. Duplicate content is rejected."""
    document_id = str(uuid.uuid4())
    digest = content_hash(data)
    pages = extract_text(filename, data)
    chunks = chunk_pages(pages, document_id)
    vectors = embed_texts([chunk.content for chunk in chunks])
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM documents WHERE content_hash = %s", (digest,))
            if cur.fetchone(): raise ValueError("This document has already been uploaded.")
            cur.execute("INSERT INTO documents (id, filename, content_hash, status) VALUES (%s, %s, %s, 'ready')", (document_id, filename, digest))
            for chunk, vector in zip(chunks, vectors):
                cur.execute("INSERT INTO document_chunks (id, document_id, page_number, content, embedding) VALUES (%s, %s, %s, %s, %s)", (chunk.chunk_id, document_id, chunk.page, chunk.content, vector))
    return {"id": document_id, "filename": filename, "status": "ready", "chunks": len(chunks)}

def list_documents() -> list[dict]:
    with db_connection() as conn:
        rows = conn.execute("SELECT id, filename, version, status, error, uploaded_at FROM documents ORDER BY uploaded_at DESC").fetchall()
    return [{"id": str(row[0]), "filename": row[1], "version": row[2], "status": row[3], "error": row[4], "uploaded_at": row[5].isoformat()} for row in rows]

def delete_document(document_id: str) -> None:
    with db_connection() as conn: conn.execute("DELETE FROM documents WHERE id = %s", (document_id,))

def retrieve_chunks(question: str, limit: int = 5) -> list[dict]:
    vector = embed_texts([question])[0]
    with db_connection() as conn:
        rows = conn.execute("SELECT c.id, d.filename, c.page_number, c.content FROM document_chunks c JOIN documents d ON d.id = c.document_id WHERE d.status = 'ready' ORDER BY c.embedding <=> %s LIMIT %s", (vector, limit)).fetchall()
    return [{"chunk_id": row[0], "filename": row[1], "page": row[2], "content": row[3]} for row in rows]
