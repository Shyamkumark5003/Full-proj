"""Split policy markdown files into one chunk per section."""
import re
from dataclasses import dataclass
from pathlib import Path

SECTION_RE = re.compile(r"^## Section (\d+): (.+)$")
REQUIRED_KEYS = ("doc_id", "title", "version", "effective_date", "access_level")


@dataclass(frozen=True)
class Chunk:
    doc_id: str
    title: str
    version: str
    effective_date: str
    access_level: str
    section_no: int
    section_title: str
    text: str


def parse_front_matter(raw: str) -> tuple[dict[str, str], str]:
    parts = raw.split("---", 2)
    if len(parts) < 3 or parts[0].strip():
        raise ValueError("missing front matter")
    meta: dict[str, str] = {}
    for line in parts[1].strip().splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    missing = [key for key in REQUIRED_KEYS if not meta.get(key)]
    if missing:
        raise ValueError(f"missing front matter keys: {missing}")
    return meta, parts[2]


def chunk_policy_file(path: Path) -> list[Chunk]:
    """Return one chunk per section. The chunk text keeps the clause numbers."""
    meta, body = parse_front_matter(path.read_text(encoding="utf-8"))

    sections: list[tuple[int, str, list[str]]] = []
    for line in body.splitlines():
        match = SECTION_RE.match(line)
        if match:
            sections.append((int(match.group(1)), match.group(2), []))
        elif sections and line.strip():
            sections[-1][2].append(line.strip())

    chunks: list[Chunk] = []
    for number, heading, clauses in sections:
        header = f"{meta['title']} ({meta['version']}), Section {number}: {heading}"
        chunks.append(
            Chunk(
                doc_id=meta["doc_id"],
                title=meta["title"],
                version=meta["version"],
                effective_date=meta["effective_date"],
                access_level=meta["access_level"],
                section_no=number,
                section_title=heading,
                text=header + "\n" + "\n".join(clauses),
            )
        )
    return chunks
