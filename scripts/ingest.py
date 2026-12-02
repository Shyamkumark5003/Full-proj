"""Load the policy documents into Postgres (pgvector).

Run from the project root: python scripts/ingest.py
Safe to run again: it replaces all existing chunks.
"""
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.connection import get_connection  # noqa: E402
from app.rag.chunking import chunk_policy_file  # noqa: E402
from app.rag.embedder import embed_texts  # noqa: E402

POLICY_DIR = Path("data/policies")

INSERT_SQL = """
INSERT INTO policy_chunks
    (doc_id, title, version, effective_date, access_level,
     section_no, section_title, chunk_text, embedding)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
"""


def main() -> int:
    files = sorted(POLICY_DIR.glob("*.md"))
    if not files:
        print(f"No policy files found in {POLICY_DIR}. Run from the project root.")
        return 1

    chunks = [chunk for path in files for chunk in chunk_policy_file(path)]
    print(f"Read {len(files)} files, {len(chunks)} chunks.")
    print("Creating embeddings (the first run downloads the model, about 130 MB)...")
    embeddings = embed_texts([chunk.text for chunk in chunks])

    rows = [
        (
            chunk.doc_id,
            chunk.title,
            chunk.version,
            date.fromisoformat(chunk.effective_date),
            chunk.access_level,
            chunk.section_no,
            chunk.section_title,
            chunk.text,
            embedding,
        )
        for chunk, embedding in zip(chunks, embeddings)
    ]

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM policy_chunks")
            cur.executemany(INSERT_SQL, rows)

    counts = Counter(chunk.access_level for chunk in chunks)
    print(f"Stored {len(rows)} chunks: {dict(counts)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
