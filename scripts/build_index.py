"""PDF -> units -> chunks -> embeddings. Run once (the API also runs it on
first start if the index is missing).

    python -m scripts.build_index
"""

import sys
import time
from collections import Counter
from pathlib import Path

from app.config import settings
from app.index import BookIndex
from app.ingest.chunker import build_chunks
from app.ingest.pdf_reader import read_book
from app.ingest.render import render_units

CROPS_DIR = Path(settings.index_dir).parent / "crops"


def build(pdf_path: str | None = None) -> BookIndex:
    pdf_path = pdf_path or settings.pdf_path
    t0 = time.perf_counter()
    units = read_book(pdf_path)          # raises ValueError if the PDF can't be read
    images = render_units(pdf_path, units, CROPS_DIR)
    chunks = build_chunks(units, images)
    index = BookIndex.build(chunks, settings.index_dir)
    counts = Counter(c.type for c in chunks)
    sizes = [len(c.text) for c in chunks]
    print(f"{len(units)} units -> {len(chunks)} chunks {dict(counts)}; "
          f"chars min/median/max = {min(sizes)}/{sorted(sizes)[len(sizes)//2]}/{max(sizes)}; "
          f"{time.perf_counter() - t0:.1f}s", file=sys.stderr)
    return index


if __name__ == "__main__":
    build()
