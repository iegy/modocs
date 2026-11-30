# Handoff

Next actions, in order:
1. Enable GitHub Pages (Settings → Pages → Source: GitHub Actions), then run the "Website" workflow.
2. Run the feasibility build: Android engine per ADR 0001 on an `ubuntu-latest` runner; record time/disk.
3. Pin chosen upstream revisions + hashes in `third_party/PINS.md`.
4. Build the DOCX/XLSX/PPTX PoC on both targets; record results in docs/TEST-RESULTS.md.
5. Create the MSIX from the PoC using `packaging/store-identity.json`; validate with `tools/validate_store_identity.py`.

Secrets needed from the owner (never commit): Android release keystore (via Actions secrets). Windows Authenticode is optional.
Partner Center submission is performed by the owner.
