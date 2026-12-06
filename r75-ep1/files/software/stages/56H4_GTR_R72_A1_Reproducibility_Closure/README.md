# 56H4 GTR R72-A1 — private reproducibility closure

Active manuscript remains **R72**, unchanged. This is an audit/transfer capsule, not a new manuscript or a new scientific result. It contains the original R71-A2 evidence archive and a unified verifier for frozen timing accounting, the R72 archive lineage, and the six source-file identities. No new raw data are distributed. Keep private pending rights and author approvals.

## Executed on 2026-12-05
- Full R72 archive SHA-256 pinned in `reproduce.py`. CRC and nested manifests: 50 unique ZIP archives (including R72), 46 manifest files, 1,007 local manifest entries matched. The additional 20 entries in the R61 manifest copy were verified by equality to the authoritative manifest in the hash-pinned R61 archive, whose entries were also verified; they are not 20 additional distinct files.
- Six admitted source files supplying seven service recordings: exact sizes and SHA-256 matched the existing source locks (247,515,580 bytes). `source_lock.json` provides the original acquired identities and private Drive links. This is not validation of every original publisher container or the full project source history.
- Frozen timing replay regenerated 110,400 workload/profile/repeat rows and 260 summary groups. Four outputs were byte-identical to the archived originals. Separate pandas arithmetic audit passed all 2,108,475 predicates using 166,770 existing timing observations. These are reproduced calculations, not new timing measurements or new scientific observations.
- Separate source-bound codec replay logged PASS for three Bridge recordings and the healthy Jacket recording (80 parent-policy instances, 3,680 workloads). It was stopped by the runtime time limit before completion. No assertion failure was logged before stopping. The final full raw-replay ledgers were not produced; three recordings remain unverified by this new execution. See `verification/raw_replay_partial.log`.
- `reproduce.py` was tested end-to-end in frozen audit mode with `--r72` and `--inputs`, producing `verification/QA.json`. The optional complete `--raw` branch is a launcher for the preserved R71-A1 program, not a newly tested complete execution or a resumable runner.

## Run locally (no Colab required)
Use Python 3.11+ with assertions enabled, numpy and pandas (versions used in this audit in `verification/environment.json`). Extract this ZIP. In its root, execute:

```
python reproduce.py --out audit_run
```

This verifies the bundled codec evidence and recomputes frozen accounting. To verify the entire historical R72 lineage, supply the unchanged original R72 archive:

```
python reproduce.py --out lineage_audit --r72 /path/to/56H4_GTR_R72_Research_and_Transfer_PRIVATE.zip
```

For source-file identity verification, additionally provide `--inputs /path/to/inputs`, with all six files placed at the relative paths specified in `source_lock.json`. Use the exact acquired bytes and distinguish the two original CSVs by their locked local names. The `--raw` flag launches the full preserved byte replay; requires those inputs plus python-lz4 and native libzstd (see nested evidence protocol). Allow adequate execution time. Every run requires a new output directory. Frozen calculations can reproduce exactly; fresh timings need not. No uploads or downloads are performed by the verifier.

## Open gates
Direct execution of QPET/Compression Safeguards not completed; public Pamy2 redistribution rights still HOLD; R60/R63 historical recovery and author/repository decisions remain open. Keep R72 frozen and preserve its claim boundaries. No new theoretical development or numerical result is authorized by this capsule.
