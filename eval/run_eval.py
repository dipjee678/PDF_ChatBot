"""Run every question in eval/questions.json through the real pipeline and
score it.

    python -m eval.run_eval              # all questions
    python -m eval.run_eval --only C1 F3 # a few

Scoring is deliberately simple and strict:
  * answer:   every "must" group needs at least one of its phrases in the
              answer (case-insensitive); "must_not" phrases must be absent.
              For not_in_book questions the answer must be the "I don't know"
              reply with an empty source list.
  * source:   at least one returned source is on an expected page.

Keyword checks can be wrong in both directions, so results.md also has the
full answers - read them, don't just trust the score.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

from app.answer import NOT_IN_BOOK, Answerer
from app.config import settings
from app.index import BookIndex
from app.llm import LLMError, make_llm

HERE = Path(__file__).parent


def norm(s: str) -> str:
    return s.lower().replace("−", "-").replace("–", "-")


def score(q: dict, answer: str, sources: list[dict]) -> tuple[bool, bool, str]:
    a = norm(answer)
    if q["category"] == "not_in_book":
        ok = answer.startswith("I don't know") and not sources
        return ok, ok, "" if ok else "answered instead of saying 'I don't know'"
    if answer.startswith("I don't know"):
        return False, False, "said 'I don't know' but the book has the answer"
    missing = [g for g in q.get("must", []) if not any(norm(p) in a for p in g)]
    bad = [p for p in q.get("must_not", []) if norm(p) in a]
    rx = [r for r in q.get("must_regex", []) if not re.search(r, a)]
    ok = not missing and not bad and not rx
    pages = set(q.get("pages", []))
    src_ok = any(s["page"] in pages for s in sources) if pages else True
    why = []
    if missing:
        why.append("missing " + " / ".join(g[0] for g in missing))
    if bad:
        why.append("contains " + ", ".join(bad))
    if rx:
        why.append("no match for " + ", ".join(rx))
    if not src_ok:
        why.append("no source on page " + ",".join(map(str, sorted(pages))))
    return ok, src_ok, "; ".join(why)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--set", default="questions", help="questions (main set) or questions_hard")
    ap.add_argument("--pause", type=float, default=7.0, help="seconds between LLM calls (free-tier rate limits)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    questions = json.loads((HERE / f"{args.set}.json").read_text(encoding="utf-8"))
    if args.only:
        questions = [q for q in questions if q["id"] in args.only]

    answerer = Answerer(BookIndex.load(settings.index_dir), make_llm())
    rows = []
    for i, q in enumerate(questions):
        for attempt in range(3):
            try:
                r = answerer.ask(q["question"])
                break
            except LLMError as exc:
                if attempt == 2:
                    raise
                wait = 30 * (attempt + 1)
                print(f"  LLM error ({exc}); retrying in {wait}s", file=sys.stderr)
                time.sleep(wait)
        ok, src_ok, why = score(q, r.answer, r.sources)
        rows.append({**q, "answer": r.answer, "sources": r.sources, "decision": r.decision,
                     "calculation": r.calculation, "correct": ok, "source_ok": src_ok, "why": why,
                     "seconds": r.timings.get("total_s"), "tokens": r.usage.get("input_tokens", 0) + r.usage.get("output_tokens", 0),
                     "cost": r.usage.get("est_cost_usd", 0.0)})
        mark = "PASS" if ok else "FAIL"
        print(f"{mark} {q['id']:4} {q['question'][:70]}" + (f"  <- {why}" if why else ""))
        if r.usage and i < len(questions) - 1:
            time.sleep(args.pause)

    name = "results" if args.set == "questions" else "results_hard"
    if args.only:  # a partial run must not overwrite the full report
        name += "_partial"
    write_reports(rows, name)


def load_reviews() -> dict:
    """My verdicts after reading the answers (eval/manual_review.json).
    The keyword check is a first pass; where I disagree with it, this wins."""
    path = HERE / "manual_review.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_reports(rows: list[dict], name: str = "results") -> None:
    reviews = load_reviews()
    for r in rows:
        rev = reviews.get(r["id"])
        r["manual"] = rev["verdict"] == "pass" if rev else r["correct"]
        r["review_note"] = rev["note"] if rev else ""
    (HERE / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r["category"]].append(r)
    lines = ["# Evaluation results", "",
             f"Model: `{settings.llm_provider}` / `{settings.gemini_model if settings.llm_provider == 'gemini' else settings.groq_model}`, "
             f"embeddings `{settings.embed_model}`, top-k {settings.top_k}.", "",
             "| Category | Keyword check | After reading the answers | Right source |", "|---|---|---|---|"]
    for cat, rs in by_cat.items():
        n = len(rs)
        lines.append(f"| {cat} | {sum(r['correct'] for r in rs)}/{n} | {sum(r['manual'] for r in rs)}/{n} | {sum(r['source_ok'] for r in rs)}/{n} |")
    n = len(rows)
    lines.append(f"| **all** | **{sum(r['correct'] for r in rows)}/{n}** | **{sum(r['manual'] for r in rows)}/{n}** | **{sum(r['source_ok'] for r in rows)}/{n}** |")
    secs = [r["seconds"] for r in rows if r["seconds"]]
    if secs:
        lines += ["", f"Median time per question: {sorted(secs)[len(secs)//2]:.1f} s. "
                  f"Total tokens: {sum(r['tokens'] for r in rows):,}. "
                  f"Cost: ${sum(r['cost'] for r in rows):.4f} (free tier; set LLM_PRICE_* in .env for a paid plan)."]
    lines += ["", "## Every answer", ""]
    for r in rows:
        src = "; ".join(f"{s['label'] or s['type']} p.{s['page']} ({s['section']})" for s in r["sources"]) or "none"
        verdict = "PASS" if r["manual"] else "FAIL"
        if r["manual"] != r["correct"]:
            verdict += f" (keyword check said {'PASS' if r['correct'] else 'FAIL'})"
        lines += [f"### {r['id']} — {verdict} ({r['category']})",
                  f"**Q:** {r['question']}  ", f"**Expected:** {r['expected']}  ",
                  "**Got:**", "", "> " + r["answer"].replace("\n", "\n> "), "",
                  f"Sources: {src}"
                  + (f"  \nCheck: {r['why']}" if r["why"] else "")
                  + (f"  \nReview: {r['review_note']}" if r["review_note"] else ""), ""]
    (HERE / f"{name}.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote {HERE / (name + '.md')}")


def rewrite(name: str) -> None:
    """Re-render a report from its saved JSON (e.g. after editing manual_review.json)."""
    rows = json.loads((HERE / f"{name}.json").read_text(encoding="utf-8"))
    write_reports(rows, name)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--rewrite":
        rewrite(sys.argv[2])
    else:
        main()
