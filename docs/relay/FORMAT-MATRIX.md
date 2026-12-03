# Windows document capabilities

This matrix distinguishes the shell from engine-only round trips. “Pending” requires fixture-based evidence. The native workstation gate is R23.

| Formats | Open in shell | Create / edit / save copy | PDF conversion | Print / preview |
|---|---|---|---|---|
| DOCX | Server GUI verified | Blank Writer, bilingual edit and create-only save/reopen verified | Verified | Pending |
| XLSX | Server GUI verified | Editable engine sessions; fixture edits/save verified in R02, per-format GUI fidelity pending | Verified | Live XLSX virtual print and native dialog cancellation verified on Server. Physical printer acceptance pending |
| PPTX | Server GUI verified | Editable engine sessions; fixture edits/save verified in R02, per-format GUI fidelity pending | Verified | Pending |
| UTF-8 TXT | Server GUI verified | Edit/save-copy verified | Pending | Pending |
| PDF | Dedicated PDFium viewer, bilingual fixture raster and direct logical text copy verified on Server | Read-only. PDF editing is R12 | — | Bilingual virtual output independently checked on Server. Physical printer acceptance pending |
| PNG | WIC viewer verified on Server | Rotate, flip, undo/redo, PNG and white-background JPEG copy verified | — | Pending |
| JPG, JPEG | WIC viewer verified in 100-cycle packaged tests | JPEG encoding independently decoded after editing a PNG. JPEG-source edit fidelity remains open | — | Pending |
| DOC, ODT, RTF, DOTX, OTT | Pending R08 | Pending | Pending | Pending |
| XLS, ODS, CSV, TSV, XLTX, OTS | Pending R09 | Pending | Pending | Pending |
| PPT, ODP, POTX, OTP | Pending R10 | Pending | Pending | Pending |
| LOG, Markdown, HTML, XML, JSON, EPUB, XPS | Pending R15 | Pending per format | Pending | Pending |
| TIFF, WebP, BMP, GIF, SVG, ODG, ICO, HEIC, MHTML, ZIP | Pending R13/R15 evaluation, including local decoding and license checks | Pending per format | Pending | Pending |
| DOCM, XLSM, PPTM | Refused by shell; macro and embedded active content blocked during OOXML preflight | Pending preservation review; never silently strip macros | Pending | Pending |

R18 verifies associations, offline packaging and fidelity. Default applications must remain under Windows user control. R16 evaluates optional Jisr interoperability using the public contract and reviewed licenses. [R02 engine evidence](R02-WINDOWS-ENGINE.md) · [R05 packaged GUI](https://github.com/iegy/modocs/actions/runs/47066008555/job/144113154020)

R07 verified all nine Mo Arabic marks in a saved and reopened DOCX, selection-only removal in DOCX and UTF-8 TXT, and undo/redo in saved DOCX copies on Server x64. Native cell, slide and PDF text contexts still need their own evidence. [Interactive checks and independent output inspection](R07-ARABIC-CLOSE.md)

R07.1 separates live Writer/Calc/Impress/TXT PDF export from saved-file conversion. The packaged staged Writer exported unsaved bilingual text verified with Poppler at 02708cc. PDFium implements a read-only page view; text extraction depends on Unicode mapping. WIC implements PNG/JPEG viewing, lossless rotation/flip of decoded pixels, undo/redo and create-only PNG/JPEG publication. JPEG encoding is lossy. R12 advanced PDF editing, R13 image adjustments and R23 native client gates remain open. See R07.1-STABILIZATION.md for artifact-specific results.
