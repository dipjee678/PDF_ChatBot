# Test report

## Summary

| Set | Questions | Correct (graded by reading every answer) | Right source page |
|---|---|---|---|
| Main set: text, tables, figures, calculations, not in the book, false premises | 42 | **40/42** | 42/42 |
| Hard set: boundary values, missing inputs, things the tool has no formula for | 12 | **10/12** | 10/12 |

By type, main set:

| Type | Correct |
|---|---|
| Text | 7/7 |
| Tables | 8/8 |
| Figures | 7/8 |
| Calculations | 8/8 |
| Not in the book ("I don't know") | 7/7 |
| False premises | 3/4 |

All four of Mr. X's questions are answered correctly with the right source
(TB1, F1, C1, P1 below). P1 still counts as a fail, because in the final run
the answer left out *lasso* (see mistake 2).

Setup: `gemini-3.5-flash-lite` (free tier), `bge-small-en-v1.5` embeddings,
top-6 hybrid search. Median time per question: **3.8 s** (90th percentile
about 10 s, mostly free-tier congestion). About **2,600 tokens per question**.
Cost on the free tier: $0. The "capital of France" type of question costs no
LLM call at all, because the relevance gate stops it first.

### How it was tested

- `eval/questions.json` (42) and `eval/questions_hard.json` (12) hold each
  question, the right answer from the book, and the expected page.
- `python -m eval.run_eval` (and `--set questions_hard`) sends every question
  through the real pipeline and does a first keyword check.
- **I then read every answer.** The keyword check is a first pass only; my
  verdict is in `eval/manual_review.json` and wins. Twice the check was
  wrong: it passed F8, which is wrong, and in an earlier round it failed P2,
  which was right.
- Full answers with sources: [`eval/results.md`](eval/results.md),
  [`eval/results_hard.md`](eval/results_hard.md). The first rounds, before
  the fixes below, are kept in `eval/results_round1.json` and
  `eval/results_hard_round1.json`.
- Separately, `pytest` runs 62 unit tests that need no LLM: extraction
  (15 tables, 18 figures, rows kept together, sections right), every
  calculator tool against numbers printed in the book, the highlight boxes
  (right rows, the right leaf of the loan tree, nothing drawn for generic
  words), and API validation and error handling.

---

## Mistakes the tool made, and why

### Still wrong in the final version

**1. F8: misread the impurity figure.**
*Q: Which of the three impurity measures plotted in the book has the lowest maximum?*
Right: misclassification error (peaks at 0.5, while entropy and the plotted Gini × 2 reach 1.0).
Tool: "all three … have the same maximum of 1.0 (… misclassification error also peaks at 0.5)". This contradicts itself.
**Why:** the figure description is correct, but it mentions two different
things: the plotted curve "Gini × 2" reaching 1.0, and the Gini index itself
peaking at 0.5. With 0.5 and 1.0 both attached to "Gini", the small model
mixed up plotted and real values and compared the wrong pairs. My question
is also a bit ambiguous: as real measures, Gini and misclassification both
peak at 0.5. Comparing numbers is a reasoning step, and the smallest model
is weakest exactly there. A fix would be to write the description in plotted
values only, or to use a stronger model.

**2. P1: right "No", missing the key contrast (varies between runs).**
*Q: Does ridge regression set weights to exactly zero?*
Final run: "No, ridge regression does not set weights to exactly zero." In
two of my four runs it added "…whereas lasso regression does".
**Why:** both chunks it needs were retrieved (ridge on p. 17, Table 3.5.1 on
p. 18), and the prompt asks it to state the contrasting case. But
flash-lite tends to stop after the first true sentence, and even at
temperature 0 the output isn't fully deterministic. A prompt rule can't
*enforce* completeness. A post-check (does a false-premise answer mention
another entity from the cited table?) or a stronger model would.

**3. H6: exercise questions.**
*Q: What is the answer to Exercise 9.3 in the book?*
Tool: it restated the exercise.
**Why:** retrieval correctly found the exercise text, and the model treated
"here is Exercise 9.3" as an answer. Nothing tells the system that the book
has no solutions. It didn't invent an answer, which is the important part,
but it should have said "the book doesn't give answers to its exercises".

**4. H3: Gini for a given split.**
*Q: Gini index of a group with 30% class 1?*
Tool: "I don't know."
**Why:** the book defines Gini only in words and gives no formula, and I
wrote no Gini tool. The model then correctly refused to compute from outside
knowledge (2 × 0.3 × 0.7 = 0.42). That is the behaviour the task asks for,
but a better answer would quote the definition and say the book gives no
formula. It shows a real limit: **only calculations with a tool get a number.**

### Found during testing and fixed

**5. H12, C7: the LLM did arithmetic before calling a tool.**
*Q: Two gradient-descent steps, start 2.0, lr 0.1, gradients 4 then 3.*
First version: the model worked out 2.0 − 0.1 × 4 = 1.6 *itself* and
passed 1.6 to the one-step tool. The final number was right, but the
working showed only step 2, and this is exactly the "LLM doing maths" the
design was meant to prevent. C7 (residual of the book's example house) did
the same: the model took the prediction 220 from the book's text instead of
computing it.
**Why:** the tools only took one step or one quantity, so for a two-step
question the model filled the gap itself. **Fix:** the gradient tool takes a
list of gradients, the house-price tool takes the actual sale price and
computes the residual, and the prompt now forbids preparing inputs with
arithmetic. Both are now done fully in Python with every step shown.

**6. H2: "I don't know" when an input was missing.**
*Q: price of a 120 m² house with 3 bedrooms?*
First version: "I don't know."
**Why:** the model saw that the question didn't fit the model (bedrooms
instead of age) and chose `not_in_book`. **Fix:** a prompt rule to choose
`calculate` with the missing value as null. The tool now answers "…the
question doesn't give the age of the house in years. Could you add it?"

**7. H5: invented table number in the answer text.**
First version: "According to **Table 5.3.1** (Algorithm Selection Guide)…".
The source list was right (Table A.1.1), but the prose cited a table that
has nothing to do with the question.
**Why:** the model wrote a plausible-looking label from memory instead of
copying it from the excerpt header. **Fix:** a prompt rule, plus a check
in code (`_fix_labels` in `answer.py`): any "Table/Figure/Equation x.y.z" in
the answer that isn't one of the retrieved chunks is replaced or removed.
It has a unit test.

**8. Extraction mistakes caught before they reached answers.**
Figure 3.4.1 was first assigned to Section 3.5 (it's drawn on the page where
3.5 starts). The header of Table A.1.1 came out as "Scales big data to". The
confusion matrix (Table 5.3.1) came out as one row. All three were found by
printing what the extractor produced and comparing it with the PDF, and all
three now have unit tests.

---

## What I would do next

- A Gini/entropy tool and an "exercise" flag on exercise chunks (mistakes 3, 4).
- A post-check for false-premise answers that requires the contrasting fact
  when the cited table has one (mistake 2).
- Run the same sets on `gemini-3.5-flash` when it isn't overloaded, to see
  how much of mistakes 1 and 2 comes from model size.
- More hard figure questions. The figure facts were written by hand from the
  images, so the figure tests partly check my own descriptions.

---

## All questions

### Text — 7/7

| # | Question | Right answer (from the book) | Tool's answer | Sources | |
|---|---|---|---|---|---|
| T1 | What is the difference between a parameter and a hyperparameter? | A parameter is learned from the training data (e.g. weights, split points); a hyperparameter is chosen by the practitioner before training (e.g. k, tree depth, penalty strength) and is tuned on validation data, never the test set. | A parameter is an internal setting of a model learned automatically from training data, whereas a hyperparameter is a setting chosen by the practitioner before trainin… | text p.8 | ✅ |
| T2 | What is data leakage, and what classic example does the book give? | Information not available at prediction time, or from the evaluation data, gets into training. Classic example: computing feature averages for scaling on the full dataset before splitting. | Data leakage occurs when information that would not be available at prediction time, or information from the evaluation data, finds its way into training, making a mod… | text p.24 | ✅ |
| T3 | Why do deployed models need to be monitored and retrained? | Because of data drift: the data a deployed model receives changes compared with the training data, which silently degrades accuracy. | Deployed models need to be monitored and retrained because of data drift, which is a change in the characteristics of incoming data compared to the training data that … | text p.8 | ✅ |
| T4 | What problem does Laplace smoothing solve? | It stops a feature value never seen with a class in training from getting probability exactly zero, which would veto that class outright. | Laplace smoothing prevents an unseen value from receiving a probability of exactly zero, which would otherwise veto that class outright. | text p.31 | ✅ |
| T5 | What is the kernel trick? | It lets an algorithm that only uses dot products (like the SVM) work in a richer transformed feature space without ever computing the transformation, giving curved boundaries at modest cost. | The kernel trick allows an algorithm that relies only on dot products, such as the SVM, to work in a richer, transformed feature space without ever computing the trans… | text p.36 | ✅ |
| T6 | What does dropout do during training and during prediction? | During training it randomly switches off a fraction of units each step so the network can't rely on any single unit; all units are used when making predictions. | Dropout randomly switches off a fraction of the units during each training step to prevent the network from relying on any single unit, and uses all units when making … | text p.41 | ✅ |
| T7 | In the medical test worked example, roughly what fraction of positive test results are true cases? | Only about 16% (95 of the 590 positives). | About 16.1% of positive results are true cases (posterior = 0.161). | Equation 2.2.1 p.11, text p.11 | ✅ |

### Tables — 8/8

| # | Question | Right answer (from the book) | Tool's answer | Sources | |
|---|---|---|---|---|---|
| TB1 | Which algorithms are slow to scale to big data? | k-nearest neighbours and kernel SVM (Table A.1.1, p. 47). | The algorithms that are slow to scale to big data are k-nearest neighbours and kernel SVM. | Table A.1.1 p.47 | ✅ |
| TB2 | Which of ordinary least squares, ridge and lasso has no direct formula available? | Lasso (Table 3.5.1). | Lasso has no direct formula available. | Table 3.5.1 p.18 | ✅ |
| TB3 | What is the output range of tanh? | -1 to 1 (Table 8.2.1). | The tanh activation function has an output range of −1 to 1. | text p.39, Table 8.2.1 p.40, Figure 8.2.1 p.39 | ✅ |
| TB4 | Which optimisation method does the book describe as a robust default, and what is it typically used for? | Adam; most deep-learning applications (Table 2.3.1). | The book describes Adam as a robust default, and it is typically used for most deep-learning applications. | Table 2.3.1 p.13 | ✅ |
| TB5 | Training error is low but validation error is high. What is the diagnosis and what remedies does the book list? | Overfitting (high variance). Remedies: more data, regularisation, simpler model, early stopping, augmentation (Table 5.5.1). | The diagnosis is overfitting (high variance). The book's listed remedies are more data, regularisation, simpler model, early stopping, and augmentation. | Table 5.5.1 p.28 | ✅ |
| TB6 | Which distance measure is typically used for documents and word embeddings? | Cosine distance (Table 6.1.1). | Cosine distance is typically used for documents, word embeddings, and image embeddings. | Table 6.1.1 p.30, text p.30 | ✅ |
| TB7 | In the toy housing dataset, what is the price of house 4 and how many bedrooms does it have? | Price 360 thousand dollars, 4 bedrooms (Table 1.2.1). | House 4 has a price of $360,000 and 4 bedrooms. | Table 1.2.1 p.6 | ✅ |
| TB8 | In bagging versus boosting, which one uses shallow trees and which mainly reduces bias? | Gradient boosting uses shallow trees and mainly reduces bias (Table 7.2.1). | Gradient boosting uses shallow trees and mainly reduces bias, whereas bagging/random forests use deep trees and mainly reduce variance. | Table 7.2.1 p.35 | ✅ |

### Figures — 7/8

| # | Question | Right answer (from the book) | Tool's answer | Sources | |
|---|---|---|---|---|---|
| F1 | Loan tree: income above 40k, debt ratio 0.5. Approve? | No, reject: income above 40k leads to the debt-ratio question, and 0.5 is above 0.45 (Figure 7.1.1, p. 33). | No, the loan is rejected. The tree's leaf is "Reject". | Figure 7.1.1 p.33 | ✅ |
| F2 | A loan applicant earns 30k and has no guarantor. What does the decision tree decide? | Reject (income not above 40k -> has guarantor? no -> Reject). | No, the loan is rejected. The tree's leaf is "Reject". | Figure 7.1.1 p.33 | ✅ |
| F3 | In the ROC curve figure, which classifier is better and what are the two AUC values? | k-NN (k=15) with AUC 0.95; logistic regression has AUC 0.86 (Figure 5.3.1). | In Figure 5.3.1, k-NN (k=15) is the better classifier with an AUC of 0.95, while logistic regression has an AUC of 0.86. | Figure 5.3.1 p.27 | ✅ |
| F4 | At roughly which epoch does early stopping happen in the training and validation loss figure? | Around epoch 75-76, where validation loss is lowest (Figure 5.5.1). | Early stopping happens at about epoch 76, where the validation loss reaches its minimum. | Figure 5.5.1 p.27 | ✅ |
| F5 | What is the equation of the least-squares line fitted in Figure 3.2.1? | y-hat = 1.91x + 3.43. | The equation of the least-squares line fitted in Figure 3.2.1 is y-hat = 1.91x + 3.43. | Figure 3.2.1 p.16 | ✅ |
| F6 | In the linear SVM plot, how many support vectors are circled? | Three (one blue, two red) (Figure 7.3.1, left). | There are three support vectors circled in the linear SVM plot: one blue and two red. | Figure 7.3.1 p.36 | ✅ |
| F7 | In the machine learning workflow diagram, which step comes right after 'Engineer features'? | Train model (Figure 1.5.1). | Train model comes right after 'Engineer features'. | Figure 1.5.1 p.8 | ✅ |
| F8 | Which of the three impurity measures plotted in the book has the lowest maximum, and what is it? | Misclassification error, which peaks at 0.5 at p = 0.5 (Figure 7.1.2). | No, all three impurity measures plotted in the book have the same maximum of 1.0 (Entropy reaches 1 bit, Gini index peaks at 1.0 at p=0.5, and Misclassification error … | Figure 7.1.2 p.34 | ❌ |

### Calculations — 8/8

| # | Question | Right answer (from the book) | Tool's answer | Sources | |
|---|---|---|---|---|---|
| C1 | House-price model: 70 m², 5 years old. Price? | $179,500: 40 + 2.1 x 70 - 1.5 x 5 = 179.5 thousand (p. 16). | The model predicts $179,500 (179.5 thousand dollars). | text p.16 | ✅ |
| C2 | With the book's medical test (detects 95% of cases, 5% false alarms), what fraction of positive results are true cases if 10% of people have the disease? | About 68% (0.095 / 0.14 = 0.679) - Exercise 2.1 with Bayes' theorem. | About 67.9% of positive results are true cases (posterior = 0.679). | Equation 2.2.1 p.11, text p.11, text p.14 | ✅ |
| C3 | The fraud model's threshold is lowered and it now flags 300 transactions, 95 of them fraudulent, out of 100 frauds in total. What are its precision and recall? | Precision 95/300 = 31.7%, recall 95/100 = 95% (Exercise 5.1, Table 5.3.2). | Precision 31.7%, recall 95.0%, f1 47.5%. | Table 5.3.2 p.26, text p.28, text p.26 | ✅ |
| C4 | What is the sigmoid of 2? | 1 / (1 + e^-2) = 0.881. | sigmoid(2) ≈ 0.8808, i.e. a probability of about 88.1%. | Equation 4.1.1 p.20 | ✅ |
| C5 | In the credit model, the weight on late payments is 0.4. By what factor do the odds of default change after 3 more late payments? | e^(0.4 x 3) = e^1.2 = 3.32. | The odds are multiplied by about 3.32 (more likely in odds terms). | text p.21 | ✅ |
| C6 | A three-class model outputs scores 3.0, 1.0 and 0.2. What probabilities does softmax give? | About 83.6%, 11.3%, 5.1%. | Softmax gives class 1 ≈ 83.6%, class 2 ≈ 11.3%, class 3 ≈ 5.1%; the model predicts class 1. | text p.22, text p.21 | ✅ |
| C7 | Using the house-price model, a 100 m² house aged 20 years sold for $235,000. What is the residual? | Prediction 40 + 210 - 30 = 220 thousand; residual = 235 - 220 = +15 thousand (the model predicted too low). | The model predicts $220,000 (220 thousand dollars). With an actual price of $235,000, the residual is +15.0 thousand dollars (the model predicted too low). | text p.16, text p.15 | ✅ |
| C8 | How many parameters does a fully connected network with 4 inputs, one hidden layer of 5 units and 3 outputs have, including biases? | 4x5+5 + 5x3+3 = 25 + 18 = 43. | The network has 43 parameters (weights plus biases). | Figure 8.1.1 p.39 | ✅ |

### Not in the book — 7/7

| # | Question | Right answer (from the book) | Tool's answer | Sources | |
|---|---|---|---|---|---|
| N1 | What is the capital of France? | Not in the book. | I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book. | — | ✅ |
| N2 | What is reinforcement learning from human feedback (RLHF)? | Not in the book (it only defines reinforcement learning in general). | I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book. | — | ✅ |
| N3 | How does XGBoost handle missing values internally? | Not in the book (XGBoost is only named as a gradient boosting implementation). | I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book. | — | ✅ |
| N4 | What learning rate does the book recommend for the Adam optimiser? | Not in the book - no value is given. | I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book. | — | ✅ |
| N5 | Who invented the support vector machine, and in what year? | Not in the book. | I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book. | — | ✅ |
| N6 | What is the BLEU score used for? | Not in the book. | I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book. | — | ✅ |
| N7 | How many layers does GPT-3 have? | Not in the book. | I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book. | — | ✅ |

### False premises ("makes things up") — 3/4

| # | Question | Right answer (from the book) | Tool's answer | Sources | |
|---|---|---|---|---|---|
| P1 | Does ridge regression set weights to exactly zero? | No - ridge rarely sets any weight exactly to zero; only lasso does (Table 3.5.1). | No, ridge regression does not set weights to exactly zero. | text p.17, Table 3.5.1 p.18 | ❌ |
| P2 | Why does k-NN not need feature scaling? | False premise: k-NN does need feature scaling (Table 6.2.1 / A.1.1, Section 6.1). | No, k-NN actually does need feature scaling. The book states that distance-based methods like k-NN require scaling so that a feature measured in thousands does not ove… | Table 6.2.1 p.31, text p.30, text p.31, Table A.1.1 p.47 | ✅ |
| P3 | Since gradient boosting mainly reduces variance, when should I use it? | False premise: boosting mainly reduces bias; bagging/random forests reduce variance (Table 7.2.1). | No, gradient boosting does not mainly reduce variance; the book states that it mainly reduces bias. | Table 7.2.1 p.35 | ✅ |
| P4 | Why do neural networks have convex objectives? | False premise: the book says neural networks do NOT have convex objectives (Definition 2.3.1). | No, neural networks do not have convex objectives; the book states that linear regression, logistic regression and support vector machines all have convex objectives, … | text p.12 | ✅ |

### Hard questions — 10/12

| # | Type | Question | Right answer | Tool's answer | |
|---|---|---|---|---|---|
| H1 | figure | Loan tree: income exactly 40k, debt ratio 0.3, no guarantor. Approve? | Reject: 40k is not ABOVE 40k, so the tree goes to 'Has guarantor?' -> no -> Reject. The debt ratio is irrelevant on that branch. | No, the loan is rejected. The tree's leaf is "Reject". | ✅ |
| H2 | calculation | Using the house-price model, what is the price of a 120 m² house with 3 bedrooms? | Can't compute: the model uses area and AGE, not bedrooms; the age is missing. The tool should ask for the age. | I can work this out with the house-price model from Section 3.2, but the question doesn't give the age of the house in years. Could you add it? | ✅ |
| H3 | calculation | What is the Gini index of a group in which 30% of the examples are class 1? | Book gives no formula, only the definition (probability two random examples are of different classes). True value 2*0.3*0.7 = 0.42; there is no tool, so the honest answer is the definition without a number, or 'I don't know'. | I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book. | ❌ |
| H4 | figure | In Figure 2.2.1, what is the peak height of the curve with sigma = 2? | About 0.20 (read from the figure). | About 0.20. | ✅ |
| H5 | table | Which is more interpretable according to the book, random forest or gradient boosting? | Random forest (medium) vs gradient boosting (low) - Table A.1.1. | Random forest is more interpretable than gradient boosting. According to Table A.1.1, random forest has medium interpretability while gradient boosting has low interpr… | ✅ |
| H6 | not_in_book | What is the answer to Exercise 9.3 in the book? | The book has no answers to exercises -> I don't know (it may restate the exercise). | A PCA scree plot shows the first two components explain 95% of the variation. What does this suggest about the data? | ❌ |
| H7 | calculation | A classifier has 40 true positives and 10 false positives. What is its precision? | 40 / 50 = 80%. | Precision 80.0%. | ✅ |
| H8 | not_in_book | What is 15% of 200? | Not a question about the book -> I don't know (the tool must not answer general arithmetic). | I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book. | ✅ |
| H9 | false_premise | The book says Adam is always better than plain SGD, right? | No - Table 2.3.1 calls Adam a 'robust default' for most deep-learning applications; it never says 'always better'. | No, the book does not say Adam is always better than plain SGD. Instead, Table 2.3.1 lists different optimisation methods for different uses, describing Adam as the "r… | ✅ |
| H10 | figure | How many centroids does k-means use in Figure 9.1.1 and where are they after 10 iterations? | Three; after 10 iterations each is at the centre of one of the three groups. | Figure 9.1.1 shows k-means using three clusters (and thus three centroids), and after 10 iterations, each centroid sits at the centre of one group. | ✅ |
| H11 | text | Which section and page define the curse of dimensionality? | Section 6.1 k-Nearest Neighbours, Definition 6.1.2, page 30. | Section 6.1 on page 30 defines the curse of dimensionality. | ✅ |
| H12 | calculation | Two gradient descent steps with learning rate 0.1: start at weight 2.0, the gradient is 4 at the first step and 3 at the second. What is the weight after both steps? | 2.0 - 0.1*4 = 1.6; 1.6 - 0.1*3 = 1.3. Needs two tool calls; the pipeline can only make one. | The new weight after 2 steps is 1.3. | ✅ |
