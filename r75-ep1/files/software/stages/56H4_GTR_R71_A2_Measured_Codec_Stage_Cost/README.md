# 56H4 — R71-A2: measured lossless codec stages (PRIVATE)
Active paper: Query-Specific Geometry Certificates for Compressed Robotic and Mechanical Trajectories: Exact Native-Time Verification and Progressive Engineering Review.

Seven existing records, 237,325 source rows, 120 parent-policy instances, 4,320 query comparisons, 5,520 alternative workloads, same source-bound raw frame bodies and byte decisions as R71-A1. No source, tolerance, query or representation change. Actual compression/decompression measurements on 11,118 distinct bodies within parents, five profiles, three rotated repeats; 166,770 verified selected frame roundtrips. All three prior byte ledgers reproduced byte-identically. See frozen PROTOCOL.md and results/QA.json. The separate pandas audit verifies 2,108,475 predicates over timings and accounting. It is not a second independent timing measurement.

## Main results (decimal MB, seconds)
| Profile | Direct MB | Selected MB | Direct codec stages (s) | Gate, cold held quote (s) | Gate, preencoded held (s) |
|---|---:|---:|---:|---:|---:|
| Gzip-9 | 94.432041 | 90.303323 | 5.486075 | 18.635043 | 5.461931 |
| Zstandard-3 | 88.840349 | 84.836228 | 1.756054 | 3.441313 | 1.751279 |
| Zstandard-9 | 90.767403 | 86.768053 | 5.781503 | 14.261639 | 5.776517 |
| LZ4 | 126.962502 | 122.633562 | 0.618593 | 1.458155 | 0.616230 |
| Adaptive | 88.767508 | 84.695731 | 12.224991 | 36.637346 | 12.230032 |
Adaptive vs matched Zstandard-3 gate saves 140,497 B (0.16561% of Zstd3 selected bytes) but adds 33.196034 s in the cold-quote codec-stage sum. Its serial codec+payload model crossing is 0.033859 Mbit/s (three repeat-specific crossings 0.032851–0.033631); preencoded-held crossing 0.107262 Mbit/s. These numbers are conditional arithmetic, not measured network throughput. The direct Zstd3 baseline is smaller than the Gzip9 gate, demonstrating the danger of mismatched codecs. Zstd3 is a practical fixed trade-off in this aggregate; LZ4 is faster but larger. No universally optimal codec or physical latency advantage inferred. No positive jacket byte savings. No independence of alternative workloads. Timing results are sum of individual stage medians, not an observed session; repeat-specific totals are not confidence intervals. Raw body generation, representations, query/index planning, extra control, memory/cache policy, source acquisition and transport not measured here. Do NOT add these sums mechanically to R71 source timings (overlapping stages). Preencoded held is conditional accounting, not newly executed caching. Adaptive encodes all four compressed candidates; exact quote costs charged to both possible arms. No new TCP experiment, QPET/Safeguards comparison or field validation.

## Reproduction
Install Python 3, numpy, pandas, python-lz4, libzstd (recorded in QA). Obtain the source files using nested R69-A1 source locks. Same filenames as R71-A1. Use assertions enabled and fresh output directories:
```
python run.py --a1 evidence/56H4_GTR_R71_A1_Matched_Lossless_Codec_Audit_PRIVATE.zip --bridge-dir /path/to/bridge --upc-dir /path/to/jacket --pamy-dir /path/to/pamy --out replay
python aggregate.py replay results_replayed
python audit.py replay results_replayed
```
For audit of frozen timing observations without raw-data access, extract the nested A1 archive's results/frame_ledger.csv and results/workload_ledger.csv into a directory `frozen/replay/`, copy packaged results/frame_timings.csv to `frozen/`, then run `python aggregate.py frozen regenerated` and `python audit.py frozen regenerated`. Timing observations themselves will vary on rerun; byte ledgers are deterministic with matching versions. No raw third-party data newly redistributed. Private author-review only; Pamy2 license, R60/R63 recovery, competitor execution and author/repository approvals remain open.
