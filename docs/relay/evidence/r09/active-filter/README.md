# Active text filter in three spreadsheet formats

The synthetic workbook has a right-to-left worksheet with three records. Column B filters on القاهرة. Rows 2 and 4 match. Row 3 still contains the أسوان record, ID 002 and amount 11. The input XLSX stores both the criterion and the hidden-row state. LibreOffice 26.8.3.1, build 861effc5289d539f15c4c18d1ba8579ffd78728b, created the ODS and XLS controls using calc8 and MS Excel 97.

Before the fix, protected XLS import rejected the filter records. The other two formats passed. After the fix, each input went through the shell snapshot validator, native Calc load, a C2 edit from 8 to 20, the controller's protected same-format save and a fresh native reopen. In all three reopened documents the native unnamed database still filtered field index 1 by equality to القاهرة. Row visibility was true, true, false, true and C2 was 20. The six saved files are the original controls and the actual edited outputs.

The XLS reader admits the observed BIFF8 single text equality form and matches its active dropdown to the associated column. Other filter encodings need separate evidence. The Windows staged and packaged operator tests edit and reopen this XLS and inspect the independent rich copy for the filter criteria, hidden row and amounts.

[Mohammed Hussein | iegy.net](https://iegy.net) · [info@iegy.net](mailto:info@iegy.net)
