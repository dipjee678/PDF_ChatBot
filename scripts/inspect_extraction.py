"""Print what the extractor pulls out of the book, page by page.

Run this before touching anything downstream - most retrieval problems start
with bad extraction.

    python -m scripts.inspect_extraction            # summary of every unit
    python -m scripts.inspect_extraction --kind table
"""

import argparse
import sys
from collections import Counter

from app.config import settings
from app.ingest.pdf_reader import read_book


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["text", "table", "figure", "formula"])
    ap.add_argument("--page", type=int)
    ap.add_argument("--full", action="store_true", help="print full text instead of a preview")
    args = ap.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")
    units = read_book(settings.pdf_path)
    print("unit counts:", dict(Counter(u.kind for u in units)))
    for u in units:
        if args.kind and u.kind != args.kind:
            continue
        if args.page and u.page != args.page:
            continue
        body = u.text if args.full or u.kind in ("table", "formula") else u.text[:110].replace("\n", " / ")
        print(f"\n[p{u.page}] {u.kind:7} {u.subtype:14} {u.section} | {u.label}")
        if u.caption:
            print("   caption:", u.caption)
        if body:
            print("  ", body.replace("\n", "\n   "))
        if u.kind == "figure":
            print("   in-figure text:", u.extra.get("text_in_figure", "")[:200])


if __name__ == "__main__":
    main()
