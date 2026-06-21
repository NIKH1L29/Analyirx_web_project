"""Question-answering endpoint — the main RAG entry point."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_rag_pipeline
from app.config import get_settings
from app.db.session import get_db
from app.rag.graph import RAGPipeline
from app.schemas import QueryRequest, QueryResponse

router = APIRouter(prefix="/query", tags=["query"])
settings = get_settings()


@router.post("", response_model=QueryResponse)
async def ask_question(
    payload: QueryRequest,
    db: AsyncSession = Depends(get_db),
    rag: RAGPipeline = Depends(get_rag_pipeline),
) -> QueryResponse:
    """
    RAG endpoint: retrieve relevant chunks → generate grounded answer.

    The response includes source chunks so the client can show citations.
    """
    result = await rag.run(
        session=db,
        question=payload.question,
        top_k=payload.top_k,
    )

    return QueryResponse(
        answer=result["answer"],
        sources=result["contexts"],
        model=settings.openai_chat_model,
    )
