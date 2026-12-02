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
