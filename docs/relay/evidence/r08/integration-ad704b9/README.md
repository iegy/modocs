# Mo Writer integration review at ad704b9

The full Windows workflow reused the development package built at `4c9727a2e459d6c97dd3f18fcedc28277773ec12`. The package build was skipped on the review run. The hosted suite passed staged and packaged regressions, both 100-cycle mixed suites, format and template round trips, Arabic hover, live PDF, independent Writer and spreadsheet virtual printing, two-page Writer preview, comparative measurements and exact Setup/Portable publication. The Windows engine proof passed. General CI passed on retry after the first run passed all 35 tests and timed out before the asset step finished.

| Development package | SHA-256 of download |
|---|---|
| Setup | `14153d26b0f5e7e87ebaf80bf0dd46171675a8c927ef37f02870184cdb8747d6` |
| Portable | `85710118300bd3f80c77899967031c880d61f4addc2a43b634907a08ca47c721` |

The desktop archive SHA-256 is `c7e5883503160f7c5822b5731a37dffc1ce294ad0501d20faad3fb81bab4814a`. The performance archive SHA-256 is `4f431bef6f4d460912a7a5576f8248e063670ffe738dbb117f9ac89a849c50af`.

## Windows Server results under a 900 MiB application job cap

The host was Windows Server 2025 x64 build 26100 on AMD EPYC 7763, with four visible logical processors. Each short scenario has ten samples. The p95 is the nearest-rank 95th percentile. Values are median / p95.

| Scenario | Time (ms) | Tree private memory (MiB) |
|---|---:|---:|
| Shell ready | 267.5 / 278 | 29.58 / 29.66 |
| Idle workspace | — | 30.66 / 30.73 |
| Cold Writer | 5583 / 5757 | 407.57 / 409.23 |
| Warm Writer | 490.5 / 493 | 413.99 / 415.23 |
| Small PDF | 442 / 498 | — |
| Small image | 52 / 774 | — |

The Office `soffice.bin` process accounted for a median 335.35 MiB during cold Writer. The same-worker paired run measured median cold Writer at 9,077 ms for the baseline and 5,619 ms for the Portable candidate, and 9,099 ms and 5,709 ms for the Setup candidate. The paired CSV uses the legacy filename `R07.1.csv` for the candidate. Its input metadata records the tested hashes. The owner's cold Writer target is under 3 seconds and tree-private target is under 300 MB. The native i3-4130/4 GB Windows 10, Windows 11, physical printing and remaining release gates stay open.

[Complete Windows integration](https://github.com/iegy/modocs/actions/runs/47227249355) · [Windows engine proof](https://github.com/iegy/modocs/actions/runs/47227249268) · [General CI](https://github.com/iegy/modocs/actions/runs/47227249286) · [Desktop evidence](https://github.com/iegy/modocs/actions/runs/47227249355/artifacts/15785882189) · [Raw benchmarks](https://github.com/iegy/modocs/actions/runs/47227249355/artifacts/15785042214) · [Setup](https://github.com/iegy/modocs/actions/runs/47227249355/artifacts/15784762482) · [Portable](https://github.com/iegy/modocs/actions/runs/47227249355/artifacts/15785122016)
