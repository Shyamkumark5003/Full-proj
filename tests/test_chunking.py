from pathlib import Path

from app.rag.chunking import chunk_policy_file

POLICY_DIR = Path(__file__).resolve().parent.parent / "data" / "policies"

MANAGER_DOCS = {
    "compensation-revision-guide",
    "disciplinary-procedure-guide",
    "manager-leave-approval-guide",
    "performance-review-guide",
}


def test_leave_policy_has_one_chunk_per_section():
    chunks = chunk_policy_file(POLICY_DIR / "leave-policy.md")
    assert len(chunks) == 8
    assert chunks[0].section_no == 1
    assert chunks[3].section_title == "Notice required"
    assert "4.1 Earned leave of up to 5 working days" in chunks[3].text


def test_every_file_produces_chunks_with_valid_access_level():
    files = sorted(POLICY_DIR.glob("*.md"))
    assert len(files) >= 10
    for path in files:
        chunks = chunk_policy_file(path)
        assert chunks, path.name
        for chunk in chunks:
            assert chunk.access_level in {"employee", "manager"}


def test_manager_documents_are_labelled_manager():
    labelled = {
        chunk.doc_id
        for path in POLICY_DIR.glob("*.md")
        for chunk in chunk_policy_file(path)
        if chunk.access_level == "manager"
    }
    assert labelled == MANAGER_DOCS
