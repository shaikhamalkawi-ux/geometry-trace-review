# External source access and rights — 6 December 2026

The frozen [R75-EP1 evidence](../r75-ep1/README.md) remains unchanged. This access note supplements its historical rights register; it does not relicense the research code or certify every archived parent-file lineage.

- DaRUS V1: https://doi.org/10.18419/DARUS-3003 — CC BY 4.0. Eleven exact original MAT recordings are included in the frozen evidence, with attribution and hashes.
- CORA jacket V3: https://doi.org/10.34810/DATA1011 — the official dataset page identifies CC0 1.0. The two historical acquired CSVs are locked by byte length and SHA-256. Run `python source-access/fetch_jacket.py /path/to/inputs` from the repository root to acquire them from the original publisher and verify their exact identities. The helper has been tested with mocked downloads and failure/reuse cases; current live acquisition was not repeated. No raw CSV is mirrored here.
- Hell Bridge V4: https://zenodo.org/records/14632942 — CC BY 4.0. Published container data_100Hz.h5, MD5 43406591cd7f8b8bd1b0b868d3312e38. The earlier replay uses archived admitted partitions, not a freshly recovered full publisher HDF5.
- Pamy2 V1.0: https://doi.org/10.17617/3.OMM0JP — dataset-level CC0 1.0 confirmed in retained DataCite metadata. Exact parent-file lineage remains open. Raw/partition files are not mirrored.
- QPET: use the original pinned source route in the frozen evidence. The executed scalar branch's root license remains unresolved; do not redistribute its source or binaries by implication.
- Compression Safeguards: published source archive https://doi.org/10.5281/zenodo.23776642, MPL-2.0. Use the frozen acquisition instructions.

The additional helper changes no scientific benchmark, archive, certificate or browser application. A successful download verifies identity against the historical source lock; it is not a new replay of the seven-record service.
