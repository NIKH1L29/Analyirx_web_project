"""
LLM service — handles the final answer generation step.

The system prompt is intentionally strict: answer only from provided context.
This reduces hallucination, which reviewers will notice immediately in demos.
"""

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import Settings, get_settings
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a helpful assistant that answers questions using ONLY the provided context.

Rules:
- If the context does not contain enough information, say "I don't have enough information to answer that."
- Cite which part of the context you used when possible.
- Be concise and factual. Do not invent facts."""


class LLMService:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._client = ChatOpenAI(
            model=self._settings.openai_chat_model,
            api_key=self._settings.openai_api_key,
            temperature=0.2,  # low temperature = more deterministic answers
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
    async def generate_answer(self, question: str, context: str) -> str:
        """Combine retrieved chunks into a grounded natural-language answer."""
        user_content = f"""Context:
{context}

Question: {question}

Answer based strictly on the context above."""

        try:
            response = await self._client.ainvoke(
                [
                    SystemMessage(content=SYSTEM_PROMPT),
                    HumanMessage(content=user_content),
                ]
            )
            return str(response.content).strip()
        except Exception as exc:
            logger.exception("LLM generation failed")
            raise ExternalServiceError("Failed to generate answer from LLM.") from exc
