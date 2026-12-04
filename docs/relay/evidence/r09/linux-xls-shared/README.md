# Shared formulas in a BIFF8 workbook

The [input XLS](../../../../../tests/fixtures/windows-sheets/calculations.xls) contains two related ROUND formulas and five aggregate formulas on the Arabic RTL sheet حسابات. The adjacent ROUND formulas use BIFF8 shared references and relative cell operands. Linux LibreOfficeDev 26.8.0.0.alpha0 (2c87e51eeaa2b413ff4ae097b2705eea1995d8e5) opened this XLS and wrote calculations.xls using MS Excel 97. A fresh invocation reopened that result and produced calculations.xlsx for independent inspection.

xlrd reported cached values 21, 16, 37, 18.5, 2, 16 and 21 in cells C2 through C8 in both binary workbooks. openpyxl found ROUND(A2*B2,2), ROUND(A3*B3,2), SUM, AVERAGE, COUNT, MIN and MAX in the reopened output. The sheet retained its Arabic name and RTL view. Both XLS files passed the application preflight using the packaged olefile 0.47 wheel. The input XLS has no frozen pane. The Windows harness separately changes the price in B2 to 10 and checks seven formulas and new cached values after an XLS save and reopen.

[Mohammed Hussein | iegy.net](https://iegy.net)
