# Refreshed R07.3 candidate performance

The Windows Server 2025 job completed the paired Setup and Portable comparison and the 900 MiB application-tree cap scenario for `775c7b6974448bb647c616f89fb3ece43fd01807`. The historical CSV name `R07.1.csv` contains the refreshed R07.3 candidate. These raw copies use LF in Git. [Performance job](https://github.com/iegy/modocs/actions/runs/47333525915/job/145046871521) · [Original archive](https://github.com/iegy/modocs/actions/runs/47333525915/artifacts/15842157328)

Each constrained row below has ten samples on the AMD EPYC 7763 Windows Server host. P95 uses the nearest rank.

| Scenario | Time median / p95 | Tree-private RAM median / p95 |
|---|---:|---:|
| Home ready | 674 / 865 ms | 32.9 / 33.0 MiB |
| Cold Writer | 6,413 / 6,666 ms | 407.1 / 408.5 MiB |
| Warm Writer | 510 / 829 ms | 413.9 / 414.8 MiB |
| Small PDF | 466 / 629 ms | 426.8 / 428.8 MiB |
| Small image | 58 / 1,598 ms | 412.7 / 414.4 MiB |

The paired median cold Writer open was 6,054 ms for Portable and 6,438 ms for Setup, against 9,950 ms and 10,717 ms for their R07 baselines on the same host. The existing cold Writer latency and memory targets remain unmet in the constrained Server samples. The small-image p95 also exceeded one second. Native i3-4130/4 GB Windows 10 measurements remain outstanding. [Reference requirements](../../../WINDOWS-QUALITY.md#r071-mandatory-low-spec-reference)
