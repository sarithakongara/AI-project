CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS documents (
  id UUID PRIMARY KEY, filename TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
  content_hash TEXT NOT NULL UNIQUE, status TEXT NOT NULL, error TEXT,
  uploaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS document_chunks (
  id TEXT PRIMARY KEY, document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  page_number INTEGER, content TEXT NOT NULL, embedding vector(1536) NOT NULL
);
CREATE TABLE IF NOT EXISTS ingestion_events (
  id BIGSERIAL PRIMARY KEY, document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
  status TEXT NOT NULL, message TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS document_chunks_embedding_idx ON document_chunks USING hnsw (embedding vector_cosine_ops);
