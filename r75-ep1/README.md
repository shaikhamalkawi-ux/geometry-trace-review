# R75-EP1 — public reproducibility companion

**Scientific scope.** Query-specific geometry certificates for compressed robotic and mechanical trajectories. Source-bound waveform verification and conditional recipient-side evidence sufficiency are distinct products. The browser demonstrator covers the former. It is not a safety certificate or fault classifier.

## Start here

- [Interactive application source](../app.html) — download the standalone HTML and open in Chrome or Edge. If GitHub Pages is enabled, use the Pages link in the root README.
- [Full Reproducibility Appendix (91 pages)](files/appendix/Reproducibility_Appendix_R75_91pages.pdf) and [relocated narrative](files/appendix/relocated_narrative.md).
- [Original DaRUS MAT data](files/reproduction/darus/inputs/) — 11 records, 554,226 rows, CC BY 4.0 (larger MAT files are losslessly split under `binary_parts/`; the preparation command restores exact filenames and bytes); [attribution and license](files/reproduction/darus/DATA_LICENSE.md).
- [Software by stage](files/software/), [R44](files/reproduction/r44/), [C2](files/reproduction/c2/), [C3](files/reproduction/c3/), [paired influence analysis](files/results/leave_one_record_out.csv).
- [Source identities and external dependencies](files/THIRD_PARTY.md), [rights boundary](files/LICENSE_STATUS.md), [replay protocol](files/REPLAY.md).

## Reproduce

Clone the repository or download the ZIP. From this folder, run:

```sh
python prepare_reproduction.py /path/to/new/gtr-replay
python /path/to/new/gtr-replay/verify_release.py
```

The first command reassembles large MAT and payload ZIP files according to `BINARY_PARTS.json`, restores the saved waveform payloads and checks every file hash. The second checks original data fingerprints, 88 C3 archives, 66 R44 archives, 968 saved exact area predicates, 44 unadapted failures and 22 leave-one-out comparisons. This is not a fresh codec decode. Follow the replay protocol for the original external software; QPET and Safeguards upstream source and binaries are not redistributed. Historical scripts may require separately acquired private inputs.

The full appendix and source/code evidence are available here. The journal-facing manuscript and main source are retained separately for author review. Public access is not a new software license.
