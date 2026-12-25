# Third-party components

Original MoDocs code is MPL-2.0. The Windows packages also contain the components
below, unmodified, with their own licence files. Versions and SHA-256 digests are
pinned in `src/windows/shell/build.ps1`, `stage_tools.ps1`, `stage_tmo.ps1` and
`src/tools/requirements-windows.txt`.

| Component | Version | Used for | Licence |
| --- | --- | --- | --- |
| LibreOffice (The Document Foundation) with its bundled Python | 26.8.3 | Word, spreadsheet and presentation editing | MPL-2.0 and the licences in `runtime/LICENSE.html` |
| PDFium through pypdfium2 | 5.13.0 (viewer), 5.16.0 (tools) | PDF view, print and text | BSD-3-Clause, Apache-2.0 and bundled notices |
| [TMO](https://github.com/iegy/tmo) engine and TMO Studio, Mohammed Hussein | 1.0.3 | `.tmo` documents | Apache-2.0, fonts OFL-1.1 |
| Microsoft WebView2 SDK | 1.0.4443.33 | Hosting TMO Studio | BSD-style (`WebView2-LICENSE.txt`); the runtime belongs to Windows |
| 7-Zip, Igor Pavlov | 26.06 | Archives | LGPL-2.1-or-later, BSD-3-Clause parts, unRAR restriction |
| Tesseract | 5.5.3 | Text recognition | Apache-2.0 |
| Tesseract `tessdata_best` models, Arabic and English | commit `e12c65a` | Text recognition | Apache-2.0 |
| Libraries loaded by Tesseract (Leptonica, libtiff, jbigkit, libiconv, libintl, libidn2, libunistring, curl, OpenJPEG, libwebp and others) | as in the official 5.5.3 Windows installer | Text recognition, in Tesseract's own process | BSD, MIT, LGPL and, for jbigkit, GPL-2.0-or-later. Sources: [MSYS2](https://packages.msys2.org/) |
| pikepdf with qpdf | 10.19.0 | PDF editing | MPL-2.0, Apache-2.0 |
| pyHanko, certvalidator, asn1crypto, oscrypto | 0.38.2, 0.33.2, 1.5.1, 1.3.0 | PDF signatures | MIT |
| cryptography with OpenSSL | 51.0.1 | Vault, versions, Mo Drop | Apache-2.0 or BSD-3-Clause |
| fpdf2 | 2.9.0 | Text and picture layers | LGPL-3.0-only |
| Pillow, lxml, fontTools, uHarfBuzz, segno, olefile | see lock file | Pictures, XML, fonts, QR codes, old Office files | MIT-CMU, BSD-3-Clause, MIT, Apache-2.0, BSD |
| aiohttp and its helpers, attrs, certifi, cffi, idna, packaging, pycparser, tzdata, tzlocal, uritools | see lock file | Required by the packages above. MoDocs makes no internet requests with them. | Apache-2.0, MIT, MPL-2.0, BSD |
| Amiri font | 1.000 | Arabic text added to PDFs | OFL-1.1 |

## Android application

Downloads and SHA-256 digests are pinned in `tools/android/`.

| Component | Version | Used for | Licence |
| --- | --- | --- | --- |
| Collabora Online for Android with its LibreOffice engine | `co-26.04-2026-10-13` | Documents, sheets and slides | MPL-2.0 and the licences shown in the application |
| Pyodide with CPython | 314.0.8 | Running the tools | MPL-2.0, PSF-2.0 |
| Tesseract, built by tesseract.js-core, and `tessdata_fast` | 6.1.2 | Text recognition | Apache-2.0 |
| 7-Zip, built by 7z-wasm | 1.2.0, from 7-Zip 24.09 | Archives | LGPL-2.1-or-later, unRAR restriction |
| pikepdf with qpdf, built by `pikepdf-wasm.sh` | 10.19.0, 12.4.4 | PDF editing | MPL-2.0, Apache-2.0 |
| The Python packages in `phone-packages.json` | see that file | As on Windows | As above |
| AndroidX | see the build files | System interfaces | Apache-2.0 |

**Replacing fpdf2 or another library.** Its plain source files are in
`toolbox/`. MoDocs checks that folder against `toolbox.sha256`, a text file. After
changing a library, put the new SHA-256 of each changed file there.

**Mo Drop — Powered by Jisr** follows the behaviour described by the owner's
[Jisr](https://github.com/iegy/Jisr) project. No Jisr code is included.

"LibreOffice", "Microsoft" and "WebView2" are trademarks of their owners. No
endorsement is implied. The artwork in `brand/` belongs to the MoDocs project.
