# R10 blank-document opening

The owner's [Windows 10 workstation report](https://github.com/iegy/modocs/issues/5#issuecomment-7432527584) described slow opening and creation of empty documents, especially spreadsheets and presentations. DOCX felt relatively responsive. The owner tried product `7f7857a` and reported the functions they exercised working. The report does not enumerate individual successful cases or provide timings.

## Windows Server baseline

The [Windows baseline job](https://github.com/iegy/modocs/actions/runs/47484166948/job/145561908383) used the reviewed Portable ZIP with SHA-256 `cc6a71849617b71ab712a043e0ef296caf847f6f5e79ee7317b09e99309ec9c0`. The runner was Windows Server 2025 build 26100 with 2 AMD EPYC 7763 cores, 4 logical processors and 16 GiB RAM. MoDocs ran in Arabic with both Standard and Low memory policies. [Raw Standard samples](before-standard.csv) · [Raw Low samples](before-low.csv) · [Original artifact](https://github.com/iegy/modocs/actions/runs/47484166948/artifacts/15917443842)

Each condition has three fresh app processes. Each process opens the same case twice, closing the first tab between opens. The probe starts its clock at the shell create/open command after file and format choice. The first edit is a key in Writer, a committed cell value in Calc or a new slide in Impress. For keyboard focus it uses a pointer hit-test in the embedded editor. Saving, closing and checking the source bytes happen outside the edit timing. OS file cache was left in its normal state.

Each cell is the median in milliseconds for shell open / first edit.

| Mode and scenario | DOCX first | DOCX next | XLSX first | XLSX next | PPTX first | PPTX next |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard, new | 4479 / 4547 | 193 / 253 | 4377 / 4718 | 162 / 242 | 4606 / 4801 | 187 / 347 |
| Standard, saved blank | 5123 / 5203 | 417 / 481 | 4421 / 4738 | 214 / 302 | 4595 / 4788 | 210 / 369 |
| Low, new | 4629 / 4696 | 190 / 245 | 4269 / 4598 | 160 / 234 | 4439 / 4641 | 181 / 358 |
| Low, saved blank | 4977 / 5041 | 418 / 490 | 4371 / 4694 | 239 / 316 | 4443 / 4643 | 211 / 373 |

The Office lease and UNO connection took median 3.21–3.52 s on the first open. Native model creation/loading and preparation took 0.42–1.04 s. Protected snapshot and preflight cost at most 6 ms at the median for these blank samples. The largest first-open cost was engine startup. Saved blank DOCX spent longer in native model load and preparation than saved XLSX or PPTX on this runner. The DOCX, XLSX and PPTX first edits used different native actions. The Windows Server results describe this benchmark and cannot establish the workstation's timings or ordering.

The candidate starts its private Office process while the editing controller imports its modules, and removes the second workspace refresh at initial tab selection. Captions, consumer security settings and source protection use the existing opening path. Candidate measurements include separate peer creation, native load, model preparation, activation and first usable edit. This report will add the paired result from the matching candidate package.
