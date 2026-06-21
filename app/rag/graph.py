"""
LangGraph RAG workflow.
Flow:
  START → retrieve → generate → END
"""

from typing import TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.schemas import RetrievedChunk
from app.services.llm_service import LLMService
from app.services.retrieval_service import RetrievalService


class RAGState(TypedDict):
    question: str
    top_k: int
    contexts: list[RetrievedChunk]
    context_text: str
    answer: str


class RAGPipeline:
    def __init__(
        self,
        retrieval_service: RetrievalService | None = None,
        llm_service: LLMService | None = None,
    ) -> None:
        self._retrieval = retrieval_service or RetrievalService()
        self._llm = llm_service or LLMService()
        self._settings = get_settings()
        self._graph = self._build_graph()

    def _build_graph(self):
        """Wire nodes into a linear graph — extend with conditional edges later."""
        graph = StateGraph(RAGState)

        graph.add_node("retrieve", self._retrieve_node)
        graph.add_node("generate", self._generate_node)

        graph.add_edge(START, "retrieve")
        graph.add_edge("retrieve", "generate")
        graph.add_edge("generate", END)

        return graph.compile()

    async def _retrieve_node(self, state: RAGState, config: RunnableConfig) -> dict:
        """Node 1: embed the question and pull similar chunks from pgvector."""
        session: AsyncSession = config["configurable"]["session"]

        raw_contexts = await self._retrieval.retrieve(
            session=session,
            question=state["question"],
            top_k=state["top_k"],
        )

        chunks = [
            RetrievedChunk(
                content=ctx.content,
                document_title=ctx.document_title,
                similarity=ctx.similarity,
            )
            for ctx in raw_contexts
        ]

        # Format context as numbered blocks — helps the LLM cite sources
        context_text = "\n\n".join(
            f"[Source {i + 1}: {c.document_title}]\n{c.content}"
            for i, c in enumerate(chunks)
        )

        return {"contexts": chunks, "context_text": context_text}

    async def _generate_node(self, state: RAGState, config: RunnableConfig) -> dict:
        """Node 2: pass retrieved context to the LLM for a grounded answer."""
        del config  # session not needed here, but kept for signature consistency
        if not state["context_text"]:
            return {
                "answer": "I don't have enough information to answer that.",
            }

        answer = await self._llm.generate_answer(
            question=state["question"],
            context=state["context_text"],
        )
        return {"answer": answer}

    async def run(
        self,
        session: AsyncSession,
        question: str,
        top_k: int | None = None,
    ) -> RAGState:
        """Execute the full RAG graph and return final state."""
        initial_state: RAGState = {
            "question": question,
            "top_k": top_k or self._settings.retrieval_top_k,
            "contexts": [],
            "context_text": "",
            "answer": "",
        }

        final_state = await self._graph.ainvoke(
            initial_state,
            config={"configurable": {"session": session}},
        )
        return final_state
