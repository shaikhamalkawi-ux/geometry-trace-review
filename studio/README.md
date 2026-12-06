# Geometry Trace Review Studio

[Open the live application](https://shaikhamalkawi-ux.github.io/geometry-trace-review/app.html). Select **Run built-in verified example**; the synthetic recording needs no uploads. Use **View results** for the certificate dashboard, channel diagnostics and signed-area projection. The CSV/Excel import, saved archive verification, progressive window updates and two-record comparison remain available; advanced panels are collapsed by default.

## What is new
- Guided three-step start and responsive navigation.
- Row reduction, matched-lossless byte saving (only if a baseline was measured), and peak tolerance utilization; separate certificate predicates and explicit lossless fallback.
- Four channel summaries: maximum absolute error, RMSE, MAE, peak row/time and displayed fraction of the peak limit.
- Equal-scale paired-coordinate geometry plot with an endpoint chord, selectable global/local scope, signed twice-area, exact-certificate-based sign and local direct/strong status.
- Verified-only channel CSV and JSON summary; print/save PDF. Reports retain the original exact audit objects. Descriptive metrics and plots are not additional admission predicates.
- Source-bound verification, selected channels, recorded numerical limits and original-source requirement remain unchanged. The complete recipient-side conditional evidence service is not implemented in this interface.

## Verification and preservation
The four inherited script blocks (numerical engine, XLSX parser, original event and rendering logic, guided example) are byte-identical to the [previous tested app](https://github.com/shaikhamalkawi-ux/geometry-trace-review/blob/48902e8f5592a78d983a711ef7177df2f668e0b2/app.html). The appended interface layer and styles are provided separately for review, and embedded in the standalone HTML. No new external libraries or data uploads. No change to R75 experiments or evidence.

The original 600-row synthetic case retains 56 rows and produces the identical 4,437-byte archive (matched lossless 14,746 B; maximum error 0.004840483). Independent rational arithmetic checks all six global and six local projections. Browser tests covered CSV and Excel source import, restored-only and reverified states, settings invalidation, extension, exact-value full mode, zero-area fallback, generated report contents, print dispatch and a 390px mobile viewport. See [application QA](APPLICATION_QA.json). Browser testing used the exact local HTML, not an independent hosted deployment test; filesystem download navigation was not available in the test environment, so report bytes were checked via the download helper. Existing live URL unchanged.

App SHA-256: `6c133938194746e233c153e3524fa494b1e5b99a3b8af94a753cdea9e1afff88`.
The frozen [R75 evidence](../r75-ep1/README.md) is unchanged. No new software licence is asserted.
