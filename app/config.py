"""Application settings loaded from environment variables (.env)."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class LlmSettings:
    api_key: str
    base_url: str
    model: str


def get_database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env first.")
    return url


def get_llm_settings() -> LlmSettings:
    api_key = os.getenv("LLM_API_KEY", "")
    if not api_key or api_key == "replace_with_your_key":
        raise RuntimeError("LLM_API_KEY is not set. Put your key in .env first.")
    return LlmSettings(
        api_key=api_key,
        base_url=os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1"),
        model=os.getenv("LLM_MODEL", "openai/gpt-oss-20b"),
    )


def get_min_retrieval_score() -> float:
    return float(os.getenv("MIN_RETRIEVAL_SCORE", "0.0"))


def get_top_k() -> int:
    """How many policy chunks are sent to the model per question."""
    return int(os.getenv("RETRIEVAL_TOP_K", "6"))


def get_query_prefix() -> str:
    """Optional text put in front of every search question before embedding."""
    return os.getenv("QUERY_PREFIX", "")


def get_n8n_base_url() -> str:
    """Where n8n listens. Empty means: do not send events."""
    return os.getenv("N8N_BASE_URL", "")


def get_n8n_webhook_secret() -> str:
    """Secret the service sends to n8n in the X-Webhook-Secret header."""
    return os.getenv("N8N_WEBHOOK_SECRET", "")


def get_internal_api_key() -> str:
    """Key n8n must send to call the internal endpoints of this service."""
    return os.getenv("INTERNAL_API_KEY", "")
