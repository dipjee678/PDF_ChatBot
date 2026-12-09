"""The numbers here are the ones printed in the book (worked examples and
exercises), so these tests check the calculator against the book itself."""

import math

import pytest

from app.calculator import CalcError, run_tool


def test_house_price_mr_x_question():
    # Task sheet: 70 m2, 5 years -> $179,500 (40 + 2.1*70 - 1.5*5)
    r = run_tool("house_price", {"area_m2": 70, "age_years": 5})
    assert r.value == pytest.approx(179_500)
    assert "179,500" in r.answer
    assert any("40 + 2.1 × 70 − 1.5 × 5" in s for s in r.steps)


def test_house_price_book_worked_example():
    # p.16: 100 m2, 20 years -> 40 + 210 - 30 = 220 thousand
    assert run_tool("house_price", {"area_m2": 100, "age_years": 20}).value == pytest.approx(220_000)


def test_house_price_rejects_bad_input():
    with pytest.raises(CalcError):
        run_tool("house_price", {"area_m2": 70})
    with pytest.raises(CalcError):
        run_tool("house_price", {"area_m2": -5, "age_years": 3})


def test_loan_tree_mr_x_question():
    r = run_tool("loan_tree", {"income_above_40k": True, "debt_ratio": 0.5})
    assert r.value == "Reject"
    assert r.answer.startswith("No")


@pytest.mark.parametrize("args, expected", [
    ({"income": 52000, "debt_ratio": 0.30}, "Approve"),
    ({"income": 52, "debt_ratio": 0.45}, "Approve"),      # 0.45 is not *above* 0.45
    ({"income": 35000, "has_guarantor": True}, "Approve"),
    ({"income": 35000, "has_guarantor": False}, "Reject"),
])
def test_loan_tree_paths(args, expected):
    assert run_tool("loan_tree", args).value == expected


def test_loan_tree_asks_for_missing_value():
    r = run_tool("loan_tree", {"income_above_40k": True})
    assert r.value is None and "debt ratio" in r.answer


def test_bayes_medical_test_worked_example():
    # p.11: 1% prevalence, 95% detection, 5% false alarms -> about 16%
    r = run_tool("bayes", {"prior": 0.01, "true_positive_rate": 0.95, "false_positive_rate": 0.05})
    assert r.value == pytest.approx(95 / 590, rel=1e-6)


def test_bayes_exercise_2_1():
    # Exercise 2.1: same test, 10% prevalence
    r = run_tool("bayes", {"prior": 10, "true_positive_rate": 95, "false_positive_rate": 5})
    assert r.value == pytest.approx(0.095 / 0.14)


def test_sigmoid():
    assert run_tool("sigmoid", {"z": 0}).value == pytest.approx(0.5)
    assert run_tool("sigmoid", {"z": 2}).value == pytest.approx(1 / (1 + math.exp(-2)))


def test_softmax_worked_example():
    # p.22: scores 2.0, 1.0, 0.1 -> about 66%, 24%, 10%
    probs = run_tool("softmax", {"scores": [2.0, 1.0, 0.1]}).value
    assert [round(p, 2) for p in probs] == [0.66, 0.24, 0.10]


def test_metrics_fraud_worked_example():
    # p.26: 10 000 transactions, 100 frauds, 120 flagged, 80 truly fraudulent
    m = run_tool("classification_metrics", {"tp": 80, "flagged": 120, "actual_positives": 100, "total": 10000}).value
    assert m["precision"] == pytest.approx(80 / 120)
    assert m["recall"] == pytest.approx(0.8)
    assert m["f1"] == pytest.approx(0.727, abs=1e-3)
    assert m["accuracy"] == pytest.approx(0.994)


def test_metrics_exercise_5_1():
    m = run_tool("classification_metrics", {"tp": 95, "flagged": 300, "actual_positives": 100}).value
    assert m["precision"] == pytest.approx(95 / 300)
    assert m["recall"] == pytest.approx(0.95)


def test_odds_multiplier_credit_example():
    # p.21: weight 0.4 multiplies odds by about 1.5; -0.7 roughly halves them
    assert run_tool("odds_multiplier", {"weight": 0.4}).value == pytest.approx(1.49, abs=0.01)
    assert run_tool("odds_multiplier", {"weight": -0.7}).value == pytest.approx(0.50, abs=0.01)


def test_network_parameters_figure_8_1_1():
    assert run_tool("network_parameters", {"layer_sizes": [3, 4, 4, 2]}).value == 46


def test_gradient_step():
    assert run_tool("gradient_step", {"old_weight": 2, "learning_rate": 0.1, "gradient": 4}).value == pytest.approx(1.6)


def test_least_squares_line_figure_3_2_1():
    assert run_tool("least_squares_line", {"x": 5}).value == pytest.approx(1.91 * 5 + 3.43)


def test_unknown_tool():
    with pytest.raises(CalcError):
        run_tool("does_not_exist", {})


def test_house_price_residual_book_example():
    # p.16: predicted 220, sold for 235 -> residual +15
    r = run_tool("house_price", {"area_m2": 100, "age_years": 20, "actual_price": 235000})
    assert r.value["residual"] == pytest.approx(15_000)
    assert "+15.0 thousand" in r.answer


def test_gradient_descent_several_steps():
    r = run_tool("gradient_step", {"old_weight": 2.0, "learning_rate": 0.1, "gradients": [4, 3]})
    assert r.value == pytest.approx(1.3)
    assert len(r.steps) == 3
