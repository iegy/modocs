# Project status (updated 2026-12-01)

Legend: ✅ verified · 🟡 written, unverified · ❌ not started

| Area | State | Evidence / note |
| --- | --- | --- |
| Repository, MPL-2.0 license, README, SECURITY | ✅ | committed |
| Brand assets (owner-supplied SVG/ICO) + derived Android/Store/web assets | ✅ | `brand/`, `tools/gen_brand_assets.sh` |
| Store identity config + validator | ✅ | `packaging/store-identity.json`; validator derives PFN `g4tsa1896qc42` = expected (see tests) |
| Engine ADR | 🟡 | research only, PoC pending (docs/adr/0001) |
| CI workflows (tests, Pages, Android feasibility) | 🟡 | written; results are published to branch `ci-results` for reading; not yet seen |
| Website | 🟡 | static bilingual page in `website/`; Pages must be enabled by owner |
| Android feasibility build (Collabora engine) | ❌ | needs NDK 27+, Linux; cannot run in the 2-core authoring sandbox |
| Windows feasibility build / MSIX | ❌ | |
| DOCX/XLSX/PPTX/PDF round-trip PoCs | ❌ | |
| Everything else in the brief (PDF tools, OCR, vault, transfer, installer, MSIX, release) | ❌ | |

No installable package exists. No Store availability or certification is claimed.
