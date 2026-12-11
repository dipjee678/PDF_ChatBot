"""Units -> chunks.

Chunk size: about 700-1000 characters (roughly 150-220 tokens), never
cutting a unit. Why that size:

  * The book is dense and definition-driven. A typical paragraph defines one
    term in 40-120 words and is self-contained. Bigger chunks would mix 5-6
    unrelated definitions, and the embedding of the mix matches none of them
    well; smaller chunks would cut definitions in half.
  * bge-small-en-v1.5 was trained on passages of this length (512 token max,
    but quality drops well before that).
  * We send the top 6 chunks to the LLM, so ~1.2k tokens of context: enough
    for a table + a definition + a worked example, still cheap on free tiers.

Rules:
  * a table, a figure, a formula box, a worked example, a definition box,
    a key idea and a chapter summary are each one chunk, whatever their size;
  * plain term paragraphs in the same section are packed together up to the
    size limit;
  * every chunk starts with a short header (section + page) so the embedding
    knows where it came from - "ridge" in 3.5 is about regression, not trees.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from app.config import settings
from app.highlight import unit_marks
from app.ingest.pdf_reader import Unit

TARGET_CHARS = 900
STANDALONE = {"definition", "worked_example", "key_idea", "summary", "exercise"}


@dataclass
class Chunk:
    id: str
    type: str               # text | table | figure | formula  (the API's "type")
    section: str
    page: int
    label: str
    text: str               # what the LLM sees
    embed_text: str         # what gets embedded / keyword-indexed
    pages: list[int]
    image: str = ""         # crop file name for the UI, if any
    marks: list = field(default_factory=list)   # table rows / figure text lines on the image (app.highlight)

    def source(self) -> dict:
        return {"section": self.section, "page": self.page, "type": self.type, "label": self.label}


def _load_json(path) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def _table_text(u: Unit) -> str:
    """Markdown for the LLM plus one sentence per row, so that a question
    phrased like 'which algorithms are slow to scale to big data' matches
    'k-nearest neighbours ... Scales to big data: slow' word for word."""
    header = u.extra["header"]
    lines = [u.caption or u.label, "", u.text, "", "Row by row:"]
    for row in u.extra["rows"]:
        name = row[0] or "(row)"
        cells = [f"{h or 'value'}: {c}" for h, c in zip(header[1:], row[1:]) if c]
        lines.append(f"- {name} — " + "; ".join(cells))
    return "\n".join(lines)


def _figure_text(u: Unit, desc: dict) -> str:
    parts = [u.caption or u.label]
    if desc.get("description"):
        parts.append("What the figure shows: " + desc["description"])
    if desc.get("facts"):
        parts.append("Facts read from the figure:\n" + "\n".join(f"- {f}" for f in desc["facts"]))
    inner = u.extra.get("text_in_figure", "")
    if inner and not desc:
        # no description available: the labels printed in the figure are
        # still better than nothing
        parts.append("Text printed in the figure: " + inner)
    return "\n".join(parts)


def _formula_text(u: Unit, formulas: dict) -> str:
    f = formulas.get(u.label, {})
    text = u.text
    if f.get("plain"):
        text += f"\nFormula ({u.label}, {f.get('name', '')}): {f['plain']}"
    return text


def _header(section: str, page: int, label: str = "") -> str:
    where = f"[{section} | page {page}" + (f" | {label}" if label else "") + "]"
    return where


def build_chunks(units: list[Unit], images: dict[str, str] | None = None) -> list[Chunk]:
    images = images or {}
    figures = _load_json(settings.figures_file)
    formulas = _load_json(settings.formulas_file)

    chunks: list[Chunk] = []
    buf: list[Unit] = []

    def flush():
        if not buf:
            return
        text = "\n".join(u.text for u in buf)
        first = buf[0]
        pages = sorted({u.page for u in buf} | {p for u in buf for p in u.extra.get("continues_on", [])})
        chunks.append(Chunk(
            id=f"c{len(chunks):03d}", type="text", section=first.section, page=first.page, label="",
            text=text, embed_text=f"{_header(first.section, first.page)}\n{text}", pages=pages))
        buf.clear()

    for u in units:
        if u.kind == "text" and u.subtype not in STANDALONE:
            if buf and (buf[0].section != u.section or sum(len(b.text) for b in buf) + len(u.text) > TARGET_CHARS):
                flush()
            buf.append(u)
            continue

        flush()
        pages = sorted({u.page} | set(u.extra.get("continues_on", [])))
        if u.kind == "table":
            text = _table_text(u)
        elif u.kind == "figure":
            text = _figure_text(u, figures.get(u.label, {}))
        elif u.kind == "formula":
            text = _formula_text(u, formulas)
        else:
            text = u.text
        chunks.append(Chunk(
            id=f"c{len(chunks):03d}", type=u.kind, section=u.section, page=u.page, label=u.label,
            text=text, embed_text=f"{_header(u.section, u.page, u.label)}\n{text}", pages=pages,
            image=images.get(u.label, ""), marks=unit_marks(u)))
    flush()
    return chunks


def save_chunks(chunks: list[Chunk], path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump([asdict(c) for c in chunks], f, ensure_ascii=False, indent=1)


def load_chunks(path) -> list[Chunk]:
    with open(path, encoding="utf-8") as f:
        return [Chunk(**c) for c in json.load(f)]
