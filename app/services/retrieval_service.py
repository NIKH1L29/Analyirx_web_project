"""
Vector retrieval over pgvector.

We use cosine distance (<=> operator) because OpenAI embeddings are normalised.
The query embeds the user question, then we join chunks back to their parent
document for human-readable source titles in the API response.
"""

from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.exceptions import DatabaseError
from app.core.logging import get_logger
from app.db.models import Document, DocumentChunk
from app.services.embedding_service import EmbeddingService

logger = get_logger(__name__)


@dataclass
class RetrievedContext:
    content: str
    document_title: str
    similarity: float


class RetrievalService:
    def __init__(
        self,
        embedding_service: EmbeddingService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._embeddings = embedding_service or EmbeddingService()
        self._settings = settings or get_settings()

    async def retrieve(
        self,
        session: AsyncSession,
        question: str,
        top_k: int | None = None,
    ) -> list[RetrievedContext]:
        """
        Find the most relevant chunks for a question.

        Returns an empty list (not an error) when nothing clears the threshold —
        the LLM step will then honestly say it lacks information.
        """
        k = top_k or self._settings.retrieval_top_k

        try:
            query_vector = await self._embeddings.embed_text(question)
        except Exception:
            raise

        # Cosine similarity = 1 - cosine_distance
        distance_expr = DocumentChunk.embedding.cosine_distance(query_vector).label("distance")

        stmt = (
            select(
                DocumentChunk.content,
                Document.title,
                distance_expr,
            )
            .join(Document, Document.id == DocumentChunk.document_id)
            .order_by(distance_expr)
            .limit(k)
        )

        try:
            result = await session.execute(stmt)
            rows = result.all()
        except Exception as exc:
            logger.exception("Vector search query failed")
            raise DatabaseError("Similarity search failed.") from exc

        contexts: list[RetrievedContext] = []
        for content, title, distance in rows:
            similarity = 1.0 - float(distance)
            if similarity >= self._settings.similarity_threshold:
                contexts.append(
                    RetrievedContext(
                        content=content,
                        document_title=title,
                        similarity=round(similarity, 4),
                    )
                )

        return contexts

    async def ensure_vector_extension(self, session: AsyncSession) -> None:
        """Run once at startup — pgvector must exist before we create tables."""
        await session.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
