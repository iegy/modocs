# Sorting Arabic records with an explicit header

Release-matched Linux Calc 26.8.3.1 received a table of literal strings through its live model. A direct native Sort Ascending on the active cell sorted the text header into the records. Declaring the worksheet's unnamed database range, setting its header and filter, and sorting that range with an explicit header and key retained ID and الاسم as the first row. Sort Undo restored the original order; Redo reapplied it. The filter change is one grouped undo operation.

Independent openpyxl inspection of confirmed-sort.xlsx found a worksheet AutoFilter at A1:B3, RTL enabled, and the Arabic names أوّل and ثانٍ paired with text identifiers 001 and 002. The Windows case separately exercises real menu clicks and an export of the reopened worksheet.

[Mohammed Hussein | iegy.net](https://iegy.net)
