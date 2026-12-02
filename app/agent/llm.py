"""Call the chat model through an OpenAI-compatible API (Groq by default)."""
from functools import lru_cache

from openai import BadRequestError, OpenAI

from app.config import get_llm_settings


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    settings = get_llm_settings()
    return OpenAI(api_key=settings.api_key, base_url=settings.base_url, timeout=30.0)


def chat_json(messages: list[dict[str, str]]) -> str:
    """Send the messages and return the model's text reply (JSON mode if supported)."""
    settings = get_llm_settings()
    client = _client()
    try:
        response = client.chat.completions.create(
            model=settings.model,
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )
    except BadRequestError:
        # Some models reject JSON mode. Retry without it; parsing is validated anyway.
        response = client.chat.completions.create(
            model=settings.model, messages=messages, temperature=0
        )
    return response.choices[0].message.content or ""


def chat_with_tools(messages: list[dict], tools: list[dict]):
    """Send the messages with tool definitions and return the model's message object."""
    settings = get_llm_settings()
    response = _client().chat.completions.create(
        model=settings.model,
        messages=messages,
        tools=tools,
        tool_choice="auto",
        temperature=0,
    )
    return response.choices[0].message
