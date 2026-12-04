# BIFF8 frozen pane comparison

The [input XLS](../../../../../tests/fixtures/windows-sheets/frozen.xls) was created with xlwt 1.3.0 and has an Arabic RTL worksheet with a row and column frozen at B2. Linux LibreOfficeDev 26.8.0.0.alpha0 opened this XLS and wrote frozen.xls using MS Excel 97. xlrd independently found both split positions equal to one, the frozen flag set and RTL retained in both binary workbooks. Both passed the updated preflight with the packaged olefile 0.47.

A second headless invocation opened the saved binary and exported frozen.xlsx using Calc MS Excel 2007 XML. openpyxl found RTL and the formula SUM(B2) but no frozen pane. This loss affects the legacy-to-rich-copy path in this control. The Windows gate now requires the actual pane element, both splits and B2 in the rich copy after a same-format XLS save and reopen.

A separate run with the release-matched Linux LibreOffice 26.8.3.1 (861effc5289d539f15c4c18d1ba8579ffd78728b) loaded the source into a live Calc document over UNO. Both view split modes were 2 with positions 1. Using storeToURL, as the editor does, produced pinned-pane.xls and pinned-pane.xlsx. Independent xlrd and openpyxl inspection found both split positions and B2 respectively. The packaged Windows case remains required.

[Mohammed Hussein | iegy.net](https://iegy.net)
