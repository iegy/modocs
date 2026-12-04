# Candidate Windows Server measurements

Windows Server 2025 ran candidate e8a771c on an AMD EPYC 7763 with two exposed cores and four logical processors. The constrained run limited the application process tree to 900 MiB. Each scenario shown has ten samples. P95 uses nearest rank. [Performance job](https://github.com/iegy/modocs/actions/runs/47340261076/job/145071970400) · [Original archive](https://github.com/iegy/modocs/actions/runs/47340261076/artifacts/15846279061)

| Scenario | Median / p95 time (ms) | Median / p95 tree-private memory (MiB) |
| --- | ---: | ---: |
| shell_ready | 688 / 782 | 33.0 / 33.0 |
| first_writer | 5,924 / 6,235 | 408.2 / 409.4 |
| warm_writer | 506 / 522 | 414.0 / 415.3 |
| small_pdf | 452 / 485 | 427.8 / 429.8 |
| small_image | 58 / 686 | 413.4 / 415.4 |

The existing small Office targets are under three seconds to open and under 300 MB for Writer. Cold Writer exceeded both on this Server host. Native i3-4130 / 4 GB Windows 10 verification remains open. The installed and portable folders contain interleaved R07 baseline and candidate measurements and input digests. [Reference requirements](../../../WINDOWS-QUALITY.md#r071-mandatory-low-spec-reference)

[Mohammed Hussein | iegy.net](https://iegy.net)
