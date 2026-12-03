# R01 · Office engine feasibility

3 December 2026 · Base `6188158f89d420ea68ca993f873bddb573abcadb` from merged PR #6.

Collabora is the first candidate to test on Windows x64 and Android ARM64. LibreOffice is the Windows fallback. ONLYOFFICE provides a desktop comparison for OOXML fidelity. The Android build evidence identifies a native-tool directory mismatch and gives R03 a bounded experiment. Both platforms still need an embedded offline edit, save and reopen proof. [R00 merge](https://github.com/iegy/modocs/pull/6) · [Provisional ADR](../adr/0002-engine-proof-order.md)

## Evidence matrix

| Candidate and evaluation pin | Windows x64 | Android ARM64 | Redistribution, maintenance and fidelity |
| --- | --- | --- | --- |
| **Collabora Office** · Release-series source tag `co-26.04-2026-10-13`, peeled commit `8a967e9a09d7312ff56384f3e8ea24902dfab160`. The stable branch pointed at `ddbc7831a69445933306413d2d013c163398b03a` on the evaluation date. | The upstream desktop recipe builds the engine, web assets and CODA application into a runnable tree. It uses MSVC/Visual Studio 2026 and MSYS2. The tagged tree includes an APPX packager and a Windows Desktop manifest with minimum version `10.0.17763.0` and a VC runtime dependency. The declaration needs installation and editing checks on Windows 10 and 11. The Store listing and snapshot APPX establish product and packaging precedent. A matching redistributable binary, exact source and checksum still need to be established for MoDocs. [Windows recipe][co-win] · [Tagged manifest][co-appx] · [Upstream APPX snapshots][co-snapshots] · [Store listing][co-store] | The upstream app builds its native engine on Linux/macOS, then packages it with Gradle. The tagged Gradle configuration declares NDK `29.0.14206865`, min SDK 26, and compile/target SDK 37. Use the Gradle pin for the toolchain. The tagged README has an older example NDK path. ARM64 configuration succeeded on the historical revision, and its subsequent builds failed as detailed below. [Android recipe][co-android] · [Tagged Gradle config][co-gradle] · [Configure run][android-configure] | The repository declares MPL-2.0 for the main code and additional component licenses, including the browser notices. Track the source revision, patches, external tarball checksums, bundled fonts and notices per artifact. Treat trademark permission and package identity separately from the source license. Gerrit is the active upstream, with security fixes to track on the release branch. Vendor OOXML support warrants checking DOCX/XLSX/PPTX alongside ODF and Arabic/English fixtures on both targets. [Source and licensing][co-source] · [Brand policy][co-marks] · [OOXML formats][co-ooxml] |
| **LibreOffice** · `libreoffice-26.8.3.1`, peeled commit `861effc5289d539f15c4c18d1ba8579ffd78728b`. | The official 26.8.3 x64 MSI has a published size of 376,311,808 bytes and SHA-256 `0e6918c273eabbdbbd800ee0dacbbf130a14c13c2e4cec861b06dd59e015bf94`. Those are upstream metadata. Use a separately reviewed bundled runtime or source build to test UNO or LibreOfficeKit with a disposable profile and MoDocs-owned UI and packaging. Windows install, in-app editing and MSIX behavior remain to be tested. [MSI metadata][lo-msi] · [LibreOfficeKit][lo-kit] | The Foundation's Android distribution has experimental editing. It offers a reference for LibreOfficeKit integration and retains native cross-build and mobile-editing work before it can qualify. [Official Android distribution][lo-mobile] | LibreOffice publishes under MPL-2.0 and asks contributors to license contributions jointly under MPL-2.0 and LGPLv3+. Audit the pinned runtime and third-party licenses and follow the Foundation's trademark policy. Upstream publishes security advisories and documents Arabic complex text layout. UNO/Kit behavior and Arabic, formulas and slide fidelity need fixture evidence for the selected runtime. [Licensing][lo-license] · [Trademark policy][lo-marks] · [Advisories][lo-security] · [Arabic complex text layout][lo-rtl] |
| **ONLYOFFICE** · Desktop Editors `v9.4.0`, commit `7b9cd379f428ce23c7ef9c93cbb93f1e3c75f613`. This pin covers Desktop Editors. | Upstream ships an offline Windows desktop editor. The public Desktop Editors API documents integration with document management systems. A bundled interactive editing seam and a MoDocs MSIX would need separate proof. Use the desktop release as a comparison for OOXML files. [Offline desktop][oo-desktop] · [Desktop API][oo-api] · [Release][oo-release] | The standalone Documents app supports on-device files. The documented Android WebView integration uses a document server and commercial mobile web editors. A versioned public native embedding SDK and redistribution terms for the standalone mobile engine remain unverified, so this path cannot meet the current two-platform gate. [On-device app][oo-android] · [Mobile integration][oo-mobile] | The pinned desktop license is AGPLv3 with additional terms covering modification notices, legal notices in the UI, trademarks and some CC BY-SA 4.0 content. A fork would need review of corresponding source and the license boundary with MPL-covered MoDocs files. Track component pins and security updates if this candidate advances. Editing in the upstream desktop app provides a comparison point for OOXML, while Arabic bidi and ODF fidelity need fixtures. [Pinned license][oo-license] · [Desktop format support][oo-formats] |

No third-party runtime was added. Before distributing an evaluation artifact, record provenance and SHA-256, license and corresponding-source obligations, rebranding, runtime dependencies and applicable signing, then use the existing MoDocs package identity. The Collabora tag and branch SHA are evaluation inputs. A binary may come from a different revision, and the active release branch should be checked for security fixes before choosing the build pin.

## Android native-tool diagnostic

The Android runs used Gerrit revision `d99c9ebd557bebc1055c48d4955073bcfda87e67`, NDK `29.0.14206865` and `CPAndroidAarch64`. All three failed runs attempted to run `concat-deps` from `workdir/LinkTarget/Executable/`. The first run also reported `svidl` missing there. The second and third reported `unoidl-write` missing there. Reducing parallelism and preceding the target build with `make cross-toolset` did not clear those failures. [Failure 1][android-build-1] · [Failure 2][android-build-2] · [Failure 3][android-build-3]

The later native-tool diagnostic reports about 10m 8s for `make cross-toolset` and lists all three binaries under `workdir_for_build/LinkTarget/Executable/`. Its logged Android `config_host.mk` pointed `WORKDIR_FOR_BUILD` and `INSTDIR_FOR_BUILD` at `workdir` and `instdir`. Native `config_build.mk` declared `workdir_for_build` and `instdir_for_build`. The archived diagnose job pipes through `tail`. The printed paths and binaries are the evidence for this finding. [Native-tool diagnostic][android-diagnose]

Upstream's `cross-toolset` invokes gbuild with `gb_Side=build`. On the Android side, `gb_Executable_get_command` resolves the native executable via the `NONE` layer and `WORKDIR_FOR_BUILD`. Upstream `configure.ac` generates the build-side config and rewrites its directory paths separately from the settings it imports for the Android side. This is where to trace the first divergence. [Archived source inspection][android-inspect] · [Pinned Makefile.in][co-make] · [Pinned TargetLocations.mk][co-locations] · [Pinned configure.ac][co-configure]

Local checks used Python 3.12.14 and GNU Make 4.4.1. Replaying the archived literal config values with `tools/check_android_host_tools.py --config-only` returned 1 and reported both directory mismatches. A disposable copy with the two lookup values copied from the native settings returned 0. In a make harness, the upstream `TargetLocations.mk` and `Executable.mk` layer definitions expanded all three tool commands into `workdir/LinkTarget/Executable/` using the archived values and into `workdir_for_build/LinkTarget/Executable/` using the corrected values. The expansion agreed at the historical revision, release tag and observed branch head. This isolates the lookup mismatch. Fresh configure output, native executable architecture and successful Android build progress beyond the failing steps remain open.

To replay the archived settings from a checkout that has the result ref:

```bash
git fetch --no-tags origin ci-results
replay=$(mktemp -d)
git show 8e68049ca67bc48b9da2d8dfddfb77e52d3fe390:results/android-feasibility-diagnose/latest.md > "$replay/diagnose.md"
for side in host build; do
    sed -nE "s/^config_${side}\.mk:[0-9]+:(export .*)$/\1/p" "$replay/diagnose.md" > "$replay/config_${side}.mk"
done
python3 tools/check_android_host_tools.py "$replay" --config-only   # expected exit 1
```

The checker also verifies that the three native files exist and are executable when run without `--config-only`. Its regression tests cover the archived mismatch, corrected config before compilation and missing or non-executable files after the tool build. All nine tests, including the existing Store identity suite, passed locally. [Checker](../../tools/check_android_host_tools.py) · [Tests](../../tests/test_android_host_tools.py)

## Bounded proof runs

- **R02 Windows.** Start with the pinned Collabora desktop tree or an artifact with verified redistribution provenance. Check the required toolchain, package inputs and signature before committing to a full source-build job. The archived MoDocs pipeline probe installed, launched and uninstalled its C# marker and ended with a WACK warning. Record actual Win10/Win11 install and launch results for the editor and check app-local runtime dependencies, package identity, clean-machine offline behavior and re-open behavior. Keep LibreOffice 26.8.3 available if the Collabora package cannot be sourced or built within the runner budget. [Archived MoDocs package probe][windows-probe]
- **R03 Android.** Configure the evaluation revision once on a clean Linux runner. Run the checker in config-only mode and retain the relevant settings and configure log. If the mismatch recurs, trace the nested configure variables or test explicit make overrides for `WORKDIR_FOR_BUILD` and `INSTDIR_FOR_BUILD` using the native config's paths. Run only `cross-toolset`, with a 20-minute budget, and preserve its exit code. Use the checker and `file` on the three tools, then run one previously failing gbuild target and record the resolved path, status and output. Advance to the ARM64 engine and Gradle build only after that gate passes. Keep the generated configuration, compiler/NDK pins and job metrics for the next experiment.
- **Both platforms.** With network access disabled after setup, open synthetic DOCX, XLSX and PPTX fixtures, edit and save copies, reopen, and verify the original hashes. Check Arabic/English text, bidi layout, a document table and image, a spreadsheet formula and style, and slide text and image. Inspect OOXML parts independently of the editor and compare renders for fidelity. Record version, device/OS, artifact hash, license inventory, elapsed time, peak disk and logs. A packaging-only or configure-only check does not satisfy the platform gate.

GitHub documents a six-hour hosted job limit and 14 GB SSD for standard runner specifications. The historical jobs reported 4 CPUs with 15 GB RAM and 89 GB free after Linux cleanup, and 122 GB free in the Windows probe. These are individual observations. Measure availability and peak use on the proof job, and separate source checkout, tool build and packaging evidence before committing to another large build. [Runner specifications][gh-runners] · [Job limits][gh-limits] · [Android run][android-diagnose] · [Windows run][windows-probe]

[co-win]: https://www.collaboraoffice.org/post/build-co-windows/
[co-appx]: https://gerrit.collaboraoffice.com/projects/online/commits/8a967e9a09d7312ff56384f3e8ea24902dfab160/files/windows%2Fcoda%2FAppxManifest.xml.in/content
[co-snapshots]: https://pkgs.collaboraoffice.com/downloads/Collabora-Office-Windows-Snapshot/
[co-store]: https://apps.microsoft.com/detail/9P9MRBXJJG0M
[co-android]: https://www.collaboraoffice.org/post/build-code-android/
[co-gradle]: https://gerrit.collaboraoffice.com/projects/online/commits/8a967e9a09d7312ff56384f3e8ea24902dfab160/files/android%2Fapp%2Fbuild.gradle/content
[co-source]: https://www.collaboraoffice.org/online/
[co-marks]: https://www.collaboraonline.com/trademark-policy/
[co-ooxml]: https://help.collaboraoffice.com/latest/en-US/text/shared/guide/ms_user.html?DbPAR=SHARED&System=WIN
[co-make]: https://gerrit.collaboraoffice.com/projects/online/commits/d99c9ebd557bebc1055c48d4955073bcfda87e67/files/engine%2FMakefile.in/content
[co-locations]: https://gerrit.collaboraoffice.com/projects/online/commits/d99c9ebd557bebc1055c48d4955073bcfda87e67/files/engine%2Fsolenv%2Fgbuild%2FTargetLocations.mk/content
[co-configure]: https://gerrit.collaboraoffice.com/projects/online/commits/d99c9ebd557bebc1055c48d4955073bcfda87e67/files/engine%2Fconfigure.ac/content
[lo-msi]: https://download.documentfoundation.org/libreoffice/stable/26.8.3/win/x86_64/LibreOffice_26.8.3_Win_x86-64.msi.mirrorlist
[lo-kit]: https://docs.libreoffice.org/libreofficekit.html
[lo-mobile]: https://www.libreoffice.org/download-other/#android-ios
[lo-license]: https://www.libreoffice.org/licenses/
[lo-marks]: https://wiki.documentfoundation.org/Special:MyLanguage/TradeMark_Policy
[lo-security]: https://www.libreoffice.org/security/
[lo-rtl]: https://help.libreoffice.org/latest/en-US/text/shared/guide/ctl.html
[oo-release]: https://github.com/ONLYOFFICE/DesktopEditors/releases/tag/v9.4.0
[oo-desktop]: https://helpcenter.onlyoffice.com/desktop/installation/windows-version/desktop-install-windows
[oo-api]: https://api.onlyoffice.com/docs/desktop-editors/get-started/overview
[oo-android]: https://helpcenter.onlyoffice.com/mobile/android/documents/getting-started/overview
[oo-mobile]: https://api.onlyoffice.com/docs/docs-api/get-started/how-it-works/mobile-integration
[oo-license]: https://github.com/ONLYOFFICE/DesktopEditors/blob/7b9cd379f428ce23c7ef9c93cbb93f1e3c75f613/LICENSE
[oo-formats]: https://helpcenter.onlyoffice.com/desktop/getting-started
[android-configure]: https://github.com/iegy/modocs/actions/runs/46542730031
[android-build-1]: https://github.com/iegy/modocs/blob/7a828ed4b066ef0d5fae0e0667f7b44df386e09b/results/android-feasibility-build/latest.md
[android-build-2]: https://github.com/iegy/modocs/blob/0725894bdb6492b291b1dd09362e52bf08c8493b/results/android-feasibility-build/latest.md
[android-build-3]: https://github.com/iegy/modocs/blob/f94db229bf626b9a390152bc3cec48ccd0a5e71a/results/android-feasibility-build/latest.md
[android-diagnose]: https://github.com/iegy/modocs/blob/8e68049ca67bc48b9da2d8dfddfb77e52d3fe390/results/android-feasibility-diagnose/latest.md
[android-inspect]: https://github.com/iegy/modocs/blob/ab776590b36fd1b2530b4050974899f6691781e5/results/upstream-inspect/latest.md
[windows-probe]: https://github.com/iegy/modocs/actions/runs/46560462586
[gh-runners]: https://docs.github.com/en/actions/reference/runners/github-hosted-runners
[gh-limits]: https://docs.github.com/en/actions/reference/limits
