"""
Document ingestion — chunk raw text, embed each chunk, persist to Postgres.
"""

import uuid

from langchain.text_splitter import RecursiveCharacterTextSplitter
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.exceptions import DatabaseError, ValidationError
from app.core.logging import get_logger
from app.db.models import Document, DocumentChunk
from app.services.embedding_service import EmbeddingService

logger = get_logger(__name__)


class IngestionService:
    def __init__(
        self,
        embedding_service: EmbeddingService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._embeddings = embedding_service or EmbeddingService()
        self._settings = settings or get_settings()
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=self._settings.chunk_size,
            chunk_overlap=self._settings.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    def _chunk_text(self, content: str) -> list[str]:
        """Split long documents into embeddable pieces."""
        chunks = self._splitter.split_text(content.strip())
        if not chunks:
            raise ValidationError("Document content produced zero chunks after splitting.")
        return chunks

    async def ingest(
        self,
        session: AsyncSession,
        title: str,
        content: str,
        source: str | None = None,
        s3_key: str | None = None,
    ) -> tuple[uuid.UUID, int]:
        """
        Full ingestion pipeline: chunk → embed → save.

        Returns (document_id, chunk_count) so the route can build the response.
        """
        chunks = self._chunk_text(content)

        try:
            vectors = await self._embeddings.embed_documents(chunks)
        except Exception:
            raise

        document = Document(title=title, source=source, s3_key=s3_key)
        session.add(document)
        await session.flush()  # get document.id before inserting chunks

        for index, (chunk_text, vector) in enumerate(zip(chunks, vectors, strict=True)):
            session.add(
                DocumentChunk(
                    document_id=document.id,
                    content=chunk_text,
                    chunk_index=index,
                    embedding=vector,
                )
            )

        try:
            await session.flush()
        except Exception as exc:
            logger.exception("Failed to persist document chunks")
            raise DatabaseError("Could not save document to database.") from exc

        logger.info("Ingested document %s with %d chunks", document.id, len(chunks))
        return document.id, len(chunks)
