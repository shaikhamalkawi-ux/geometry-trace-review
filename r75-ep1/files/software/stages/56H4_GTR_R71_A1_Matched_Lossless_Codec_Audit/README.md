# 56H4 — R71-A1: lossless codec sensitivity and matched exact review (PRIVATE)
Active paper: Query-Specific Geometry Certificates for Compressed Robotic and Mechanical Trajectories: Exact Native-Time Verification and Progressive Engineering Review. R71 remains frozen. This extension isolates an unresolved competitor-fairness objection: is the observed byte benefit caused by the choice of Gzip? No original source data, manuscript, representation, tolerances, retrieval plans, or mathematical claims were altered. See PROTOCOL.md, frozen before the run.

## Results
All seven recordings (237,325 original rows), 120 parent-policy instances, 4,320 distinct parent/query comparisons, and 5,520 workload alternatives replayed using the original R69-A1 source-bound program. Source identity and all original fields agreed (115,920 field comparisons). Five matched codec profiles produced 27,600 workload rows. For 11,118 distinct frame bodies within their parents, all five candidates (raw plus four compressed variants) roundtripped byte-identically: 55,590 encode/decode checks. All 23,688 frame occurrences were accounted for. The separate ledger audit performed 899,155 checks and matched the original R70 gzip gate in 5,520/5,520 workloads. The R71 private archive's 23/23 manifest entries verified. This is an independently written arithmetic verifier, not an independent analyst or a second raw-data execution.

| Profile | Direct bytes | Selected bytes | Savings % | Coupled choices |
|---|---:|---:|---:|---:|
| gzip9 | 94432041 | 90303323 | 4.372158 | 1131 |
| zstd3 | 88840349 | 84836228 | 4.507097 | 1090 |
| zstd9 | 90767403 | 86768053 | 4.406152 | 1108 |
| lz4 | 126962502 | 122633562 | 3.409621 | 1041 |
| adaptive | 88767508 | 84695731 | 4.587013 | 1131 |

Every profile uses raw fallback and identical four-byte length / one-byte codec-ID overhead. Consequently the R70 raw byte bound remains valid for the unchanged two retrieval frame bodies. For each workload and matched profile, gate cost does not exceed direct cost before extra computation/control. Codec selection is not free. Adaptive is a measured serialized-byte minimum over the tested candidates, not a latency-optimized codec. It reduced aggregate direct bytes as well as selected bytes. Direct zstd3 (88,840,349 B) is smaller than gzip9 selected (90,303,323 B); do not claim method gains from unmatched codecs. Pamy2 savings are 48.38–54.88%, Bridge 1.65–2.26%, Jacket 0%, aggregated over each cohort's existing alternatives. These are repeated computational workloads, not independent experimental observations or evidence of universal generalization. The denominator of every saving percentage is direct cost under the same codec. The primary prior gzip result is reproduced, not replaced. No new TCP exchange, compression/preparation-time measurement, hardware comparison or total system latency guarantee. The adaptive arm requires encoding multiple candidates. Do not apply R71 gzip timing thresholds to the alternative profiles.

## Reproduction
`evidence/` contains the original R69-A1 source-bound archive and R69-A3 gate ledger archive unchanged. Obtain the same two Bridge batch ZIPs, two Jacket CSVs with distinct original local names and two Pamy2 extracted batch ZIPs using source IDs and locks in the nested original evidence (see R69-A1 README). No raw source data are redistributed. Install Python 3, NumPy, python-lz4, and libzstd; actual versions in results/QA.json. Run in a new directory with assertions enabled:

```
python run.py --a1 evidence/56H4_GTR_R69_A1_Cold_Start_Exact_Review_Audit_PRIVATE.zip --evidence extracted --bridge-dir /path/to/bridge --upc-dir /path/to/jacket --pamy-dir /path/to/pamy --out replay
python audit.py --results replay --a3 evidence/56H4_GTR_R69_A3_SourceSide_ByteBound_Dispatch_PRIVATE.zip --r71 /path/to/56H4_GTR_R71_Research_and_Transfer_PRIVATE.zip
```
`frame_ledger.csv` stores raw SHA256, frame kind and candidate sizes, no raw coordinate values. `workload_ledger.csv` stores each profile's costs and decisions; `summary.csv` gives complete cohort/policy/workload summaries. Reproduce exact encoded sizes with matching library versions; the verifier also checks the original R71 archive separately. A second fresh raw replay was not executed in this turn; arithmetic independently reconstructed from the frame ledger.

## Competitor scope and decisions
KEEP matched codec sensitivity and the no-loss byte bound. HOLD latency comparison across codecs and direct QPET/Safeguards execution; the attempted `git ls-remote https://github.com/JLiu-1/QPET-Artifact.git HEAD` returned DNS resolution failure, no installed QPET package. QPET publication artifact is https://github.com/JLiu-1/QPET-Artifact (PVLDB 18(8), DOI 10.14778/3742728.3742739). Its declared QoI constraint contract differs from exact source-row review; generic lossless codecs are not QPET substitutes. Zstandard format: RFC 8878 (https://www.rfc-editor.org/rfc/rfc8878.html). LZ4 implementation: python-lz4 4.4.5 frame API, level 0. No external algorithm performance claimed for QPET or Safeguards. Existing R60/R63 and Pamy2 license blockers unchanged. Do not publish this private evidence archive. No Colab needed. No modifications to R71 or Hussein's original paper. No Drive upload performed.
