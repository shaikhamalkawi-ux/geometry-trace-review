# Integral Review Studio — R94 browser companion V1

## Start here

Download `Integral_Review_Studio_R94.html` from the release package (or `integral-review.html` at the repository root), save the HTML file, and open it with a current Chrome or Edge browser. The complete interface, algorithms, examples and Excel template are embedded. It does not require Python, a server, CDN libraries, or an internet connection. The first screen loads a synthetic teaching example automatically.

1. Click **Load example** to reset the example, or **Download example Excel** and replace the values in its first worksheet. The `Guide` worksheet explains the required format.
2. Import `.xlsx` or UTF-8 CSV data with unique headers `p`, `q`, and optional numeric `timestamp`. Retain the original row order. Use values rather than formulas and text cells for high-precision decimal numbers. Input limits: 20,000 rows, 10 MB; ordinary unencrypted workbook ZIPs.
3. Select the query quantity, reconstruction grid and authorized additional rows. Enter zero-based inclusive start/end row indices, then click **Run numerical review**. The research-defined 5% same-sign rule and 0.5%-span coordinate caps are unchanged. The default synthetic example is rows 2–6 in index mode: held 0, interval [-3,3], UNRESOLVED.
4. Click **Disclose planned rows** to obtain the sufficient completion if permitted. In the synthetic example the two complementary original rows 1 and 7 resolve the result exactly to 0 (PASS). The two exact query endpoints are counted separately. The optional offline search gives the exact realized minimum when there are at most 12 candidate rows. It is an exhaustive small-instance oracle, not the full paper's frontier optimizer.
5. Export the evidence JSON and import it into **Review evidence** to verify it without the full original source. A repeated canonical archive admission can be reused; disclosed rows are still checked. The browser has its own schema, distinct from the research wire protocol.

## Correspondence with the research

The app implements the rectangular special case of P1, P2 two-cut conditional bounds, P3/P5 small-instance common-set enumeration, P4 sufficient authorized-side completion, R90 continuous-feasibility and admission reuse, and R92 exact common-grid matching and index/time comparisons. The research page contains the unchanged saved 1,012-query ledger, five scopes, three recorded examples, R87 lifecycle evidence, R84 contrast finding, R90 measured CPU results and R92 paired results. The browser does not reproduce the entire raw-source experiment, the general polygon model, the full joint-frontier algorithm, the original wire format, new measured network/CPU comparisons or physical calibration. The original source records must remain available. All synthetic examples are identified as synthetic.

## Verification

- `BROWSER_QA.json`: 22 functional checks on the exact HTML document in Chromium with the network disabled; no external requests or runtime errors. Managed-browser policy blocked both file:// and loopback navigation. The test therefore uses a blank-page DOM-content harness; it does not establish that a direct local file URL or a hosted GitHub Pages URL has been opened in that environment. This limitation is not hidden. The file itself has no external executable dependency.
- `CORE_QA.json`: 160 deterministic synthetic recordings, 320 integral/area checks, 34 two-partial-block cases. Comparison against the pinned R85/R90 implementation; exact caps, knots, reconstruction, bounds, plans, completion and cache checks. SHA-256 fallback checked separately against the standard library on five strings.
- The same template workbook is downloadable from inside the HTML and as a separate file. Its bytes were compared with the downloaded embedded copy and re-imported in the browser test.
- Public baseline: https://github.com/shaikhamalkawi-ux/geometry-trace-review/tree/7b69f2f1ae76697ad9e4978382f240d6206416b7/r94-evidence
- Supplemental evidence: https://github.com/shaikhamalkawi-ux/geometry-trace-review/tree/c8e73e73831a57fce637ee55c17947c629ee34bc/r94-ep11-companion

The English-only application release changes no manuscript or scientific baseline. It is a research prototype, not a safety certificate or source authentication system. The historical four-channel Review Studio is preserved.
