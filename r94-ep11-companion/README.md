# R94 research companion — figure assets and supplemental mathematical checks

This additive companion corresponds to the same locked R94 science and R90 receiver as the existing [public evidence deposit](../r94-evidence/README.md). The current private author-review manuscript has the title **Sharp Conditional Bounds and Selective Retrieval for Integral Queries on Compressed Engineering Trajectories**. Its latest editorial revision changes the abstract and conclusion only; no numerical result, theorem, threshold, figure data or receiver implementation is changed. The scientific evidence cited in the manuscript remains pinned at [7b69f2f](https://github.com/shaikhamalkawi-ux/geometry-trace-review/tree/7b69f2f1ae76697ad9e4978382f240d6206416b7/r94-evidence).

## Contribution-to-evidence index

| Statement / experimental component | Existing public evidence and scope |
|---|---|
| P1: sharp determinant-chain interval, vertex extrema | [R82 exact implementation](../r94-evidence/inputs/R82/ucsd_replay.py), [EP8 finite tests](../r94-evidence/tests/independent_proof_logic_checks.py), [EP5 checks](tests/ep5_independent_math_crosscheck.py) |
| P2: sharp two-cut localization | [R85 receiver](../r94-evidence/inputs/R85/wire_replay.py), [EP4 synthetic cases](tests/ep4_synthetic_checks.py), EP5 exact linear equality-constrained box tests; requires exact endpoints, independent continuous row regions, truthful and jointly feasible block totals |
| P3: realized inside-row minimum with complete search and common witness | [EP8 finite tests](../r94-evidence/tests/independent_proof_logic_checks.py), EP4 inside-only clipping; source-aware offline minimum, not an online performance guarantee |
| P4: authorized complement and one-sided extrema | [R80 proof and baseline](../r94-evidence/inputs/R80/baseline/THEOREM_AND_PROOF.md), [R82 replay](../r94-evidence/inputs/R82/ucsd_replay.py), both new-to-GitHub synthetic check files; shorter fully authorized side suffices for exact completion, not a general byte or verdict optimum |
| P5: common-set endpoint-source factorization | [EP8 finite tests](../r94-evidence/tests/independent_proof_logic_checks.py), EP4 one- and two-cut synthetic checks, EP5 pattern checks; same-side witnesses must share one actual row set; no polynomial frontier-size guarantee |
| Recorded workload and serialized comparisons | [R85 query ledger](../r94-evidence/inputs/R85/results/receiver_queries.csv), [batch ledger](../r94-evidence/inputs/R85/results/wire_batches.csv), [additional request sensitivity](../r94-evidence/inputs/R85/results/negotiation_sensitivity.csv), [R87 row-cache ledger](../r94-evidence/inputs/R87/cache/cache_trace_results.csv) |
| Consistency and verified admission reuse | [R90 receiver code](../r94-evidence/inputs/R90/code/checked_receiver.py), [cache](../r94-evidence/inputs/R90/code/verified_cache.py), [synthetic checks](../r94-evidence/inputs/R90/code/test_verified_cache.py), [timing summary](../r94-evidence/inputs/R90/results/timing_summary.csv) |
| Separate common-recorded-grid transfer | [R92 paired comparisons](../r94-evidence/inputs/R92/results/paired_comparison.csv), [R92 source grid lock](../r94-evidence/inputs/R92/source_grid_lock.csv); 260 underlying windows, not 520 independent trials |

These are links to implementations, finite checks and saved evidence, not a claim that the finite tests prove the propositions or reproduce all source-dependent experiments. The evaluated receiver uses sufficient completion, not a complete minimum-disclosure search for every query.

## Original vector illustrations

All six PDF assets below are exact bytes from the current manuscript's figure source package, unchanged from the preceding edition. They contain only project-generated schematics and plots of already deposited numerical inputs. The [plotting scripts and data](../r94-evidence/figures/README.md) remain unchanged. Figure numbering follows the current article, not the historical asset filenames.

| Article figure | Asset | Role |
|---|---|---|
| 1 | [Recorded verdict intervals](fig03_real_verdict_intervals.pdf) | Three UCSD examples; retrospective reference and initial attainable interval |
| 2 | [Conditional geometry](fig01_conditional_geometry.pdf) | Schematic row region, two boundary cuts, clipping and decision |
| 3 | [Selective disclosure](fig02_selective_disclosure.pdf) | Schematic completion and common-set patterns |
| 4 | [Payload boundary](fig04_payload_boundary.pdf) | Actual serialized application bytes, including adverse cold cases; not network performance |
| 5 | [Receiver cost](fig05_receiver_cost.pdf) | Two local CPU passes; hit-only and miss-only subsets |
| S1 | [Common recorded grid](figS01_common_grid.pdf) | Exact stride matching schematic and paired error-change magnitudes; no cross-channel interpolation |

## Run the checks

From the repository root, use ordinary Python with assertions enabled:

```sh
python r94-evidence/run_checks.py
python r94-ep11-companion/verify_companion.py
```

The first command verifies the existing 654-file manifest and rechecks the saved scientific ledgers, R90 synthetic tests, EP8 finite proof-logic checks and regenerated figure inputs. The second verifies this companion's file hashes and reruns the two additional previously archived synthetic suites. The EP5 script is byte-identical to the original; the EP4 script retains the complete finite synthetic code, with a new output statement in place of its private source-archive identity audit. Both numerical check dictionaries match their original archived QA results. See [test provenance](TEST_PROVENANCE.json). The EP4 pattern checks are dependent finite comparisons, not independent experimental trials. None is a new instrument measurement or mathematical proof.

The figure PDFs are pre-rendered vector assets, not new scientific results. The unpublished manuscript, private proof-review source archives, source-dependent private audit code, correspondence, rights-pending original measurements and reserved research branches are not deposited here. The same [rights boundary](../r75-ep1/files/LICENSE_STATUS.md) applies; no new licence or DOI is declared.
