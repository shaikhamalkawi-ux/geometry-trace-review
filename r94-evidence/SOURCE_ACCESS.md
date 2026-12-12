# Original data sources and reuse

The companion does not distribute original third-party measurement records. Use the provider records and the exact SHA-256/MD5 identities in the relevant source registers for authorized reproduction. All numerical rows in this public extract are derived integral/area bounds, decisions, cost/timing observations, source metadata or synthetic test cases, rather than a substitute for the source arrays.

| Source | Provider / identifier | Scope and access |
|---|---|---|
| UCSD cold-formed steel | Morrison & Wilson, [Zenodo 22087404](https://doi.org/10.5281/zenodo.22087404) | Recorded force–displacement, 23 selected specimens; dataset-level CC BY 4.0 recorded in R82 source lock. |
| UPC/Salerno stainless steel | González-de-León et al., [Zenodo 10829958](https://doi.org/10.5281/zenodo.10829958) | Recorded paired channels, one specimen; dataset-level CC BY 4.0 recorded in R82. |
| EPFL shear–slip | El Jisr & Lignos, [Zenodo 4660271](https://doi.org/10.5281/zenodo.4660271) | Selected published tables, table order only; check provider terms. |
| ETH cyclic RC walls | Beyer, Dazio & Priestley, [Zenodo 21846](https://doi.org/10.5281/zenodo.21846); [article](https://doi.org/10.1080/13632460802003272) | Selected complete recorded-time actuator exports and processed wall pairs from two specimens. Verify source-member identity; check provider terms. |
| DaRUS ball-screw | Hinze & Zeh, [DaRUS-3003](https://doi.org/10.18419/DARUS-3003) | Dataset-level CC BY 4.0. R92 uses 26 different additional-force sweeps; see provider file IDs and exact checksums in `inputs/R92/source_grid_lock.csv`. Earlier eleven validation recordings have a separate evidence contract. |
| Cravero moment–rotation | Cravero, Elkady & Lignos, [article](https://doi.org/10.1061/(ASCE)ST.1943-541X.0002499); pinned original repository paths in `inputs/R80/RAW_INPUT_MANIFEST.csv` | Twelve recorded traces, source file identity locked; no raw redistribution. |
| Minnesota and TRUNC pilots | Original project source protocols in R81DEV1/R81DEV2 | Limited recorded-coordinate transfer; unresolved time/calibration/specimen provenance; no detailed raw-source ledgers or original data included here. |

The recorded-grid and table-order scopes do not establish instrument calibration or physical work. Reuse of another study's data does not imply independent physical experiments or a new licence. Third-party comparator binaries and rights-pending original records are not included. Source-identity metadata redactions remove private storage locators without changing numerical evidence.
