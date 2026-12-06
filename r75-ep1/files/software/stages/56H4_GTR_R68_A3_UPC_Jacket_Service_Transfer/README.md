# 56H4 — R68-A3: UPC Jacket local-service transfer (private research extension)

## Decision
KEEP the transfer of the exact-prefix implementation to a second experimental apparatus. HOLD any universal latency, bandwidth, strong-compression, network deployment or independent field-validation claim. R68 remains immutable. A3 is not a revision of Hussein's original paper. No new theorem, no new acquisition requirement, no Colab run.

## Admission and frozen evaluation
Use the two complete original-format UPC Jacket CSV files named `experiment_2-1.csv` in the two previously admitted R64-E1 conditions, A_05/Healthy and A_05/9Nm/level_1. The selection rule is the first numbered test experiment in each condition from the frozen R64-E1 ledger; the other two admitted test recordings are not tested in A3. This is a bounded cross-apparatus service transfer, not an independent prospective dataset or a damage-classification test. Both files match original acquired SHA-256 and MD5, size, 99,097 finite rows, all 24 original channels, and selected sensor_1/sensor_4 paired-signal digest. A total of 198,194 distinct source rows. Keep original recorded voltage difference and uniform sample-index comparisons; do not infer physical units, measured time or continuous exceedance duration. The R64-E1 19-entry SHA manifest was checked. Its `query_math.py` and `external_transfer.py` match the copies used by the R68-A2 bridge service exactly. Inherited UPC calibration, tolerance definitions (1% primary and 5% sensitivity), all 10 parent deciles per recording-policy and all 36 queries per parent unchanged. All 40 parent identities and all 1,440 archived query arithmetic results matched. No use of labels for selection or new calibration.

Original input access: see `evidence/upc_source_lock.json`. Rename the two same-named Google Drive files to their distinct `local_name` values; never overwrite one input with the other. No raw source is included in this package. Source license CC0 is recorded in the inherited R64-E1 source register, not newly reverified here. The data sources are DOI 10.34810/DATA1011 v3.0 and its data paper DOI 10.1016/j.dib.2024.110222, as recorded in the inherited evidence.

## Execution contract
`code/service_extension.py` is the unchanged A2 reference implementation; `code/service_upc.py` adapts only the admission/input path, record names and scope wording. Same six methods, persistent localhost TCP, application frames (min of lossless raw/gzip payloads), empty additional-row cache per workload, same per-method verification, shuffled order, two repetitions. Each of 40 parent-policy cases has 36 singletons, nine consecutive nonoverlapping four-query blocks and one 36-query workload. 1,840 distinct workloads, 22,080 timed method-repetitions and 51,840 verified query completions. Repeated timings and queries are dependent computational observations, not independent experiments. The completed labels of all methods were verified against original exact labels, and row payloads were checked byte-for-byte against source coordinates. Same-evidence controls: all missing rows; separate-window prefix; coupled original scan; coupled prefix; optional hybrid routing. Trusted-answer comparator returns labels without raw-row evidence and is a different evidence contract. Hybrid routes to full only when its requested set equals the nonempty missing set, not a latency optimizer. See A2 for details. Prefix code uses uniform sample indices only; do not reuse it unweighted on irregular native time. 

## Aggregate measurements (two records)
Bytes are actual application-framed requests and replies, summed across one repetition of each distinct workload. They do not include source/base/index construction or physical network overhead. Timings are pooled medians of measured per-workload planning/encoding/round trip/completion time across both repetitions. Common held representation, query plan creation, source index, connection setup and independent audit checks excluded. `parent_build.csv` logs setup diagnostics separately. Its interval-prefix setup includes common transform preparation including audit truth. No timing comparison across different recording lengths or different runs is claimed.

|Policy|Queries|Full bytes|Separate prefix bytes|Coupled prefix bytes|Coupled byte reduction vs separate|
|---|---:|---:|---:|---:|---:|
|1%|1|285048|1536|996|35.15625%|
|1%|4|71262|1536|996|35.15625%|
|1%|36|7918|924|498|46.10390%|
|5%|1|3346164|2486676|1551451|37.60944%|
|5%|4|836541|762168|687371|9.81372%|
|5%|36|92949|92949|92295|0.70361%|

The 1% primary case retains 197,957/198,212 (99.87135%) parent rows, including repeated boundaries. At 5% retention is 191,253/198,212 (96.48911%). The healthy record has zero added-row requests for both certificate-based methods at 1%, so its individual relative percentage is undefined, not zero or 100%. The pooled 1% saving at 36 queries is only 426 application bytes across the 20 workloads; do not mistake relative improvement for large absolute savings or total compression. The two test recordings belong to one experimental apparatus, distinct from the bridge. At 5% the 36-query byte advantage is only 654 B; on the 9Nm recording alone, it is zero. These negative results are retained.

|Policy|Queries|Full median ms|Separate prefix|Coupled scan|Coupled prefix|Hybrid|Trusted answer|
|---|---:|---:|---:|---:|---:|---:|---:|
|1%|1|1.6772|0.0093|0.9676|0.0128|0.0130|0.0025|
|1%|4|1.7679|0.0181|4.0001|0.0282|0.0297|0.0041|
|1%|36|3.9409|0.1020|33.8366|0.1812|0.1610|0.0187|
|5%|1|2.6275|0.9385|1.4553|0.6335|0.6329|0.1150|
|5%|4|2.6770|1.1813|5.0319|1.1308|1.1710|0.1501|
|5%|36|4.7264|2.0469|36.6940|1.9386|4.8846|0.2105|

At 36 queries/5% the new coupled-prefix execution reduces the pooled median by ~94.72% versus its scan implementation, but the absolute improvement over the optimized separate-window control is small. At 1% the optimized separate-window control is faster. The optional hybrid is slower than coupled prefix in the pooled 5%/36 median; no latency-superiority claim. Trusted-answer reply is the cheapest evidence product for these pooled medians if trusting source labels is sufficient. The parent preparation median is approximately 174 ms/161 ms (1%/5%); query planning approximately 0.47 ms/55.15 ms. These excluded setup times matter, particularly for one-off workloads; not a complete end-to-end deployment comparison.

## Verification and replay
Independent ledger verifier: 312,030 assertions passed; 3,680 groups have matching row counts and bytes for coupled scan, coupled prefix and hybrid; 2,880 initial intervals and 16,239 final intervals checked against original exact arithmetic, plus 2,000 unique synthetic interval checks (identical seed per recording, not counted twice). Two original raw files independently read and checked. All timings were recorded on this local execution; a rerun need not reproduce them bitwise. Run with normal assertions enabled, Python 3.13.5 / NumPy 2.3.5:
```
python code/service_upc.py --raw-dir /path/to/raw --evidence evidence --record A_05_Healthy_experiment_2-1.csv --out replay_healthy --repeats 2
python code/service_upc.py --raw-dir /path/to/raw --evidence evidence --record A_05_9Nm_level_1_experiment_2-1.csv --out replay_level1 --repeats 2
python code/verify_upc.py
sha256sum -c SHA256SUMS.txt
```
Verifier audits existing result ledgers. To audit new live replay in a separate working copy, replace results/healthy and results/level1 with replay directories, then regenerate audit/summary (time-dependent). No comparison of times to a published external implementation; QPET/Compression Safeguards remain open. Robot/Pamy2 service transfer HOLD: R61 uses time-weighted native intervals and historical source-verified parents, not this uniform-index prefix. R60 canonical dependencies (R59 and R36 complete archives) and R63 standalone replay were not recovered from the local files or exact-name Drive search. Need correct weighted prefix and exact source/parent linkage before a robot claim. Pamy2 redistribution status still HOLD. No changes to R68 and no Drive upload.
