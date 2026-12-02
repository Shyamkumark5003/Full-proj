"""Run the golden set and write the results to eval/results/.

Usage (from the project root):
  python scripts/run_eval.py                    # full run: retrieval + LLM answers
  python scripts/run_eval.py --retrieval-only   # no LLM calls, fast
  python scripts/run_eval.py --top-k 4 --delay 2
"""
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent.answering import generate_answer  # noqa: E402
from app.agent.llm import chat_json  # noqa: E402
from app.config import get_llm_settings, get_min_retrieval_score, get_query_prefix, get_top_k  # noqa: E402
from app.evaluation import (  # noqa: E402
    build_catalogue,
    error_score,
    load_golden_set,
    ratio,
    render_markdown,
    score_case,
    summarise,
)
from app.rag.embedder import MODEL_NAME  # noqa: E402
from app.rag.retrieval import search_policies  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_FILE = ROOT / "eval" / "golden_set.json"
POLICY_DIR = ROOT / "data" / "policies"
RESULT_DIR = ROOT / "eval" / "results"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrieval-only", action="store_true")
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--delay", type=float, default=1.5, help="seconds between LLM calls")
    args = parser.parse_args()

    top_k = args.top_k or get_top_k()
    cases = load_golden_set(GOLDEN_FILE)
    catalogue = build_catalogue(POLICY_DIR)
    mode = "retrieval-only" if args.retrieval_only else "full"

    scores, details = [], []
    for index, case in enumerate(cases):
        detail = {"id": case.id, "role": case.role, "question": case.question}
        try:
            hits = search_policies(
                case.question, role=case.role, top_k=top_k, min_score=get_min_retrieval_score()
            )
            detail["retrieved"] = [f"{h.citation} [{h.access_level}]" for h in hits]
            result = None
            if not args.retrieval_only:
                result = generate_answer(case.question, hits, chat_json)
                detail.update(
                    found=result.found, reason=result.reason, answer=result.answer,
                    citations=result.citations,
                )
            score = score_case(case, catalogue, hits, result)
        except Exception as exc:  # keep going so one failure does not hide the others
            score = error_score(case, f"{type(exc).__name__}: {exc}")
        scores.append(score)
        detail.update(passed=score.passed, notes=list(score.notes))
        details.append(detail)
        print(f"{case.id} {'PASS' if score.passed else 'FAIL'}  {'; '.join(score.notes)}")
        if not args.retrieval_only and index < len(cases) - 1:
            time.sleep(args.delay)

    summary = summarise(cases, scores)
    meta = {
        "run_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "mode": mode,
        "model": "not used" if args.retrieval_only else get_llm_settings().model,
        "embedding_model": MODEL_NAME,
        "top_k": top_k,
        "query_prefix": bool(get_query_prefix()),
    }

    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    stem = "retrieval" if args.retrieval_only else "full"
    (RESULT_DIR / f"{stem}.json").write_text(
        json.dumps({"meta": meta, "summary": summary, "cases": details}, indent=2, default=str),
        encoding="utf-8",
    )
    (RESULT_DIR / f"{stem}.md").write_text(
        render_markdown(meta, cases, scores, summary), encoding="utf-8"
    )

    print()
    print(f"Mode: {mode}   top-k: {top_k}   query prefix: {'on' if meta['query_prefix'] else 'off'}")
    print(f"Cases passed:              {ratio(summary['total'])}")
    print(f"Expected section found:    {ratio(summary['retrieval_hit'])}")
    print(f"Correct citation:          {ratio(summary['citation_ok'])}")
    print(f"Key facts present:         {ratio(summary['keywords_ok'])}")
    print(f"Refusals correct:          {ratio(summary['refusals_ok'])}")
    print(f"Restricted content leaks:  {summary['leaks']}")
    print(f"Written to eval/results/{stem}.md and {stem}.json")
    return 1 if summary["leaks"] else 0


if __name__ == "__main__":
    sys.exit(main())
