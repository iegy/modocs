# Recalculated Arabic feature workbook

A private copy of the archived feature-input.xlsx had its B2 numeric value changed from 7 to 10. Linux LibreOfficeDev 26.8.0.0.alpha0 (2c87e51eeaa2b413ff4ae097b2705eea1995d8e5) read that copy and wrote edited.xlsx using the Calc MS Excel 2007 XML filter. The original fixture checksum is in the owner kit.

From the repository root, run the independent comparison with the following command.

```sh
python3 docs/relay/evidence/r09/linux-calc-baseline/verify.py --edited --feature docs/relay/evidence/r09/linux-feature-edit/edited.xlsx
```

B4 retained SUM(B2:B3), its two-decimal format and the recalculated value 16. Both sheets retained their expected data. The clustered column chart, source ranges, conditional rule, filter, freeze and protection checks passed. The Windows harness separately edits B2 through the native grid, saves, reopens and captures the result. Both distribution outputs require independent inspection.

[Mohammed Hussein | iegy.net](https://iegy.net)
