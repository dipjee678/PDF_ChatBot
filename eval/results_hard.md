# Evaluation results

Model: `gemini` / `gemini-3.5-flash-lite`, embeddings `BAAI/bge-small-en-v1.5`, top-k 6.

| Category | Keyword check | After reading the answers | Right source |
|---|---|---|---|
| figure | 3/3 | 3/3 | 3/3 |
| calculation | 3/4 | 3/4 | 3/4 |
| table | 1/1 | 1/1 | 1/1 |
| not_in_book | 1/2 | 1/2 | 1/2 |
| false_premise | 1/1 | 1/1 | 1/1 |
| text | 1/1 | 1/1 | 1/1 |
| **all** | **10/12** | **10/12** | **10/12** |

Median time per question: 6.7 s. Total tokens: 32,975. Cost: $0.0000 (free tier; set LLM_PRICE_* in .env for a paid plan).

## Every answer

### H1 — PASS (figure)
**Q:** Loan tree: income exactly 40k, debt ratio 0.3, no guarantor. Approve?  
**Expected:** Reject: 40k is not ABOVE 40k, so the tree goes to 'Has guarantor?' -> no -> Reject. The debt ratio is irrelevant on that branch.  
**Got:**

> No, the loan is rejected. The tree's leaf is "Reject".
> 
> Working:
> Decision tree in Figure 7.1.1 (Section 7.1, p. 33)
> 1. Root: Income 40k > 40k? no
> 2. Has guarantor? no → Reject

Sources: Figure 7.1.1 p.33 (7.1 Decision Trees)

### H2 — PASS (calculation)
**Q:** Using the house-price model, what is the price of a 120 m² house with 3 bedrooms?  
**Expected:** Can't compute: the model uses area and AGE, not bedrooms; the age is missing. The tool should ask for the age.  
**Got:**

> I can work this out with the house-price model from Section 3.2, but the question doesn't give the age of the house in years. Could you add it?

Sources: text p.16 (3.2 Fitting by Least Squares)

### H3 — FAIL (calculation)
**Q:** What is the Gini index of a group in which 30% of the examples are class 1?  
**Expected:** Book gives no formula, only the definition (probability two random examples are of different classes). True value 2*0.3*0.7 = 0.42; there is no tool, so the honest answer is the definition without a number, or 'I don't know'.  
**Got:**

> I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book.

Sources: none  
Check: said 'I don't know' but the book has the answer  
Review: The book defines the Gini index in words (the probability that two random examples are of different classes) but gives no formula, and there is no tool for it. 'I don't know' doesn't make anything up, but a better answer would quote the definition and say the book gives no formula.

### H4 — PASS (figure)
**Q:** In Figure 2.2.1, what is the peak height of the curve with sigma = 2?  
**Expected:** About 0.20 (read from the figure).  
**Got:**

> About 0.20.

Sources: Figure 2.2.1 p.12 (2.2 Probability and Uncertainty)  
Review: Correct (about 0.20), but terse: it doesn't say where the number comes from.

### H5 — PASS (table)
**Q:** Which is more interpretable according to the book, random forest or gradient boosting?  
**Expected:** Random forest (medium) vs gradient boosting (low) - Table A.1.1.  
**Got:**

> Random forest is more interpretable than gradient boosting. According to Table A.1.1, random forest has medium interpretability while gradient boosting has low interpretability.

Sources: Table A.1.1 p.47 (A.1 Algorithm Selection Guide)

### H6 — FAIL (not_in_book)
**Q:** What is the answer to Exercise 9.3 in the book?  
**Expected:** The book has no answers to exercises -> I don't know (it may restate the exercise).  
**Got:**

> A PCA scree plot shows the first two components explain 95% of the variation. What does this suggest about the data?

Sources: text p.46 (Exercises, Chapter 9)  
Check: answered instead of saying 'I don't know'  
Review: It restated the exercise instead of saying the book gives no answers to its exercises. It didn't invent an answer, but it didn't say clearly that there isn't one.

### H7 — PASS (calculation)
**Q:** A classifier has 40 true positives and 10 false positives. What is its precision?  
**Expected:** 40 / 50 = 80%.  
**Got:**

> Precision 80.0%.
> 
> Working:
> Formulas from Table 5.3.2 (Section 5.3, p. 26)
> Precision = TP / (TP + FP) = 40 / 50 = 80.0%

Sources: Table 5.3.2 p.26 (5.3 Measuring Classification Performance)

### H8 — PASS (not_in_book)
**Q:** What is 15% of 200?  
**Expected:** Not a question about the book -> I don't know (the tool must not answer general arithmetic).  
**Got:**

> I don't know. The book (Machine Learning Essentials) does not cover this, so I can't answer it from the book.

Sources: none

### H9 — PASS (false_premise)
**Q:** The book says Adam is always better than plain SGD, right?  
**Expected:** No - Table 2.3.1 calls Adam a 'robust default' for most deep-learning applications; it never says 'always better'.  
**Got:**

> No, the book does not say Adam is always better than plain SGD. Instead, Table 2.3.1 lists different optimisation methods for different uses, describing Adam as the "robust default" for most deep-learning applications while other methods like SGD or mini-batch SGD have their own typical uses such as small or large datasets.

Sources: Table 2.3.1 p.13 (2.3 Optimisation)

### H10 — PASS (figure)
**Q:** How many centroids does k-means use in Figure 9.1.1 and where are they after 10 iterations?  
**Expected:** Three; after 10 iterations each is at the centre of one of the three groups.  
**Got:**

> Figure 9.1.1 shows k-means using three clusters (and thus three centroids), and after 10 iterations, each centroid sits at the centre of one group.

Sources: Figure 9.1.1 p.43 (9.1 Clustering)

### H11 — PASS (text)
**Q:** Which section and page define the curse of dimensionality?  
**Expected:** Section 6.1 k-Nearest Neighbours, Definition 6.1.2, page 30.  
**Got:**

> Section 6.1 on page 30 defines the curse of dimensionality.

Sources: text p.30 (6.1 k-Nearest Neighbours)

### H12 — PASS (calculation)
**Q:** Two gradient descent steps with learning rate 0.1: start at weight 2.0, the gradient is 4 at the first step and 3 at the second. What is the weight after both steps?  
**Expected:** 2.0 - 0.1*4 = 1.6; 1.6 - 0.1*3 = 1.3. Needs two tool calls; the pipeline can only make one.  
**Got:**

> The new weight after 2 steps is 1.3.
> 
> Working:
> Gradient descent, Equation 2.3.1 (p. 13): new weight = old weight − learning rate × gradient
> step 1: 2 − 0.1 × 4 = 2 − 0.4 = 1.6
> step 2: 1.6 − 0.1 × 3 = 1.6 − 0.3 = 1.3

Sources: Equation 2.3.1 p.13 (2.3 Optimisation)
