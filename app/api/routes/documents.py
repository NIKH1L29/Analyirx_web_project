"""Document ingestion endpoints."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_ingestion_service, get_s3_service
from app.config import get_settings
from app.db.models import Document, DocumentChunk
from app.db.session import get_db
from app.schemas import DocumentIngestRequest, DocumentIngestResponse, DocumentSummary
from app.services.ingestion_service import IngestionService
from app.services.s3_service import S3StorageService

router = APIRouter(prefix="/documents", tags=["documents"])
settings = get_settings()


@router.post("", response_model=DocumentIngestResponse, status_code=201)
async def ingest_document(
    payload: DocumentIngestRequest,
    db: AsyncSession = Depends(get_db),
    ingestion: IngestionService = Depends(get_ingestion_service),
    s3: S3StorageService = Depends(get_s3_service),
) -> DocumentIngestResponse:
    """
    Accept raw text, chunk it, embed each chunk, and store in pgvector.

    If S3 is configured, we also archive the original text — useful for audit
    trails and re-processing with a different chunk strategy later.
    """
    s3_key = None
    if settings.s3_enabled:
        object_key = f"{uuid.uuid4()}.txt"
        s3_key = s3.upload_text(key=object_key, content=payload.content)

    doc_id, chunk_count = await ingestion.ingest(
        session=db,
        title=payload.title,
        content=payload.content,
        source=payload.source,
        s3_key=s3_key,
    )

    return DocumentIngestResponse(
        document_id=doc_id,
        title=payload.title,
        chunk_count=chunk_count,
    )


@router.get("", response_model=list[DocumentSummary])
async def list_documents(db: AsyncSession = Depends(get_db)) -> list[DocumentSummary]:
    """Quick inventory of what's been indexed — handy for debugging demos."""
    stmt = (
        select(
            Document.id,
            Document.title,
            Document.source,
            Document.created_at,
            func.count(DocumentChunk.id).label("chunk_count"),
        )
        .outerjoin(DocumentChunk, DocumentChunk.document_id == Document.id)
        .group_by(Document.id)
        .order_by(Document.created_at.desc())
    )
    rows = (await db.execute(stmt)).all()

    return [
        DocumentSummary(
            id=row.id,
            title=row.title,
            source=row.source,
            created_at=row.created_at,
            chunk_count=row.chunk_count,
        )
        for row in rows
    ]
