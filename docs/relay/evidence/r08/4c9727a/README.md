# Verified Windows PDFium Writer preview and printing at 4c9727a

The packaged desktop archive SHA-256 is `72d71b7a686ecd9eb338d50c58c90937b48fa530897534ce9bf5d6db9465acb4`. Setup in standard mode and Portable in forced low-memory mode showed both pages of the pinned two-page ODT through the new preview. Both real Page Down interactions showed page 2 and Page Up restored page 1. The captured Arabic preview says page 1 of 2 and page 2 of 2 and contains the distinct bilingual text. The independent Poppler source check and image comparison both passed, with 284 differing content pixels on page change and zero on return for each distribution. The one-page virtual prints independently matched the source glyph coverage and page geometry in both packages.

Run `python3 src/windows/shell/test/inspect_print.py --writer docs/relay/evidence/r08/4c9727a` with Pillow and Poppler installed to inspect the archived artifacts again. Native physical printer and reference hardware acceptance remain in the release gates.

[Exact Windows package candidate](https://github.com/iegy/modocs/actions/runs/47226011903) · [Verified desktop archive](https://github.com/iegy/modocs/actions/runs/47226011903/artifacts/15783619784) · [Independent log](independent-preview-and-print.log)
