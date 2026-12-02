"""Check that the LLM key and model work.

Run from the project root: python scripts/llm_ping.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent.llm import chat_json  # noqa: E402


def main() -> int:
    reply = chat_json(
        [{"role": "user", "content": 'Reply with this JSON only: {"status": "ok"}'}]
    )
    print("Model reply:", reply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
