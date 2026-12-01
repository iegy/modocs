# Handoff

Next actions, in order:
1. Enable GitHub Pages (Settings → Pages → Source: GitHub Actions), then re-run the "Website" workflow or push a change under website/.
2. Run the feasibility build: Android engine per ADR 0001 on an `ubuntu-latest` runner; record time/disk.
3. Pin chosen upstream revisions + hashes in `third_party/PINS.md`.
4. Build the DOCX/XLSX/PPTX PoC on both targets; record results in docs/TEST-RESULTS.md.
5. Create the MSIX from the PoC using `packaging/store-identity.json`; validate with `tools/validate_store_identity.py`.

Secrets needed from the owner (never commit): Android release keystore (via Actions secrets). Windows Authenticode is optional.
Partner Center submission is performed by the owner.

## Reading CI results without the Actions API
Workflows publish their status and log tail to the `ci-results` branch (`results/<name>/latest.md`) via
`tools/publish_results.sh`. Read with: `git fetch origin ci-results && git show origin/ci-results:results/ci/latest.md`.
The heavy engine experiment is `.github/workflows/android-feasibility.yml` (manual: stage `configure` first, then `build`).
