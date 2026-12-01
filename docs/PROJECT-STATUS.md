# Project status (updated 2026-12-01)

Legend: ✅ verified · 🟡 written, unverified · ❌ not started

| Area | State | Evidence / note |
| --- | --- | --- |
| Repository, MPL-2.0 license, README, SECURITY | ✅ | committed |
| Brand assets (owner-supplied SVG/ICO) + derived Android/Store/web assets | ✅ | `brand/`, `tools/gen_brand_assets.sh` |
| Store identity config + validator | ✅ | `packaging/store-identity.json`; validator derives PFN `g4tsa1896qc42` = expected (see tests) |
| Engine ADR | 🟡 | research only, PoC pending (docs/adr/0001) |
| CI tests workflow | ✅ | run 46542298394 on commit 1c19499: 6 tests OK, brand assets regenerate OK (branch `ci-results`) |
| Android engine **configure** (arm64, NDK 29, pinned online@d99c9eb) on free runner | ✅ | run 46542730031: configure succeeded, 92 GB disk free after. **Full `make` not yet run** |
| Android engine full build | ❌ | 3 attempts failed identically at ~12 min (missing host tools `concat-deps`/`unoidl-write`); see docs/TEST-RESULTS.md |
| Windows MSIX packaging pipeline (probe app, registered identity) | ✅ | run 46559994857: pack, identity check, test-sign, install, PFN check, launch, per-user data, uninstall. Probe only; WACK not yet run |
| Pages workflow | 🟡 | written; not yet run, Pages must be enabled by owner |
| Website | 🟡 | static bilingual page in `website/`; Pages must be enabled by owner |
| Android feasibility build (Collabora engine) | ❌ | needs NDK 27+, Linux; cannot run in the 2-core authoring sandbox |
| Windows feasibility build / MSIX | ❌ | |
| DOCX/XLSX/PPTX/PDF round-trip PoCs | ❌ | |
| Everything else in the brief (PDF tools, OCR, vault, transfer, installer, MSIX, release) | ❌ | |

No installable package exists. No Store availability or certification is claimed.
