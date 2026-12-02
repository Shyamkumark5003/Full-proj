"""Permission-aware search over policy chunks.

The access filter is part of the SQL query, so chunks the role may not read
are never returned from the database at all.
"""
from dataclasses import dataclass

from app.db.connection import get_connection
from app.rag.access import allowed_access_levels
from app.rag.embedder import embed_query

SEARCH_SQL = """
SELECT doc_id, title, version, access_level, section_no, section_title,
       chunk_text, 1 - (embedding <=> %s) AS score
FROM policy_chunks
WHERE access_level = ANY(%s)
ORDER BY embedding <=> %s
LIMIT %s
"""


@dataclass(frozen=True)
class Hit:
    doc_id: str
    title: str
    version: str
    access_level: str
    section_no: int
    section_title: str
    text: str
    score: float

    @property
    def citation(self) -> str:
        return f"{self.title} {self.version}, Section {self.section_no}"


def search_policies(
    question: str, role: str, top_k: int = 4, min_score: float = 0.0
) -> list[Hit]:
    """Return the best matching chunks this role is allowed to read."""
    allowed = allowed_access_levels(role)
    if not allowed:
        return []

    query_vector = embed_query(question)
    with get_connection() as conn:
        rows = conn.execute(
            SEARCH_SQL, (query_vector, allowed, query_vector, top_k)
        ).fetchall()

    hits = [Hit(*row) for row in rows]
    return [hit for hit in hits if hit.score >= min_score]
