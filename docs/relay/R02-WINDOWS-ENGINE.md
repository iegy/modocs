# R02 · Windows offline office engine

## Runtime and provenance

R02 started from `develop` at `2d75e380378753c0a72581d7b8e67cae187cb2cd` after PR #7. Collabora's Windows snapshot listing did not establish a stable binary with its matching source, checksum and redistribution evidence. This proof follows the R01 fallback using the official LibreOffice 26.8.3 x64 MSI. [R01 matrix](R01-ENGINE-FEASIBILITY.md) · [Collabora snapshot listing](https://pkgs.collaboraoffice.com/downloads/Collabora-Office-Windows-Snapshot/) · [Foundation MSI metadata](https://download.documentfoundation.org/libreoffice/stable/26.8.3/win/x86_64/LibreOffice_26.8.3_Win_x86-64.msi.mirrorlist)

The Windows job verified Authenticode signed by The Document Foundation and SHA-256 `0e6918c273eabbdbbd800ee0dacbbf130a14c13c2e4cec861b06dd59e015bf94`. It extracted the installer administratively into a private directory and ran the bundled native engine from that layout. Source tag `libreoffice-26.8.3.1` peels to `861effc5289d539f15c4c18d1ba8579ffd78728b`. The upstream source archive checksum is `83006a81376988d04a73eaa4dcf44f6f12774a81fd763726406a831905a9de28`. [Source tag](https://github.com/LibreOffice/core/tree/libreoffice-26.8.3.1) · [Source archive checksum](https://download.documentfoundation.org/libreoffice/src/26.8.3/libreoffice-26.8.3.1.tar.xz.sha256)

LibreOffice publishes under MPL-2.0 with component notices. The extracted root `LICENSE.html` hash was `b6bab46903cb571ed658514c28eb420aa4b398443d8f64a65a229157f51a0e6b`. The run also recorded notice hashes for Python components and dictionary extensions. The test package is confined to the ephemeral runner. The job uploads synthetic documents, hashes and logs. Any later distribution needs the corresponding-source offer, a per-component notice inventory and a trademark review under the MoDocs identity. [LibreOffice licenses and trademark policy](https://www.libreoffice.org/licenses/) · [Recorded notice inventory](https://github.com/iegy/modocs/actions/runs/47037407532/job/144016959738)

## Verified offline round trips

The free public `windows-2025` x64 runner reported Windows Server 2025 Datacenter 10.0.26100, image `20261123.321.1`. The engine ran in its own app-local Win32 process with an isolated profile. The controller used a unique local UNO named pipe. It opened files with macro execution and external document updates disabled. [Windows run](https://github.com/iegy/modocs/actions/runs/47037407532) · [Execution log](https://github.com/iegy/modocs/actions/runs/47037407532/job/144016959738)

The control connected to a public TCP address before isolation. Windows then reported 45 active outbound block rules for the runtime executables, including `soffice.bin` and bundled Python. The same Python process image received Windows socket error 10013 before and after the document tests. The GitHub runner retained its network access to send logs and outputs.

| Format | Save and reopen evidence | Independent OOXML check |
| --- | --- | --- |
| DOCX | Modified English and Arabic paragraphs and a table cell, retained a second cell and appended an image. | Verified saved paragraph text and RTL flag, table contents and the pixel data of both relationship-linked images. |
| XLSX | Changed a formula to `=A2*B2`, calculated 42, applied bold and a background color. | Verified formula XML, cached value, input cells and label, and the font and fill selected by the cell style. |
| PPTX | Edited slide text and added an image. | Verified slide count, edited text and exact pixel data for the original and inserted images. |

All five input digests remained identical. The output hashes are in the run log and the test files are in the `r02-windows-evidence` artifact. The downloaded artifact matched GitHub's SHA-256. Re-running the verifier locally produced the same output digests. The original fixtures and disposable copies with modified DOCX table text, XLSX formula or PPTX slide text were rejected. The downloaded files also opened with python-docx, openpyxl and python-pptx, which confirmed the requested edits and preserved content. [Verifier](../../src/windows/engine-probe/verify.py) · [Artifacts](https://github.com/iegy/modocs/actions/runs/47037407532#artifacts)

## Package and platform evidence

The MSIX follow-up stages the same engine under the existing MoDocs Store identity, uses the existing test-signing and installation harness, and exercises an activated package entry point with Windows package identity. The package opens the same fixtures with outbound rules applied to the installed paths. The job checks the saved XML independently before uninstall. In the first MSIX run, MakeAppx, test signing, installation and package activation succeeded. The packaged LibreOffice Python launcher then timed out during the first network control, before any packaged edits. The upstream launcher starts another process and waits for it. The next run tests the actual bundled interpreter directly with explicit Python and UNO settings and separates the socket control from UNO initialization. The MSI log places `python313.dll` in `program` and the interpreter in a nested `bin` directory. The test package also stages a copy of the interpreter alongside the DLL, where the packaged loader searches for it. [Microsoft packaged DLL search order](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order#standard-search-order-for-packaged-apps) [First package log](https://github.com/iegy/modocs/actions/runs/47037903818/job/144018637275) · [Upstream launcher source](https://github.com/LibreOffice/core/blob/861effc5289d539f15c4c18d1ba8579ffd78728b/pyuno/zipcore/python.cxx)

The second MSIX run verified the relocated interpreter and the packaged egress control with Windows socket error 10013. The Office launcher returned `0xC0000409` before the UNO pipe opened. The app-local round trips outside MSIX passed again. The follow-up tests the native `soffice.bin` entry point directly and captures Windows crash events. [Second MSIX run](https://github.com/iegy/modocs/actions/runs/47039182731) · [Upstream Windows launcher](https://github.com/LibreOffice/core/blob/861effc5289d539f15c4c18d1ba8579ffd78728b/desktop/win32/source/loader.cxx)

The direct native entry point also exited with `0xC0000409`. Windows Application Error event 1000 identified LibreOffice `soffice.bin` 26.8.3.1 as the faulting process and `ucrtbase.dll` 10.0.26100.33648 as the faulting module. Its recorded package identity was `iegy.netMOHAMMEDHUSSEIN.MoDocs_0.0.1.0_x64__g4tsa1896qc42`. This narrows the problem to native startup after package activation and Python egress verification. The faulting module and status alone do not identify the underlying cause. The app-local round trips and independent checks passed again in the same job. [Native startup and Windows events][direct-msix]

The repeatable pull-request gate verifies the app-local engine. The following MSIX diagnostic compares the installed engine with an app-private writable copy.

The Foundation lists Windows 10 and 11 for this release. This verification uses Windows Server CI with Win32 headless integration. Windows 10 and 11 client UI, visual fidelity beyond the checked document structures and pixels, and production Store certification need separate evidence. [Upstream system requirements](https://www.libreoffice.org/get-help/system-requirements/)

## WindowsApps and writable-layout follow-up

PR #8 was merged as a partial checkpoint at `29ed037bd7948ca9e49c5a79a010c69ab99dd84a`. The follow-up uses the signed, SHA-256-pinned LibreOffice 26.8.3 MSI and one test-signed MSIX on the free Windows x64 runner. The regular app-local test is the control. Both packaged trials use the same activated MoDocs process, the direct `soffice.bin` command and separate profiles and fixture copies. The staged engine copied to the package's private LocalCache comes from the same inputs as the signed package. The driver compares hashes for the interpreter, `soffice.bin`, `mergedlo.dll` and `fundamental.ini`, and checks that the LocalCache program directory accepts a temporary test file. [Owner checkpoint](https://github.com/iegy/modocs/issues/5#issuecomment-7368723125) · [Windows package file behavior](https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes)

Each location has outbound block rules for its executable images and must report Windows socket error 10013 before and after the engine trial. The driver records the engine process's package identity, LibreOffice warnings and Windows Application Error events when present. Whenever a trial starts successfully, it must run the existing DOCX, XLSX and PPTX acceptance tests and pass the independent OOXML checker. Package identity validation and test signing apply to the same package used in both trials.

A source push on a `feature/r02-msix-*` diagnostic branch runs the two layouts in one job. Pull requests retain the app-local acceptance check. The diagnostic artifacts contain the application log, per-trial startup logs if available, crash events and any verified synthetic output. The runner keeps the runtime and signed test package private.

The comparison ran at `6075ca4d0743ddfc7d5595047570f356426577ac`. The app-local `soffice.exe` control opened, edited, saved and reopened all three documents on the same Windows runner. The independent checker passed during CI and on the downloaded archive. The five input hashes were unchanged. The installed package matched the existing MoDocs identity, with 47 active outbound rules for the installed layout and 46 for the writable runtime. Both trials received socket error 10013 before and after the engine attempt. The four checked runtime file hashes matched, including `soffice.bin` SHA-256 `b96aa13d0bf7569a28fba0e50350679e2d9c3632593fc04382390f0d0c41f7e4`. [Comparison job][msix-comparison] · [Artifact][msix-artifact]

| Attempt | Native process identity | Observed startup result |
| --- | --- | --- |
| 1. Installed `WindowsApps` runtime | MoDocs package full name | `soffice.bin` exited with `0xC0000409` before UNO opened. Windows Application Error event 1000 named `ucrtbase.dll` 10.0.26100.33648. |
| 2. Package-private writable `LocalCache` copy | `GetPackageFullName` returned 15700 (`APPMODEL_ERROR_NO_PACKAGE`) | `soffice.bin` exited with status 0, but the UNO pipe never opened within 30 seconds. Windows event 1000 named `KERNELBASE.dll` 10.0.26100.33822 and recorded exception code `0x00000000`. |

Both outcomes in `outcomes.json` are false. The writable copy changed the observed failure and the engine process's identity, so this run cannot isolate writability from the identity and path changes. Exit status 0 in the second trial is not a passing round trip. No per-trial LibreOffice warning file was produced. The archive retains the controller log, both Windows events and the passing app-local documents. Its verified SHA-256 is `d28948f9b278cc525b8a42c235568a04b47a1de6d4394245945205b982709ee7`. [Windows error 15700](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--12000-15999-#appmodel_error_no_package) · [Outcome and logs][msix-artifact]

R02 is blocked on packaged startup. The two requested attempts exhausted this shift's diagnostic scope. A future targeted experiment can compare `soffice.exe` with direct `soffice.bin` in the same writable layout, checking the wrapper's startup arguments and package identity while keeping the offline and OOXML gates. The existing successful app-local control uses `soffice.exe`. Run that launcher comparison before repeating a full package job. [Upstream Windows launcher](https://github.com/LibreOffice/core/blob/861effc5289d539f15c4c18d1ba8579ffd78728b/desktop/win32/source/loader.cxx)

## Reproduction

The workflow runs on pull requests to `develop` that touch the Windows proof. It installs the pinned verifier dependency, downloads and checks the pinned MSI, then runs this command on the standard Windows x64 image with an elevated PowerShell session. Use fresh working and evidence directories. Add `-TestMsix` to exercise the package diagnostic with .NET and the Windows SDK tools. The workflow also exposes a manual `test_msix` input.

```powershell
python -m pip install Pillow==13.0.0
./src/windows/engine-probe/run.ps1 -Work "$env:RUNNER_TEMP/r02-engine" -Evidence "$env:RUNNER_TEMP/r02-evidence"
```

To inspect downloaded artifacts on a separate machine, run the verifier with the checked-in fixtures and the archived input manifest.

```bash
python src/windows/engine-probe/verify.py tests/fixtures/windows-engine evidence/input-sha256.json --outputs evidence/documents
```

[direct-msix]: https://github.com/iegy/modocs/actions/runs/47040426334/job/144027097882

[msix-comparison]: https://github.com/iegy/modocs/actions/runs/47042957266/job/144035647705
[msix-artifact]: https://github.com/iegy/modocs/actions/runs/47042957266/artifacts/15688707343
