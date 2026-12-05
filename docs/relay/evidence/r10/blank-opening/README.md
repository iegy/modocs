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

The candidate starts its private Office process while the editing controller imports its modules, and removes the second workspace refresh at initial tab selection. Captions, consumer security settings and source protection use the existing opening path. Candidate measurements include separate peer creation, native load, model preparation, activation and first usable edit.


## Paired results for product `7a43e33`

Both Windows Server 2025 build 26100 runners reported an AMD EPYC 9V45, 2 cores, 4 logical processors and 16 GiB RAM. Each runner alternated the exact reviewed and candidate Portable ZIPs. The candidate Portable SHA-256 was `14835a54982b1453f9873be165432fd57cc50d30d290fb3c6fd33bc705e3dbf7`. Each run recorded 72 opening and first-edit samples per version. All 288 samples had a first native edit on the initial attempt and passed the save, close and original-bytes checks. Each cell shows the median open / first edit in milliseconds before → after within one runner.

### First runner

| Memory and operation | DOCX first | DOCX next | XLSX first | XLSX next | PPTX first | PPTX next |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard, new | 3642 / 3720 → 3682 / 3741 | 122 / 184 → 129 / 192 | 3612 / 3850 → 3370 / 3640 | 116 / 196 → 116 / 198 | 3677 / 3813 → 3545 / 3663 | 123 / 229 → 128 / 254 |
| Standard, saved | 4025 / 4080 → 3943 / 4002 | 284 / 333 → 280 / 331 | 3586 / 3821 → 3438 / 3863 | 155 / 234 → 156 / 231 | 3448 / 3583 → 3295 / 3443 | 144 / 282 → 142 / 247 |
| Low, new | 3725 / 3800 → 3396 / 3452 | 129 / 182 → 119 / 192 | 3342 / 3599 → 4805 / 5053 | 113 / 189 → 114 / 191 | 3918 / 4065 → 3869 / 3999 | 126 / 265 → 132 / 238 |
| Low, saved | 3734 / 3800 → 4059 / 4123 | 274 / 339 → 277 / 348 | 3489 / 3724 → 3360 / 3596 | 160 / 235 → 165 / 236 | 3830 / 3957 → 3585 / 3728 | 151 / 277 → 151 / 272 |

[Raw samples and environment](paired-7a43e33) · [Original comparison job](https://github.com/iegy/modocs/actions/runs/47484729890/job/145565148794)

### Repeat on an independent runner

| Memory and operation | DOCX first | DOCX next | XLSX first | XLSX next | PPTX first | PPTX next |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard, new | 2635 / 2697 → 2492 / 2549 | 115 / 183 → 114 / 177 | 2496 / 2734 → 2322 / 2545 | 108 / 186 → 111 / 192 | 2783 / 2902 → 2561 / 2687 | 106 / 217 → 107 / 216 |
| Standard, saved | 3071 / 3143 → 2769 / 2828 | 261 / 329 → 263 / 315 | 2530 / 2758 → 2481 / 2727 | 149 / 219 → 148 / 219 | 2687 / 2798 → 2589 / 2724 | 128 / 232 → 124 / 248 |
| Low, new | 2622 / 2679 → 2588 / 2662 | 113 / 181 → 112 / 159 | 2337 / 2579 → 2434 / 2659 | 101 / 198 → 105 / 188 | 2600 / 2733 → 2602 / 2724 | 110 / 229 → 113 / 207 |
| Low, saved | 2806 / 2857 → 2845 / 2923 | 262 / 321 → 258 / 308 | 2533 / 2751 → 2504 / 2732 | 152 / 220 → 148 / 231 | 2629 / 2765 → 2639 / 2756 | 128 / 236 → 126 / 235 |

[Raw samples and environment](repeat-7a43e33) · [Repeated comparison job](https://github.com/iegy/modocs/actions/runs/47485265052/job/145565368355)

Standard first edit when creating a blank XLSX improved by 210 and 189 ms. New PPTX improved by 150 and 215 ms. DOCX changed by +21 and −148 ms. Opening a saved XLSX improved by 148 and 49 ms. Its first edit varied by +42 and −31 ms. Saved PPTX improved on both runners. Subsequent operations remained in the same range.

Low-memory new XLSX first edit increased by 1454 and 80 ms. The larger increase fell in engine lease/UNO connection. In the first run this stage moved from 2671 to 4103 ms at the median while native load and preparation changed from 313 to 315 ms. In the repeat it moved from 1754 to 1851 ms. The private-engine overlap applies to Standard. Low memory uses the existing shared engine. The measured Low result remains open for diagnosis on native Windows 10 and should be checked alongside the first and next opens there.

### Where the time went on the repeat runner

The dominant phase remained the first engine lease and UNO connection. The repeat results below show medians in milliseconds. The candidate runs some Standard engine startup and controller import work at the same time, so these stage durations overlap. Native model preparation is included in the same model interval as load on the reference. The candidate records both separately.

| Memory and operation | File | App to ready | First engine | First imports | First snapshot | First model | Candidate peer / load / prepare / activate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard, new | DOCX | 397 → 409 | 1895 → 1866 | 223 → 224 | 0 → 0 | 417 → 429 | 15 / 375 / 51 / 2 |
| Standard, new | XLSX | 407 → 411 | 1906 → 1861 | 230 → 240 | 0 → 0 | 272 → 274 | 16 / 247 / 28 / 2 |
| Standard, new | PPTX | 404 → 402 | 2000 → 1951 | 232 → 227 | 0 → 0 | 426 → 432 | 16 / 413 / 17 / 4 |
| Standard, saved | DOCX | 400 → 401 | 1995 → 1948 | 229 → 231 | 1 → 1 | 689 → 628 | 16 / 592 / 34 / 5 |
| Standard, saved | XLSX | 403 → 404 | 1895 → 1940 | 228 → 222 | 1 → 1 | 308 → 318 | 15 / 291 / 27 / 7 |
| Standard, saved | PPTX | 402 → 408 | 1894 → 1948 | 230 → 229 | 3 → 3 | 457 → 450 | 15 / 435 / 15 / 2 |
| Low, new | DOCX | 400 → 404 | 1852 → 1844 | 252 → 245 | 0 → 0 | 430 → 425 | 15 / 371 / 56 / 2 |
| Low, new | XLSX | 399 → 402 | 1754 → 1851 | 243 → 241 | 0 → 0 | 266 → 290 | 15 / 260 / 26 / 2 |
| Low, new | PPTX | 407 → 410 | 1855 → 1862 | 250 → 253 | 0 → 0 | 420 → 426 | 15 / 410 / 15 / 2 |
| Low, saved | DOCX | 406 → 413 | 1846 → 1851 | 241 → 245 | 1 → 1 | 636 → 656 | 16 / 617 / 39 / 3 |
| Low, saved | XLSX | 402 → 399 | 1863 → 1858 | 251 → 245 | 1 → 1 | 314 → 315 | 16 / 289 / 26 / 8 |
| Low, saved | PPTX | 400 → 414 | 1856 → 1867 | 251 → 246 | 3 → 3 | 445 → 449 | 15 / 436 / 16 / 2 |
