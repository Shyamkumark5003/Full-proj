"""Answer a policy question for a given role: search, then ask the model."""
from app.agent.answering import FinalAnswer, generate_answer
from app.agent.llm import chat_json
from app.config import get_min_retrieval_score
from app.rag.retrieval import search_policies

TOP_K = 6
MAX_QUESTION_CHARS = 1000


def answer_question(question: str, role: str) -> FinalAnswer:
    question = question.strip()[:MAX_QUESTION_CHARS]
    if not question:
        raise ValueError("question is empty")
    hits = search_policies(
        question, role=role, top_k=TOP_K, min_score=get_min_retrieval_score()
    )
    return generate_answer(question, hits, chat_json)
