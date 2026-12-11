"""Highlight boxes: which part of a table or figure an answer came from.

The web page shows the whole table or figure next to an answer. To point at
the exact part that was used, two things happen:

  1. At index time, every table row and every line of text inside a figure
     is stored as a "mark": its text plus its box, measured as fractions of
     the crop image (0..1), so the browser can draw it at any size.
  2. At answer time, the model lists the words it relied on ("highlights":
     a table's row names, or labels printed in a figure). Those are matched
     to the marks here. If the model gives none, row names that appear in
     the answer text are used instead.

A highlight that matches nothing, or matches too much to be useful (a word
like "yes" in half the rows), is simply not drawn: no box is better than a
wrong box.
"""

from __future__ import annotations

import re
import unicodedata

from app.ingest.render import crop_rect


def _fraction(box, crop) -> list[float]:
    cx0, cy0, cx1, cy1 = crop
    w, h = cx1 - cx0, cy1 - cy0
    x0, y0, x1, y1 = box
    clamp = lambda v: min(1.0, max(0.0, v))
    return [round(clamp((x0 - cx0) / w), 4), round(clamp((y0 - cy0) / h), 4),
            round(clamp((x1 - cx0) / w), 4), round(clamp((y1 - cy0) / h), 4)]


def unit_marks(unit) -> list[dict]:
    """Marks for one table or figure unit (see the module docstring)."""
    page_rect = unit.extra.get("page_rect")
    if not unit.bbox or not page_rect:
        return []
    crop = crop_rect(unit.bbox, page_rect)
    marks = []
    if unit.kind == "table":
        for row, box in zip(unit.extra.get("rows", []), unit.extra.get("row_boxes", [])):
            marks.append({"key": row[0], "text": " | ".join(c for c in row if c), "box": _fraction(box, crop)})
    elif unit.kind == "figure":
        for text, box in unit.extra.get("lines", []):
            marks.append({"key": text, "text": text, "box": _fraction(box, crop)})
    return marks


def _norm(s: str) -> str:
    """Lower case, accents dropped, words only: "Naïve Bayes," -> "naive bayes"."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    return " ".join(re.findall(r"[a-z0-9]+", s))


def _contains(outer: str, inner: str) -> bool:
    """Whole-word containment: "kernel svm" is in "rbf kernel svm", "svm" is not in "svms"."""
    return bool(inner) and f" {inner} " in f" {outer} "


def _table_rows(marks: list[dict], phrases: list[str], answer: str) -> list[int]:
    keys = [_norm(m["key"]) for m in marks]
    texts = [_norm(m["text"]) for m in marks]
    picked: list[int] = []

    for phrase in phrases:
        p = _norm(phrase)
        if len(p) < 2:
            continue
        # the row name, written fully or partly ("k-nearest neighbours" / "kNN row: k-nearest neighbours")
        rows = [i for i, k in enumerate(keys)
                if k and (k == p or (len(k) >= 3 and _contains(p, k)) or (len(p) >= 3 and _contains(k, p)))]
        if not rows and len(p) >= 4:
            # a cell value such as "slow": fine when it singles out a few rows
            rows = [i for i, t in enumerate(texts) if _contains(t, p)]
            if len(rows) > 3:
                rows = []
        picked += [i for i in rows if i not in picked]

    if not picked:
        a = _norm(answer)
        picked = [i for i, k in enumerate(keys) if len(k) >= 4 and _contains(a, k)]
    # every row lit up says nothing about where the answer is
    if len(picked) == len(marks) and len(marks) > 2:
        return []
    return picked


def _centre(box) -> tuple[float, float]:
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def _specific(line: str) -> bool:
    """A figure line worth matching word by word: at least two words, one of
    them a real word. Leaves out tick labels ("0.4") and edge labels ("yes")."""
    words = line.split()
    return len(words) >= 2 and any(len(w) >= 3 and w.isalpha() for w in words)


def _word_hits(lines: list[str], text: str) -> list[int]:
    """Lines whose words all appear in the text, in any order: the legend
    "k-NN (k=15) (AUC=0.95)" is in "an AUC of 0.95 for the k-NN classifier (k=15)"."""
    words = set(text.split())
    return [i for i, l in enumerate(lines) if _specific(l) and set(l.split()) <= words]


def _figure_lines(marks: list[dict], phrases: list[str], answer: str) -> list[int]:
    lines = [_norm(m["text"]) for m in marks]
    picked: list[int] = []
    ambiguous: list[list[int]] = []
    for phrase in phrases:
        p = _norm(phrase)
        if len(p) < 2:
            continue
        hits = [i for i, l in enumerate(lines)
                if l and (l == p or _contains(l, p) or (len(l) >= 4 and _contains(p, l)))]
        if not hits:
            hits = _word_hits(lines, p)
        if len(hits) > 4:      # too generic to point at anything
            continue
        if len(hits) > 1 and len({lines[i] for i in hits}) == 1:
            ambiguous.append(hits)          # the same label printed twice, e.g. two "Reject" leaves
            continue
        picked += [i for i in hits if i not in picked]
    # A repeated label: take the copy nearest the other parts the answer used
    # (on a decision tree, that is the leaf at the end of the path).
    for hits in ambiguous:
        if picked:
            cx = sum(_centre(marks[i]["box"])[0] for i in picked) / len(picked)
            cy = sum(_centre(marks[i]["box"])[1] for i in picked) / len(picked)
            best = min(hits, key=lambda i: (_centre(marks[i]["box"])[0] - cx) ** 2 + (_centre(marks[i]["box"])[1] - cy) ** 2)
            hits = [best]
        picked += [i for i in hits if i not in picked]
    if not picked:
        hits = _word_hits(lines, _norm(answer))
        picked = hits if len(hits) <= 4 else []
    return picked


def find_marks(chunk, phrases: list[str], answer: str = "") -> list[list[float]]:
    """Boxes (fractions of the crop image) to draw on this chunk's image."""
    marks = getattr(chunk, "marks", None) or []
    if not marks or chunk.type not in ("table", "figure"):
        return []
    phrases = [p for p in (phrases or []) if isinstance(p, str)]
    pick = _table_rows if chunk.type == "table" else _figure_lines
    return [marks[i]["box"] for i in pick(marks, phrases, answer)]
