# Spreadsheet filter comparison

LibreOfficeDev 26.8.0.0.alpha0 (2c87e51eeaa2b413ff4ae097b2705eea1995d8e5) opened the [feature workbook](../linux-calc-baseline/feature-input.xlsx) separately for each conversion. The worksheets are ميزانية and Reference. Each headless invocation used a fresh private profile. The direct XLSX conversion passed the [independent inspector](../linux-calc-baseline/verify.py) with a fresh budget conversion. Both intermediate-format conversions failed the frozen pane check. These results cover cross-format conversion on Linux. Same-format editing on packaged Windows requires separate measurements.

| Input and filter | Inspected XLSX | Frozen pane | Autofilter | Protected worksheet objects / scenarios flags |
|---|---|---|---|---|
| Original | feature-input.xlsx | B2 | A1:B3 | false / false |
| Direct XLSX with Calc MS Excel 2007 XML | direct.xlsx | B2 | A1:B3 | false / false |
| XLSX → calc8 → Calc MS Excel 2007 XML | xlsx-ods.xlsx | Missing | A1:B3 | true / true |
| XLSX → MS Excel 97 → Calc MS Excel 2007 XML | xlsx-xls.xlsx | Missing | A1:B3 | false / false |

The intermediate files are ods.ods and xls.xls. The ODS settings.xml view settings contain only visible-area coordinates. Reproduce by converting the original into separate empty directories using the indicated soffice filters, then converting each intermediate into a fresh output directory. Pass the resulting XLSX paths to verify.py with --feature. Compare sheet protection on Reference using openpyxl Worksheet.protection. Keep the original and require per-format evidence before allowing publication paths that depend on these mappings.

[Mohammed Hussein | iegy.net](https://iegy.net)
