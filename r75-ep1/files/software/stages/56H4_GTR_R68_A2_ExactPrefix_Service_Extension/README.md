# 56H4 — GTR R68-A2: exact-prefix service extension and evidence-contract routing (private research)

## Research decision
KEEP the exact prefix completion implementation as a reproducible engineering extension. HOLD a latency-superiority claim for the hybrid router. HOLD incorporation into the publication manuscript pending a focused editorial assessment. R68 remains unchanged; this is neither a new mathematical theorem nor a field/network deployment.

## Frozen design and sources
Use the same 36 additive comparisons, 10 parents, 1% and 5% numerical policies, and inherited calibration in R64-E2/R68. Select the A1 record and the next two archived records in the frozen ledger order, not according to measured performance:
- A1 development/replay record: `MVS_P1_DS1_SM_Y_01`
- Additional service test records: `MVS_P1_DS1_SM_Z_01`, `MVS_P1_DS2_SM_Y_01`
Each uses the first 10,001 native samples of AG01/y and AG02/y. These are three recordings from **one** bridge; the two additional records were already part of the R64-E2 mathematical evaluation, but not A1's service test. They are not a new independent apparatus or prospective validation.

Source: Hell Bridge Test Arena, DOI 10.5281/zenodo.14632942, CC BY 4.0 (inherited verified source record). Raw partitions are excluded from this package. The two exact existing batch inputs are:
- `part_7e7841f25660010d605631c5_batch00001.zip` — PRIVATE_INPUT_LOCATOR_REMOVED — SHA-256 `623ad7bffc371720d6e4e04b0054b9aa0eb981653259a0eca23c32547b02a853`
- `part_7e7841f25660010d605631c5_batch00002.zip` — PRIVATE_INPUT_LOCATOR_REMOVED — SHA-256 `209f4823cf70712a5eebdc6fe9382d45304dd078969ceafa3cb31b72be2779c2`
Both full batch SHA-256/MD5, six selected NPY member hashes, six prefix hashes, three paired signal hashes, 60 archived parent identities and 2,160 query comparisons were checked before use. Original full HDF5 was not downloaded or rehashed in A2. No new source calibration or arbitrary decision threshold.

## Methods and cost contract
Uniform native time only. For each metric, store exact integer prefix sums of the original lower and upper bounds from the held representation. For retrieved distinct indices, build prefix sums of corrections to both bounds. Use binary search for corrected interval sums. Separate-window bounds use two sums; coupled bounds partition at the four window endpoints and sum the constant-coefficient sections with the proper sign. Both implementations must agree exactly with the original interval scan. This is an implementation of the existing arithmetic, not a new scientific guarantee. Do not use this particular unweighted implementation for irregular native times without appropriate weighting.

Each of 20 parent-policy cases per recording has 36 singleton workloads, nine consecutive nonoverlapping groups of four, and one complete 36-query workload. For each, compare six products/implementations in randomized order, two repetitions, empty additional-row cache, persistent localhost TCP, identical binary framing and lossless raw-or-gzip selection. Repetitions and workloads are dependent computational observations.
- `full`: all missing rows, exact prefix completion.
- `separate_prefix`: separate-window row union, corrected prefix completion.
- `coupled_scan`: original coupled bound scan; uses the same new integer decoding as all row products.
- `coupled_prefix`: same coupled row union and exact corrected prefixes.
- `hybrid`: choose full prefix completion only if the coupled request set equals the entire nonempty missing set; otherwise choose coupled-prefix completion. This is an evidence-preserving routing decision, not a fitted or claimed optimal latency policy. It does not increase requested rows compared with coupled. No adaptive re-certification after each request.
- `trusted_answer`: if the evidence contract permits reliance on the source rather than raw-row evidence, request only unresolved labels from a trusted indexed source; reuse initially certified labels. This returns a different evidence product, so it is not a same-evidence competitor.

All row payloads were sent and received and verified byte for byte against the original values; completed labels were verified against the archived truth. `measured_total_ms` includes per-workload union, routing, sorting, encoding, actual socket round trip and client verification, excludes common held representation construction, query-set planning, source/index creation, connection setup, and audit checks. Application frame bytes are not physical TCP/IP traffic. No WAN delay, concurrent clients, production security, industrial availability or amortized deployment claim. Parent and plan setup diagnostics are separately logged; the interval-prefix setup timer also includes common transform preparation (including truth material used for audit), so it is not an isolated client-only setup cost. The source-side trusted-answer index and row-plan availability are explicit prerequisites.

## Results: two additional recordings only
The two additional records produce 22,080 timed trials and 51,840 verified query completions. The third (A1) record is separately replayed; the full A2 totals are 33,120 trials and 77,760 completions. There were zero arithmetic mismatches. The 1,000 synthetic interval cases (2,000 comparisons) use the same seed in all three runs and must not be counted as 6,000 distinct checks.

### Primary 1% policy: aggregate actual application bytes, summing one repeat per distinct workload
| Query count | Full | Separate prefix | Coupled prefix / scan / hybrid | Coupled vs separate saving |
|---:|---:|---:|---:|---:|
|1|4,516,596|2,854,523|1,781,026|37.6069%|
|4|1,129,149|921,898|782,844|15.0834%|
|36|125,461|121,812|121,812|0%|

### Warm local median total time, milliseconds (pooling both repeats, two additional records)
|Policy|Queries|Full|Separate prefix|Coupled scan|Coupled prefix|Hybrid|Trusted answer|
|---|---:|---:|---:|---:|---:|---:|---:|
|1%|1|1.212|0.812|0.531|0.468|0.472|0.114|
|1%|4|1.223|1.036|1.321|0.921|0.936|0.138|
|1%|36|1.476|1.539|5.684|1.529|1.516|0.192|
|5%|1|2.523|1.986|1.401|1.376|1.374|0.145|
|5%|4|2.525|2.504|2.905|2.445|2.405|0.161|
|5%|36|2.776|3.392|8.813|3.341|3.026|0.241|

Coupled-prefix reduction of pooled median vs coupled-scan at 36 queries: 73.10% (1%), 62.09% (5%). At 1% the coupled byte reduction disappears for all 36 requests; the 5% byte reduction likewise disappears. The full control remains faster in pooled median at 36 queries in both policies. Both new records individually show the 36-query prefix speedup, but not general superiority. The hybrid routes 444/1,840 distinct workloads in the two additional recordings to full completion and has exactly equal application bytes to the fixed coupled row product in all tested workloads. Hybrid gives no consistent median improvement over the already optimized coupled-prefix implementation; it was faster in 49.43% of paired repeats. KEEP the evidence-contract selector as an optional implementation, not a latency claim; retain the optimized fixed methods as controls. Trusted answers are fastest in these pooled medians but omit source rows. No arbitrary weighting of latency versus bytes was used.

## Verification and replay
`audit.json` records independent ledger/accounting checks. `cohort_summary.csv` separates additional records, A1 record and all records. All 5,520 matched workload-repeat groups have identical coupled-scan, coupled-prefix and hybrid application byte totals and row counts. 24 original A1 summary records match the new equivalent control/row-product byte totals, row totals and answer counts. Exact original bound scans independently check 22,517 completed intervals, and 4,320 initial intervals were compared with original arithmetic. These are checks, not separate physical experiments. New measured times need not reproduce bitwise.

Run in Python 3.13.5 / NumPy 2.3.5, with assertions enabled and fresh output directories:
```
python code/service_extension.py --batch-dir /path/to/batches --evidence evidence --record MVS_P1_DS1_SM_Y_01 --out replay_Y --repeats 2
python code/service_extension.py --batch-dir /path/to/batches --evidence evidence --record MVS_P1_DS1_SM_Z_01 --out replay_Z --repeats 2
python code/service_extension.py --batch-dir /path/to/batches --evidence evidence --record MVS_P1_DS2_SM_Y_01 --out replay_DS2 --repeats 2
python code/verify_extension.py
sha256sum -c SHA256SUMS.txt
```
The ledger verifier reads the archived `results` directories and regenerates the cohort summary and audit. To audit a replay, place the replay directories under `results/<record>` in a separate working copy. Raw-data access, R63 recovery, Pamy2 license, broader apparatus evaluation, QPET/Compression Safeguards comparisons, and author publication metadata remain unresolved. No manuscript changes. No Colab required for this executed test.
