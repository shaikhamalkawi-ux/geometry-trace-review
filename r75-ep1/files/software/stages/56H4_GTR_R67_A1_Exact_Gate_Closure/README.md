# 56H4 — R67-A1: reviewer-driven held-pair closure (PRIVATE, research only)

## Decision
R67 stays the authoritative manuscript. This extension adds a bounded two-stage scope gate for the archived pair workload. No inherited scientific result, source file, proposition or manuscript has been edited. The R67 full archive CRC passed and all 15 entries in its package manifest matched; archive SHA-256: `691f67b199b1e649c4b4da738183d941525190e91752c822f4361b51641c135c`.

## Mathematical audit
The fast gate uses known mask containment and subadditivity. In the 7,193 held pairs (1,048 distinct parent-local union masks in 138 parent-policy cases), reuse the archived constraints `Ax=b, Cx<=d, x>=0, x integer`. For union indicator c, certify a lower bound using unrestricted y and nonpositive z, with `A^T y+C^T z<=c`; upward-round `b^T y+d^T z` for the integer objective. Apply the same procedure to -c for the upper bound. An attaining feasible integer witness certifies the endpoint. These are standard weak-duality bounds, not a new theorem. They identify both endpoints, equal in all 1,048 held masks. SciPy generates candidates; the standard-library checker verifies exact feasibility and rational dual inequalities. Source incidence reconstruction is inherited, not a separately implemented raw-source audit.

| Source / policy | Previously held | Selective proved | All missing proved |
|---|---:|---:|---:|
| Bridge 1% | 4014 | 3626 | 388 |
| Bridge 5% | 1602 | 1090 | 512 |
| Jacket 5% | 1577 | 1577 | 0 |
| Total | 7193 | 6293 | 900 |

The two-stage planner certifies the retrieval category in all 201,600 archived pair workloads: no rows 54,894; selective 87,533; all missing 59,173. The exact count interval is a singleton in 186,202/201,600, NOT all pairs. No claim about physical row identity, globally minimum retrieval, adaptive recertification, latency, metadata acquisition cost or actual network saving. Pair cases are dependent. Fallback masks were selected after inspecting R67; this is a retrospective exact calculation, not prospective validation.

## Reproduce
Requires pinned `56H4_GTR_R65_Research_and_Transfer_PRIVATE.zip` and `56H4_GTR_R65_A3_CacheAware_Union_Audit_PRIVATE.zip` (hashes enforced in inherited contexts). From this folder:
```
python audit_hold.py /path/to/R65.zip /path/to/A3.zip results --verify
python plan_with_fallback.py /path/to/R65.zip /path/to/A3.zip results/certificates.json --self-test
```
Both verification commands use Python's standard library. To regenerate the candidates rather than verify the stored certificates, omit --verify from the first command and install NumPy/SciPy; do this in a separate output folder. No Colab or external data retrieval is required. The inherited scripts are included unchanged. The saved-certificate planner is specifically for archived pairs; it does not pretend to handle unseen requests.

## Review and submission boundaries
The manuscript separates the source-bound waveform contract from conditional scalar certificates and explicitly excludes physical safety, fault diagnosis, network cost and universal compression superiority. The main mathematical value is the conditional sharp interval, block-localization and joint disclosure framework; standard determinant identities and weak duality should not be sold as novel mathematics. External vibration tests support only the additive-descriptor branch. No implementation comparison against QPET or Compression Safeguards was performed in R67; the tested controls are narrower. Retain the negative dense-workload and near-full-retention results. The public software release, license/DOI, author approvals, exact journal template and complete historic R63 standalone replay remain open. The Pamy2 official project links to the motion dataset, but the dataset license could not be read from Edmond or DataCite in this review; the hardware BSD license is not evidence of a data license. Do not redistribute the raw data based on that license. No further experiments are needed merely to add counts. The bounded fallback could be inserted as a concise supplement note during a later authorized production revision, not another long development cycle.
