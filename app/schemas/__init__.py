"""Pydantic request/response schemas — API contract separate from ORM."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


# ── Documents ────────────────────────────────────────────────

class DocumentIngestRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=512)
    content: str = Field(..., min_length=10, description="Raw text to chunk and embed")
    source: str | None = Field(None, max_length=1024)


class DocumentIngestResponse(BaseModel):
    document_id: UUID
    title: str
    chunk_count: int
    message: str = "Document ingested successfully."


class DocumentSummary(BaseModel):
    id: UUID
    title: str
    source: str | None
    created_at: datetime
    chunk_count: int


# ── Query / RAG ──────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    top_k: int | None = Field(None, ge=1, le=20, description="Override default retrieval count")


class RetrievedChunk(BaseModel):
    content: str
    document_title: str
    similarity: float


class QueryResponse(BaseModel):
    answer: str
    sources: list[RetrievedChunk]
    model: str


# ── Health ───────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str
    database: str
