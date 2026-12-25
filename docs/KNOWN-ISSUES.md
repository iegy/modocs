# Known issues

- Tested on Windows Server 2025 in CI. Real Windows 10 and 11 PCs, printers and phones are not yet covered.
- Packages are not code-signed, so SmartScreen may warn.
- PDF text editing changes one line at a time and needs an upright page. A longer replacement can cover the text beside it. A font that lacks a needed letter is replaced.
- Text search and copy from a PDF depend on the text stored in it. Some Arabic PDFs store wrong text although they look right.
- Recovery cannot restore changes made after the last successful checkpoint. See [R07.1](relay/R07.1-STABILIZATION.md).
- ZIP passwords must use English letters, digits and symbols. 7Z accepts Arabic.
- The phone warns about the Mo Drop certificate because the PC makes it for itself.
