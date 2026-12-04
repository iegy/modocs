# Packaged Windows regression and print evidence

Windows Server 2025 x64 exercised Setup and Portable from candidate e8a771c. The desktop manifest matches the staged and hybrid manifests. Both distributions completed 100 mixed open/close cycles, controller-loss isolation, XLSX print cancellation and shutdown, native tab pin/reorder, vertical rail, search, close/reopen and fresh-process restore. The desktop restored the previous input desktop, uninstalled Setup and reported zero surviving package processes. [Packaged desktop job](https://github.com/iegy/modocs/actions/runs/47340261076/job/145071970402) · [Original artifact](https://github.com/iegy/modocs/actions/runs/47340261076/artifacts/15846409581) · [Desktop-verified package hashes](verified-SHA256SUMS)

| Review surface | Installed | Portable |
| --- | --- | --- |
| Real tab drag | [Geometry and results](workspace/workspace.log) | [Geometry and results](workspace-portable/workspace.log) |
| Vertical tabs | [Installed capture](workspace/vertical-tabs.png) | [Portable capture](workspace-portable/vertical-tabs.png) |
| Arabic protected close | [Installed capture](workspace/writer-close-prompt.png) | [Portable capture](workspace-portable/writer-close-prompt.png) |
| Writer formatting | [Installed capture](writer-installed/writer-odt/writer-formatting-ar.png) | [Portable capture](writer-portable/writer-odt/writer-formatting-ar.png) |
| Writer preview | [Installed second page](writer-installed/writer-print/writer-preview-page-two.png) | [Portable second page](writer-portable/writer-print/writer-preview-page-two.png) |
| Lifecycle measurements | [100 installed cycles](mixed-installed/mixed-timings.csv) | [100 portable cycles](mixed-portable/mixed-timings.csv) |

Both independent GitHub Actions inspections passed. The same scripts passed locally against the archived outputs, checking the bilingual PDF and live spreadsheet prints, Writer virtual prints and the distinct two-page preview with navigation back to the first page. [PDF and Calc job](https://github.com/iegy/modocs/actions/runs/47340261076/job/145081055759) · [Writer job](https://github.com/iegy/modocs/actions/runs/47340261076/job/145081055702) · [PDF and Calc inspection output](independent-pdf-calc-print.txt) · [Writer inspection output](independent-writer-print.txt)

[Mohammed Hussein | iegy.net](https://iegy.net)
