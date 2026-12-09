"""Book formulas and fitted models, computed in Python.

The LLM is never trusted with arithmetic. When a question needs a number,
the LLM only picks which of these tools applies and pulls the inputs out of
the question (see answer.py). The tool does the maths and writes out every
step, so the working in the answer is exactly what was computed.

Every tool records where in the book its formula or model comes from; that
location becomes the answer's source.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class CalcResult:
    answer: str                 # one-line result
    steps: list[str]            # the working, line by line
    value: Any = None


@dataclass
class Tool:
    name: str
    title: str                  # short human name, used in replies
    description: str            # shown to the LLM router
    params: dict[str, str]      # name -> short description (type in brackets)
    sources: list[dict]         # section / page / type / label in the book
    fn: Callable[..., CalcResult] = field(repr=False)


class CalcError(ValueError):
    """Raised when the inputs don't make sense (missing value, p > 1, ...)."""

    def __init__(self, message: str, missing: str | None = None):
        super().__init__(message)
        self.missing = missing


def _num(args: dict, key: str, required: bool = True) -> float | None:
    v = args.get(key)
    if v is None or v == "":
        if required:
            raise CalcError(f"missing value for '{key}'", missing=key)
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        raise CalcError(f"'{key}' must be a number, got {v!r}")


def _fmt(x: float, digits: int = 4) -> str:
    """Print numbers the way a person would: no trailing zeros, no 1e-05."""
    if x == int(x) and abs(x) < 1e12:
        return f"{int(x):,}".replace(",", " ") if abs(x) >= 10000 else str(int(x))
    s = f"{x:.{digits}f}".rstrip("0").rstrip(".")
    return s


def _pct(x: float) -> str:
    return f"{x * 100:.1f}%"


# ----------------------------------------------------------------- tools

def house_price(args: dict) -> CalcResult:
    """Worked example 'Reading a fitted model', p.16: price ($1000) = 40 + 2.1 x area - 1.5 x age."""
    area = _num(args, "area_m2")
    age = _num(args, "age_years")
    if area <= 0:
        raise CalcError("area must be positive")
    if age < 0:
        raise CalcError("age cannot be negative")
    a_term = 2.1 * area
    g_term = 1.5 * age
    price_k = 40 + a_term - g_term
    dollars = price_k * 1000
    steps = [
        "Model from the worked example (Section 3.2, p. 16): price (in $1000) = 40 + 2.1 × area − 1.5 × age",
        f"= 40 + 2.1 × {_fmt(area)} − 1.5 × {_fmt(age)}",
        f"= 40 + {_fmt(a_term)} − {_fmt(g_term)}",
        f"= {_fmt(price_k)} thousand dollars",
    ]
    answer = f"The model predicts ${dollars:,.0f} ({_fmt(price_k)} thousand dollars)."
    actual = _num(args, "actual_price", required=False)
    if actual is not None:
        actual_k = actual / 1000 if actual > 10000 else actual   # 235000 or 235
        res = actual_k - price_k
        steps += [f"Residual = actual − predicted = {_fmt(actual_k)} − {_fmt(price_k)} = {_fmt(res)} thousand dollars"]
        side = "too low" if res > 0 else "too high" if res < 0 else "exactly right"
        answer += f" With an actual price of ${actual_k * 1000:,.0f}, the residual is {res:+,.1f} thousand dollars (the model predicted {side})."
        return CalcResult(answer, steps, {"predicted": dollars, "residual": res * 1000})
    return CalcResult(answer, steps, dollars)


def least_squares_line(args: dict) -> CalcResult:
    """Fitted line printed inside Figure 3.2.1: y-hat = 1.91 x + 3.43."""
    x = _num(args, "x")
    y = 1.91 * x + 3.43
    steps = [
        "Fitted line shown in Figure 3.2.1 (p. 16): ŷ = 1.91 × x + 3.43",
        f"= 1.91 × {_fmt(x)} + 3.43",
        f"= {_fmt(1.91 * x)} + 3.43 = {_fmt(y)}",
    ]
    return CalcResult(f"The fitted line gives ŷ = {_fmt(y)}.", steps, y)


def residual(args: dict) -> CalcResult:
    actual = _num(args, "actual")
    predicted = _num(args, "predicted")
    r = actual - predicted
    meaning = "the model predicted too low" if r > 0 else "the model predicted too high" if r < 0 else "a perfect prediction"
    steps = [
        "Residual = true target − prediction (Section 3.2, p. 15)",
        f"= {_fmt(actual)} − {_fmt(predicted)} = {_fmt(r)}",
    ]
    return CalcResult(f"The residual is {_fmt(r)} ({meaning}).", steps, r)


def loan_tree(args: dict) -> CalcResult:
    """Walk the decision tree in Figure 7.1.1."""
    above = args.get("income_above_40k")
    income = _num(args, "income", required=False)
    if above is None:
        if income is None:
            raise CalcError("need the applicant's income (or whether it is above 40k)")
        # incomes can be given as 52 (thousand) or 52000
        income_k = income / 1000 if income > 1000 else income
        above = income_k > 40
        income_note = f"Income {_fmt(income_k)}k > 40k? {'yes' if above else 'no'}"
    else:
        above = bool(above)
        income_note = f"Income above 40k? {'yes' if above else 'no'}"

    steps = ["Decision tree in Figure 7.1.1 (Section 7.1, p. 33)", f"1. Root: {income_note}"]
    if above:
        ratio = _num(args, "debt_ratio", required=False)
        if ratio is None:
            return CalcResult(
                "Income is above 40k, so the tree next asks whether the debt ratio is above 0.45 - "
                "I need the debt ratio to give a decision (above 0.45 → Reject, otherwise → Approve).",
                steps + ["2. Debt ratio above 0.45? (not given)"], None)
        high = ratio > 0.45
        decision = "Reject" if high else "Approve"
        steps.append(f"2. Debt ratio {_fmt(ratio)} > 0.45? {'yes' if high else 'no'} → {decision}")
    else:
        g = args.get("has_guarantor")
        if g is None:
            return CalcResult(
                "Income is not above 40k, so the tree asks whether the applicant has a guarantor - "
                "with a guarantor → Approve, without → Reject.",
                steps + ["2. Has guarantor? (not given)"], None)
        decision = "Approve" if g else "Reject"
        steps.append(f"2. Has guarantor? {'yes' if g else 'no'} → {decision}")
    verdict = "No, the loan is rejected." if decision == "Reject" else "Yes, the loan is approved."
    return CalcResult(f"{verdict} The tree's leaf is \"{decision}\".", steps, decision)


def bayes(args: dict) -> CalcResult:
    """Bayes' theorem (2.2.1), set up like the medical-test worked example."""
    prior = _num(args, "prior")
    sens = _num(args, "true_positive_rate")
    fpr = _num(args, "false_positive_rate")
    for name, v in (("prior", prior), ("true_positive_rate", sens), ("false_positive_rate", fpr)):
        if v > 1:  # allow 95 meaning 95%
            v = v / 100
        if not 0 <= v <= 1:
            raise CalcError(f"{name} must be a probability")
        if name == "prior":
            prior = v
        elif name == "true_positive_rate":
            sens = v
        else:
            fpr = v
    p_pos = sens * prior + fpr * (1 - prior)
    if p_pos == 0:
        raise CalcError("P(positive) is zero")
    post = sens * prior / p_pos
    n = 10000
    ill = prior * n
    tp = sens * ill
    fp = fpr * (n - ill)
    steps = [
        "Bayes' theorem, Equation 2.2.1 (p. 11): P(ill | +) = P(+ | ill) × P(ill) / P(+)",
        f"P(+) = P(+ | ill)·P(ill) + P(+ | healthy)·P(healthy) = {_fmt(sens)}×{_fmt(prior)} + {_fmt(fpr)}×{_fmt(1 - prior)} = {_fmt(p_pos, 5)}",
        f"P(ill | +) = {_fmt(sens)}×{_fmt(prior)} / {_fmt(p_pos, 5)} = {_fmt(post, 4)}",
        f"Same thing in counts, out of 10 000 people: {_fmt(tp)} true positives and {_fmt(fp)} false positives, "
        f"so {_fmt(tp)} / {_fmt(tp + fp)} ≈ {_pct(post)} of positives are real cases.",
    ]
    return CalcResult(f"About {_pct(post)} of positive results are true cases (posterior = {_fmt(post, 3)}).", steps, post)


def sigmoid(args: dict) -> CalcResult:
    z = _num(args, "z")
    s = 1 / (1 + math.exp(-z))
    steps = [
        "Sigmoid, Equation 4.1.1 (p. 20): sigmoid(z) = 1 / (1 + e^(−z))",
        f"e^(−{_fmt(z)}) = {_fmt(math.exp(-z), 5)}",
        f"sigmoid({_fmt(z)}) = 1 / (1 + {_fmt(math.exp(-z), 5)}) = {_fmt(s, 4)}",
    ]
    return CalcResult(f"sigmoid({_fmt(z)}) ≈ {_fmt(s, 4)}, i.e. a probability of about {_pct(s)}.", steps, s)


def logistic_probability(args: dict) -> CalcResult:
    """Weighted score then sigmoid (Definition 4.1.1)."""
    intercept = _num(args, "intercept", required=False) or 0.0
    weights = args.get("weights") or []
    features = args.get("features") or []
    if not weights or len(weights) != len(features):
        raise CalcError("need one weight per feature value")
    terms = [float(w) * float(x) for w, x in zip(weights, features)]
    z = intercept + sum(terms)
    s = 1 / (1 + math.exp(-z))
    parts = " + ".join(f"{_fmt(float(w))}×{_fmt(float(x))}" for w, x in zip(weights, features))
    steps = [
        "Logistic regression (Definition 4.1.1, p. 20): score z = intercept + Σ weight × feature, probability = sigmoid(z)",
        f"z = {_fmt(intercept)} + {parts} = {_fmt(z)}",
        f"sigmoid({_fmt(z)}) = 1 / (1 + e^(−{_fmt(z)})) = {_fmt(s, 4)}",
    ]
    return CalcResult(f"The predicted probability of the positive class is {_fmt(s, 3)} ({_pct(s)}).", steps, s)


def odds_multiplier(args: dict) -> CalcResult:
    """Credit-model worked example, p. 21: one unit adds w to the log-odds, multiplying the odds by e^w."""
    w = _num(args, "weight")
    units = _num(args, "units", required=False) or 1.0
    factor = math.exp(w * units)
    steps = [
        "Worked example 'Interpreting a credit model' (Section 4.2, p. 21): raising a feature by one unit adds its weight to the log-odds,",
        "so the odds are multiplied by e^(weight × change)",
        f"e^({_fmt(w)} × {_fmt(units)}) = {_fmt(factor, 3)}",
    ]
    direction = "more" if factor > 1 else "less"
    return CalcResult(f"The odds are multiplied by about {_fmt(factor, 2)} ({direction} likely in odds terms).", steps, factor)


def softmax(args: dict) -> CalcResult:
    scores = [float(s) for s in (args.get("scores") or [])]
    names = args.get("labels") or [f"class {i + 1}" for i in range(len(scores))]
    if len(scores) < 2:
        raise CalcError("softmax needs at least two scores")
    m = max(scores)
    exps = [math.exp(s - m) for s in scores]
    total = sum(exps)
    probs = [e / total for e in exps]
    steps = [
        "Softmax (Section 4.3, p. 21): p_i = e^(score_i) / Σ_j e^(score_j)",
        "e^scores: " + ", ".join(f"{n}: e^{_fmt(s)} = {_fmt(math.exp(s), 4)}" for n, s in zip(names, scores)),
        f"sum = {_fmt(sum(math.exp(s) for s in scores), 4)}",
        "probabilities: " + ", ".join(f"{n} {_pct(p)}" for n, p in zip(names, probs)),
    ]
    best = names[probs.index(max(probs))]
    return CalcResult("Softmax gives " + ", ".join(f"{n} ≈ {_pct(p)}" for n, p in zip(names, probs)) + f"; the model predicts {best}.", steps, probs)


def classification_metrics(args: dict) -> CalcResult:
    """Table 5.3.2 formulas. Accepts TP/FP/FN/TN directly, or the 'fraud detector' style:
    total cases, actual positives, number flagged, flagged that are truly positive."""
    tp = _num(args, "tp", required=False)
    fp = _num(args, "fp", required=False)
    fn = _num(args, "fn", required=False)
    tn = _num(args, "tn", required=False)
    flagged = _num(args, "flagged", required=False)
    positives = _num(args, "actual_positives", required=False)
    total = _num(args, "total", required=False)
    steps = ["Formulas from Table 5.3.2 (Section 5.3, p. 26)"]
    if tp is None:
        raise CalcError("need the number of true positives (correctly flagged positives)")
    if fp is None and flagged is not None:
        fp = flagged - tp
        steps.append(f"False positives = flagged − true positives = {_fmt(flagged)} − {_fmt(tp)} = {_fmt(fp)}")
    if fn is None and positives is not None:
        fn = positives - tp
        steps.append(f"False negatives = actual positives − true positives = {_fmt(positives)} − {_fmt(tp)} = {_fmt(fn)}")
    if tn is None and total is not None and fp is not None and fn is not None:
        tn = total - tp - fp - fn
        steps.append(f"True negatives = total − TP − FP − FN = {_fmt(tn)}")

    out = {}
    if fp is not None and tp + fp > 0:
        out["precision"] = tp / (tp + fp)
        steps.append(f"Precision = TP / (TP + FP) = {_fmt(tp)} / {_fmt(tp + fp)} = {_pct(out['precision'])}")
    if fn is not None and tp + fn > 0:
        out["recall"] = tp / (tp + fn)
        steps.append(f"Recall = TP / (TP + FN) = {_fmt(tp)} / {_fmt(tp + fn)} = {_pct(out['recall'])}")
    if "precision" in out and "recall" in out and out["precision"] + out["recall"] > 0:
        p, r = out["precision"], out["recall"]
        out["f1"] = 2 * p * r / (p + r)
        steps.append(f"F1 = 2·P·R / (P + R) = 2×{_fmt(p, 4)}×{_fmt(r, 4)} / ({_fmt(p, 4)} + {_fmt(r, 4)}) = {_pct(out['f1'])}")
    if tn is not None and fp is not None and fn is not None:
        n = tp + fp + fn + tn
        out["accuracy"] = (tp + tn) / n
        steps.append(f"Accuracy = (TP + TN) / all = ({_fmt(tp)} + {_fmt(tn)}) / {_fmt(n)} = {_pct(out['accuracy'])}")
        if tn + fp > 0:
            out["specificity"] = tn / (tn + fp)
            steps.append(f"Specificity = TN / (TN + FP) = {_fmt(tn)} / {_fmt(tn + fp)} = {_pct(out['specificity'])}")
    if not out:
        raise CalcError("not enough counts to compute any measure")
    summary = ", ".join(f"{k} {_pct(v)}" for k, v in out.items())
    return CalcResult(f"{summary[0].upper()}{summary[1:]}.", steps, out)


def gradient_step(args: dict) -> CalcResult:
    """One or several gradient-descent updates (Equation 2.3.1). Several
    steps are done here, not by the LLM, so every step is in the working."""
    w = _num(args, "old_weight")
    lr = _num(args, "learning_rate")
    grads = args.get("gradients")
    if grads in (None, [], ""):
        grads = [_num(args, "gradient")]
    try:
        grads = [float(g) for g in grads]
    except (TypeError, ValueError):
        raise CalcError("gradients must be numbers")
    steps = ["Gradient descent, Equation 2.3.1 (p. 13): new weight = old weight − learning rate × gradient"]
    for i, g in enumerate(grads, 1):
        new = w - lr * g
        prefix = f"step {i}: " if len(grads) > 1 else ""
        steps.append(f"{prefix}{_fmt(w)} − {_fmt(lr)} × {_fmt(g)} = {_fmt(w)} − {_fmt(lr * g)} = {_fmt(new)}")
        w = new
    after = f" after {len(grads)} steps" if len(grads) > 1 else ""
    return CalcResult(f"The new weight{after} is {_fmt(w)}.", steps, w)


def network_parameters(args: dict) -> CalcResult:
    layers = [int(x) for x in (args.get("layer_sizes") or [])]
    if len(layers) < 2 or any(x <= 0 for x in layers):
        raise CalcError("need at least two positive layer sizes, e.g. [3, 4, 4, 2]")
    steps = ["Fully connected network (Section 8.1, Figure 8.1.1): each layer has (inputs × units) weights + units biases"]
    total = 0
    for a, b in zip(layers, layers[1:]):
        n = a * b + b
        total += n
        steps.append(f"{a} → {b}: {a}×{b} + {b} = {n}")
    steps.append(f"Total = {total}")
    return CalcResult(f"The network has {total} parameters (weights plus biases).", steps, total)


def knn_vote(args: dict) -> CalcResult:
    votes = args.get("votes") or {}
    if not votes:
        raise CalcError("need the class of each neighbour")
    votes = {str(k): int(v) for k, v in votes.items()}
    k = sum(votes.values())
    winner = max(votes, key=votes.get)
    frac = votes[winner] / k
    steps = [
        "k-NN classification (Definition 6.1.1, p. 29): majority vote among the k nearest neighbours",
        "votes: " + ", ".join(f"{c}: {v}" for c, v in votes.items()) + f" (k = {k})",
        f"winner: {winner}, vote fraction {votes[winner]}/{k} = {_pct(frac)}",
    ]
    return CalcResult(f"The new example is classified as \"{winner}\" with a rough confidence of {_pct(frac)}.", steps, winner)


# ----------------------------------------------------------------- registry

def _src(section, page, typ="text", label=""):
    return {"section": section, "page": page, "type": typ, "label": label}


TOOLS: dict[str, Tool] = {t.name: t for t in [
    Tool("house_price", "the house-price model from Section 3.2",
         "House-price linear model from the worked example in Section 3.2: price in $1000 = 40 + 2.1*area(m2) - 1.5*age(years). "
         "Use for any question asking the price of a house from its area and age, or the residual for a house with a known sale price.",
         {"area_m2": "floor area in square metres [number]", "age_years": "age of the house in years [number]",
          "actual_price": "the price the house really sold for, if given, in dollars or thousands [number|null]"},
         [_src("3.2 Fitting by Least Squares", 16, "text")], house_price),
    Tool("least_squares_line", "the fitted line in Figure 3.2.1",
         "The fitted line drawn in Figure 3.2.1: y-hat = 1.91x + 3.43. Use only when the question refers to that figure's fitted line.",
         {"x": "feature value [number]"},
         [_src("3.2 Fitting by Least Squares", 16, "figure", "Figure 3.2.1")], least_squares_line),
    Tool("residual", "the residual formula", "Residual = true target - prediction (Section 3.2).",
         {"actual": "true target [number]", "predicted": "model prediction [number]"},
         [_src("3.2 Fitting by Least Squares", 15, "text")], residual),
    Tool("loan_tree", "the loan decision tree in Figure 7.1.1",
         "The loan-approval decision tree in Figure 7.1.1 (income above 40k? then debt ratio above 0.45 or has guarantor?). "
         "Use for any loan approve/reject question.",
         {"income": "applicant income in dollars or thousands, if a number is given [number|null]",
          "income_above_40k": "true/false if the question only says above/below 40k [bool|null]",
          "debt_ratio": "debt ratio, e.g. 0.5 [number|null]",
          "has_guarantor": "whether the applicant has a guarantor [bool|null]"},
         [_src("7.1 Decision Trees", 33, "figure", "Figure 7.1.1")], loan_tree),
    Tool("bayes", "Bayes' theorem",
         "Bayes' theorem (Equation 2.2.1) for a diagnostic test: probability of having the condition given a positive test. "
         "Also answers 'what fraction of positive results are true cases'.",
         {"prior": "base rate / prevalence as a probability, e.g. 0.01 [number]",
          "true_positive_rate": "P(positive | condition), sensitivity, e.g. 0.95 [number]",
          "false_positive_rate": "P(positive | no condition), e.g. 0.05 [number]"},
         [_src("2.2 Probability and Uncertainty", 11, "formula", "Equation 2.2.1")], bayes),
    Tool("sigmoid", "the sigmoid function", "Sigmoid function (Equation 4.1.1) of a given score z.",
         {"z": "the score [number]"},
         [_src("4.1 Logistic Regression", 20, "formula", "Equation 4.1.1")], sigmoid),
    Tool("logistic_probability", "logistic regression",
         "Logistic regression probability from an intercept, weights and feature values: sigmoid(intercept + sum w*x).",
         {"intercept": "[number|null]", "weights": "[list of numbers]", "features": "[list of numbers, same order]"},
         [_src("4.1 Logistic Regression", 20, "formula", "Equation 4.1.1")], logistic_probability),
    Tool("odds_multiplier", "the odds interpretation of a logistic weight",
         "Logistic-regression weight interpretation (credit-model worked example, Section 4.2): odds multiply by e^(weight*change).",
         {"weight": "logistic regression weight [number]", "units": "how many units the feature increases, default 1 [number|null]"},
         [_src("4.2 Training a Classifier", 21, "text")], odds_multiplier),
    Tool("softmax", "the softmax function", "Softmax of a list of class scores (Section 4.3).",
         {"scores": "[list of numbers]", "labels": "class names in the same order [list of strings|null]"},
         [_src("4.3 More Than Two Classes", 22, "text")], softmax),
    Tool("classification_metrics", "the formulas in Table 5.3.2",
         "Precision, recall, F1, accuracy, specificity (Table 5.3.2). Give TP/FP/FN/TN, or tp plus flagged / actual_positives / total "
         "(e.g. 'flags 120 transactions, 80 truly fraudulent, 100 frauds out of 10000').",
         {"tp": "true positives [number]", "fp": "[number|null]", "fn": "[number|null]", "tn": "[number|null]",
          "flagged": "number flagged as positive [number|null]", "actual_positives": "number of truly positive cases [number|null]",
          "total": "total number of cases [number|null]"},
         [_src("5.3 Measuring Classification Performance", 26, "table", "Table 5.3.2")], classification_metrics),
    Tool("gradient_step", "the gradient-descent update", "Gradient-descent update (Equation 2.3.1), one step or several in a row.",
         {"old_weight": "starting weight [number]", "learning_rate": "[number]",
          "gradient": "gradient for a single step [number|null]",
          "gradients": "gradients for several consecutive steps, in order [list of numbers|null]"},
         [_src("2.3 Optimisation", 13, "formula", "Equation 2.3.1")], gradient_step),
    Tool("network_parameters", "the parameter count of a fully connected network",
         "Count weights + biases of a fully connected network from its layer sizes (as in Figure 8.1.1).",
         {"layer_sizes": "[list of ints, input first]"},
         [_src("8.1 From Neurons to Networks", 39, "figure", "Figure 8.1.1")], network_parameters),
    Tool("knn_vote", "a k-NN majority vote", "k-NN majority vote and vote-fraction confidence (Section 6.1 worked example).",
         {"votes": "mapping class -> number of neighbours with that class [object]"},
         [_src("6.1 k-Nearest Neighbours", 30, "text")], knn_vote),
]}


def run_tool(name: str, args: dict) -> CalcResult:
    if name not in TOOLS:
        raise CalcError(f"unknown tool '{name}'")
    return TOOLS[name].fn(args or {})


def tool_catalogue() -> str:
    """Compact description of every tool, for the router prompt."""
    lines = []
    for t in TOOLS.values():
        params = "; ".join(f"{k}: {v}" for k, v in t.params.items())
        lines.append(f"- {t.name}: {t.description}\n  args -> {params}")
    return "\n".join(lines)
