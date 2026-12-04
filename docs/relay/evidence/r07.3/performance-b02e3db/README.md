# First R07.3 candidate performance

The Windows Server 2025 run measured candidate `b02e3db28a3f283fce53c7acce31fa20b9600e59` on matched hosts. Portable and Setup comparisons interleaved ten launches per build against the existing R07 baseline. The legacy `R07.1.csv` filename contains the R07.3 candidate samples. Under the 900 MiB application-tree job cap, the host reported an AMD EPYC 9V74 with four logical CPUs. The raw CSV and host records are preserved with LF line endings. [Performance job](https://github.com/iegy/modocs/actions/runs/47330773196/job/145036477339) · [Original sample archive](https://github.com/iegy/modocs/actions/runs/47330773196/artifacts/15840626188)

| Measurement | R07 baseline median | R07.3 candidate median / p95 |
|---|---:|---:|
| Setup Home ready | 141 ms | 381 / 386 ms |
| Portable Home ready | 141 ms | 377 / 471 ms |
| Setup cold Writer | 9,019 ms | 5,444 / 5,639 ms |
| Portable cold Writer | 8,909 ms | 5,450 / 5,947 ms |
| Constrained Home ready | — | 425 / 437 ms |
| Constrained warm Writer | — | 477 / 486 ms |
| Constrained cold Writer | — | 5,462 / 6,081 ms |
| Constrained cold Writer tree private | — | 408 / 409 MiB |

The constrained cold Writer profile attributes a median 3,037 ms to UNO connection and 1,662 ms to model load. Cold Writer time and memory exceed the existing targets of 3 seconds and 300 MB. Native Windows 10 reference hardware remains a separate release gate. The observed server run preserves the measured gap. [Constrained stages](constrained/samples/open-stages.csv) · [Reference budgets](../../../WINDOWS-QUALITY.md#r071-mandatory-low-spec-reference)
