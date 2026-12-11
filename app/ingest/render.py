"""Render page regions (figures, tables) to PNG.

The figures in this book are vector drawings, not embedded images, so there
is nothing to "extract" - we crop the page region above each caption and
render it. These crops are used twice: as input for the vision model that
writes figure descriptions, and by the web UI to show the figure or table
next to an answer.
"""

from __future__ import annotations

import re
from pathlib import Path

import pymupdf


def slug(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")


def crop_rect(bbox, page_rect) -> tuple:
    """The page area a crop image shows: the unit's box plus a small margin,
    kept on the page. Highlight boxes are measured against this same area."""
    rect = (pymupdf.Rect(bbox) + (-6, -2, 6, 4)) & pymupdf.Rect(page_rect)
    return tuple(rect)


def render_region(doc: pymupdf.Document, page_no: int, bbox, out: Path, zoom: float = 2.5) -> Path:
    page = doc[page_no - 1]
    rect = pymupdf.Rect(crop_rect(bbox, page.rect))
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=rect)
    out.parent.mkdir(parents=True, exist_ok=True)
    pix.save(out)
    return out


def render_units(pdf_path: str, units, out_dir: Path) -> dict[str, str]:
    """Render every figure and table. Returns {label: relative file name}."""
    doc = pymupdf.open(pdf_path)
    done = {}
    for u in units:
        if u.kind in ("figure", "table") and u.label and u.bbox:
            bbox = u.bbox  # tables include their caption, figures include theirs
            name = f"{slug(u.label)}.png"
            render_region(doc, u.page, bbox, out_dir / name)
            done[u.label] = name
    return done
