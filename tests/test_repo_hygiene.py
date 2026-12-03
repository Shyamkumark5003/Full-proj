"""Repository hygiene: no secrets committed, every setting documented. No database needed."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECRET_WORDS = ("KEY", "SECRET", "PASSWORD", "TOKEN")
PLACEHOLDER_PREFIXES = ("replace_with", "change_me")
SKIPPED_DIRS = {".git", ".venv", "__pycache__", "node_modules", ".pytest_cache", ".ruff_cache"}
TEXT_SUFFIXES = {".py", ".md", ".json", ".yml", ".yaml", ".toml", ".txt", ".sql", ".js", ".html",
                 ".css", ".sh", ".example", ".dot", ".svg"}
SECRET_SHAPES = [
    re.compile(r"gsk_[A-Za-z0-9]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]


def read_env_example() -> dict[str, str]:
    values = {}
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def repo_text_files():
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in SKIPPED_DIRS for part in path.parts):
            continue
        if path.name == ".env":
            continue
        if path.suffix in TEXT_SUFFIXES or path.name in {"Dockerfile", ".gitignore", ".dockerignore"}:
            yield path


def test_env_file_is_ignored_by_git():
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in ignored
    assert "!.env.example" in ignored


def test_env_example_has_only_placeholders_for_secrets():
    for key, value in read_env_example().items():
        if any(word in key for word in SECRET_WORDS):
            assert value == "" or value.startswith(PLACEHOLDER_PREFIXES), f"{key} looks like a real secret"


def test_every_setting_the_code_reads_is_documented():
    code = (ROOT / "app" / "config.py").read_text(encoding="utf-8")
    used = set(re.findall(r'os\.getenv\("([A-Z0-9_]+)"', code))
    assert used
    missing = used - set(read_env_example())
    assert not missing, f"missing from .env.example: {sorted(missing)}"


def test_no_api_keys_in_the_repository_files():
    for path in repo_text_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in SECRET_SHAPES:
            assert not pattern.search(text), f"{path.relative_to(ROOT)} contains something that looks like a secret"
