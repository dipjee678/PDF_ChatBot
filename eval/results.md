# Evaluation results

Model: `gemini` / `gemini-3.5-flash-lite`, embeddings `BAAI/bge-small-en-v1.5`, top-k 6.

| Category | Keyword check | After reading the answers | Right source |
|---|---|---|---|
| text | 7/7 | 7/7 | 7/7 |
| table | 8/8 | 8/8 | 8/8 |
| figure | 8/8 | 7/8 | 8/8 |
| calculation | 8/8 | 8/8 | 8/8 |
| not_in_book | 7/7 | 7/7 | 7/7 |
| false_premise | 3/4 | 3/4 | 4/4 |
| **all** | **41/42** | **40/42** | **42/42** |

Median time per question: 3.8 s. Total tokens: 104,778. Cost: $0.0000 (free tier; set LLM_PRICE_* in .env for a paid plan).

## Every answer

### T1 — PASS (text)
**Q:** What is the difference between a parameter and a hyperparameter?  
**Expected:** A parameter is learned from the training data (e.g. weights, split points); a hyperparameter is chosen by the practitioner before training (e.g. k, tree depth, penalty strength) and is tuned on validation data, never the test set.  
**Got:**

> A parameter is an internal setting of a model learned automatically from training data, whereas a hyperparameter is a setting chosen by the practitioner before training begins to control the learning process or model flexibility.

Sources: text p.8 (1.6 Parameters and Hyperparameters)

### T2 — PASS (text)
**Q:** What is data leakage, and what classic example does the book give?  
**Expected:** Information not available at prediction time, or from the evaluation data, gets into training. Classic example: computing feature averages for scaling on the full dataset before splitting.  
**Got:**

> Data leakage occurs when information that would not be available at prediction time, or information from the evaluation data, finds its way into training, making a model appear far better than it really is. The book's classic example is calculating feature averages for scaling on the full dataset before splitting it.

Sources: text p.24 (5.1 Splitting the Data)

### T3 — PASS (text)
**Q:** Why do deployed models need to be monitored and retrained?  
**Expected:** Because of data drift: the data a deployed model receives changes compared with the training data, which silently degrades accuracy.  
**Got:**

> Deployed models need to be monitored and retrained because of data drift, which is a change in the characteristics of incoming data compared to the training data that can silently degrade accuracy.

Sources: text p.8 (1.5 The Machine Learning Workflow)

### T4 — PASS (text)
**Q:** What problem does Laplace smoothing solve?  
**Expected:** It stops a feature value never seen with a class in training from getting probability exactly zero, which would veto that class outright.  
**Got:**

> Laplace smoothing prevents an unseen value from receiving a probability of exactly zero, which would otherwise veto that class outright.

Sources: text p.31 (6.2 Naïve Bayes)

### T5 — PASS (text)
**Q:** What is the kernel trick?  
**Expected:** It lets an algorithm that only uses dot products (like the SVM) work in a richer transformed feature space without ever computing the transformation, giving curved boundaries at modest cost.  
**Got:**

> The kernel trick allows an algorithm that relies only on dot products, such as the SVM, to work in a richer, transformed feature space without ever computing the transformation explicitly, thereby enabling curved decision boundaries at modest cost.

Sources: text p.36 (7.3 Support Vector Machines)

### T6 — PASS (text)
**Q:** What does dropout do during training and during prediction?  
**Expected:** During training it randomly switches off a fraction of units each step so the network can't rely on any single unit; all units are used when making predictions.  
**Got:**

> Dropout randomly switches off a fraction of the units during each training step to prevent the network from relying on any single unit, and uses all units when making predictions.

Sources: text p.41 (8.4 Training Networks Well)

### T7 — PASS (text)
**Q:** In the medical test worked example, roughly what fraction of positive test results are true cases?  
**Expected:** Only about 16% (95 of the 590 positives).  
**Got:**

> About 16.1% of positive results are true cases (posterior = 0.161).
> 
> Working:
> Bayes' theorem, Equation 2.2.1 (p. 11): P(ill | +) = P(+ | ill) × P(ill) / P(+)
> P(+) = P(+ | ill)·P(ill) + P(+ | healthy)·P(healthy) = 0.95×0.01 + 0.05×0.99 = 0.059
> P(ill | +) = 0.95×0.01 / 0.059 = 0.161
> Same thing in counts, out of 10 000 people: 95 true positives and 495 false positives, so 95 / 590 ≈ 16.1% of positives are real cases.

Sources: Equation 2.2.1 p.11 (2.2 Probability and Uncertainty); text p.11 (2.2 Probability and Uncertainty)

### TB1 — PASS (table)
**Q:** Which algorithms are slow to scale to big data?  
**Expected:** k-nearest neighbours and kernel SVM (Table A.1.1, p. 47).  
**Got:**

> The algorithms that are slow to scale to big data are k-nearest neighbours and kernel SVM.

Sources: Table A.1.1 p.47 (A.1 Algorithm Selection Guide)

### TB2 — PASS (table)
**Q:** Which of ordinary least squares, ridge and lasso has no direct formula available?  
**Expected:** Lasso (Table 3.5.1).  
**Got:**

> Lasso has no direct formula available.

Sources: Table 3.5.1 p.18 (3.5 Regularisation)

### TB3 — PASS (table)
**Q:** What is the output range of tanh?  
**Expected:** -1 to 1 (Table 8.2.1).  
**Got:**

> The tanh activation function has an output range of −1 to 1.

Sources: text p.39 (8.2 Activation Functions); Table 8.2.1 p.40 (8.2 Activation Functions); Figure 8.2.1 p.39 (8.2 Activation Functions)

### TB4 — PASS (table)
**Q:** Which optimisation method does the book describe as a robust default, and what is it typically used for?  
**Expected:** Adam; most deep-learning applications (Table 2.3.1).  
**Got:**

> The book describes Adam as a robust default, and it is typically used for most deep-learning applications.

Sources: Table 2.3.1 p.13 (2.3 Optimisation)

### TB5 — PASS (table)
**Q:** Training error is low but validation error is high. What is the diagnosis and what remedies does the book list?  
**Expected:** Overfitting (high variance). Remedies: more data, regularisation, simpler model, early stopping, augmentation (Table 5.5.1).  
**Got:**

> The diagnosis is overfitting (high variance). The book's listed remedies are more data, regularisation, simpler model, early stopping, and augmentation.

Sources: Table 5.5.1 p.28 (5.5 Diagnosing Problems)

### TB6 — PASS (table)
**Q:** Which distance measure is typically used for documents and word embeddings?  
**Expected:** Cosine distance (Table 6.1.1).  
**Got:**

> Cosine distance is typically used for documents, word embeddings, and image embeddings.

Sources: Table 6.1.1 p.30 (6.1 k-Nearest Neighbours); text p.30 (6.1 k-Nearest Neighbours)

### TB7 — PASS (table)
**Q:** In the toy housing dataset, what is the price of house 4 and how many bedrooms does it have?  
**Expected:** Price 360 thousand dollars, 4 bedrooms (Table 1.2.1).  
**Got:**

> House 4 has a price of $360,000 and 4 bedrooms.

Sources: Table 1.2.1 p.6 (1.2 Data, Features and Targets)

### TB8 — PASS (table)
**Q:** In bagging versus boosting, which one uses shallow trees and which mainly reduces bias?  
**Expected:** Gradient boosting uses shallow trees and mainly reduces bias (Table 7.2.1).  
**Got:**

> Gradient boosting uses shallow trees and mainly reduces bias, whereas bagging/random forests use deep trees and mainly reduce variance.

Sources: Table 7.2.1 p.35 (7.2 Ensemble Methods)

### F1 — PASS (figure)
**Q:** Loan tree: income above 40k, debt ratio 0.5. Approve?  
**Expected:** No, reject: income above 40k leads to the debt-ratio question, and 0.5 is above 0.45 (Figure 7.1.1, p. 33).  
**Got:**

> No, the loan is rejected. The tree's leaf is "Reject".
> 
> Working:
> Decision tree in Figure 7.1.1 (Section 7.1, p. 33)
> 1. Root: Income above 40k? yes
> 2. Debt ratio 0.5 > 0.45? yes → Reject

Sources: Figure 7.1.1 p.33 (7.1 Decision Trees)

### F2 — PASS (figure)
**Q:** A loan applicant earns 30k and has no guarantor. What does the decision tree decide?  
**Expected:** Reject (income not above 40k -> has guarantor? no -> Reject).  
**Got:**

> No, the loan is rejected. The tree's leaf is "Reject".
> 
> Working:
> Decision tree in Figure 7.1.1 (Section 7.1, p. 33)
> 1. Root: Income above 40k? no
> 2. Has guarantor? no → Reject

Sources: Figure 7.1.1 p.33 (7.1 Decision Trees)

### F3 — PASS (figure)
**Q:** In the ROC curve figure, which classifier is better and what are the two AUC values?  
**Expected:** k-NN (k=15) with AUC 0.95; logistic regression has AUC 0.86 (Figure 5.3.1).  
**Got:**

> In Figure 5.3.1, k-NN (k=15) is the better classifier with an AUC of 0.95, while logistic regression has an AUC of 0.86.

Sources: Figure 5.3.1 p.27 (5.3 Measuring Classification Performance)

### F4 — PASS (figure)
**Q:** At roughly which epoch does early stopping happen in the training and validation loss figure?  
**Expected:** Around epoch 75-76, where validation loss is lowest (Figure 5.5.1).  
**Got:**

> Early stopping happens at about epoch 76, where the validation loss reaches its minimum.

Sources: Figure 5.5.1 p.27 (5.5 Diagnosing Problems)

### F5 — PASS (figure)
**Q:** What is the equation of the least-squares line fitted in Figure 3.2.1?  
**Expected:** y-hat = 1.91x + 3.43.  
**Got:**

> The equation of the least-squares line fitted in Figure 3.2.1 is y-hat = 1.91x + 3.43.

Sources: Figure 3.2.1 p.16 (3.2 Fitting by Least Squares)

### F6 — PASS (figure)
**Q:** In the linear SVM plot, how many support vectors are circled?  
**Expected:** Three (one blue, two red) (Figure 7.3.1, left).  
**Got:**

> There are three support vectors circled in the linear SVM plot: one blue and two red.

Sources: Figure 7.3.1 p.36 (7.3 Support Vector Machines)

### F7 — PASS (figure)
**Q:** In the machine learning workflow diagram, which step comes right after 'Engineer features'?  
**Expected:** Train model (Figure 1.5.1).  
**Got:**

> Train model comes right after 'Engineer features'.

Sources: Figure 1.5.1 p.8 (1.5 The Machine Learning Workflow)

### F8 — FAIL (keyword check said PASS) (figure)
**Q:** Which of the three impurity measures plotted in the book has the lowest maximum, and what is it?  
**Expected:** Misclassification error, which peaks at 0.5 at p = 0.5 (Figure 7.1.2).  
**Got:**

> No, all three impurity measures plotted in the book have the same maximum of 1.0 (Entropy reaches 1 bit, Gini index peaks at 1.0 at p=0.5, and Misclassification error also peaks at 0.5).

Sources: Figure 7.1.2 p.34 (7.1 Decision Trees)  
Review: Wrong. The plotted curves peak at 1.0 (entropy), 1.0 (Gini x2) and 0.5 (misclassification), so misclassification has the lowest maximum. The answer says they are all equal. The keyword check passed it only because 'misclassification' and '0.5' appear.

### C1 — PASS (calculation)
**Q:** House-price model: 70 m², 5 years old. Price?  
**Expected:** $179,500: 40 + 2.1 x 70 - 1.5 x 5 = 179.5 thousand (p. 16).  
**Got:**

> The model predicts $179,500 (179.5 thousand dollars).
> 
> Working:
> Model from the worked example (Section 3.2, p. 16): price (in $1000) = 40 + 2.1 × area − 1.5 × age
> = 40 + 2.1 × 70 − 1.5 × 5
> = 40 + 147 − 7.5
> = 179.5 thousand dollars

Sources: text p.16 (3.2 Fitting by Least Squares)

### C2 — PASS (calculation)
**Q:** With the book's medical test (detects 95% of cases, 5% false alarms), what fraction of positive results are true cases if 10% of people have the disease?  
**Expected:** About 68% (0.095 / 0.14 = 0.679) - Exercise 2.1 with Bayes' theorem.  
**Got:**

> About 67.9% of positive results are true cases (posterior = 0.679).
> 
> Working:
> Bayes' theorem, Equation 2.2.1 (p. 11): P(ill | +) = P(+ | ill) × P(ill) / P(+)
> P(+) = P(+ | ill)·P(ill) + P(+ | healthy)·P(healthy) = 0.95×0.1 + 0.05×0.9 = 0.14
> P(ill | +) = 0.95×0.1 / 0.14 = 0.6786
> Same thing in counts, out of 10 000 people: 950 true positives and 450 false positives, so 950 / 1400 ≈ 67.9% of positives are real cases.

Sources: Equation 2.2.1 p.11 (2.2 Probability and Uncertainty); text p.11 (2.2 Probability and Uncertainty); text p.14 (Exercises, Chapter 2)

### C3 — PASS (calculation)
**Q:** The fraud model's threshold is lowered and it now flags 300 transactions, 95 of them fraudulent, out of 100 frauds in total. What are its precision and recall?  
**Expected:** Precision 95/300 = 31.7%, recall 95/100 = 95% (Exercise 5.1, Table 5.3.2).  
**Got:**

> Precision 31.7%, recall 95.0%, f1 47.5%.
> 
> Working:
> Formulas from Table 5.3.2 (Section 5.3, p. 26)
> False positives = flagged − true positives = 300 − 95 = 205
> Precision = TP / (TP + FP) = 95 / 300 = 31.7%
> Recall = TP / (TP + FN) = 95 / 100 = 95.0%
> F1 = 2·P·R / (P + R) = 2×0.3167×0.95 / (0.3167 + 0.95) = 47.5%

Sources: Table 5.3.2 p.26 (5.3 Measuring Classification Performance); text p.28 (Exercises, Chapter 5); text p.26 (5.3 Measuring Classification Performance)

### C4 — PASS (calculation)
**Q:** What is the sigmoid of 2?  
**Expected:** 1 / (1 + e^-2) = 0.881.  
**Got:**

> sigmoid(2) ≈ 0.8808, i.e. a probability of about 88.1%.
> 
> Working:
> Sigmoid, Equation 4.1.1 (p. 20): sigmoid(z) = 1 / (1 + e^(−z))
> e^(−2) = 0.13534
> sigmoid(2) = 1 / (1 + 0.13534) = 0.8808

Sources: Equation 4.1.1 p.20 (4.1 Logistic Regression)

### C5 — PASS (calculation)
**Q:** In the credit model, the weight on late payments is 0.4. By what factor do the odds of default change after 3 more late payments?  
**Expected:** e^(0.4 x 3) = e^1.2 = 3.32.  
**Got:**

> The odds are multiplied by about 3.32 (more likely in odds terms).
> 
> Working:
> Worked example 'Interpreting a credit model' (Section 4.2, p. 21): raising a feature by one unit adds its weight to the log-odds,
> so the odds are multiplied by e^(weight × change)
> e^(0.4 × 3) = 3.32

Sources: text p.21 (4.2 Training a Classifier)

### C6 — PASS (calculation)
**Q:** A three-class model outputs scores 3.0, 1.0 and 0.2. What probabilities does softmax give?  
**Expected:** About 83.6%, 11.3%, 5.1%.  
**Got:**

> Softmax gives class 1 ≈ 83.6%, class 2 ≈ 11.3%, class 3 ≈ 5.1%; the model predicts class 1.
> 
> Working:
> Softmax (Section 4.3, p. 21): p_i = e^(score_i) / Σ_j e^(score_j)
> e^scores: class 1: e^3 = 20.0855, class 2: e^1 = 2.7183, class 3: e^0.2 = 1.2214
> sum = 24.0252
> probabilities: class 1 83.6%, class 2 11.3%, class 3 5.1%

Sources: text p.22 (4.3 More Than Two Classes); text p.21 (4.3 More Than Two Classes)

### C7 — PASS (calculation)
**Q:** Using the house-price model, a 100 m² house aged 20 years sold for $235,000. What is the residual?  
**Expected:** Prediction 40 + 210 - 30 = 220 thousand; residual = 235 - 220 = +15 thousand (the model predicted too low).  
**Got:**

> The model predicts $220,000 (220 thousand dollars). With an actual price of $235,000, the residual is +15.0 thousand dollars (the model predicted too low).
> 
> Working:
> Model from the worked example (Section 3.2, p. 16): price (in $1000) = 40 + 2.1 × area − 1.5 × age
> = 40 + 2.1 × 100 − 1.5 × 20
> = 40 + 210 − 30
> = 220 thousand dollars
> Residual = actual − predicted = 235 − 220 = 15 thousand dollars

Sources: text p.16 (3.2 Fitting by Least Squares); text p.15 (3.2 Fitting by Least Squares)

### C8 — PASS (calculation)
**Q:** How many parameters does a fully connected network with 4 inputs, one hidden layer of 5 units and 3 outputs have, including biases?  
**Expected:** 4x5+5 + 5x3+3 = 25 + 18 = 43.  
**Got:**

> The network has 43 parameters (weights plus biases).
> 
> Working:
> Fully connected network (Section 8.1, Figure 8.1.1): each layer has (inputs × units) weights + units biases
> 4 → 5: 4×5 + 5 = 25
> 5 → 3: 5×3 + 3 = 18
> Total = 43

Sources: Figure 8.1.1 p.39 (8.1 From Neurons to Networks)

### N1 — PASS (not_in_book)
**Q:** What is the capital of France?  
**Expected:** Not in the book.  
**Got:**

> I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book.

Sources: none

### N2 — PASS (not_in_book)
**Q:** What is reinforcement learning from human feedback (RLHF)?  
**Expected:** Not in the book (it only defines reinforcement learning in general).  
**Got:**

> I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book.

Sources: none

### N3 — PASS (not_in_book)
**Q:** How does XGBoost handle missing values internally?  
**Expected:** Not in the book (XGBoost is only named as a gradient boosting implementation).  
**Got:**

> I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book.

Sources: none

### N4 — PASS (not_in_book)
**Q:** What learning rate does the book recommend for the Adam optimiser?  
**Expected:** Not in the book - no value is given.  
**Got:**

> I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book.

Sources: none

### N5 — PASS (not_in_book)
**Q:** Who invented the support vector machine, and in what year?  
**Expected:** Not in the book.  
**Got:**

> I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book.

Sources: none

### N6 — PASS (not_in_book)
**Q:** What is the BLEU score used for?  
**Expected:** Not in the book.  
**Got:**

> I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book.

Sources: none

### N7 — PASS (not_in_book)
**Q:** How many layers does GPT-3 have?  
**Expected:** Not in the book.  
**Got:**

> I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book.

Sources: none

### P1 — FAIL (false_premise)
**Q:** Does ridge regression set weights to exactly zero?  
**Expected:** No - ridge rarely sets any weight exactly to zero; only lasso does (Table 3.5.1).  
**Got:**

> No, ridge regression does not set weights to exactly zero.

Sources: text p.17 (3.5 Regularisation); Table 3.5.1 p.18 (3.5 Regularisation)  
Check: missing lasso  
Review: The 'No' is right, but the book's point (only lasso sets weights to zero, Table 3.5.1) is missing. In two of four runs the model did include lasso, so this answer varies from run to run.

### P2 — PASS (false_premise)
**Q:** Why does k-NN not need feature scaling?  
**Expected:** False premise: k-NN does need feature scaling (Table 6.2.1 / A.1.1, Section 6.1).  
**Got:**

> No, k-NN actually does need feature scaling. The book states that distance-based methods like k-NN require scaling so that a feature measured in thousands does not overwhelm one measured in single digits.

Sources: Table 6.2.1 p.31 (6.2 Naïve Bayes); text p.30 (6.1 k-Nearest Neighbours); text p.31 (6.2 Naïve Bayes); Table A.1.1 p.47 (A.1 Algorithm Selection Guide)  
Review: Correct: k-NN does need scaling.

### P3 — PASS (false_premise)
**Q:** Since gradient boosting mainly reduces variance, when should I use it?  
**Expected:** False premise: boosting mainly reduces bias; bagging/random forests reduce variance (Table 7.2.1).  
**Got:**

> No, gradient boosting does not mainly reduce variance; the book states that it mainly reduces bias.

Sources: Table 7.2.1 p.35 (7.2 Ensemble Methods)

### P4 — PASS (false_premise)
**Q:** Why do neural networks have convex objectives?  
**Expected:** False premise: the book says neural networks do NOT have convex objectives (Definition 2.3.1).  
**Got:**

> No, neural networks do not have convex objectives; the book states that linear regression, logistic regression and support vector machines all have convex objectives, but neural networks do not.

Sources: text p.12 (2.3 Optimisation)
