"""
Shared dependencies — singleton services per process.
FastAPI uses lru_cache to make sure we don’t spin up a new OpenAI client for every request. This setup also makes it easy to swap out implementations when running unit tests.
"""

from functools import lru_cache

from app.rag.graph import RAGPipeline
from app.services.embedding_service import EmbeddingService
from app.services.ingestion_service import IngestionService
from app.services.llm_service import LLMService
from app.services.retrieval_service import RetrievalService
from app.services.s3_service import S3StorageService


@lru_cache
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()


@lru_cache
def get_llm_service() -> LLMService:
    return LLMService()


@lru_cache
def get_retrieval_service() -> RetrievalService:
    return RetrievalService(get_embedding_service())


@lru_cache
def get_ingestion_service() -> IngestionService:
    return IngestionService(get_embedding_service())


@lru_cache
def get_rag_pipeline() -> RAGPipeline:
    return RAGPipeline(get_retrieval_service(), get_llm_service())


@lru_cache
def get_s3_service() -> S3StorageService:
    return S3StorageService()
