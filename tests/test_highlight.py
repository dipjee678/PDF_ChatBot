"""Highlight boxes: the part of a table or figure an answer came from."""

import pytest

from app.config import settings
from app.highlight import find_marks
from app.ingest.chunker import build_chunks
from app.ingest.pdf_reader import read_book


@pytest.fixture(scope="module")
def chunks():
    return {c.label: c for c in build_chunks(read_book(settings.pdf_path)) if c.label}


def keys_of(chunk, boxes):
    return [m["key"] for m in chunk.marks if m["box"] in boxes]


def test_every_table_and_figure_has_marks_on_its_image(chunks):
    for c in chunks.values():
        if c.type in ("table", "figure"):
            assert c.marks, c.label
            for m in c.marks:
                x0, y0, x1, y1 = m["box"]
                assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1, (c.label, m)


def test_table_rows_by_name(chunks):
    t = chunks["Table A.1.1"]
    boxes = find_marks(t, ["k-nearest neighbours", "Kernel SVM"])
    assert keys_of(t, boxes) == ["k-nearest neighbours", "Kernel SVM"]


def test_wrapped_row_box_covers_both_printed_lines(chunks):
    # "k-nearest neigh-" / "bours" is one row printed on two lines
    t = chunks["Table A.1.1"]
    knn = next(m for m in t.marks if m["key"] == "k-nearest neighbours")
    naive = next(m for m in t.marks if m["key"].startswith("Na"))
    assert knn["box"][3] - knn["box"][1] > 1.5 * (naive["box"][3] - naive["box"][1])


def test_table_rows_from_answer_text_when_model_names_none(chunks):
    t = chunks["Table A.1.1"]
    boxes = find_marks(t, [], "The slow ones are k-nearest neighbours and kernel SVM.")
    assert keys_of(t, boxes) == ["k-nearest neighbours", "Kernel SVM"]


def test_generic_words_draw_nothing(chunks):
    t = chunks["Table A.1.1"]
    assert find_marks(t, ["yes"]) == []                       # in most rows: says nothing
    every_row = [m["key"] for m in t.marks]
    assert find_marks(t, every_row) == []


def test_decision_tree_path_picks_the_right_leaf(chunks):
    f = chunks["Figure 7.1.1"]
    boxes = find_marks(f, ["Income above 40k?", "Debt ratio above 0.45?", "Reject"])
    texts = [m["text"] for m in f.marks if m["box"] in boxes]
    assert texts == ["Income above 40k?", "Debt ratio above 0.45?", "Reject"]
    reject = next(m for m in f.marks if m["box"] in boxes and m["text"] == "Reject")
    debt = next(m for m in f.marks if m["text"].startswith("Debt ratio"))
    assert reject["box"][0] > debt["box"][0] - 0.05            # the leaf under "Debt ratio", not "Has guarantor"


def test_figure_legend_matched_by_words(chunks):
    f = chunks["Figure 5.3.1"]
    boxes = find_marks(f, [], "An AUC of 0.95 for the k-NN classifier (k=15) and 0.86 for logistic regression.")
    texts = [m["text"] for m in f.marks if m["box"] in boxes]
    assert "k-NN (k=15) (AUC=0.95)" in texts and "Logistic regression (AUC=0.86)" in texts
    assert not any(t in ("0.0", "0.2", "1.0") for t in texts)


def test_no_marks_for_text_or_unrelated_answers(chunks):
    t = chunks["Table A.1.1"]
    assert find_marks(t, ["gradient descent learning rate"], "") == []
    eq = next(c for c in chunks.values() if c.type == "formula")
    assert find_marks(eq, ["anything"], "anything") == []
