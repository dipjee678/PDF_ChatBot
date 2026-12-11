"""Question -> answer.

    question
      │
      ├─ hybrid search (FAISS + BM25) ──► top-k chunks
      │
      ├─ relevance gate: if even the best chunk is far from the question,
      │  answer "I don't know" without spending an LLM call
      │
      └─ ONE LLM call (JSON out) that decides between:
           • "answer"       - written only from the numbered chunks; the
                              model lists which chunks it used
           • "calculate"    - names a calculator tool + its inputs; Python
                              does the maths and writes the working
           • "not_in_book"  - the chunks don't contain the answer

One call instead of a separate router + answerer keeps latency down and
fits free-tier rate limits.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from app.calculator import TOOLS, CalcError, run_tool, tool_catalogue
from app.config import settings
from app.index import BookIndex, Hit
from app.llm import LLMError, estimate_cost

NOT_IN_BOOK = (
    "I don't know. The book (Machine Learning Essentials) does not cover this, "
    "so I can't answer it from the book."
)

SYSTEM_PROMPT = """You answer questions about ONE textbook, "Machine Learning Essentials". You are given numbered excerpts from it.

Hard rules:
1. Use ONLY the excerpts. Never use outside knowledge, even if you are sure it is true. If the excerpts do not contain the answer, choose "not_in_book".
2. If the question assumes something the excerpts contradict (a false premise), start with "No", say clearly that it is not so, and state what the book actually says - including the contrasting case when the book gives one (for example which other method DOES have that property). That is an "answer", not "not_in_book".
3. Excerpts of type "table" are markdown tables: read the right row and column. Excerpts of type "figure" are descriptions of a figure in the book; facts in them are part of the book.
4. NEVER do arithmetic yourself, not even one step to prepare a tool input - pass the raw numbers from the question. If answering needs a calculation with numbers the user gave (a prediction, probability, metric, update step, ...), choose "calculate" and pick the matching tool below. Pull the input values out of the question; use null for values the question does not give - choose "calculate" even when an input is missing, and the tool will ask for it. If the question gives inputs the book's model does not use (e.g. bedrooms for the house-price model), ignore them. If no tool fits, explain the formula from the excerpts without computing a number.
5. Only name a table, figure or equation number if it appears in that excerpt's header line.
6. Be direct and short: the answer first, then always one or two sentences of support from the book (the reason, the contrasting case, or the number it gives). No preamble. Do not mention "excerpts"; say "the book".
7. In "highlights", copy the exact words of the table or figure parts your answer comes from, so they can be marked on the page: for a table, the first-column name of each row you used; for a figure, the labels printed in it that you used (for a decision tree, each node and the leaf on the path). Leave it empty when no table or figure was used.

Calculator tools:
{tools}

Reply with JSON only, in this shape:
{{
  "decision": "answer" | "calculate" | "not_in_book",
  "answer": "the answer text (empty for calculate)",
  "used_excerpts": [numbers of the excerpts the answer relies on],
  "tool": "tool name or null",
  "args": {{}},
  "highlights": ["exact row names or figure labels used"]
}}"""


@dataclass
class Result:
    answer: str
    sources: list[dict]
    decision: str = "answer"
    hits: list[Hit] = field(default_factory=list)
    used_chunks: list = field(default_factory=list)
    calculation: dict | None = None
    highlights: list[str] = field(default_factory=list)   # table rows / figure labels the answer used
    timings: dict = field(default_factory=dict)
    usage: dict = field(default_factory=dict)


def _format_context(hits: list[Hit]) -> str:
    blocks = []
    for n, h in enumerate(hits, 1):
        c = h.chunk
        label = f" | {c.label}" if c.label else ""
        blocks.append(f"[{n}] type={c.type} | section {c.section} | page {c.page}{label}\n{c.text}")
    return "\n\n".join(blocks)


_LABEL_IN_TEXT = re.compile(r"\b(Table|Figure|Equation)\s+([A-Z]?\d*\.\d+\.\d+)")


def _fix_labels(answer: str, hits: list[Hit]) -> str:
    """The model sometimes writes a table/figure number that it did not get
    from the excerpts (it once called Table A.1.1 "Table 5.3.1"). A label in
    the answer text must be one of the retrieved chunks' labels. A wrong one
    is replaced when exactly one retrieved chunk of that kind exists,
    otherwise the number is dropped and only the kind stays."""
    known = {h.chunk.label for h in hits if h.chunk.label}

    def repl(m: re.Match) -> str:
        label = f"{m.group(1)} {m.group(2)}"
        if label in known:
            return label
        same_kind = [k for k in known if k.startswith(m.group(1))]
        return same_kind[0] if len(same_kind) == 1 else f"the {m.group(1).lower()}"

    fixed = _LABEL_IN_TEXT.sub(repl, answer)
    # "... book. the table lists" -> "... book. The table lists"
    return re.sub(r"(^|[.!?]\s+)the (table|figure|equation)", lambda m: m.group(1) + "The " + m.group(2), fixed)


def _dedupe(sources: list[dict]) -> list[dict]:
    seen, out = set(), []
    for s in sources:
        key = (s["section"], s["page"], s["type"], s["label"])
        if key not in seen:
            seen.add(key)
            out.append(s)
    return out


class Answerer:
    def __init__(self, index: BookIndex, llm):
        self.index = index
        self.llm = llm
        self.system = SYSTEM_PROMPT.format(tools=tool_catalogue())

    def ask(self, question: str) -> Result:
        t0 = time.perf_counter()
        hits = self.index.search(question, settings.top_k)
        t_search = time.perf_counter() - t0

        best = max((h.cosine for h in hits), default=0.0)
        if best < settings.min_relevance:
            return Result(NOT_IN_BOOK, [], "not_in_book", hits,
                          timings={"search_s": round(t_search, 3), "llm_s": 0.0, "total_s": round(t_search, 3)})

        user = f"Excerpts from the book:\n\n{_format_context(hits)}\n\nQuestion: {question}"
        reply = self.llm.complete_json(self.system, user)   # may raise LLMError
        data = reply.data
        decision = str(data.get("decision", "")).strip().lower()

        used_idx = []
        for x in data.get("used_excerpts") or []:
            try:
                i = int(x) - 1
            except (TypeError, ValueError):
                continue
            if 0 <= i < len(hits) and i not in used_idx:
                used_idx.append(i)
        used = [hits[i].chunk for i in used_idx]

        result = Result("", [], decision, hits, used)
        raw_hl = data.get("highlights")
        if isinstance(raw_hl, list):
            result.highlights = [str(x).strip()[:100] for x in raw_hl if isinstance(x, (str, int, float)) and str(x).strip()][:12]
        if decision == "calculate" and data.get("tool") in TOOLS:
            tool = TOOLS[data["tool"]]
            args = data.get("args") or {}
            try:
                calc = run_tool(tool.name, args)
                result.answer = calc.answer + "\n\nWorking:\n" + "\n".join(calc.steps)
                result.calculation = {"tool": tool.name, "args": args, "value": calc.value, "steps": calc.steps}
            except CalcError as exc:
                if exc.missing:
                    need = tool.params.get(exc.missing, exc.missing).split("[")[0].strip()
                    result.answer = f"I can work this out with {tool.title}, but the question doesn't give the {need}. Could you add it?"
                else:
                    result.answer = f"I can't compute this with {tool.title}: {exc}."
                result.calculation = {"tool": tool.name, "args": args, "error": str(exc)}
            result.sources = _dedupe(list(tool.sources) + [c.source() for c in used])
        elif decision == "calculate":
            raise LLMError(f"model asked for an unknown tool: {data.get('tool')!r}")
        elif decision == "not_in_book" or not str(data.get("answer", "")).strip():
            result.decision = "not_in_book"
            result.answer = NOT_IN_BOOK
            result.used_chunks = []
        else:
            result.decision = "answer"
            result.answer = _fix_labels(str(data["answer"]).strip(), hits)
            if not used:  # model forgot to cite: fall back to the top hit
                result.used_chunks = used = [hits[0].chunk]
            result.sources = _dedupe([c.source() for c in used])

        total = time.perf_counter() - t0
        result.timings = {"search_s": round(t_search, 3), "llm_s": round(reply.seconds, 3), "total_s": round(total, 3)}
        result.usage = {
            "model": reply.model,
            "input_tokens": reply.input_tokens,
            "output_tokens": reply.output_tokens,
            "est_cost_usd": round(estimate_cost(reply.model, reply.input_tokens, reply.output_tokens), 6),
        }
        return result
