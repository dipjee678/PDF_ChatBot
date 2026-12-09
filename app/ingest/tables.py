"""Table extraction.

PyMuPDF's find_tables() finds all 15 tables in the book, but LaTeX tables
wrap long cells onto a second line and the detector returns each printed line
as its own row. Left alone, "Kernel SVM | low | yes | slow" and
"| | | | dimensional data" would become two unrelated rows, which is exactly the
"table flattened into nonsense" problem the task warns about.

So after detection we:
  1. split rows that are really several rows stacked in one cell (the
     confusion matrix);
  2. drop columns that are empty in every body row and fold their header
     text into the column on the left ("Scales" + "to" + "big data");
  3. merge continuation lines back into the row above. A line is a
     continuation when its first cell is empty, or when the row above ended a
     cell with a hyphen (the word was split: "re-" + "gression");
  4. glue hyphenated words back together.
"""

from __future__ import annotations

import re

import pymupdf

# Word stems written with a real hyphen in this book ("long-term",
# "high-dimensional"). Anything else ending in "-" at a line break is LaTeX
# hyphenation and gets glued back together.
_REAL_HYPHEN_STEMS = {"long", "high", "low", "self", "non", "multi", "well", "mini", "medium"}


def _clean(text: str) -> str:
    text = text.replace("�", "ï")
    return re.sub(r"\s+", " ", text).strip()


def _cell_lines(cell) -> str:
    """Clean a cell but keep its line breaks (needed for _split_stacked_rows)."""
    if cell is None:
        return ""
    lines = [_clean(x) for x in str(cell).replace("<br>", "\n").split("\n")]
    return "\n".join(x for x in lines if x)


def _join(a: str, b: str) -> str:
    if not a:
        return b
    if not b:
        return a
    if a.endswith("-") and not a.endswith(" -") and b[:1].islower():
        stem = re.split(r"[\s,]", a[:-1])[-1].lower()
        if stem in _REAL_HYPHEN_STEMS:
            return a + b
        return a[:-1] + b
    return f"{a} {b}"


def _split_stacked_rows(rows: list[list[str]]) -> list[list[str]]:
    """The confusion matrix (Table 5.3.1) comes back as one row whose cells
    each hold two lines ("Positive / Negative", "True positive / False positive").
    When three or more cells have the same number of lines, they are really
    stacked rows: split them and repeat the single-line cells."""
    out = []
    for row in rows:
        parts = [c.split("\n") if c else [""] for c in row]
        counts = {len(p) for p in parts if len(p) > 1}
        multi = sum(1 for p in parts if len(p) > 1)
        if len(counts) == 1 and multi >= 3:
            k = counts.pop()
            for i in range(k):
                out.append([p[i] if len(p) == k else p[0] for p in parts])
        else:
            out.append(row)
    return out


def _drop_empty_columns(header_rows: list[list[str]], body: list[list[str]]):
    keep: list[int] = []
    for j in range(len(header_rows[0])):
        if any(r[j] for r in body):
            keep.append(j)
        elif keep:
            for h in header_rows:  # fold header text into the column on the left
                h[keep[-1]] = _join(h[keep[-1]], h[j])
    header_rows = [[h[j] for j in keep] for h in header_rows]
    body = [[r[j] for j in keep] for r in body]
    return header_rows, body


def _merge_rows(rows: list[list[str]]) -> list[list[str]]:
    merged: list[list[str]] = []
    for row in rows:
        if merged:
            prev = merged[-1]
            continuation = (
                row[0] == ""
                or any(c.endswith("-") for c in prev)
                or sum(1 for c in row if c) <= 1
            )
            if continuation:
                merged[-1] = [_join(p, c) for p, c in zip(prev, row)]
                continue
        merged.append(row)
    return merged


def to_markdown(header: list[str], rows: list[list[str]]) -> str:
    def line(cells):
        return "| " + " | ".join(c.replace("|", "/") for c in cells) + " |"
    return "\n".join([line(header), line(["---"] * len(header))] + [line(r) for r in rows])


def extract_tables(page: pymupdf.Page) -> list[dict]:
    results = []
    for t in page.find_tables().tables:
        raw = [[_cell_lines(c) for c in row] for row in t.extract()]
        if not raw:
            continue
        raw = _split_stacked_rows(raw)
        raw = [[c.replace("\n", " ") for c in row] for row in raw]

        # A wrapped header ("Interpret-" / "ability") shows up as extra rows.
        header_rows = [raw[0]]
        body = raw[1:]
        while body and (body[0][0] == "" or any(c.endswith("-") for c in header_rows[-1])):
            header_rows.append(body.pop(0))

        header_rows, body = _drop_empty_columns(header_rows, body)
        header = header_rows[0]
        for extra in header_rows[1:]:
            header = [_join(a, b) for a, b in zip(header, extra)]
        header = ["" if h == "Col1" else h for h in header]
        body = _merge_rows(body)

        results.append({
            "bbox": tuple(t.bbox),
            "header": header,
            "rows": body,
            "markdown": to_markdown(header, body),
        })
    return results
