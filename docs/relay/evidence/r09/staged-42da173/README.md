# Independent staged inspection at 42da173

The [staged artifact](https://github.com/iegy/modocs/actions/runs/47357884854/artifacts/15853709666) matches GitHub SHA-256 `32d6cb809b403951f4030ee7407b2586fa6c4d6a94aac3d01cc5392185969345`. The staged GUI step passed. Independent inspection of its output exposed two failures.

* In edited-features.xlsx, B2 stayed 7 and C3 became 10. The total remained 13. The active frozen pane began at B2, so the test's subsequent Tab and Down keystrokes moved the edit to C3. The correction targets B2 and verifies B2, SUM and cached 16 before packaging.
* The CSV and TSV files retained leading zeros, Arabic, embedded quotes, multiline text and literal =1+2. The third record had four fields instead of two and the two final empty records were missing. The released Calc runtime returns distinct UNO sheet wrappers from the sheet collection and active controller. Its drawing page retains identity through sheet renaming and index changes. A release-matched native replay using page identity retained widths 4, 4, 2, 0, 1 in both exports and distinguished a deleted and recreated sheet.

The pivot output retained إجمالي المبيعات and 16 in Summary. The reopened XLS result retained 16. Poppler found 16.00 in both the ODS and XLS PDF exports. These are staged Windows results. The external package inspector still requires each distribution's actual outputs.

[Mohammed Hussein | iegy.net](https://iegy.net)
