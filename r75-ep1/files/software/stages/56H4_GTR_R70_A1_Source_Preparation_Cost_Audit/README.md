# 56H4 — R70-A1 | Source-side preparation cost audit (private research)

Active paper: *Query-Specific Geometry Certificates for Compressed Robotic and Mechanical Trajectories: Exact Native-Time Verification and Progressive Engineering Review* (R70, unchanged). This extension examines an unresolved limitation of the R70 cold-start byte gate: whether its additional source-side preparation and planning time outweighs the application-payload savings. Protocol was fixed before the successful timed run (see PROTOCOL.md). Initial manifest reader failed on a `./` prefix in one nested archive; corrected path normalization before any timing results were generated. No change to the scientific protocol or exclusions.

## Results
All seven original recordings and 237,325 source rows were recovered and source-pair hashes match the A1 ledger (7/7). Reconstructed 120 parent-policy instances, twice each, with identical original parent identities, knot counts, held-frame sizes and 4,320 exact initial query contrasts. Measured all 5,520 workloads twice (11,040 workload timing records and 240 parent timing records). Reproduced the A3 dispatch selections and application-payload byte counts exactly in both repeats: direct 94,432,041 B, selected 90,303,323 B, 4,128,718 B saved (4.37215796%), 1,131 coupled choices. The source-side plan is skipped when H>=S. It uses no source truth beyond the admitted representation contract when evaluating q; direct quotes and selected replies necessarily use the raw source. No new network exchange was performed.

Measured aggregate incremental source processing time (summed per-item median of two repetitions), and the conditional payload-throughput crossing in the serial additive model:

| Scenario | Extra seconds | Break-even Mbit/s |
|---|---:|---:|
| Representation and interval index already prepared | 0.267539100 | 123.457633 |
| Share one parent preparation across its 46 declared alternative workloads | 10.298386321 | 3.207274 |
| Charge a fresh parent preparation to each alternative workload | 461.686511243 | 0.071541 |

For the last two scenarios, setup time is allocated from measured parent stages, not a wall-clock trial of sequential fresh sessions. The 46 alternatives comprise 36 singleton, nine four-query and one 36-query workloads; not observed repeated user requests. The two repeat-specific crossings for the shared case are 3.1903 and 3.2244 Mbit/s, a repeatability diagnostic, not a confidence interval. Under the explicitly simplified serial model, the selected strategy has lower aggregate processing-plus-payload-transfer time at throughputs below the crossing and higher time above it. This is NOT an observed network speed or a guarantee of actual end-to-end latency. Individual workloads can differ. In the Jacket cohort, no payload is saved; measured extra preparation costs cannot be offset by byte savings in this model. Pamy2 retains a large relative byte advantage in this selected dataset, not a general robotic result.

The extra processing excludes source acquisition, common query/time/threshold metadata creation and transmission, base identity calculation, direct-support geometry common to both arms, client-side verification, physical transport and extra protocol/control bytes. Direct-support serialization is measured separately and cancels under the model because the gate requires the exact quote S. Existing representation and index cost is excluded only in the explicitly prepared scenario. The code computes exact weighted prefixes on all records; timings are implementation- and environment-specific and do not establish optimality. Shared and fresh accounting assume the same previously fixed query/threshold contract is supplied to both arms. No new theorem, field or prospective validation, real network-speed claim, or QPET/Safeguards comparison. R70 stays frozen. Do not use as a public data archive; Pamy2 licensing is unresolved.

## Reproduction
Evidence includes byte-identical original A1 and A3 private archives. They contain the source IDs, source locks, software and derived ledgers. Obtain the original two Bridge batch ZIPs, both distinct Jacket test CSVs (preserve `local_name` from source lock), and the two Pamy2 extracted batch ZIPs from the existing private project storage. See A1 README for acquisition and exact names; no raw data is redistributed here. Run from a fresh directory with Python/NumPy using assertions enabled:

```
python run.py --a1 evidence/56H4_GTR_R69_A1_Cold_Start_Exact_Review_Audit_PRIVATE.zip --a3 evidence/56H4_GTR_R69_A3_SourceSide_ByteBound_Dispatch_PRIVATE.zip --evidence fresh_evidence --bridge-dir /path/to/bridge --upc-dir /path/to/jacket --pamy-dir /path/to/pamy --out fresh_results
python audit.py --a3 evidence/56H4_GTR_R69_A3_SourceSide_ByteBound_Dispatch_PRIVATE.zip --results fresh_results
```
New timing values will vary. Verify identities and aggregate arithmetic, not bitwise timing parity. The separate arithmetic audit performs 127,651 checks and verifies repeat-specific summaries. Results: `parent_timings.csv`, `workload_timings.csv`, `paired_workloads.csv`, `summary.csv`, `repeat_sensitivity.csv`, source checks and QA. `environment.json` documents the local run. This is a private extension, not a new manuscript or submission package.
