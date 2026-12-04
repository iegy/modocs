# Preliminary Calc filter comparison

Linux LibreOfficeDev 26.8.0.0.alpha0 (2c87e51eeaa2b413ff4ae097b2705eea1995d8e5) converted the synthetic XLTX template and feature-input.xlsx with the Calc MS Excel 2007 XML output filter. This tests the local engine before the pinned Windows package results. From the repository root run the commands below with a fresh output directory, then compare the generated outputs with verify.py. The archived inspector uses openpyxl 3.1.5.

```sh
soffice --headless --convert-to 'xlsx:Calc MS Excel 2007 XML' --outdir /tmp/modocs-sheets tests/fixtures/windows-sheets/budget.xltx
soffice --headless --convert-to 'xlsx:Calc MS Excel 2007 XML' --outdir /tmp/modocs-sheets docs/relay/evidence/r09/linux-calc-baseline/feature-input.xlsx
python3 docs/relay/evidence/r09/linux-calc-baseline/verify.py --budget /tmp/modocs-sheets/budget.xlsx --feature /tmp/modocs-sheets/feature-input.xlsx
```

The inspector checks the feature subset named in its output. Native interactive feature editing, chart rendering, pivot fidelity, template and other format coverage remain open. [Windows package run](https://github.com/iegy/modocs/actions/runs/47349887182)

[Mohammed Hussein | iegy.net](https://iegy.net)
