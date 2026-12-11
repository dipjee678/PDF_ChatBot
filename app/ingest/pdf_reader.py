"""Turn the book PDF into an ordered list of content units.

A "unit" is the smallest piece we never want to cut: one paragraph, one boxed
definition (with its formula), one worked example, one table or one figure.
Every unit carries the page it starts on and the section it belongs to.

The book is a single-column LaTeX document, which makes a few things easy:
  * running headers sit above y=40 and page numbers below y=680
  * section headings match the PDF outline (TOC) exactly
  * definitions, worked examples, key ideas and summaries are drawn as
    framed boxes, so the vector-drawing clusters tell us which text blocks
    belong together
  * figures are vector drawings with a "Figure x.y.z." caption underneath
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pymupdf

from app.ingest.tables import extract_tables

HEADER_MAX_Y = 40
FOOTER_MIN_Y = 680

CAPTION_RE = re.compile(r"^(Figure|Table)\s+([A-Z]?\d*\.\d+\.\d+)\.\s*")
EQUATION_RE = re.compile(r"\((\d+\.\d+\.\d+)\)\s*$")


@dataclass
class Unit:
    kind: str                 # text | table | figure | formula
    page: int                 # 1-based PDF page
    section: str              # e.g. "3.5 Regularisation"
    text: str
    label: str = ""           # "Table 3.5.1", "Figure 7.1.1", "Equation 2.2.1"
    caption: str = ""
    bbox: tuple = ()          # region on the page, used to crop images for the UI
    subtype: str = ""         # definition | worked_example | key_idea | summary | exercises
    extra: dict = field(default_factory=dict)


# --------------------------------------------------------------------- sections

def _section_titles(doc: pymupdf.Document) -> list[tuple[int, str, int]]:
    """Build numbered headings from the PDF outline.

    The outline has titles without numbers ("Regularisation"), but the page shows
    "3.5 Regularisation". Chapters are numbered 1..9 and then "A" for the appendix.
    Returns (level, "3.5 Regularisation", page).
    """
    out = []
    chapter_no = 0
    sub_no = 0
    for level, title, page in doc.get_toc():
        # The outline strings lose two non-ASCII characters; restore them so the
        # titles match the headings printed on the page.
        title = re.sub(r"Na.ve", "Naïve", title)
        title = re.sub(r"Bias.Variance", "Bias–Variance", title)
        if level == 1:
            chapter_no += 1
            sub_no = 0
            label = "A" if title.startswith("Practical Guide") else str(chapter_no)
            out.append((1, f"{label} {title}", page))
        else:
            if title == "Exercises":
                out.append((2, f"Exercises, Chapter {out_chapter_label(out)}", page))
                continue
            sub_no += 1
            out.append((2, f"{out_chapter_label(out)}.{sub_no} {title}", page))
    return out


def out_chapter_label(entries) -> str:
    for level, name, _ in reversed(entries):
        if level == 1:
            return name.split(" ", 1)[0]
    return "?"


def _norm(s: str) -> str:
    s = s.replace("�", "ï")
    s = re.sub(r"[‐-―-]", "-", s)
    return re.sub(r"\s+", " ", s).strip().lower()


# --------------------------------------------------------------------- figures

def _figure_regions(blocks, captions, body_rects, page_rect):
    """For each figure caption, the figure is everything between the last
    piece of body content above it and the caption itself."""
    regions = []
    for cap in captions:
        cap_top = cap["bbox"][1]
        top = HEADER_MAX_Y
        for r in body_rects:
            if r[3] <= cap_top - 1 and r[3] > top:
                top = r[3]
        regions.append((page_rect.x0 + 36, top + 2, page_rect.x1 - 36, cap_top - 1))
    return regions


def _text_lines(page: pymupdf.Page, region) -> list[tuple[str, tuple]]:
    """Every printed line of text inside a figure (node labels, axis titles,
    legend entries) with its box on the page, so an answer can point at it."""
    lines = []
    for block in page.get_text("dict", clip=pymupdf.Rect(region))["blocks"]:
        for line in block.get("lines", []):
            text = re.sub(r"\s+", " ", "".join(s["text"] for s in line["spans"])).replace("\ufffd", "ï").strip()
            if text:
                lines.append((text, tuple(line["bbox"])))
    return lines


def _union(a, b) -> tuple:
    if not b:
        return tuple(a)
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _inside(b, r, slack=2.0) -> bool:
    return b[0] >= r[0] - slack and b[1] >= r[1] - slack and b[2] <= r[2] + slack and b[3] <= r[3] + slack


def _overlaps_y(b, r) -> bool:
    return not (b[3] <= r[1] or b[1] >= r[3])


# --------------------------------------------------------------------- main

def read_book(path: str) -> list[Unit]:
    try:
        doc = pymupdf.open(path)
    except Exception as exc:  # corrupted / missing file
        raise ValueError(f"Could not open PDF '{path}': {exc}") from exc
    if doc.page_count == 0:
        raise ValueError(f"PDF '{path}' has no pages")

    headings = _section_titles(doc)
    heading_lookup = {_norm(name): (level, name) for level, name, _ in headings}
    # Chapter titles appear on the opening page without the number prefix.
    chapter_lookup = {_norm(name.split(" ", 1)[1]): name for level, name, _ in headings if level == 1}

    first_content_page = min(p for _, _, p in headings)
    units: list[Unit] = []
    section = "Front matter"
    chapter = ""

    for pno in range(doc.page_count):
        page = doc[pno]
        page_no = pno + 1
        if page_no < first_content_page:
            text = page.get_text().strip()
            if page_no == 2 and text:          # the preface is real content
                body = re.sub(r"\s+", " ", text.rsplit("\n", 1)[0])
                units.append(Unit("text", page_no, "Preface", body))
            continue

        # DEHYPHENATE joins words LaTeX split at a line end ("sym-\nmetric").
        flags = pymupdf.TEXTFLAGS_BLOCKS | pymupdf.TEXT_DEHYPHENATE
        raw_blocks = [b for b in page.get_text("blocks", flags=flags) if b[6] == 0]
        blocks = []
        for x0, y0, x1, y1, txt, *_ in raw_blocks:
            if y1 <= HEADER_MAX_Y or y0 >= FOOTER_MIN_Y:
                continue
            txt = txt.replace("�", "ï").strip()
            if not txt:
                continue
            blocks.append({"bbox": (x0, y0, x1, y1), "text": txt})
        blocks.sort(key=lambda b: (round(b["bbox"][1]), b["bbox"][0]))

        tables = extract_tables(page)
        table_rects = [t["bbox"] for t in tables]

        captions = []
        for b in blocks:
            m = CAPTION_RE.match(b["text"])
            if m:
                b["caption"] = (m.group(1), m.group(2))
                if m.group(1) == "Figure":
                    captions.append(b)

        # "Body" = anything that is clearly page content rather than a drawing:
        # wide left-aligned blocks, framed boxes, tables, and table captions.
        boxes = [tuple(r) for r in page.cluster_drawings() if r.width > 380]
        body_rects = list(boxes) + table_rects
        for b in blocks:
            x0, y0, x1, y1 = b["bbox"]
            if "caption" in b or (x0 < 70 and x1 - x0 > 300):
                body_rects.append(b["bbox"])
        fig_regions = _figure_regions(blocks, captions, body_rects, page.rect)
        boxes = [r for r in boxes if not any(_inside(r, f) for f in fig_regions)]

        # Collect units in reading order. Each item: (y, kind, payload)
        events = []
        for t in tables:
            events.append((t["bbox"][1], "table", t))
        for cap, region in zip(captions, fig_regions):
            events.append((region[1], "figure", {"caption": cap, "region": region}))

        box_groups: dict[int, list] = {}
        for b in blocks:
            bb = b["bbox"]
            if "caption" in b:
                if b["caption"][0] == "Table":
                    # attach to the table directly below it
                    below = [t for t in tables if t["bbox"][1] >= bb[1] - 2]
                    if below:
                        tgt = min(below, key=lambda t: t["bbox"][1])
                        tgt["caption"] = re.sub(r"\s+", " ", b["text"])
                        tgt["label"] = f"Table {b['caption'][1]}"
                        tgt["caption_bbox"] = bb
                continue
            if any(_inside(bb, r, 3) for r in table_rects):
                continue
            if any(_inside(bb, r, 4) for r in fig_regions):
                continue
            box_idx = next((i for i, r in enumerate(boxes) if _inside(bb, r, 3)), None)
            if box_idx is not None:
                box_groups.setdefault(box_idx, []).append(b)
                continue
            events.append((bb[1], "block", b))
        for idx, group in box_groups.items():
            events.append((boxes[idx][1], "box", {"blocks": group, "bbox": boxes[idx]}))

        events.sort(key=lambda e: e[0])

        for _, kind, payload in events:
            if kind == "table":
                text = payload["markdown"]
                units.append(Unit(
                    "table", page_no, section, text,
                    label=payload.get("label", ""), caption=payload.get("caption", ""),
                    bbox=_union(payload["bbox"], payload.get("caption_bbox")),
                    extra={"rows": payload["rows"], "header": payload["header"],
                           "row_boxes": payload["row_boxes"], "page_rect": tuple(page.rect)},
                ))
                continue

            if kind == "figure":
                cap = payload["caption"]
                region = payload["region"]
                inner = [b["text"] for b in blocks if _inside(b["bbox"], region, 4)]
                inner_text = " | ".join(re.sub(r"\s+", " ", t) for t in inner)
                units.append(Unit(
                    "figure", page_no, section, "",
                    label=f"Figure {cap['caption'][1]}",
                    caption=re.sub(r"\s+", " ", cap["text"]),
                    bbox=(region[0], region[1], region[2], cap["bbox"][3]),
                    extra={"text_in_figure": inner_text, "lines": _text_lines(page, region),
                           "page_rect": tuple(page.rect)},
                ))
                continue

            if kind == "box":
                parts = [b["text"] for b in sorted(payload["blocks"], key=lambda b: (round(b["bbox"][1]), b["bbox"][0]))]
                text = _join_box(parts)
                unit = _make_text_unit(text, page_no, section, payload["bbox"])
                _append_or_merge(units, unit)
                continue

            # plain block: heading, chapter title, or paragraph
            txt = payload["text"]
            key = _norm(txt)
            if key in heading_lookup:
                level, name = heading_lookup[key]
                if level == 1:
                    chapter = name
                    section = name
                else:
                    section = name
                continue
            # chapter opener: "7\nTrees, Ensembles..." or the bare title/number
            stripped = re.sub(r"^[0-9A]\s*\n", "", txt)
            if _norm(stripped) in chapter_lookup:
                chapter = chapter_lookup[_norm(stripped)]
                section = chapter
                continue
            if re.fullmatch(r"[0-9A]", txt):
                continue
            if txt == "Exercises":
                section = f"Exercises, Chapter {chapter.split(' ', 1)[0]}"
                continue
            unit = _make_text_unit(re.sub(r"\s+", " ", txt), page_no, section, payload["bbox"])
            _append_or_merge(units, unit)

    _attach_equation_numbers(units)
    _section_from_label(units, headings)
    return units


def _section_from_label(units: list[Unit], headings) -> None:
    """A figure printed at the top of a page can sit after the next section's
    heading (Figure 3.4.1 is drawn on the page where 3.5 starts). The label
    number is the reliable signal: "Figure 3.4.1" belongs to section 3.4."""
    by_number = {name.split(" ", 1)[0]: name for level, name, _ in headings if level == 2}
    for u in units:
        if u.kind in ("figure", "table", "formula") and u.label:
            number = u.label.split(" ", 1)[1].rsplit(".", 1)[0]   # "3.4.1" -> "3.4"
            if number in by_number:
                u.section = by_number[number]


def _join_box(parts: list[str]) -> str:
    """Join the blocks inside a framed box. Formula blocks often come in two
    pieces (numerator line and denominator line), so we keep newlines between
    blocks and collapse only the line wrapping inside a block."""
    cleaned = [re.sub(r"\s*\n\s*", " ", p).strip() for p in parts]
    return "\n".join(cleaned)


def _subtype(text: str) -> str:
    if text.startswith("Definition"):
        return "definition"
    if text.startswith("Worked Example"):
        return "worked_example"
    if text.startswith("Key Idea") or text.startswith("Avoid data leakage"):
        return "key_idea"
    if text.startswith("Chapter Summary"):
        return "summary"
    if re.match(r"^[0-9A]+\.\d+ ", text) and "Exercises" not in text:
        return "exercise"
    return ""


def _make_text_unit(text: str, page: int, section: str, bbox) -> Unit:
    kind = "formula" if EQUATION_RE.search(text.replace("\n", " ")) else "text"
    return Unit(kind, page, section, text, bbox=tuple(bbox), subtype=_subtype(text))


def _append_or_merge(units: list[Unit], unit: Unit) -> None:
    """A paragraph or box that runs over a page break continues with a
    lowercase word on the next page. Glue it back to the last text unit."""
    first = unit.text[:1]
    if first and (first.islower() or first in ",;.)") and unit.page > 1:
        for prev in reversed(units):
            if prev.kind in ("text", "formula"):
                if prev.page in (unit.page, unit.page - 1):
                    prev.text = prev.text.rstrip() + " " + unit.text.lstrip()
                    prev.extra.setdefault("continues_on", []).append(unit.page)
                    if unit.kind == "formula":
                        prev.kind = "formula"
                    return
                break
    # Chapter Summary bullets and exercise questions are separate blocks; keep
    # them together with their heading so they stay one readable unit.
    if units:
        prev = units[-1]
        same_place = prev.section == unit.section and prev.kind == "text"
        if same_place and prev.subtype == "summary" and unit.text.startswith("•"):
            prev.text += "\n" + unit.text
            return
        if same_place and prev.subtype == "exercise" and unit.subtype == "exercise":
            prev.text += "\n" + unit.text
            return
    units.append(unit)


def _attach_equation_numbers(units: list[Unit]) -> None:
    for u in units:
        if u.kind != "formula":
            continue
        m = EQUATION_RE.search(u.text.replace("\n", " "))
        if m:
            u.label = f"Equation {m.group(1)}"
