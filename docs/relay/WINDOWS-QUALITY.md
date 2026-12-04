# Windows signature features and release quality gates
Owner: Mohammed Hussein | iegy.net — info@iegy.net.
Owner approved all ten signature features and requires actual functionality and a smooth application, 2026-12-03. These are implementation targets, not completed features. Existing full office/PDF/other-format scope remains. No paid APIs, accounts, ads, default telemetry, cloud OCR or mandatory internet. Use ordinary deterministic local tooling, not an AI service.

## Feature gates (R22)
Each scenario requires real GUI operation, repeatable tests, raw evidence, fixture and result hashes where appropriate, independently verified output, negative tests, Arabic/English UI, documented limits, and protected originals. Do not count mock screens or buttons as implementation.

| Feature | Mandatory real scenario | Safety/failure gate |
|---|---|---|
| Mo Universal | Open Word, spreadsheet, presentation, PDF, image and text tabs in one workspace; edit and reopen supported editable formats; preserve tab state | Dirty-state warning, external file conflict, no unrelated editor launch, correct view-only labeling |
| Mo Rescue | Recover verifiable surviving content from deliberately damaged OOXML and PDF fixtures; export recovered copy with report | Never overwrite originals; bound decompression/time/memory; report partial or impossible recovery honestly |
| Mo Time Machine | Make three saved edits, list local versions, compare and restore a chosen version to a copy | Crash/interruption recovery, retention and quota, protect encrypted documents |
| Mo Privacy Shield | Detect supported metadata, authors, comments, hidden content and candidate sensitive patterns locally; show review then sanitize a copy | Independent inspection verifies selected removals; true redaction when offered; warn about unsupported hidden channels, no guarantee of detecting all secrets |
| Mo Smart Compare | Compare known DOCX and PDF revisions, identify inserted/deleted text and changed rendered regions | Identical input yields no differences; distinguish layout-only changes; report unsupported formats |
| Mo Automation — Smart Workflow Engine | Save and run the 100-document convert/compress/watermark recipe. Also exercise the plain-language, recipe and visual authoring modes, Mo Batch on thousands of files and verified cross-tool workflows | Protect originals, preview full plans, verify duplicates, bound resources, verify journal recovery and opt-in scheduler/watch shutdown |
| Mo Scan | Import Arabic and English scanned pages, deskew/crop and generate independently searchable PDF; test supported scanner/camera hardware when advertised | OCR accuracy report on fixed clean/degraded fixtures, no cloud, no claim of perfect recognition |
| Mo Toolbox | Execute all advertised conversion, PDF, image and archive tools through real operations. Exercise R15 Mo Archive browsing, workspace opening, extraction, create/update on supported formats, and independent output verification | Malformed input, wrong password, unsupported conversion, safe paths and atomic save |
| Mo Vault | Encrypt/import, lock, unlock, edit/export authorized copies and auto-lock; verify ciphertext at rest | Wrong key and tamper fail, recovery tested, no plaintext temp/cache/log leakage; documented key handling |
| Mo Drop — Powered by Jisr | Transfer both directions between the workspace and a phone browser on a private LAN. Exercise QR and PIN pairing, temporary rooms, resume, SHA-256, progress, cancellation and workspace open with no account or internet | Verify authenticated confidential browser transport and expiry. Reject unauthorized access, digest mismatch and path traversal. Use bounded resources and stop the listener at session end |

## Mo Automation and Mo Batch

- Test deterministic supported intents and ambiguity in both languages, keyboard alternatives to drag/drop, accessible RTL/LTR, all four palettes with Light/Dark/Automatic, and the clickable [Mohammed Hussein | iegy.net](https://iegy.net) credit.
- Exercise plan preview, authorized OS scheduling and folder watching, watched-output loop prevention, typed operations, bounded iterations, favorites/replay and result reporting. Verify pause/resume/cancel, partial failures, interrupted journal rollback, deterministic rename/collisions and supported cross-tool outputs with explicit privacy choices.
- Record results for the 100-document recipe and a separate thousands-file run on the existing reference machine. Use bounded streams and worker counts, keep UI progress and cancellation responsive under the existing budgets, and measure item throughput, RAM, CPU, disk use and restart cleanup. Confirm ordinary operations keep originals, duplicate detection requires secondary byte verification before any separately authorized removal, and watcher/scheduler registrations are disabled and cleaned up as requested. [Acceptance](ACCEPTANCE.md#r13-and-r22-mo-automation-acceptance)

The R19 manual must pass an offline bilingual search, PDF extraction and RTL rendering check and walkthroughs using actual Windows packages. Record exact coverage of released features, navigation, screenshots, shortcuts and limitations. [Manual acceptance](ACCEPTANCE.md#r19-searchable-manual-acceptance)

## Performance engineering (R04 onward)
Keep UI thread free of blocking engine, OCR, network and filesystem work. Lazy-load large features; bounded worker queues and memory, cancel long jobs, progress updates, safe engine reuse and clean shutdown; do not load every document engine on startup. Virtualize previews/lists, debounce searches, cache only bounded data and protect sensitive caches. Profile first; avoid cosmetic speed tricks and indefinite waits.

## Proposed measurable Windows release budgets (R17/R18)
Reference hardware: ordinary x64 quad-core PC, 8 GB RAM, SSD, Windows 10 and Windows 11. Record exact CPU, OS build, RAM, disk, power mode, runtime versions, antivirus state and fixture sizes; do not substitute server CI for client measurements. Test fresh installation offline and warmed runs, at least 10 repeated timings per short scenario; report median and p95 with raw samples. The following are acceptance targets set for engineering, not measured promises:
- Cold launch to usable workspace <= 3 s median, <= 5 s p95, excluding first install; first offline launch separately measured <= 10 s.
- Typical local input/navigation response <= 100 ms p95, warm tab switch <= 250 ms p95; no UI-thread stalls > 200 ms in ordinary interactions. Engine-heavy operations must remain interactive with cancel/progress.
- Open representative 1 MB DOCX, XLSX and PPTX <= 5 s median, <= 8 s p95 each from warm workspace; first rendered page of 10 MB 100-page PDF <= 3 s median, <= 5 s p95. Report actual page/cell counts and cold engine start separately.
- Idle workspace private working set <= 250 MB target (sum of MoDocs process tree); typical single office document <= 900 MB; measure memory peaks for 5 mixed tabs on 8 GB without sustained paging or out-of-memory. Distinguish private working set from total commit. Idle CPU <= 2% averaged over 60 s after settle; no active background polling loops.
- Long batch/OCR/recovery/comparison: visible acknowledgement <= 250 ms, progress or truthful indeterminate state at least every 2 s while busy; cancellation acknowledged <= 1 s, stop at safe checkpoint <= 10 s for standard fixtures, document any noninterruptible engine call and safely isolate it. No partial output masquerading as completed file.
- Run 100-file recipe, 100 MB PDF, 50k populated spreadsheet cells, 5 mixed tabs, 2-hour repeat-open/edit/save soak; record time, peak memory, CPU, disk, cancellation and cleanup, zero crash/hang/data loss in these scenarios. Verify no unbounded growth across repeated close/reopen cycles.
- Measure clean install size and portable archive size; report actual engine footprint, no arbitrary size promise that breaks functionality. No background network activity by default; LAN transfer only when enabled.

If target missed, report measurements, diagnose, optimize and retest. Do not silently relax budget or drop a feature; only owner-approved documented adjustment with evidence. If client hardware unavailable, report blocked; never invent timings. Release cannot be called final with a failing mandatory feature or performance gate. R22 functional integration precedes R17 hardening; R18 includes release package re-test.

## R07.1 mandatory low-spec reference

The owner also requires Windows 10 on an Intel Core i3-4130 (2 cores, 4 logical processors, 3.40 GHz), 4 GiB installed RAM, integrated Intel HD graphics and SSD. Normal workload leaves approximately 900 MB available. Evaluate startup under 1 s, idle application memory under 80 MB, first small Office document under 3 s, warm open under 1 s, small Writer application-tree private memory under 300 MB, and small PDF and ordinary image open under 1 s. Record machine RAM, available RAM and whether low-memory mode was automatic or overridden. The existing R17/R18 reference budgets and R23 client requirements still apply.
