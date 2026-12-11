# Architecture

Two pipelines: one runs once and turns the PDF into an index, the other runs
for every question.

## 1. PDF → chunks (offline, `python -m scripts.build_index`, ~30 s)

```
Machine_Learning_Essentials.pdf
        │
        │  PyMuPDF, page by page                         app/ingest/pdf_reader.py
        ▼
 ┌──────────────────────────────────────────────────────────────────────┐
 │ drop running headers (y < 40) and page numbers (y > 680)             │
 │ section headings  ← matched against the PDF outline (TOC)            │
 │ tables            ← page.find_tables() + repair of wrapped rows      │  tables.py
 │ figures           ← "Figure x.y.z." caption + the drawing above it   │
 │ boxes             ← vector-drawn frames group a definition, worked   │
 │                     example, key idea or summary into ONE unit       │
 │ formulas          ← a box/paragraph ending in "(2.2.1)"              │
 │ page breaks       ← a block starting lowercase is glued to the       │
 │                     previous paragraph                               │
 └──────────────────────────────────────────────────────────────────────┘
        │  287 units, each with page, section, label, caption, bbox
        │
        ├──► render each table/figure region to PNG       render.py → data/crops/
        │         (shown in the web page; input for the vision model)
        │
        │  + data/figure_descriptions.json   (vision-model description + facts per figure)
        │  + data/formulas.json              (readable one-line version of each equation)
        ▼
 ┌──────────────────────────────────────────────────────────────────────┐
 │ chunker: never cut a unit                                            │  chunker.py
 │   table   → caption + markdown + one sentence per row                │
 │   figure  → caption + description + facts                            │
 │   formula → its definition + clean formula                           │
 │   box     → one chunk each (definition / worked example / summary)   │
 │   other paragraphs → packed per section up to ~900 characters        │
 │   every chunk gets a header "[section | page | label]"               │
 └──────────────────────────────────────────────────────────────────────┘
        │  215 chunks: 178 text, 15 table, 18 figure, 4 formula
        ▼
   bge-small-en-v1.5 embeddings (fastembed / ONNX)  ──►  FAISS IndexFlatIP   index.py
   same text tokenised                               ──►  BM25
        │
        ▼
   data/index/  chunks.json  vectors.npy  meta.json
```

## 2. Question → answer (online, `POST /ask`)

```
{"question": "..."}
        │
        │  validation: not empty, has words, ≤ 1000 chars  ──► 422 otherwise      main.py
        ▼
 hybrid search                                                              index.py
   FAISS cosine top 30 ─┐
                        ├─ reciprocal rank fusion ─► top 6 chunks
   BM25 top 30 ─────────┘    (+ a big boost if the question names
                              "Table 3.5.1" / "Figure 7.1.1")
        │
        ▼
 relevance gate: best cosine < 0.52 ?  ──yes──►  "I don't know …", sources = []   answer.py
        │ no                                     (no LLM call)
        ▼
 ONE LLM call, JSON out, temperature 0                                       llm.py
   system prompt: use only the excerpts · correct false premises ·
                  never do arithmetic · list of calculator tools
   user prompt:   [1] type=table | section 3.5 … | page 18 | Table 3.5.1
                  <chunk text> … [6] …  + the question
        │
        ├── "answer"       {answer, used_excerpts:[2,5]}  ─► sources = those chunks
        │
        ├── "calculate"    {tool:"house_price", args:{area_m2:70, age_years:5}}
        │        │                                                           calculator.py
        │        ▼
        │   Python computes and writes the working:
        │   40 + 2.1 × 70 − 1.5 × 5 = 40 + 147 − 7.5 = 179.5  → "$179,500"
        │   sources = where the tool's model lives in the book (+ cited chunks)
        │
        └── "not_in_book"  ─► "I don't know …", sources = []
        │
        ▼
{"answer": "...", "sources": [{"section","page","type","label"}, ...]}
```

`POST /api/chat` runs the same pipeline and also returns the page crops,
timings, token counts and the calculation, which the web page uses. For a
table or figure it also returns `marks`: boxes (as fractions of the crop)
around the rows or labels the answer used. The LLM names them in a
`highlights` field; `highlight.py` matches them to row and text-line
positions stored at index time, and the page draws them over the image.

## Why it is built this way (short)

| Problem from the task | What handles it |
|---|---|
| Can't read tables | tables extracted as rows/columns, wrapped rows repaired, stored as markdown **and** one sentence per row; BM25 catches exact words like "slow" or "Scales to big data" |
| Can't see figures | each figure cropped and described by a vision model; the description + checked facts are a chunk of their own, with the figure's label/page/section |
| Can't do maths | the LLM only chooses a tool and copies numbers; `calculator.py` does the arithmetic with the book's own models and prints the steps |
| Makes things up | relevance gate before the LLM; the LLM may only use numbered excerpts and must say which ones; "not_in_book" is an allowed output; false premises are corrected, not answered |
