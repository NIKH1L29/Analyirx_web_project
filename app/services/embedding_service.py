"""
OpenAI embedding services
"""

from langchain_openai import OpenAIEmbeddings
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import Settings, get_settings
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._client = OpenAIEmbeddings(
            model=self._settings.openai_embedding_model,
            api_key=self._settings.openai_api_key,
            dimensions=self._settings.embedding_dimensions,
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
    async def embed_text(self, text: str) -> list[float]:
        """Turn a single string into a dense vector."""
        try:
            return await self._client.aembed_query(text)
        except Exception as exc:
            logger.exception("Embedding failed for query text")
            raise ExternalServiceError("Failed to generate embedding.") from exc

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Batch embed — much cheaper per token than one-at-a-time calls."""
        if not texts:
            return []
        try:
            return await self._client.aembed_documents(texts)
        except Exception as exc:
            logger.exception("Batch embedding failed")
            raise ExternalServiceError("Failed to generate document embeddings.") from exc
