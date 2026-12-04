# Windows Server performance for bb86ced

The Setup and Portable launch inputs match the [package manifest](../windows-bb86ced/SHA256SUMS). Ten observations per scenario were recorded on Windows Server 2025, build 26100, on two AMD EPYC 9V45 cores with four logical processors. The constrained process tree had a 900 MiB limit. P95 is nearest rank. The downloaded archive SHA-256 matched GitHub’s digest, `5d492b09c347e980273b5651fb1feb6b9bf24efce5682815eb5e45ba36457be9`. [Original archive](https://github.com/iegy/modocs/actions/runs/47349887182/artifacts/15849599781) · [Performance job](https://github.com/iegy/modocs/actions/runs/47349887182/job/145102720001)

| Scenario | Median / p95 elapsed ms | Median / p95 private MiB |
|---|---:|---:|
| shell_ready | 367 / 394 | 33.0 / 33.1 |
| first_writer | 4247.5 / 4549 | 408.8 / 409.6 |
| warm_writer | 312.5 / 332 | 413.9 / 414.3 |
| two_office_tabs | 436.5 / 487 | 453.7 / 454.6 |
| small_pdf | 292 / 308 | 427.9 / 428.6 |
| small_image | 36 / 772 | 413.7 / 414.6 |

Cold Writer exceeded the three-second and 300 MB targets on this host. The prior R07.3 measurements, reference PC budgets and native Windows 10/11 gates remain in the owner ledger.

[Mohammed Hussein | iegy.net](https://iegy.net)
