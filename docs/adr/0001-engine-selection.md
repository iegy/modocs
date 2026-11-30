# ADR 0001 — Office engine selection (status: PROPOSED, feasibility NOT yet proven)

## Context
MoDocs needs real DOCX/XLSX/PPTX/ODF editing offline on Android (arm64) and Windows x64. Re-implementing office
formats is out of scope. The brief requires an executable proof-of-concept before UI investment.

## Evidence gathered (2026-12-01, from public upstream pages and `git ls-remote`)
- Collabora publishes an **Android** build recipe: engine built with NDK 27+ (up to 30 reported) for
  arm64-v8a/armeabi-v7a/x86/x86_64, then the app built with Gradle from the `online` monorepo
  (`https://gerrit.collaboraoffice.com/online`, engine under `engine/`). Native parts build on **Linux/macOS only**.
  Source: https://www.collaboraoffice.org/post/build-code-android/
- Collabora Office **Desktop** (same web UI as Collabora Online, running locally/offline) shipped Nov 2025 for
  Windows 11 (64-bit) **as an APPX package**, macOS and Linux Flatpak. This is a strong precedent that a full
  desktop engine can run inside an MSIX container. Sources: press release 2025-11-26, linuxiac/betanews coverage.
- Collabora states Android/iOS apps are released under MPL-2.0 "and others".
- Monorepo HEAD observed at `ddf20c7576ca3cf181586f3e0ae9d772e4362fee` (gerrit.collaboraoffice.com/core HEAD);
  stable branch `distro/collabora/co-26.04` at `c1013fad0d38683630b48c01b6d5208b8d81181e`;
  LibreOffice core tag `libreoffice-26.8.3.1` = `80b13170fbe29d19ee0a7b8f56cc4cb7fe8bfcb2`.
  These are observation points, **not yet chosen pins**.

## Decision (provisional)
Adopt the Collabora engine + Collabora Online web UI as the base for both platforms, rebranded as MoDocs,
because it is the only candidate with demonstrated offline editing on both Android and Windows/MSIX.
Native shell per platform. Flutter/Qt rejected for now: they would not remove the need for the engine bridge.

## Open risks (each needs a PoC before this ADR is ACCEPTED)
1. Full engine build exceeds a standard GitHub-hosted runner's time/disk (6 h job limit, ~14 GB free disk on Linux
   public runners; 2-4 vCPU). Needs split/cached build or legal prebuilt artifacts. Unmeasured.
2. Windows engine build toolchain (MSVC/Cygwin) on hosted runners: unmeasured.
3. Trademark/branding obligations for redistribution under a new name: needs review of upstream branding terms.
4. PDF editing is not an engine strength; PDFium/qpdf integration is separate work.
5. Min Android API level is dictated by the engine/NDK: unverified.

## Consequences
No editor is claimed until the PoC (open → edit → save → reopen with formatting retained, on both targets) passes.
