# 56H4 GTR — R65-A3: cache-aware workload identification audit
2026-12-04 | PRIVATE RESEARCH ONLY | Active manuscript remains R65.

## Motivation and result
R65's external additive comparisons charge query-specific serialized traffic independently. A2 established that completing a parent once can be cheaper than repeating such requests. A3 asks a fairer question: how many distinct original rows would suffice if the *same frozen queries* were batched and repeated requests removed in both separate-window and coupled-window controls? This is a retrospective count-identification audit, not a new raw-data replay, measured network experiment, or adaptive controller. No new data, Colab or row identities were recovered.

## Count identification from archived ledgers
The pinned original source archive has SHA-256 `e7518e948d6b1d6133aa86ae03f19fa93698d95534acc266062acb904684ef1f`. E1 and E2 have 16 test recordings, 160 distinct parent segments, two numerical policies, 320 parent-policy instances and 11,520 dependent queries. Epsilon is strictly positive; the native grid is sample index. Both endpoints are retained. In the original `parent_copy`, every non-knot row has a nondegenerate absolute-gap interval (upper strictly larger than lower); squaring a nonnegative interval preserves this property. Threshold uncertainty is a subset of the same missing rows. The last row is excluded from the left-sample quadrature and is retained anyway.

Each parent has the frozen five overlapping half-windows and two additional nested pairs. Split the native index into eight disjoint half-open atoms at all query endpoints. In atom j let e_j count missing rows uncertain for threshold exceedance, v_j count all other missing rows. Use nonnegative integer counts, capacity e_j+v_j <= atom length (subtract one for retained first endpoint), and sum(e_j+v_j)=N-K. For unresolved absolute/squared comparisons, the archived request count is the sum of e_j+v_j over its active support; for unresolved exceedance comparisons it is the sum of e_j. The separate support is the window union; the coupled support is where signed duration coefficients are nonzero. Initially decided queries request no rows and impose no constraint on the latent support count. Support incidence is constant within each atom, including integer-floor endpoint placement. Exceedance uses the same held-parent threshold throughout its queries. These statements are derived directly from the frozen E1/E2 `external_transfer.py` and `query_math.py`.

For a pre-known workload, the union of frozen requests is represented by a binary objective vector over e_j,v_j: a row is included if its class belongs to at least one unresolved query's support. The two union vectors are componentwise nested (coupled <= separate), so their difference counts rows requested only by the separate control. Minimize and maximize each of the three objectives over the count constraints. The solver supplies candidate primal/dual certificates, not the proof itself. For integer objective c, integer witness x and rational multipliers y (equalities), z<=0 (capacity inequalities), check Ax=B, Cx<=D, x>=0, A^T y+C^T z<=c. The integer minimum is at least ceil(B^T y+D^T z); equality with a feasible integer witness proves the optimum for the count model. Apply to -c for the upper endpoint. A separate standard-library script reconstructs the support matrices from the ledgers, verifies each witness and rational certificate with exact arithmetic, and recomputes the central aggregate values. It uses no optimization library. A feasible count assignment need not correspond to a physically realizable original signal; therefore non-singleton ranges are guaranteed outer bounds on the actual count, sharp only for this aggregate count model. Singleton ranges identify the actual union cardinality conditional on the frozen ledger contract. They do not identify individual rows.

## Primary results and sensitivity
| Source | Policy | Missing rows | Coupled repeated row requests | Coupled distinct union | Separate distinct union | Coupled distinct-row reduction vs separate |
|---|---|---:|---:|---:|---:|---:|
| UPC Jacket | 1% | 495 | 78 | 44 | 93–96 | 52.69–54.17% |
| UPC Jacket | 5% | 13,974 | 206,923 | 13,906 | 13,974 | 0.49% |
| Hell Bridge | 1% | 47,400 | 764,537 | 45,211 | 46,355–46,364 | 2.47–2.49% |
| Hell Bridge | 5% | 92,755 | 1,838,780 | 92,458 | 92,755 | 0.32% |

The coupled union is identified in 320/320 parent-policy instances. Separate union and the difference are identified in 317/320; the remaining three have certified bounds. The coupled and separate unions are necessarily equal in 297/320, including 37 instances with no separate request. Among the 283 instances with some separate request, they coincide in 260, and the coupled union is strictly smaller in 23. In the primary bridge cohort, 101 of 114 instances needing coupled disclosure request every missing row in the frozen union; at sensitivity, 119/120. Primary UPC has near-full retention and very small absolute request counts. Thus the reported independent-query byte savings cannot be interpreted as equal savings against a deduplicated control. The bridge primary comparison of 31.74% independent-query bytes and 2.47–2.49% distinct rows under batch reuse has different estimands; do NOT call this a measured decrease in byte savings. The absolute row reductions are 49–52, 68, 1,144–1,153 and 297, respectively, in the order above.

## Conditional batch packet upper bounds
For U distinct rows, a parent-scoped union request/response could use the existing two 82-byte headers and 24 total bytes per row (4-byte requested index, 20-byte response with index and two binary64 coordinates). The original packer chooses the smaller of raw and GZIP9. Hence 164+24U if U>0, zero otherwise, is a raw-format size cap, conditional on a valid authenticated parent-level union scope and the same trust/authorization contract. The union protocol is not implemented or measured here; metadata necessary to communicate an unknown workload, extra framing, latency, source I/O, common base and storage are excluded. Relative to the previously observed *no-cache coupled* packet totals, the caps are:
| Source | Policy | No-cache bytes | Batch cap bytes | Conditional saving at least |
|---|---|---:|---:|---:|
| UPC Jacket | 1% | 3,184 | 1,876 | 41.08% |
| UPC Jacket | 5% | 3,089,582 | 340,304 | 88.99% |
| Hell Bridge | 1% | 15,404,181 | 1,103,760 | 92.83% |
| Hell Bridge | 5% | 36,209,756 | 2,238,672 | 93.82% |

This is not a measured batch comparison versus a separate-window batch. An online cache-aware strategy that recomputes intervals after each response may need fewer rows, and a trusted direct ternary answer may cost less when row evidence is not needed. The fixed union is sufficient, not minimum for all queries jointly. No per-row identity, exact GZIP packet sizes, network traffic or realized engineering workflow can be inferred from counts. Primary and sensitivity policies remain separate; neither is a physical safety tolerance.

## Scientific decision
KEEP A3 as result-bearing retrospective companion, with explicit negative workload result. KEEP R65 locked and its separate-vs-coupled results unchanged; see `Candidate_Manuscript_Insertion.md` for a bounded proposed disclosure to integrate in a later version. HOLD actual online re-certification, optimized joint disclosure, measured batched packet cost, any claims of field deployment, new data, or a new manuscript until appropriate source access and approval. No new mathematical theorem added. The prior R63 original package remains unrecovered; Pamy2 dataset-specific license remains HOLD; do not redistribute original data. No author/journal approvals assumed. No change to Hussein's original paper. Do not restart Colab.

## Reproduce and verify
Dependencies for solving: Python 3.10+, numpy (tested 2.3.5; actual recorded version in audit.json) and scipy (tested 1.17.0; actual recorded version in audit.json). Verification: Python 3.10+ standard library only.
```
python audit_cache.py /path/to/56H4_GTR_R65_Research_and_Transfer_PRIVATE.zip fresh_results
python verify_cache.py /path/to/56H4_GTR_R65_Research_and_Transfer_PRIVATE.zip fresh_results > fresh_results/independent_verification.json
```
The six output files were byte-identical in a fresh-directory replay on the same environment. 59 original manifest entries verified. All 1,920 exact primal/dual extremum certificates verified independently (320 × three objectives × two directions). `results/` includes full proofs, parent/cohort/record summaries, input hashes and the independent report. No new numerical results are assigned to R65 itself.

Original R65: PRIVATE_INPUT_LOCATOR_REMOVED
Project folder: PRIVATE_INPUT_LOCATOR_REMOVED
