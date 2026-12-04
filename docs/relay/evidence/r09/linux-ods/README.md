# OpenDocument spreadsheet filter evidence

Linux LibreOfficeDev 26.8.0.0.alpha0 (2c87e51eeaa2b413ff4ae097b2705eea1995d8e5) produced budget.ots from the budget XLTX fixture with calc8_template. The same engine opened the [OTS fixture](../../../../../tests/fixtures/windows-sheets/budget.ots) and wrote budget.ods with calc8. In a separate invocation it opened [the feature ODS](../linux-calc-filters/ods.ods) and wrote roundtrip.ods with calc8. All conversions used fresh output directories and profiles. The feature input already lacks frozen pane settings.

Independent XML inspection found the original conditional range and rule (>6), the A1:B3 database range with visible filter buttons, the B2:B3 chart series, A2:A3 category and B1 legend ranges, the Reference sheet protection and SUM formula in the same-format output. The budget conversion retained the Arabic sheet name, SUM(B2:B3) and cached 13. The Windows OTS test edits the amount, saves an ODS, checks for 16 and reopens it for live PDF export. Windows evidence is pending.

[Mohammed Hussein | iegy.net](https://iegy.net)
