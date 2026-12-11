# How AI was used

> **Before submitting:** this file describes how the project was built in
> the Claude Code session that produced it. If you change code, run more
> tests, rewrite parts yourself, or record your own video afterwards, update
> the "who wrote what" section so it stays true. The task says honesty matters more than how much
> AI was used.

## Tools

| Tool | Used for |
|---|---|
| **Claude Code** (Anthropic, model Claude Opus 5.5), run as an agent in the Claude desktop app | Reading the task PDF and the book, writing the code, tests, web page and docs, running the tests and the evaluation, and checking its own output |
| **Claude's vision** (same session) | Looking at the 18 rendered figure crops and writing `data/figure_descriptions.json` |
| **Gemini `gemini-3.5-flash-lite`** (Google AI Studio free tier) | The LLM inside the chatbot, which answers the questions |
| **bge-small-en-v1.5** (via fastembed) | Embeddings. Not generative, just a local model |

## Who wrote what

**Claude Code wrote almost all of the code and text in this repository:**
the extractor, the table repair, the figure cropping, the chunker, the
hybrid search, the calculator tools, the prompt, the FastAPI app, the web
page, the highlight boxes, the 62 unit tests, the 54 evaluation questions with their expected
answers, and the first drafts of all four markdown documents.

**The human side (me).** I did not write the code. My part was the brief,
the decisions about what to build and how it should look, and the
submission:

- **Set up the project.** Gave Claude Code the task PDF and the link to the
  book, created the Gemini API key in Google AI Studio and put it in `.env`,
  and created the GitHub repository the code is pushed to.
- **Chose the LLM.** Picked Gemini on the free tier, so the chatbot costs
  nothing to run.
- **Set the look of the web page.** Asked for an interface that looks made
  by a person, not a generated template. When Claude offered several design
  directions for the redesign, I chose "clean study workspace": a calm,
  reading-focused layout.
- **Asked for a feature.** During the redesign I asked for tables and
  figures to be clickable so they can be opened and looked at closely. That
  became the full-screen zoom viewer. Later I asked for a box around the
  exact part of a table or figure that an answer came from; that became the
  highlight boxes.
- **Decided when it was done.** Told it when to commit and push, and decided
  what goes into the submission.
- **Presentation.** Asked for a slide deck, presentation scripts and a demo
  video. Claude Code made these too, including the video's narration (a
  Windows text-to-speech voice). I present the project myself.

**How the work was checked, not just generated:**
- The extractor's output was printed and read page by page before any
  search code was written (`scripts/inspect_extraction.py`). All 15 tables
  were compared with the PDF.
- Every figure description was written by looking at the rendered figure,
  and the numbers in them (AUC 0.95/0.86, early stop ≈ epoch 76,
  ŷ = 1.91x + 3.43, 46 network parameters) were checked against the image and
  the captions.
- The calculator tests use numbers printed in the book itself (worked
  examples and exercises), not numbers the AI made up.
- Every evaluation answer was read in full, not only scored by keywords.
  That is how F8 was found (see TEST_REPORT.md).

## Ideas that were dropped

1. **Letting the LLM do the arithmetic and "showing its working".** This is
   the easy design and usually gives the right number, but the task's own
   hint (do the maths in Python) is right: a model can write a plausible
   working with a wrong result. The final design never lets it compute. Even
   that wasn't enough at first: in testing it still pre-computed one step
   (H12 in the report), so a multi-step gradient tool and a stricter rule
   were added.
2. **A hard-coded price table** to show the dollar cost per question. The
   first version had per-model prices written from memory. They were
   removed because nobody could verify them. The cost is now computed
   from prices you set in `.env` (0 on the free tier), and token counts are
   always shown.
3. **A separate "router" LLM call** before the answer call (one call to
   decide answer/calculate/unknown, a second to answer). This was replaced
   by one call returning JSON with a `decision` field. Half the latency, and
   it fits free-tier rate limits.
4. **Streaming answers** (a bonus item). Not done: the answer is a small
   JSON object that has to be checked (decision, sources) before anything is
   shown, so streaming tokens would mean showing unchecked text.

## Mistakes the AI made, and how they were found

1. **Figures assigned to the wrong section.** The first extractor gave
   every unit the section of the last heading above it. Figure 3.4.1 is
   drawn at the top of the page where Section 3.5 starts, so its source said
   "3.5 Regularisation". Found by reading the extractor's printed list of
   figures. Fixed by taking the section from the label number.
2. **Broken code from quick patches, twice.** Inline Python scripts used to
   edit files mangled backslash escapes. Once, `"\n"` turned into real line
   breaks inside string literals in `tables.py`. Later, the regex
   `\b(Table|Figure…)` in `answer.py` got a backspace character instead of
   `\b`, so the new label guard silently matched nothing. The first was found
   by reading the changed file; the second only because its unit test failed.
   After that, code containing backslashes was edited directly, not through
   generated scripts.
3. **The wrong default model.** The code first defaulted to
   `gemini-2.5-flash`. With the real key the API answered "404 … no longer
   available to new users". Found on the first real call; the available
   models were listed and `gemini-3.5-flash-lite` was chosen.
4. **Too much trust in its own grader.** The keyword checker gave 42/42 on
   the first full run. Reading the answers showed F8 was a self-contradicting
   answer that only passed because the right words appeared in it. The
   report now has a "keyword check" and an "after reading" column, and the
   reviewer's verdict wins.
5. **The eval runner overwrote its own report.** Adding the hard question
   set, an edit to the output file name didn't apply, and the hard results
   overwrote `results.md`. Found by grepping the file after the run. Fixed,
   and the main set was re-run.
