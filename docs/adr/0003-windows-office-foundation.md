# R04 · App-local office engine for Windows

**Decision accepted for R04 integration following owner review request.** Ship one Windows x64 application layout containing the MoDocs shell, its controller and the verified LibreOffice 26.8.3 runtime. EXE installation and portable ZIP will carry the same files. Build-time downloads belong to packaging. Opening and editing documents uses local binaries, a private profile and a local UNO named pipe. Preserve the R02 edits and independent OOXML checks as regression gates. [R02 provenance and evidence](../relay/R02-WINDOWS-ENGINE.md)

## Shell, session and operation boundaries

The R05 Windows shell owns HWNDs, keyboard focus, tabs, accessibility, dirty state and consent. Its first interactive integration test should attach a visible UNO document frame to a MoDocs-owned Win32 child window through an appropriate UNO window peer. Exercise typing Arabic and English, IME, DPI changes, resize, tab switches, save-copy and reopen inside that window. Native window embedding, focus and accessible text remain explicit R05 risks. Keep the editor session separate from background exports so cancelling a batch can never terminate an unsaved tab. The shell should dispatch operations to a controller event loop off the UI thread and marshal state changes back to the UI dispatcher. Render previews on demand and discard off-screen previews under a byte-limited LRU budget.

The implemented v1 operation accepts an absolute Office input and a new local PDF destination. Submission returns an observable job handle immediately. It reports queued, exporting, committing and terminal states. The owner may cancel until commit begins. A full queue reports overload immediately. One persistent consumer sleeps on the queue when idle. In the Windows adapter, the native engine and bundled Python start on first demand and serve successive exports. Closing the queue rejects submissions, cancels outstanding work and tears down the worker. The IPC messages are UTF-8 JSON lines over inherited pipes. The request fields are `v=1`, `op=export_pdf`, `source` and `stage`. Success is acknowledged after UNO has closed the document. An invalid response, EOF or timeout fails the operation and discards the worker. Keep protocol versioning independent of the shell. [Queue](../../src/foundation/office_queue.py) · [Windows adapter](../../src/windows/office/adapter.py) · [UNO worker](../../src/windows/office/worker.py)

A future Android adapter can implement export and close using private staged files obtained via SAF. File grants and Android lifecycle belong to that adapter. The shared contract exposes operation, progress, cancellation and committed output. R21 owns device validation. Windows R05 can proceed after R04 review.

## Resources and document safety

The queue allows four waiting handles by default, one in-flight job and one heavy engine. There is no engine or transfer listener at startup. Each Windows worker places itself and subsequently launched Office processes in a kill-on-close Job Object with a 2 GiB commit limit. UNO startup has a 35 s connection deadline. Export has a 90 s default timeout. Cancellation kills a blocked worker and discards its profile before returning. Normal shutdown requests EOF, then escalates after three seconds. The shell should release the queue after the last workspace closes and create another on demand. Jobs expose elapsed queue and operation times without recording document contents.

Preflight copies up to 100 MiB into a unique sibling staging directory and opens the snapshot read-only. It bounds member count at 4,096, declared expansion at 256 MiB and each relationships part at 1 MiB. The current v1 operation rejects external relationships, encrypted members, embedded objects and VBA project members. UNO disables macros and link updates. The final PDF must have the PDF signature and be at most 256 MiB. Same-volume publication fails when another writer wins the destination. Normal failure and cancellation remove staging. Use trusted user-selected local directories; release hardening must also address adversarial concurrent path replacement, crash-leftover cleanup, a hard scratch-volume quota during native writes and application-level network isolation outside CI. File-size checks at commit do not cap the native engine's peak scratch usage. Vault plaintext must stay out of this ordinary export path. [Preflight](../../src/foundation/office_input.py) · [Race and cancellation tests](../../tests/test_office_queue.py)

## Feature allocation

The full format and product scope remains in the master plan. These boundaries assign ownership for later work. Each row retains its R22 acceptance scenarios. [Master plan](../relay/MASTER-PLAN.md) · [Mandatory Windows quality gates](../relay/WINDOWS-QUALITY.md)

| Feature | Boundary and gate |
|---|---|
| Mo Universal | R05 shell and independent document sessions, with lazy Office, PDF, text and image adapters. Exercise mixed tabs, conflicts and focus. |
| Mo Rescue | Isolated parser with size, time and memory limits. Produce a recovered copy with a partial-recovery report. |
| Mo Time Machine | Version store after atomic commit. Enforce retention and verify restore-to-copy after interruption. |
| Mo Privacy Shield | Review proposed changes in the shell and verify sanitized copies using an independent parser. |
| Mo Smart Compare | Background text and bounded raster comparison. Separate layout changes from text changes. |
| Mo Automation | Bounded jobs with a durable per-file recipe journal, safe restart and individual outcomes. |
| Mo Scan | Load OCR only after import. Run local Arabic and English models in a cancellable worker and check searchable text. |
| Mo Toolbox | Register operations only after capability tests. Apply per-format budgets and preserve source files. |
| Mo Vault | Separate encrypted store, key lifecycle and plaintext handling policy. Exclude sensitive data from general staging and caches. |
| Mo Drop | Separate, explicitly enabled private-LAN service. Stop the listener at session end and test bidirectional phone-browser transfer. |

### Mo Drop and Jisr

The owner's public Jisr README describes resumable transfers, SHA-256, device pairing and a temporary browser room with QR/PIN. These are candidate **behavioral** integration points. Phone-to-phone encryption claims alone do not establish browser-room transport security. Before implementing reuse, obtain the owner's approved revision and component license inventory, review the protocol and key handling privately, and agree on a versioned integration interface. A possible boundary is a short-lived session with authorized send/receive handles, expiry, byte limits, cancellation and a verified final digest. The user chooses destination files, never a client-provided filesystem path. Require authenticated confidential transport, private-interface selection, rate limits and expiry. Test interrupted transfers, hash mismatch, unauthorized requests, directory traversal rejection and listener shutdown. No private implementation was included or linked into MoDocs. [Public Jisr description](https://github.com/iegy/Jisr/blob/2cf3a7272f9626734fc9472dc28b4f5297b5cdcd/README.md)

## Distribution and benchmarks

Use the pinned upstream MSI digest, verified Foundation Authenticode signer, exact source tag and archive hash in R02. Packaging must inventory the shipped runtime, Python, fonts, dictionaries, extensions, C/C++ runtimes and their individual notices and licenses against the final EXE and ZIP. Preserve upstream notices including LICENSE.html; ship license texts, a corresponding-source notice and accessible sources for covered versions and modifications. Record package hashes, SBOM, upstream URLs, patches and build recipes beside each release. Review any component with unclear terms before distribution. Keep MoDocs branding and owner credit, use “LibreOffice” descriptively, and review the Foundation trademark policy before publishing artwork or endorsement claims. The current tests distribute synthetic outputs. R18 owns the final binary-by-binary audit and offline install check. [Upstream licensing](https://www.libreoffice.org/about-us/licenses/) · [Trademark policy](https://wiki.documentfoundation.org/TradeMark_Policy)

On CI, capture submission, queue, service and event-loop heartbeat samples, worker reuse, process exit, cleanup, fixture/output hashes and independently parsed PDF text. Distinguish cold startup from subsequent warm jobs. Synthetic server timings support regression diagnosis. R17/R18 require the reference Windows 10 and 11 clients, 10 repeats with median and p95, UI input and tab-switch measurements, whole-tree memory, idle CPU and the soak and batch scenarios specified in WINDOWS-QUALITY. [Windows smoke](../../src/windows/office/smoke.py) · [Performance budgets](../relay/WINDOWS-QUALITY.md)

Credit: Mohammed Hussein | iegy.net

## Verified Windows checkpoint

On implementation commit `3cca7d6`, Windows Server 2025 build 26100 ran the R02 fixture round trips and the R04 adapter behind 45 outbound block rules. All three exports reused worker PID 6032. The cold DOCX operation took 9,266 ms and the subsequent XLSX and PPTX operations took 250 ms and 313 ms. The largest observed event-loop heartbeat interval was 47 ms. Each PDF contained one page with the expected text. Cold-start cancellation and orderly shutdown both passed their cleanup checks. The 14 repository unit tests include five new scheduler/preflight regressions. The separate final follow-up also monitors controller process death in the Windows job and uses a high-resolution timer for heartbeat and cancellation. [Windows job](https://github.com/iegy/modocs/actions/runs/47055819156/job/144078779621) · [Raw samples and hashes](../relay/evidence/r04/export-samples.json) · [PR CI](https://github.com/iegy/modocs/actions/runs/47055819140)

The downloaded archive matched SHA-256 `c5b1f1256c3f6e08e4dfabd24acd05788b09e73b91de439b9d9c94188f13af66`. Independent local Poppler extraction recovered the English and Arabic paragraphs and table cells from Writer, the spreadsheet label and calculated 13 from Calc, and “Original slide” from Impress. These checks apply to the three synthetic fixtures. [Evidence archive](https://github.com/iegy/modocs/actions/runs/47055819156/artifacts/15695342282)
