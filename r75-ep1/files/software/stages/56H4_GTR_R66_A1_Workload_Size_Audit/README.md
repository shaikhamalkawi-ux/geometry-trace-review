# 56H4 — R66-A1 | Workload-size and deduplicated retrieval audit

**Status:** private retrospective research extension; R66 remains the author-review baseline. No manuscript, inherited scientific result, theorem, physical experiment, or source data was changed. Do not modify Hussein's original paper.

## Question and estimand
R66 compares the 36 frozen queries per parent both individually and as a deduplicated union. The present audit investigates the intermediate workload sizes k = 1, 2, 4, 8, 12, 18, 24, 36. These sizes and the uniform-subset design were selected for this audit after the R66 results were available, before running the new size-profile calculations. For each parent and policy, choose uniformly from the k-element subsets of the same 36 distinct frozen query identities. This is a transparent hypothetical workload, not a fitted model of engineering demand, a new measured workload, or a randomized experiment on a new source. It reuses the original, initial-state request sets without sequential recertification and assumes perfect parent-local row reuse. No row identities are recovered.

For an atom/class with count x_j and request frequency f_j among the 36 initial queries, the number of k-subsets that cover a member row is C(36,k)-C(36-f_j,k), with C(n,k)=0 for n<k. Linearity of expectation gives the exact expected union cardinality conditional on the counts: sum_j x_j [C(36,k)-C(36-f_j,k)]/C(36,k). The two methods use the same query subset. Their expected difference follows by subtracting the coverage coefficients. The R65/A3 integer count model is retained. Rational dual lower bounds on each signed integer numerator, rounded upward only on the integer numerator, imply certified outer bounds on each expectation and its difference. Floating optimization is only a candidate generator. The separate standard-library verifier reconstructs all query supports and constraints and checks the rational inequalities exactly. It verifies a feasible archived integer witness for every parent-policy case; a singleton identifies the expectation conditional on the frozen count model. Non-singleton bounds are conservative; they need not be sharp or physically attainable.

## Main findings
At the primary bridge tolerance, the pooled expected distinct-row reduction against the separate-window method is 32.4498% for k=1; 10.5479–10.5907% for k=4; 7.2177–7.3382% for k=8; and 2.4679–2.4868% for k=36. The primary bridge coupled expected union already reaches 80.750–80.752% of missing rows at k=4 and 87.678–87.683% at k=8. The 5% bridge policy reaches 92.572–92.574% of missing rows at k=4. The 5% jacket reduction likewise decreases from 40.6202% to 0.4866%. The primary jacket is a counterexample to interpreting the profile as universally decreasing: relative savings increase, but near-full retention means very few rows remain to be fetched. At k=36 the coupled union is 44 rows, compared with 93–96 for the separate control, out of 495 missing rows over 40 parents. All percentages are ratios of pooled expectations, not expectations of per-parent percentages. Leave-one-record-out ranges are descriptive sensitivity to the observed records, not confidence intervals.

## Verification
- 320 parent-policy cases from 160 distinct parents in 16 evaluation recordings.
- 2,560 parent-policy-workload-size cases; 15,360 exact rational bound checks.
- Coupled expected unions identified in 2,544/2,560 cases; separate expected unions in 2,389/2,560; differences in 2,384/2,560. Remaining results are certified outer bounds.
- 960 single-query exact sum checks and 960 full-workload crosschecks against A3.
- No independent replicate structures, no real workload distribution, no measured batch bytes, no optimal adaptive policy, no runtime or deployment claim. The 1% and 5% policies are numerical tolerances, not safety thresholds.
- R66 authoritative research ZIP passed all nine internal manifest entries. Loose PDF attachments differed in bytes; PyMuPDF exact extracted text and 72-dpi RGB render comparisons showed zero changed pages in main (28), supplement (78), and combined (106). Use ZIP members as authoritative for hashing. The cause of the binary differences was not established.
- Full historical raw replay and Pamy2 rights closure remain pending; R63 is unrecovered. Colab is unnecessary for this audit.

## Files and replay
`cohort_summary.csv` contains exact numerator totals, denominators, display values, and record-deletion sensitivity for every source/policy/size. `record_summary.csv` gives recording-level results. The four batch folders contain 2,560 parent bound rows and the rational certificates. `verification.json` records independently checked totals. `profile_solver.py` uses NumPy 2.3.5 and SciPy 1.17.0; `verify_profile.py` uses Python's standard library. Both read original ledger evidence from the pinned R65 archive and A3 certificate archive; the original R66 transfer contains both (A3 is nested inside its transfer companion). For verification without optimization, execute:

```
python verify_profile.py /path/to/56H4_GTR_R65_Research_and_Transfer_PRIVATE.zip /path/to/56H4_GTR_R65_A3_CacheAware_Union_Audit_PRIVATE.zip .
```

For fresh generation, run `bash run_all.sh R65.zip A3.zip fresh_results`. The first full solver attempt reached the execution time limit; four smaller deterministic batches completed successfully, followed by exact verification. A newly generated dual witness need not be byte-identical across solver versions; compare verified bounds and source identities. No public release is authorized. Preserve R66 unchanged; only integrate a short workload-size clarification if it materially improves the final paper.
