# Conditional geometry certificates — reproducibility companion

This research companion extends the historical Geometry Trace Review repository with the numerical evidence underlying the current conditional integral-query study. The scientific baseline is R94; the receiver implementation is R90. The associated article is **Sharp Conditional Bounds and Selective Retrieval for Integral Queries on Compressed Engineering Trajectories**. The paper itself remains under author review. This directory is a selected, independently checkable public extract, not a complete copy of the original private research releases.

## Run the checks

Python 3 with assertions enabled (do not use `-O`), standard library only for the checks below. Download this directory as part of a repository ZIP or clone the repository; no original measurement files are needed for the saved-ledger and synthetic checks.

```sh
cd r94-evidence
python run_checks.py
```

The runner checks the public manifest, reruns `verify_capsule.py` (exact fractional arithmetic and saved-ledger reconciliation), R90 synthetic receiver/cache tests, and the independent finite mathematical checker; it also rebuilds figure inputs from the verified ledgers. It compares actual output with included expected records. The tests are not new instrument measurements, a general theorem proof, a fresh timing measurement, or independent human review.

## Contribution-to-evidence map

| Research contribution | Code and evidence |
|---|---|
| Exact vertex extrema, two-cut bounds, and integral decisions | [R82](inputs/R82), [R83](inputs/R83), [R85](inputs/R85), [proof-logic tests](tests/independent_proof_logic_checks.py) |
| Offline realized disclosure and common-set witnesses | [R80](inputs/R80), [R84](inputs/R84), [proof-logic tests](tests/independent_proof_logic_checks.py) |
| Exact three-way decision example | [standalone HTML](inputs/R82/Engineer_Review_Exact.html), [decision script](inputs/R82/review_decision.js) |
| Five-scope empirical evaluation and exact serialized costs | [R82](inputs/R82), [EPFL scope](inputs/R82DEV1), [ETH](inputs/R83), [R85](inputs/R85/results) |
| Persistent original-row cache | [R87](inputs/R87/cache) |
| Continuous feasibility guard, contradictory and incomplete evidence | [R88](inputs/R88), including synthetic fixtures |
| Full-workload replay and measured local receiver cost | [R89](inputs/R89) |
| Identity-bound verified-admission cache and its negative controls | [R90](inputs/R90), including unchanged test code and exact saved evidence |
| Exact common recorded grid and row-count sensitivities | [R92](inputs/R92) |
| Current six deterministic figures | [figure scripts, data and instructions](figures/README.md) |
| Earlier limited external-coordinate pilots | [R81DEV1](inputs/R81DEV1), [R81DEV2](inputs/R81DEV2); separate scope, not pooled |

## Recorded findings and boundaries

The fixed five-scope workload comprises 1,012 dependent queries, initially 764 compatible, 160 incompatible and 88 unresolved. All 88 are completed exactly (final 820/192). In the specified zlib comparison the certificate wins 48/84 cold batches and 84/84 primary shared-archive batches (83/84 when charging the additional request). The original data are recorded-coordinate evidence, not physical safety or calibrated work. R90 saves 29.18% and 30.63% summed local CPU against the same implementation without reuse, with adverse miss-only costs retained. A feasible but false total can pass the consistency guard: numerical feasibility does not establish source authenticity. The R92 modes share 260 original query windows, not 520 independent experiments; cold row counts favor direct retrieval in all 26 cases. R84 finds no improvement in 631 tested contrasts. These distinct workloads must not be pooled. The 5% criterion is research-defined. The realized minimum-disclosure search is source-aware and offline; the tested shorter-authorized-side rule is sufficient rather than universally optimal.

## Reproduction levels and source access

`SOURCE_MEMBER_REGISTER.json` records byte-identical selected original members. `provenance/parent_archives.json` records the original complete archive identities; `provenance/public_file_lineage.json` identifies the original members and public byte hashes, and `provenance/metadata_redactions.json` records private location identifier redactions only. The original archive checksums in `provenance/original_manifests/` describe the entire original releases, not this selected extract. Verify this tree using the public `SHA256SUMS.txt` instead. Some raw replay programs require the exact original release ZIPs, original source files, and original runtime dependencies. Obtain these separately with applicable permission; selected extracts or repacked ZIPs are not substitutes for the immutable original archive hashes. Full raw-source replay and new timing runs are outside the standalone runner. See the original scientific protocols, source locks, and [source attribution](SOURCE_ACCESS.md).

## Rights and scope

This deposit contains selected project-generated research code, derived numerical ledgers, hashes, scientific protocols and synthetic fixtures. It excludes original third-party measurement arrays and retained-coordinate payloads, unpublished manuscripts, personal correspondence, private author/editorial reviews, third-party executable dependencies and research branches whose publication/related-project permissions remain unresolved. Public access does not grant a new software licence, copyright assignment, or a DOI. The repository's historical [rights boundary](../r75-ep1/files/LICENSE_STATUS.md) remains in force. Do not infer permission to redistribute original sources from this companion; cite their providers and respect their terms. The author-side evidence remains separately preserved. The use of AI-assisted research code, mathematical checks and drafting does not constitute independent human review.
