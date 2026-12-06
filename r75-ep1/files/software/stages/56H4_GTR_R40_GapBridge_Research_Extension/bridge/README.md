# R40-GapBridge — separate private research extension

R39 integrated remains the active manuscript (23+19 pages). The other R39 branch remains a separate exploratory audit. This package does not replace either. No new public release.

## Reproduction
Verify the exact R39 core replay ZIP listed in DEPENDENCIES.json, then extract it into `core/` alongside `bridge/`. It contains the selected MAT originals, source ledger, prior exact archives, and lossless control table. Extract this extension ZIP into the same parent. The copied baseline code is unchanged. Original R38 volume B and the other pilot remain separately available for historical provenance; not needed for the bridge calculation itself.

From the parent directory, run `sha256sum -c SHA256SUMS.txt` (package-level manifest). To regenerate, work on a disposable copy: remove only generated `bridge/results/checkpoints/*.json` from that copy, keep the frozen input sources, and run `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python bridge/code/gap_bridge.py core`. The script uses up to four processes, writes 22 cases and 44 archives, and verifies baseline and new archives by two arithmetic paths. Do not expect wall times to reproduce. Compare substantive numeric fields and archive digests; gzip implementations can differ by environment. The 44 new archives include the 22 matched full controls, not 44 independent experiments. The GTR-R39 research wrapper carries an extra exact gap witness; R38 browser compatibility is not asserted.

Use the protocol, source crosswalk, summary, case CSV, QA and saved archives together. Source originals are deliberately not duplicated in this ZIP. The primary gap bound is a scenario, not a physical or calibrated machine tolerance.
