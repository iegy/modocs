# Release-matched spreadsheet controls

Linux LibreOffice 26.8.3.1, build 861effc5289d539f15c4c18d1ba8579ffd78728b, performed these conversions using isolated live UNO documents and storeToURL. The official Linux DEB archive SHA-256 was e7cd3538e85818ff9dd9bb65386769fde927011242aace5a144989f4000dcabf. The product ships the Windows build.

* For each of XLS and ODS, open the matching archived [intermediate file](../linux-calc-filters/) and export XLSX as before-FORMAT.xlsx. Independently save that same input with MS Excel 97 or calc8 as same.FORMAT. Reopen it and export after-FORMAT.xlsx. Both comparisons retained all fixture cell values, formula and cache, chart type/series and ranges, filter, conditional rule and the original intermediate sheet-protection flags. Both intermediate inputs already lacked B2 freeze. The legacy chart input contains BIFF object and internal reference records outside the shell's admitted subset. These XLS results are engine-only.
* Convert the [original pivot workbook](../../../../../tests/fixtures/windows-sheets/region-totals.xlsx) with a raw native filter into each format as pivot-in.FORMAT. Save a second same-format copy as pivot-same.FORMAT. Export each to its archived inspection XLSX. Every inspection showed the pivot and numeric total 16, with the default English label Total Result. These raw conversions bypass the application's XLSX caption adapter and do not prove preservation of the explicit Arabic caption across formats.
* The CSV/TSV replay imported the two owner fixtures through import_rows, edited A1, renamed the source sheet, inserted another sheet before it and exported by the active sheet number. The retained drawing page matched the active sheet, stayed distinct from a deleted and recreated sheet, and enabled copy_display_values to restore all five record widths. restored.csv and restored.tsv contain the resulting bytes.
* Native creation feasibility produced column.xlsx and created-pivot.xlsx from a two-column Arabic source with amounts 7 and 10. Sheet.Charts.addNewByName used heading and category labels. The pivot descriptor used the source rectangle, a row field and a SUM data field on a separately inserted summary sheet. These samples are engine experiments. User-facing creation and edits still require application integration and verification.

Run the independent checks from the repository root.

```sh
python3 docs/relay/evidence/r09/linux-calc-controls/verify.py
```

The [Mo Arabic replay](../linux-calc-arabic/verify.py) takes a private UNO pipe name and a fresh output filename. Run it with the release-matched bundled Python and src/windows/shell on PYTHONPATH. Other release-matched comparisons cover [frozen BIFF8](../linux-xls-panes/) and [worksheet sort and filter](../linux-calc-sort/).

[Mohammed Hussein | iegy.net](https://iegy.net)
