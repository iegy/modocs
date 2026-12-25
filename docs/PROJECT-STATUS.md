# Project status — 25 December 2026

Development branch: `develop`. Work under review: `feature/r17-r22-acceptance`.
Preview: `0.8.0-beta.1`, for testing only. `0.8.0-beta.2` is being prepared.

| Area | State | Evidence |
| --- | --- | --- |
| Word, spreadsheet and presentation editing | Works on Windows Server 2025 in CI, native Windows 10/11 check open | [Full suite](https://github.com/iegy/modocs/actions/runs/51750745229) on d9d17f9, R08–R10 in [TASKS.json](relay/TASKS.json) |
| Printing chosen pages | Works in CI with Microsoft Print to PDF. A physical printer has not been tried. | `ToolsSmoke.cs`, `PageChoice` |
| 42 tools: PDF, conversion, pictures, OCR, archives, protection, rescue | 60 tests on Linux and Windows. Nine tools are also driven through the packaged interface. | `tests/test_tools.py`, [Windows run](https://github.com/iegy/modocs/actions/runs/51726942270) |
| PDF editor | Drawing, undo, redo, save in place and backup driven natively. The other editing tools are tested below the interface only. | same run |
| Mo Vault, Time Machine, Smart Compare, Automation | Driven natively with real files | same run |
| Mo Drop — Powered by Jisr | Room opens natively. Transfer, resume, pairing and refusal tested with a TLS client. No real phone yet. | same run, `Drop` tests |
| TMO documents and TMO Studio | View, convert, lock and Studio start driven natively. Saving from Studio has not been driven. | same run |
| Manual | Bilingual, searchable, generated from the tools' declarations, opens with F1 | `website/help.html` |
| Ten signature features | All pass through the packaged interface in Arabic and English and four palettes | [run](https://github.com/iegy/modocs/actions/runs/51832593864) |
| Large batches | One hundred Word files to compressed, watermarked PDF in 62 to 75 seconds on a CI machine | same run |
| Setup and Portable | Built in CI, not code-signed | `preview-release.yml` |

## Not done

- Acceptance on real Windows 10 and 11 workstations (R23), and with a physical printer and phone.
- Scanning from a device is written but has not been tried with a real scanner. Pictures and PDFs of scans work.
- Editing text in rotated PDF pages, and moving text to a new line.
- Performance on reference Windows hardware (R17).
- Code signing. No certificate exists.
- Android and Microsoft Store. The owner deferred both until the Windows version is accepted. The recorded Android engine failure came from build-tool paths pointing at the target folder instead of the host folder.
