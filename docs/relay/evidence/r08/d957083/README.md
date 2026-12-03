# Windows Writer round trips at d957083

The GitHub artifact's verified SHA-256 is `74465334024240043848be908b32d869c8153d86becd97e84387ce9289293b7d`. Setup and Portable each passed legacy DOC and RTF creation, actual keyboard edits and independent saved-file readback. Both created new DOCX and ODT documents from the native templates while preserving the originals. Portable forced low-memory mode. Setup ran in standard mode.

Both ODT scenarios displayed a Windows file picker validation dialog for `writer-source.png`. The project command was still open when the harness advanced. Independent inspection of both saved ODTs found no image element or Pictures member. The files retained the bilingual text, two-row table and Arabic annotation. The ODT image, search, spelling, preview and printing steps are still open on this revision. The earlier basic ODT edit, recovery and PDF checkpoint remains separately verified.

[Workflow](https://github.com/iegy/modocs/actions/runs/47217740675) · [Verified archive](https://github.com/iegy/modocs/actions/runs/47217740675/artifacts/15781771160)
