# TMO engine and TMO Studio

MoDocs opens, converts, locks and creates `.tmo` documents with the owner's own
[TMO project](https://github.com/iegy/tmo), Copyright (c) 2026 Mohammed Hussein,
Apache License 2.0.

| | |
|---|---|
| Version | 1.0.3 |
| Commit | `97aed66b4dd176f6f51629d35f0e609404833b1b` |
| Used as | `tmo-format` Python extension (Rust) and the TMO Studio pages with their WebAssembly core |
| Changes | None on Windows. MoDocs supplies the same host functions the TMO desktop app supplies. For Android, `tools/android/python-wasm.sh` removes the marks for JavaScript pages before building the same code for the phone's Python. |

Nothing prebuilt is stored here. `src/windows/shell/stage_tmo.ps1` clones the
pinned commit and builds both parts on the packaging runner. The `LICENSE` and
`NOTICE` files of that commit ship with MoDocs.

To move to a newer TMO: change the commit and version in `stage_tmo.ps1` and in
this table, then run the tool tests.
