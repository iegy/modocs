# R09 packaged Windows Server development acceptance

The [Windows shell run](https://github.com/iegy/modocs/actions/runs/47405735052) tested harness `a027b3d64220b2d35642b9371f4fe7331fb98e01` on the exact Setup and Portable binaries from f39460b. The [CI run](https://github.com/iegy/modocs/actions/runs/47405734996), [engine proof](https://github.com/iegy/modocs/actions/runs/47405735073), [isolated packaged desktop](https://github.com/iegy/modocs/actions/runs/47405735052/job/145295782907), [independent workbook and print inspection](https://github.com/iegy/modocs/actions/runs/47405735052/job/145304322079) and [package digest verification](https://github.com/iegy/modocs/actions/runs/47405735052/job/145304656659) passed.

| Package | SHA-256 |
|---|---|
| [MoDocs-setup-x64.exe](https://github.com/iegy/modocs/actions/runs/47405735052/artifacts/15881360621) | `6b84f0f2735b6896a93e38357efea1451e7b8e77cb38cb7f1fca805ad06c32d1` |
| [MoDocs-portable-x64.zip](https://github.com/iegy/modocs/actions/runs/47405735052/artifacts/15879029695) | `005243f7eebf999ba62e3329382d6e113ff69bd7e718f2d0f79d9e7a1dfb8e59` |

Installed and Portable each completed 100 mixed open/close cycles, cancellation, controller-loss isolation, and shutdown during blocked XLSX printing. The template, live bilingual edit, settings, and Writer regressions also passed. The R09 suites exercised XLSX, bounded BIFF8 XLS, ODS, UTF-8 CSV and TSV, and protected XLTX and OTS creation. The independent inspector matched the formula and cached results, frozen panes, chart and pivot ranges, conditional rule, filter, protected sheet, and saved record values. Both packages retained the Arabic pivot caption and total 21 after refresh, Save As, Save a Copy, in-place Save and reopen. The retained previous file contains total 16. The original bytes were checked in the harness. All seven spreadsheet PDF export and Microsoft Print to PDF comparisons passed per distribution, including the Arabic text and ink checks. [Full logs, outputs and screenshots](https://github.com/iegy/modocs/actions/runs/47405735052/artifacts/15881265542)

| Windows Server desktop sample | Installed | Portable |
|---|---:|---:|
| Mixed cycles | 100 | 100 |
| XLSX open median over 13 cycles | 182 ms | 181 ms |
| XLSX close median over 13 cycles | 326 ms | 326 ms |

The [producer performance run](https://github.com/iegy/modocs/actions/runs/47384075965/artifacts/15868793449) was reused after checking the package and measurement recipe. Its constrained cold Writer median was 5,325.5 ms and 407.19 MiB private over ten samples. A [repeat on the same packages](https://github.com/iegy/modocs/actions/runs/47403726602/artifacts/15878823192) measured 4,760 ms and 409.79 MiB. Both exceed the reference targets of under 3 s and 300 MB. The native Windows 10/11 reference measurements, physical printing, and final owner acceptance remain tracked in the [owner kit](../../../OWNER-ACCEPTANCE.md).

The real Calc grid accepted Ctrl+Home and the arrow sequence with exact-range checks. The earlier isolated name-box Return overstep is documented separately and still needs a physical keyboard replay in the native client gate. Legacy XLS pivot caches remain unsupported and the tested XLS export omitted the record needed to preserve the custom caption. [Name-box evidence](../name-box-8739728/) · [Legacy XLS investigation](../packaged-f39460b/#legacy-xls-pivot-caption)

The archived screens show the Ocean palette, Automatic mode and DPI 96 at 1040×720. [Installed Arabic](installed/sheet-tools-ar.png) · [Installed English](installed/sheet-tools-en.png) · [Portable Arabic](portable/sheet-tools-ar.png) · [Portable English](portable/sheet-tools-en.png) · [Archived file hashes](SHA256SUMS)

[Mohammed Hussein | iegy.net](https://iegy.net)
