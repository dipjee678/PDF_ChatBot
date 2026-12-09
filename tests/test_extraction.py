"""Checks on what we pull out of the PDF. The counts come from the task
sheet: 48 pages, 15 tables, 18 figures."""

import re

import pytest

from app.config import settings
from app.ingest.chunker import build_chunks
from app.ingest.pdf_reader import read_book


@pytest.fixture(scope="module")
def units():
    return read_book(settings.pdf_path)


@pytest.fixture(scope="module")
def chunks(units):
    return build_chunks(units)


def by_label(units, label):
    return next(u for u in units if u.label == label)


def test_counts(units):
    assert sum(u.kind == "table" for u in units) == 15
    assert sum(u.kind == "figure" for u in units) == 18
    assert sum(u.kind == "formula" for u in units) == 4


def test_every_table_and_figure_is_fully_labelled(units):
    for u in units:
        if u.kind in ("table", "figure"):
            assert re.fullmatch(r"(Table|Figure) [A-Z0-9]\.\d+\.\d+", u.label), u.label
            assert u.caption.startswith(u.label)
            assert 1 <= u.page <= 48
            number = u.label.split()[1].rsplit(".", 1)[0]
            assert u.section.startswith(number + " "), (u.label, u.section)


def test_algorithm_guide_rows_stay_together(units):
    t = by_label(units, "Table A.1.1")
    rows = {r[0]: r for r in t.extra["rows"]}
    assert t.extra["header"][3] == "Scales to big data"
    assert rows["k-nearest neighbours"][3] == "slow"
    assert rows["Kernel SVM"][3] == "slow"
    assert rows["Random forest"][3] == "yes"
    assert len(rows) == 8


def test_ridge_vs_lasso_table(units):
    t = by_label(units, "Table 3.5.1")
    row = next(r for r in t.extra["rows"] if r[0].startswith("Sets weights exactly to zero"))
    assert row[1:] == ["no", "no", "yes"]   # OLS, ridge, lasso


def test_confusion_matrix_is_split_into_two_rows(units):
    t = by_label(units, "Table 5.3.1")
    assert len(t.extra["rows"]) == 2
    assert t.extra["rows"][0][2] == "True positive (TP)"


def test_figure_7_1_1_on_page_33_in_section_7_1(units):
    f = by_label(units, "Figure 7.1.1")
    assert f.page == 33 and f.section == "7.1 Decision Trees"
    assert "Debt ratio above 0.45?" in f.extra["text_in_figure"]


def test_figure_at_top_of_page_keeps_its_own_section(units):
    # drawn on p.18 after the 3.5 heading, but it belongs to 3.4
    assert by_label(units, "Figure 3.4.1").section.startswith("3.4")


def test_formulas_keep_their_definition(units):
    bayes = by_label(units, "Equation 2.2.1")
    assert "Definition 2.2.1" in bayes.text and "(2.2.1)" in bayes.text


def test_paragraph_across_page_break_is_rejoined(units):
    u = next(u for u in units if u.text.startswith("Definition 7.2.1 (Random forest)"))
    assert "strong default for tabular data" in u.text


def test_no_running_headers_leak(units):
    for u in units:
        assert not re.search(r"CHAPTER \d [A-Z ]{8,}", u.text), u.text[:80]


def test_worked_example_is_one_chunk(chunks):
    c = next(c for c in chunks if "Reading a fitted model" in c.text)
    assert "40 + 210" in c.text and "residual is +15" in c.text


def test_each_table_and_figure_is_exactly_one_chunk(chunks):
    labels = [c.label for c in chunks if c.type in ("table", "figure")]
    assert len(labels) == len(set(labels)) == 33


def test_table_chunk_has_row_sentences(chunks):
    c = next(c for c in chunks if c.label == "Table A.1.1")
    assert "- Kernel SVM — " in c.text and "Scales to big data: slow" in c.text


def test_figure_chunk_has_description(chunks):
    c = next(c for c in chunks if c.label == "Figure 7.1.1")
    assert "Debt ratio above 0.45" in c.text and "Reject" in c.text
