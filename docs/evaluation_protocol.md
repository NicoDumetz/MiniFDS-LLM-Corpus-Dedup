# Evaluation Protocol

## 1. Purpose

This project evaluates a MiniDFS storage prototype and a pipeline for detecting exact and lexical near-duplicate documents.

The near-duplicate benchmark will answer two questions:

1. How accurately does MinHash estimate document similarity?
2. How much can MinHash and LSH reduce comparison costs while retaining similar document pairs?

The experiments will measure detection quality, execution time and memory consumption. They will not evaluate LLM training or claim improvements in model quality.

This protocol must be recorded before generating the final benchmark. Any later change must be documented with its reason and date.

## 2. Scientific Basis

The approach is inspired by Lee et al. (2022), particularly Sections 4.2 and 5.2.

Their NearDup method uses MinHash with 5-grams to identify candidate document pairs. It then applies an edit-similarity threshold greater than 0.8. The paper discusses documents that share substantial text while differing in fields such as names, places and dates.

Our main reference will instead be exact Jaccard similarity over sets of five-token shingles. This directly evaluates the similarity that MinHash estimates.

The Jaccard thresholds, synthetic generation procedure and benchmark sizes below are experimental choices for this project. They are not presented as settings reproduced from Lee et al.

## 3. Scope of the Datasets

Two complementary datasets will be maintained.

### Natural corpus

The extracted WikiText-103 corpus will support:

- MiniDFS storage and retrieval experiments
- exact-deduplication experiments
- exploratory analysis of natural near-duplicates
- qualitative examples of repeated text

The existing approximate near-duplicate audit does not provide an exhaustive reference for the full corpus.

### Controlled benchmark

A separate benchmark will contain WikiText-derived originals, LLM-generated variants and distractor documents.

It will support quantitative evaluation of MinHash and LSH.

Synthetic results will be reported separately from natural-corpus observations. The proportion of duplicates in the controlled benchmark will not be interpreted as an estimate of their prevalence in real LLM corpora.

## 4. Document Representation

Every document will undergo the following deterministic preprocessing:

1. Apply Unicode NFC normalization.
2. Apply Unicode case folding.
3. Split the text on whitespace.
4. Construct every sequence of five consecutive tokens.
5. Represent the document as a set of these shingles.

Punctuation will remain part of the tokens. Repeated occurrences of the same shingle will contribute only once.

The extracted title will remain part of the text if it is included in the source article. Metadata fields will not be included.

Documents containing fewer than five tokens will be excluded and recorded.

All evaluated methods must use the same preprocessing rules. The reference implementation and the evaluated implementation will be checked against shared preprocessing fixtures.

## 5. Exact Similarity and Labels

For documents A and B, let S(A) and S(B) denote their shingle sets.

Their exact Jaccard similarity is:

J(A, B) = |S(A) ∩ S(B)| / |S(A) ∪ S(B)|

The primary decision threshold will be 0.80.

Secondary results will be reported at thresholds 0.70 and 0.90.

At a threshold t:

- A positive pair has J(A, B) ≥ t.
- A negative pair has J(A, B) < t.

Labels will be determined by exact computation. They will not depend on the generation prompt, the source-family relationship or the LLM's assessment.

Articles from different sources may form a positive pair. Variants of the same source may form a negative pair.

Exact copies after the defined normalization will be identified separately. The primary near-duplicate results will exclude those pairs, with inclusive results provided as a supplementary measurement.

A Jaccard score of 1 does not necessarily imply identical text because sets do not preserve shingle multiplicity or the full document sequence.

## 6. Source Selection

Sources will be selected from the WikiText-103 training split only.

The original Parquet files and extracted JSONL files will remain unchanged.

Before selection:

- Remove repeated source texts using the benchmark normalization.
- Exclude empty or malformed articles.
- Exclude articles outside the selected length ranges.

Complete articles will be selected from three length categories:

- 300 to 600 tokens
- 601 to 1,000 tokens
- 1,001 to 1,500 tokens

Source articles will be distributed equally across these categories where possible. They will not be truncated to satisfy a length category.

Sampling will use a fixed seed, recorded in the configuration.

Topic diversity will be reviewed before generation. Any replacements must follow a documented rule and must not depend on MinHash results.

## 7. Development and Final Test Sets

The initial benchmark will have the following composition:

| Component | Development | Final test |
|---|---:|---:|
| Source articles | 30 | 60 |
| Generated variants per source | 4 | 4 |
| Distractor articles | 50 | 100 |
| Total documents | 200 | 400 |

Distractors are additional source articles for which no variants are generated. They will not be assumed to be negative matches without exact verification.

Source assignment will occur before variant generation.

A source article and all its variants must remain in the same split.

The development split will be used for parameter selection. The final test split will be reserved for evaluation after parameters have been fixed.

All selected original articles, including distractors, will be checked for cross-split similarity. Source groups connected by a Jaccard score of at least 0.70 must remain in the same split or be replaced before generation.

After generation, cross-split overlaps will be checked again. Any resulting reassignment must move the complete source family and occur before the benchmark is frozen.

These checks prevent related texts from appearing in both parameter selection and final evaluation.

## 8. Generation Procedure

An LLM will generate four variants for each source article.

The generation specification will cover different forms and intensities of surface modification. The exact prompts and transformation categories will be finalized during a pilot study.

Generation will aim to retain coherent text while producing a range of lexical similarities.

The LLM will not assign similarity scores or final labels.

For each generation, record:

- source article ID
- source-text checksum
- transformation category
- full prompt
- model identifier and available version information
- available generation parameters
- generation date
- returned text
- attempt number

The generated texts will be stored so that evaluation remains reproducible even if an identical LLM response cannot be generated again.

## 9. Pilot Study

A pilot will use six source articles, with two from each length category.

Pilot sources and their variants will not appear in the final test set.

The pilot will check:

- whether the instructions produce usable documents
- whether the transformations preserve reasonable coherence
- whether the generated variants cover different similarity levels
- whether the reference calculations and output formats work correctly

Prompts may be revised during the pilot.

The generation specification must be fixed before producing the final benchmark. Pilot results will not be included in the final performance metrics.

## 10. Acceptance and Rejection Rules

A generated variant will be accepted if:

- it contains document text rather than an explanation or refusal
- it is not empty or accidentally truncated
- it satisfies the required output format
- it is sufficiently coherent to serve as a document

A variant will not be rejected solely because its measured similarity differs from the requested modification level.

Unexpected similarity values will be retained and reported. Exact copies will be marked explicitly.

Each rejected generation will be preserved with its rejection reason.

At most two replacement attempts will be allowed after the initial generation for a variant that fails the acceptance rules.

If all attempts fail, the missing variant will be recorded. The pipeline must not silently substitute another result.

## 11. Human Quality Review

All pilot variants will be reviewed manually.

For the final benchmark, a fixed random sample of at least 20% of generated variants will be reviewed. Sampling will cover all transformation categories and source-length categories.

The review will examine:

- readability and internal coherence
- accidental truncation
- compliance with the requested transformation
- presence of generation instructions or commentary in the text

Reviewers will not use MinHash results to decide whether a document is acceptable.

Human review assesses text quality. It does not override the exact Jaccard labels.

If systematic problems are found, the affected category will receive additional review. Any revision or regeneration must occur before final evaluation and be documented.

The benchmark does not establish the factual accuracy of generated variants.

## 12. Exact Reference Construction

Exact Jaccard similarity will be computed for every unordered document pair within each split.

For the initial sizes, this produces:

- 19,900 development pairs
- 79,800 final-test pairs

This includes comparisons:

- between originals and variants
- between variants of the same source
- between different source families
- involving distractors

The reference implementation will use complete textual shingles rather than MinHash signatures.

It will be implemented independently from the evaluated similarity-estimation and candidate-generation code.

Small manually verifiable examples will test identical sets, disjoint sets and partially overlapping sets before reference generation.

All pair scores will be saved. Labels for different thresholds will be derived from the same scores.

## 13. Coverage Requirements

Before evaluating MinHash, report the distribution of exact Jaccard scores.

The initial coverage targets for the final test set are:

- at least 100 non-exact positive pairs at Jaccard ≥ 0.80
- positive pairs involving at least 30 source families
- at least 30 pairs in the interval [0.75, 0.80)
- at least 30 pairs in the interval [0.80, 0.85)

These targets provide positive examples and cases near the decision boundary. They do not guarantee statistical reliability on their own.

If coverage is insufficient, add sources in predetermined batches using the same selection and generation rules.

Do not lower the threshold, remove difficult pairs or select documents based on MinHash performance to satisfy coverage.

The benchmark must not be artificially balanced by removing ordinary negative pairs. Its final class distribution will be reported.

Any extension of the initial benchmark and its computational cost will be documented.

## 14. Benchmark Freeze

Before final evaluation, freeze:

- source and variant texts
- split assignments
- preprocessing specification
- exact pair scores
- acceptance and rejection records
- generation prompts
- evaluation thresholds

Record file checksums and the repository commit used to produce the benchmark.

Changes after the freeze require a new benchmark version. Results from different versions must not be merged without explanation.

## 15. MinHash Estimation Evaluation

Compare MinHash-estimated Jaccard values with the exact reference.

Report:

- mean absolute error
- 95th percentile of absolute error
- estimation bias
- error by exact-similarity range

Suggested reporting ranges are:

- [0.00, 0.30)
- [0.30, 0.50)
- [0.50, 0.70)
- [0.70, 0.80)
- [0.80, 0.90)
- [0.90, 1.00]

Results by range are required because the large number of unrelated pairs could otherwise hide estimation errors on highly similar pairs.

## 16. Candidate-Generation Evaluation

Evaluate the unique candidate pairs produced by LSH before exact verification.

At each threshold, report:

- true-positive count
- false-positive count
- false-negative count
- candidate recall
- candidate precision
- total number of unique candidates
- fraction of all pairwise comparisons avoided

Definitions:

Recall = TP / (TP + FN)

Precision = TP / (TP + FP)

Comparison reduction = 1 - candidate count / possible pair count

If there are no positive reference pairs, recall will be reported as undefined.

If no candidates are returned, candidate precision will be reported as undefined.

Candidate precision describes the efficiency of the retrieval stage. It must not be confused with the precision after exact verification.

## 17. Evaluation After Exact Verification

Candidate pairs will be checked using exact Jaccard and the selected threshold.

Report final precision, recall and F1 where defined.

Exact verification should remove false positives under the same reference definition. Remaining false positives would indicate an implementation inconsistency.

Exact verification cannot recover positive pairs that candidate generation missed.

The candidate-stage measurements must therefore remain visible alongside final results.

Pair-detection quality will be evaluated before any clustering or document-removal policy is applied.

## 18. Parameter Selection

MinHash signature sizes and LSH configurations will be selected using only the development split.

The parameter grid must be recorded before the search begins.

Report the trade-off between recall, candidate count and execution time for the tested configurations.

For the primary configuration, target development recall of at least 0.95 at Jaccard ≥ 0.80. Among configurations meeting that target, select the one with the lowest median end-to-end runtime.

If no configuration reaches the target, report this and select the configuration with the highest recall. Use runtime to break ties.

The 0.95 target is an engineering objective, not a guaranteed test result.

Final-test results must not be used to tune parameters. Any later tuning creates a new development cycle and requires a separate final evaluation.

## 19. Runtime and Memory Measurements

Compare the MinHash-LSH pipeline with exhaustive exact comparison on identical documents.

Measure:

- preprocessing and shingle construction
- signature construction
- index construction and candidate generation
- exact candidate verification
- total runtime
- peak resident memory
- temporary disk usage where applicable

The primary runtime will include preprocessing and all detection stages. Dataset generation and creation of the evaluation reference will be excluded.

Both approaches must receive the same treatment concerning input loading and caching. The timing boundaries will be documented.

Record the hardware, operating system, software versions and thread counts.

Use five MinHash seeds fixed before final evaluation. Perform three timing repetitions per seed and configuration.

Report the median runtime and its range. Report detection variability across seeds separately from timing variability.

No unrelated heavy workloads should run during measurements.

## 20. Uncertainty and Dependence

Report raw counts alongside percentages.

Results from different MinHash seeds will show the variability of the randomized method.

Variants from the same source are related observations. Pair counts must not be treated as fully independent samples.

Any confidence interval based on resampling must account for source families. If a suitable procedure is not implemented, report per-family results and seed variability without claiming a formal confidence interval.

## 21. Natural-Corpus Checks

The known natural WikiText pairs will be retained as qualitative test cases.

They will be reported separately from the controlled benchmark because they were already inspected during development.

Retrieval of these known pairs does not establish recall over the complete WikiText corpus.

Full-corpus runtime measurements may be used to study system behavior, but synthetic-benchmark accuracy must not be presented as measured accuracy on the full natural corpus.

## 22. Required Artifacts

The experiment must retain:

- benchmark configuration
- source-selection manifest
- original and generated documents
- generation prompts and metadata
- accepted and rejected generation records
- human-review records
- split assignments
- exact pairwise similarity scores
- benchmark checksums
- parameter-search results
- per-seed detection results
- timing and memory measurements
- software and hardware information

Generated data and results will be stored separately from the immutable WikiText source files.

## 23. Interpretation and Limitations

This benchmark evaluates lexical similarity and candidate retrieval.

It does not establish:

- semantic equivalence between documents
- the safety of deleting every detected document
- the prevalence of duplicates in real training corpora
- improvements in LLM quality or memorization
- performance on a real multi-node cluster

LLM-generated variants may contain generator-specific patterns. Natural examples provide a complementary check, but do not remove this limitation.

The final report will describe these limitations together with the measured benefits and failures.

## Reference

Lee, K., Ippolito, D., Nystrom, A., Zhang, C., Eck, D., Callison-Burch, C. and Carlini, N. (2022).
“Deduplicating Training Data Makes Language Models Better.”
Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics, Volume 1, pp. 8424–8445.

https://aclanthology.org/2022.acl-long.577/