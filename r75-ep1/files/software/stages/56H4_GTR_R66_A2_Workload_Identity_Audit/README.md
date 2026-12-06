# 56H4 — R66-A2 | Distribution-free workload saturation and source-side planning

**Decision:** retain R66 as the manuscript baseline. A2 is a private retrospective research extension; it does not edit the paper, add a manuscript theorem, or alter Hussein's original work. A1 remains an explicitly hypothetical uniform-subset expectation; A2 does not replace it.

## Estimand and derivation
For a given parent-policy case, each of the 36 distinct frozen initial-state queries has a fixed request mask over 16 atom/classes (8 time atoms, threshold-uncertain versus other missing rows). Let `x` be the nonnegative integer class-count vector constrained by the archived ledger and capacities. The union mask for a workload `S` is the bitwise OR of the individual masks. Its distinct-row count is `c(S)^T x`. Define `W_k(x) = max_{|S|=k} c(S)^T x`. This is a maximum over query identities, not an expectation, and assumes perfect parent-local reuse without sequential recertification.

A dynamic program records the minimum number of distinct query identities needed to attain each union mask. Repeated masks are redundant for this minimum. Every mask reachable with at most k queries is contained in the union of some k distinct queries (pad with unused identities). Nonnegative counts imply that the maximum over at-most-k masks equals the exact-k maximum. For each reachable mask, the count constraints give a rationally certified lower and upper cardinality bound. Taking the maximum of the lower bounds and of the upper bounds bounds the actual `W_k(x)` for every feasible `x`. A common shortcut is `W_1 <= W_k <= W_36`; if the archived largest single request equals both verified full-union endpoints, the entire curve is identified without optimization. Lower/upper rational duals are checked using exact fractions; a floating LP solver is only a certificate generator. No enumeration of all 36 choose k subsets is required. Neither the atom counts nor actual row identities are reconstructed uniquely in general.

## Results
- 320 parent-policy cases, 160 distinct parents, 16 evaluation recordings, 11,520 archived comparisons. All 320 cases have positive missing-row count.
- 640 method-parent cases x 36 sizes = 23,040 maxima/intervals. 22,935 are singleton; all 11,520 coupled maxima are identified, 105 separate-window maxima retain bounds. 28,655 reachable union masks across method-parent cases. 1,280 inherited and 150 new rational dual bounds verified. Independent inherited A3 verifier rechecks its original 1,920 extremum proofs; A2 verification uses reverse DP processing order and no optimization. The verifier shares source reconstruction code with generation; it is not a separately implemented independent verifier for A2.
- Coupled worst-case workload saturates its full 36-query union cardinality by one query in 312/320 cases, by two in the remaining 8/320. This is a parent-specific maximizing choice, not a common pair across recordings.
- In 260/320 cases there exists a single query whose fixed request set includes every missing row. All other cases have a full-union count strictly below the missing total. This concerns the frozen request protocol, not an information-theoretic lower bound on all possible protocols.
- Primary bridge: 45,012/47,400 missing rows (94.962%) in the sum of parent-specific single-query maxima; 45,211/47,400 (95.382%) with two or more. This contrasts with the A1 uniform-single-query expected 21,237.139/47,400 (44.804%). Sensitivity bridge: 92,458/92,755 (99.680%) already at one query. Primary jacket: 44/495 (8.889%) already at one query; sensitivity jacket: 13,865/13,974 (99.220%) at one and 13,906/13,974 (99.513%) at two.
- Primary bridge nested window pairs (including the three metrics): 337/720 full-missing requests (46.806%); other window pairs: 154/3,600 (4.278%). This is descriptive over dependent queries. Do not treat query family alone as a deterministic classifier; some other window pairs also request every missing row. Unequal durations need not cancel on overlap.

## Executable planning gate
`query_plan.py` uses the verified ledger counts of the initial request masks and full union. For a selected workload, known subset-mask counts give lower bounds, known superset-mask counts and the sum of selected request counts give upper bounds. Gate: upper zero -> NO_ROWS_REQUIRED; upper < missing total -> SELECTIVE_ROWS_CERTIFIED; lower = missing total -> ALL_MISSING_ROWS_REQUIRED; otherwise HOLD_COMPARE_COSTS. It does not infer an operationally optimal transfer choice, a minimal sufficient disclosure, or a byte saving: it identifies fixed-request row-count alternatives. It assumes counts are already available at the source; obtaining, authenticating and transmitting metadata and decisions may add costs.

Tests: 11,520 exact single-query bounds, 320 exact full unions, 320 empty workloads, 201,600 pair-workload witness containment checks, of which 179,009 have singleton bounds. 194,407 of the pair cases have a definite gate (96.432%): no rows 54,894; selective 81,240; all missing 58,273; HOLD 7,193. These are combinatorial test cases, not independent measurements. The pair witness check uses feasible archived count vectors, not recovered row identities; the subset/superset inequalities establish the bounds for every feasible vector.

## Reproduction
Pinned inputs: R65 `e7518e948d6b1d6133aa86ae03f19fa93698d95534acc266062acb904684ef1f`, A3 `9620f791f2f3c192aa9b3152cc7e4e0d499e9a65cd2281769b7913057b81d90a`. Both are preserved in the prior R66/A1 transfer lineage. Standard-library verification:

```
python audit_worst_case.py R65.zip A3.zip . --verify
python query_plan.py R65.zip A3.zip --self-test
```
Fresh generation: omit `--verify` and use a new output directory (requires SciPy). Solver version may produce different valid dual witnesses. Example of a fixed selected workload:

```
python query_plan.py R65.zip A3.zip --source 'Hell Bridge' --record MVS_P1_DS1_SM_Y_01 --policy primary_1pct --parent 0 --queries abs:0-1 square:first-full
```

No new Colab, raw-source replay, field experiment, network measurement, external license confirmation, public redistribution, or submission was performed. R63 and Pamy2 source-specific licensing remain unresolved. Preserve the existing source and author approvals. Project destination: PRIVATE_INPUT_LOCATOR_REMOVED
