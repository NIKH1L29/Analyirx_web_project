-- Run manually if you prefer SQL over SQLAlchemy auto-create.
-- docker exec -i analytix-postgres psql -U analytix -d analytix < scripts/init_db.sql

CREATE EXTENSION IF NOT EXISTS vector;

-- Tables are created by SQLAlchemy on startup, but here for reference:

-- CREATE TABLE documents (
--     id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
--     title VARCHAR(512) NOT NULL,
--     source VARCHAR(1024),
--     s3_key VARCHAR(1024),
--     created_at TIMESTAMPTZ DEFAULT NOW()
-- );

-- CREATE TABLE document_chunks (
--     id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
--     document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
--     content TEXT NOT NULL,
--     chunk_index INT NOT NULL,
--     embedding vector(1536)
-- );

-- Build this AFTER bulk ingestion for best recall:
-- CREATE INDEX ix_document_chunks_embedding_cosine
--   ON document_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
