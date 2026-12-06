# 56H4 GTR R72-A2 — complete source-bound replay closure (private)

Active scientific manuscript: **R72, unchanged**, “Query-Specific Geometry Certificates for Compressed Robotic and Mechanical Trajectories: Exact Native-Time Verification and Progressive Engineering Review.” Original R72 research ZIP SHA-256: `6954d4671b260896841499f54954c927c901c3ba85bd1aa30ec3fb30b8cab3b3`.

## Newly executed on 2026-12-05
R72-A1's partial codec replay (4 of 7 recordings) has been completed by a fresh, record-isolated replay of **all seven**. Each record ran using the frozen R71-A1 and R69-A1 calculation/serialization functions. The wrapper alters only record selection and corresponding source/cardinality guards; it retains original mathematical, decoding, identity, and byte comparison assertions. All six acquired source files were matched by byte length and SHA-256, covering three admitted bridge records, two Jacket CSVs, and two Pamy2 segments. No numerical setting or source admission was changed. In particular, Pamy2 uses the fresh R68-A4 representation, not a recovered R60 representation.

All seven source-bound record replays passed: 237,325 source rows, 120 parent-policy instances, 4,320 original query comparisons, 5,520 workload alternatives, 27,600 workload/profile rows, 23,688 message occurrences, 11,118 distinct message bodies within parents, 55,590 lossless codec round trips, and 115,920 comparisons of original workload fields. Five merged ledgers and two regenerated summaries matched the original archived files byte-for-byte. `reproduced/` contains the newly generated matching CSV outputs, while `verification/QA.json` contains per-record and merged hashes; `record_logs/` preserves execution logs. `verification/checkpoint_replay.log` records a second execution using the completed checkpoints: all seven checkpoint ledgers were revalidated against frozen outputs, and merge/aggregation again passed. No fresh timing values were generated. This supplements, rather than replaces, R72-A1's frozen timing arithmetic audit and original archive-lineage verification.

## Reproduce
The included previous A1 capsule is pinned by hash and contains the nested, unchanged codec evidence; raw data are NOT bundled. Obtain the six existing acquired input files using `source_lock.json`, preserve its exact local names and directory layout, and retain private access controls. Bridge partitions and Pamy2 extracted batches are admitted sources, not complete publisher containers. Python 3.11+ with assertions enabled, NumPy, pandas, python-lz4, and a native libzstd are required. The executed versions were Python 3.13.5, NumPy 2.3.5, lz4 4.4.5 and libzstd 1.5.7; compression-library changes may alter bytes. See prior A1 for dependency and provenance details.

From the extracted A2 folder:

```
python replay_records.py --a1 evidence/56H4_GTR_R72_A1_Reproducibility_Closure_PRIVATE.zip --inputs /path/to/inputs --work replay --workers 2
```

Use `--records 5 6 7` to run selected records. Rerun without `--records` to complete and merge all seven. A record's PASS checkpoint is written only after execution and exact ledger comparison. Repeated execution rechecks checkpoint ledgers before merging. Interrupted outputs without PASS are preserved in attempt folders and rerun. Use a new work directory to force fresh computation. The original timing audit is separately runnable from the enclosed A1 capsule with its `reproduce.py`.

## Claim and release boundary
This is a private reproducibility closure for the seven service records, not a new manuscript, fresh timing experiment, complete industrial validation, or recovery of all historical project data. No Pamy2 redistribution rights are inferred. Do not publicly deposit private archives until source rights and author approvals are resolved. QPET and Compression Safeguards executable comparisons remain HOLD; historical R60/R63 remain unrecovered; final publication/repository decisions remain author-controlled. No raw measurement files are redistributed. Do not rerun Colab merely to repeat this completed codec replay.
