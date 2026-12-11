# Ask the Book — a PDF chatbot for *Machine Learning Essentials*

A FastAPI service that answers questions about one 48-page textbook, using
only that book. It reads the text, the 15 tables, the 18 figures and the 4
numbered formulas; does calculations in Python with the book's own models;
and says "I don't know" when the book doesn't cover something.

It was built for the NidusLab AI Software Engineer Intern task, around
Mr. X's four failed questions:

| Mr. X's question | This tool answers | Source returned |
|---|---|---|
| Which algorithms are slow to scale to big data? | k-nearest neighbours and kernel SVM | Table A.1.1, p. 47 |
| Loan tree: income above 40k, debt ratio 0.5. Approve? | No, rejected (0.5 > 0.45) — with the path through the tree | Figure 7.1.1, p. 33 |
| House-price model: 70 m², 5 years old. Price? | $179,500 = 40 + 2.1 × 70 − 1.5 × 5, steps shown | Section 3.2, p. 16 |
| Does ridge regression set weights to exactly zero? | No, it shrinks them; only lasso sets weights to zero (in some runs the lasso half is left out, see the test report) | p. 17 + Table 3.5.1, p. 18 |

On my test set it gets **40 of 42** right (text 7/7, tables 8/8, figures
7/8, calculations 8/8, "not in the book" 7/7, false premises 3/4), plus
**10 of 12** on a second set of deliberately hard questions. Every answer was
read by hand. Details and the mistakes it still makes:
[TEST_REPORT.md](TEST_REPORT.md).

---

## Running it

You need Python 3.11+ and a free LLM key (Gemini or Groq).

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

cp .env.example .env              # then put your key in .env
python -m scripts.build_index     # PDF -> chunks -> embeddings, ~30 s (first run also downloads a 130 MB embedding model)
uvicorn app.main:app --port 8000
```

Open <http://localhost:8000> for the web page, or call the API:

```bash
curl -X POST http://localhost:8000/ask \
     -H "Content-Type: application/json" \
     -d '{"question": "Loan tree: income above 40k, debt ratio 0.5. Approve?"}'
```

```json
{
  "answer": "No, the loan is rejected. The tree's leaf is \"Reject\".\n\nWorking:\nDecision tree in Figure 7.1.1 (Section 7.1, p. 33)\n1. Root: Income above 40k? yes\n2. Debt ratio 0.5 > 0.45? yes → Reject",
  "sources": [{"section": "7.1 Decision Trees", "page": 33, "type": "figure", "label": "Figure 7.1.1"}]
}
```

If you skip `build_index`, the server builds the index on its first start.

**Docker:** `docker compose up --build` (reads the key from `.env`; the index is built inside the image). I checked that the pinned requirements install and the tests pass on Python 3.12, the image's version, but I have not built the image itself yet.

**Tests:** `pytest` runs 62 unit tests (extraction, calculator, highlight boxes, API) without an
LLM key. `python -m eval.run_eval` runs the 42 graded questions against the
real LLM and writes `eval/results.md`.

### Configuration (`.env`)

| Variable | Default | |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | or `groq` |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | — / `gemini-3.5-flash-lite` | free at aistudio.google.com |
| `GROQ_API_KEY` / `GROQ_MODEL` | — / `llama-3.3-70b-versatile` | free at console.groq.com |
| `TOP_K` | 6 | chunks sent to the LLM |
| `MIN_RELEVANCE` | 0.52 | below this cosine score we say "I don't know" without calling the LLM |
| `LLM_PRICE_IN_PER_M`, `LLM_PRICE_OUT_PER_M` | 0 | only for the cost shown per question |

What I used: **Gemini `gemini-3.5-flash-lite`** (free tier) for answers,
**`BAAI/bge-small-en-v1.5`** for embeddings (runs locally on CPU via fastembed,
no PyTorch), **FAISS** as the vector store. The figure descriptions are
committed, so no vision model is needed to run the tool.

---

## API

| | |
|---|---|
| `POST /ask` | `{"question": "..."}` → `{"answer": "...", "sources": [{"section", "page", "type", "label"}]}` — exactly the format in the task. `type` is `text`, `table`, `figure` or `formula`; `label` is e.g. `"Table 3.5.1"` or `""`. No answer in the book → empty `sources`. |
| `POST /api/chat` | Same question, richer reply for the web page: the page crops, timings, tokens, and the calculation. |
| `GET /health` | Is the index loaded, is the LLM configured. |
| `POST /reindex` | Rebuild the index (optionally from an uploaded PDF). |

Errors are JSON `{"detail": "..."}`:

| Situation | Status |
|---|---|
| empty / whitespace-only / no letters / longer than 1000 characters / missing field | 422 |
| LLM key missing, LLM timeout, quota or bad reply | 503 |
| PDF can't be opened or has no pages (startup or `/reindex`) | server stays up, `/health` explains, `/ask` returns 503; `/reindex` returns 400 |
| uploaded file is not a PDF | 400 |

---

## Main choices

### Reading the PDF ([`app/ingest/pdf_reader.py`](app/ingest/pdf_reader.py))

I looked at the raw output of every page before writing anything else
(`python -m scripts.inspect_extraction`). The book is a single-column LaTeX
document, which made a few rules reliable: running headers sit above y = 40,
page numbers below y = 680, and section headings match the PDF's outline
exactly. Definitions, worked examples, key ideas and chapter summaries are
drawn inside framed boxes, so I group the text blocks inside each frame into
one unit. That is what keeps a worked example or a formula together with
its explanation. A paragraph that continues on the next page starts with a
lowercase word, and gets glued back.

Every table and figure is linked to its number, caption, page and section.
The section comes from the label number, not from the page position:
Figure 3.4.1 is drawn on the page where Section 3.5 starts, but it belongs
to 3.4.

### Tables ([`app/ingest/tables.py`](app/ingest/tables.py))

`page.find_tables()` finds all 15 tables, but every wrapped line becomes its
own row, e.g. `Kernel SVM | low | yes | slow | medium-sized, high-` and then
`| | | | dimensional data`. I repair that: a line is a continuation if its
first cell is empty or the row above ended a cell with a hyphen. Hyphenated
words are glued back ("re-" + "gression") except real compounds
("long-term"). The confusion matrix came out as one row with two lines per
cell and is split back into two rows.

Each table chunk holds the caption, the table as markdown, and one sentence
per row, e.g. `- Kernel SVM — Interpretability: low; Needs scaling: yes;
Scales to big data: slow; ...`. The markdown is for the LLM to read
rows and columns; the row sentences are for search, so "slow to scale to big
data" finds the table by keyword and by meaning.

### Figures

The figures are vector drawings, not embedded images, so there is nothing to
extract. Instead:

1. Find the caption ("Figure 7.1.1. …"). The figure is everything between the
   last piece of body text above it and the caption.
2. Render that region to PNG (`data/crops/`).
3. A vision model looks at the PNG and writes a description plus a list of
   short, checkable facts — the things that are **only** in the figure:
   the tree's four rules, the ROC AUCs (0.95 vs 0.86), the early-stopping epoch
   (~76), the fitted line ŷ = 1.91x + 3.43, the three circled support vectors.
4. I checked every description against the PDF and committed it as
   `data/figure_descriptions.json`. The chunk for a figure is caption +
   description + facts.

The committed descriptions were written by Claude (a vision-capable model)
from the crops, then corrected by hand where needed. `scripts/describe_figures.py`
regenerates them with Gemini vision if you want to reproduce the step.
For the decision tree the file also stores the tree as data, and the loan
calculator walks it.

### Formulas and maths ([`app/calculator.py`](app/calculator.py))

The LLM never does arithmetic. It can only pick one of 13 tools and copy the
numbers out of the question; Python computes and writes out each step. The
tools are the book's own models: the house-price model (p. 16), the loan
tree (Figure 7.1.1), Bayes' theorem with the medical-test setup, sigmoid,
logistic probability, the odds interpretation of a weight, softmax,
precision/recall/F1/accuracy (Table 5.3.2), a gradient-descent step, the
fitted line in Figure 3.2.1, residuals, a k-NN vote and the parameter count
of a dense network. If a needed number is missing, the tool asks for it
instead of guessing ("…the question doesn't give the age of the house").

The 4 numbered equations are extracted with their definitions. PDF text
flattens fractions (`sigmoid(z) = 1 1 + e−z`), so a readable one-line form is
added from `data/formulas.json`.

### Chunking ([`app/ingest/chunker.py`](app/ingest/chunker.py))

Up to ~900 characters (≈200 tokens), and a unit is never cut. A table, a
figure, a formula, a definition box, a worked example and a summary are each
exactly one chunk, whatever their length; plain term paragraphs in the same
section are packed together. The result is 215 chunks with a median of 380
characters.

Why that size: almost every paragraph in this book defines one term in
40–120 words. Bigger chunks would mix several unrelated definitions and
match none of them well; smaller ones would cut definitions in half. Six
chunks of this size (~1.2k tokens) is enough context for a table plus a
definition plus a worked example, and cheap on a free tier.

### Search ([`app/index.py`](app/index.py))

Hybrid: FAISS (cosine over bge-small embeddings) and BM25, merged with
reciprocal rank fusion. Embeddings understand "slow to scale"; BM25 catches
exact tokens like `lasso`, `0.45`, `k-NN` and `Table A.1.1`. A question that
names a table or figure gets that chunk directly. At 215 chunks a flat FAISS
index is exact and fast, so there's no reason for an approximate one.

### "I don't know" (two layers)

1. Before the LLM: if even the best chunk has cosine < 0.52 the question is
   far from anything in the book ("capital of France"), and we answer
   "I don't know" without an LLM call. The threshold is set between the
   off-topic questions (≈0.32–0.47) and the real ones (≥0.66) in my tests.
2. In the LLM call: `not_in_book` is one of the three allowed decisions,
   and the prompt forbids outside knowledge. This catches the near misses,
   like RLHF (the book defines RL, not RLHF) or XGBoost internals (the book
   only names XGBoost).

False premises ("Since gradient boosting mainly reduces variance…") are
answered with "No" and what the book really says, with sources.

### One LLM call per question

The same call decides between answering, calculating and "not in the
book", returns JSON, and lists which excerpts it used; those become
`sources`. One call instead of a separate router + answerer halves the
latency and stays inside free-tier rate limits.

### Bonus parts

A web page: a searchable list of all tables and figures, the matching table
or figure shown next to each answer (click it to open a full-screen viewer
with zoom), boxes on that table or figure around the exact rows or labels
the answer used (see below), the calculation as a collapsible "Working" box, citation chips,
chat history kept in the browser, and a layout that works on phones. Also
cost and speed per question, and Docker.
No streaming: answers are short and JSON-shaped, so streaming would add
complexity for little gain.

### Highlight boxes ([`app/highlight.py`](app/highlight.py))

The whole table or figure is shown, with a box around the part the answer
came from: the k-nearest neighbours and kernel SVM rows of Table A.1.1, or
the path through the loan tree in Figure 7.1.1.

- **Index time:** every table row and every line of text inside a figure is
  stored with its position on the crop image (as fractions, so it scales).
  A table row that wraps onto two printed lines gets one box covering both.
- **Answer time:** the LLM's JSON also lists `highlights`, the row names or
  figure labels it used. These are matched to the stored rows and lines;
  without them, row names that appear in the answer are used instead.
- **No box rather than a wrong box:** a word found in most rows ("yes") or a
  match on every row draws nothing. When the same label is printed twice
  (two "Reject" leaves), the one nearest the other matched labels is used.

Figures whose content is only a curve (no printed text near the answer)
get no box; the whole figure is still shown. `POST /ask` is unchanged.

---

## What doesn't work well yet

- **Figure facts are only as good as the descriptions.** Values read off a
  plot are approximate ("early stop at about epoch 76"). A question about a
  detail the description doesn't mention can't be answered. They are also
  hand-checked for *this* book; another PDF would get the generated
  descriptions without that check.
- **Questions that need two tools in a row.** The LLM picks one tool per
  question. I added the residual to the house-price tool and multi-step
  updates to the gradient tool for the common cases, but e.g. "precision of the model in Exercise 5.1, then F1 at the
  old threshold" in one question won't work.
- **Only the calculations I wrote tools for.** A calculation the book
  describes in words but I have no tool for (e.g. Gini of a given split, PCA
  compression ratio) gets an explanation of the formula, not a number.
- **The extractor is tuned to this book's layout** (header/footer positions,
  framed boxes, "Figure x.y.z." captions). Another LaTeX book would mostly
  work; a two-column paper or a scanned PDF would not.
- **Small-model reasoning.** The free `flash-lite` model sometimes stops
  after the first true sentence (P1 leaves out "only lasso does" in some
  runs), and it got one comparison of numbers in a figure wrong (F8).
- **Exercises.** Asked for "the answer to Exercise 9.3", it restates the
  exercise instead of saying the book has no solutions.
- **The relevance threshold is fixed.** Tuned on my questions; with a
  different embedding model it must be re-tuned.
- **Free-tier limits.** The default Gemini model on the free tier is fast,
  but under load it can return 503; the API then returns a 503 with the
  reason. The stronger `gemini-3.5-flash` was overloaded when I tested.

---

## Layout

```
app/
  main.py            FastAPI app, validation, errors
  answer.py          question -> search -> one LLM call -> answer/calculation
  calculator.py      the book's formulas and models in Python
  index.py           FAISS + BM25 hybrid search
  highlight.py       boxes on the table rows / figure labels an answer used
  llm.py             Gemini / Groq wrappers (JSON mode, timing, tokens)
  config.py          settings from .env
  ingest/
    pdf_reader.py    PDF -> units (text, tables, figures, formulas)
    tables.py        table repair
    render.py        figure/table crops
    chunker.py       units -> chunks
  static/            the web page (plain HTML/CSS/JS)
data/
  Machine_Learning_Essentials.pdf
  figure_descriptions.json   committed figure descriptions
  formulas.json              readable formulas
scripts/
  build_index.py, inspect_extraction.py, describe_figures.py
eval/
  questions.json, run_eval.py, results.md
tests/               pytest, no LLM key needed
```

See also [ARCHITECTURE.md](ARCHITECTURE.md), [TEST_REPORT.md](TEST_REPORT.md),
[AI_USAGE.md](AI_USAGE.md).
