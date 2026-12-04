# XLSX pivot caption fidelity regression

The synthetic Sales sheet contains two regions and three numeric sales amounts. The Summary sheet has a worksheet-backed pivot named RegionTotals with a custom Arabic grand-total caption specified both in the pivot definition and the displayed cell. Linux LibreOfficeDev 26.8.0.0.alpha0 (2c87e51eeaa2b413ff4ae097b2705eea1995d8e5) reopened source.xlsx and wrote saved.xlsx with Calc MS Excel 2007 XML. Openpyxl read grandTotalCaption as إجمالي المبيعات in the input and None in the output. Summary!A4 changed from إجمالي المبيعات to Total Result. The two regional totals and grand total remained 6, 10 and 16. The source file remains intact. The Linux result requires separate verification on the pinned Windows engine and a protected editing regression.

[Mohammed Hussein | iegy.net](https://iegy.net)
