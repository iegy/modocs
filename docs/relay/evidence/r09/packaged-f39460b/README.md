# R09 Windows Server candidate f39460b

The [package producer](https://github.com/iegy/modocs/actions/runs/47384075965) passed the package job, staged Sheets suite, active-export inspection and matched-host performance. The [packaged GUI job](https://github.com/iegy/modocs/actions/runs/47384075965/job/145224486000) failed in Portable after the protected XLTX, formula, reopen and close checks passed. Installed mixed acceptance did not run. [Setup EXE and Portable ZIP artifact](https://github.com/iegy/modocs/actions/runs/47384075965/artifacts/15868715153) · [Verified package hashes](verified-SHA256SUMS)

`CheckPivotCaption` saved and reopened the pivot with the Arabic grand-total caption. Both the input and published XLSX store A1 as the initial active cell on Sales. The name-box focus and typed B2 checks completed. The later selection poll reported B3, confirmed by the native grid and name box in the [failure capture](mixed-failure.png). B3 still contains its fixture value 6. The edit to B2 had not started. The [harness exception](mixed-error.log) and [session journal](mixed-failure-journal.txt) record the sequence.

The staged native Windows suite completed the same pivot scenario on the same revision. Its [outputs and logs](https://github.com/iegy/modocs/actions/runs/47384075965/artifacts/15869500018) and the [packaged failure archive](https://github.com/iegy/modocs/actions/runs/47384075965/artifacts/15868950974) were downloaded and matched their GitHub SHA-256 digests.

Independent XML inspection of staged `refreshed-pivot.xlsx` found Sales!B2=12, Sales!B3=6 and Summary!B4=21. Summary!A4 and the pivot definition both retained إجمالي المبيعات. The existing inspectors passed the staged budget and advanced XLSX, ODS chart and pivot, and BIFF8 chart round trip.

The selected [staged outputs](staged/) include the edited CSV and TSV. An independent CSV reader confirmed leading zeros, mixed Arabic, embedded newlines and original field widths. The active-filter XLSX inspection confirmed the selected Arabic criterion, the hidden record and C2=20 after the protected XLS edit and reopen. The [English menu](staged/sheet-tools-en.png) and [Arabic menu](staged/sheet-tools-ar.png) are real Windows captures from the staged binary. [Archived evidence hashes](archived-SHA256SUMS)

The result is compatible with Return committing the address and an additional navigation event reaching the grid. There is no key-event trace in the failed run, so the source of that movement is unconfirmed. The follow-up harness submits one checked physical Return pair in a single Windows call, observes the name box losing focus, and keeps the exact range and workbook checks. It records both distributions and must reuse the existing package. The [Server performance samples](https://github.com/iegy/modocs/actions/runs/47384075965/artifacts/15868793449) are separate from native Windows 10/11 reference acceptance.

| Windows Server 2025 scenario | Samples | Median time | Median process-tree private memory |
|---|---:|---:|---:|
| Installed cold Writer open | 10 | 5,567 ms | 393.70 MiB |
| Portable cold Writer open | 10 | 5,379 ms | 393.80 MiB |
| Portable cold Writer open, 900 MiB job cap | 10 | 5,325.5 ms | 407.19 MiB |
| Portable warm Writer open, 900 MiB job cap | 10 | 406.5 ms | 414.38 MiB |
| Portable second Office tab, 900 MiB job cap | 10 | 656 ms | 454.89 MiB |

The constrained host had 16 GiB visible RAM and approximately 13 GiB available. Cold Writer spent a median 3,134 ms connecting to UNO and 1,454.5 ms loading the native model. The cold Writer timing and memory exceeded the reference-PC targets even on this host. [Raw constrained samples](constrained/) · [Windows quality gates](../../../WINDOWS-QUALITY.md)

## Legacy XLS pivot caption

The pinned Excel 97 importer reads the caption from BIFF8 `SXVIEWEX9` and applies it to the live DataPilot. The exporter only emits that record for the grid-header layout. A read-only OLE inspection found one `SXVIEW`, zero `SXVIEWEX9` records and a separate `_SX_DB_CUR/0001` cache in each archived XLS pivot control. The workbook cells can retain the rendered label without preserving the metadata that refresh uses. The release-matched Calc control read the grand-total name as unset after XLS reopen and reverted to the default label on refresh. XLSX and ODS retained the label and refreshed total in their controls. [Importer](https://github.com/LibreOffice/core/blob/861effc5289d539f15c4c18d1ba8579ffd78728b/sc/source/filter/excel/xipivot.cxx#L1509) · [Exporter](https://github.com/LibreOffice/core/blob/861effc5289d539f15c4c18d1ba8579ffd78728b/sc/source/filter/excel/xepivot.cxx#L1584) · [Original XLS controls](../linux-calc-controls/)

The protected BIFF8 checker rejects both archived inputs at the top-level stream allowlist. Supporting this needs a validated local pivot cache path and a caption-preserving export that retains the original layout. Keep legacy XLS pivots excluded until both are verified.

[Mohammed Hussein | iegy.net](https://iegy.net)
