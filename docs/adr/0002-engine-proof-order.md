# ADR 0002 · Office engine proof order

**Status** — Proposed, 3 December 2026. This ADR updates the test order in the historical proposal. The engine decision belongs to R04 after the platform proofs. [Historical ADR](0001-engine-selection.md)

## Context

MoDocs needs embedded offline editing on Windows x64 and Android ARM64, including DOCX, XLSX and PPTX. The repository has an MSIX packaging probe and an Android configure result. R01 found that the Android build looked for three build-machine executables in the target workdir after the native tool build had put them in a separate workdir. [R01 evidence matrix and diagnostic](../relay/R01-ENGINE-FEASIBILITY.md)

## Decision

1. Test the Collabora desktop stack first in R02. Its source recipe produces a local runnable tree and the tagged source includes APPX packaging. If the build or artifact provenance prevents the Windows proof, test a pinned bundled LibreOffice runtime with an isolated profile and a MoDocs-owned editing surface.
2. Test Collabora ARM64 in R03. Resolve and verify the native-tool paths, then pass the first previously failing gbuild target before spending a hosted job on the full build.
3. Use ONLYOFFICE Desktop Editors as an OOXML comparison. Revisit it as an embeddable engine if a suitable Android path and the pinned component licenses are verified.

## Consequences

R02 and R03 each need edit, save, reopen, independent content and fidelity checks, and installation and licensing evidence. R04 can select different integrations if the evidence favors separate engines. MoDocs requires local editing without a separate office installation or remote service. Artifact identity, branding, notices and source are part of the proof. [Relay acceptance](../relay/ACCEPTANCE.md)
