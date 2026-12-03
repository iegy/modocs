# R07 Windows workspace acceptance

The Windows x64 application in PR #14 uses the approved develop base `9937e5d`. Its tested implementation is `4a344d97bd58e2354f5794cb0c3438356b465f2c`. The EXE and portable ZIP contain the same application-local runtime used for the scoped tests.

## Reopened meeting template

The original packaged test saved an Arabic meeting template, closed it, reopened its DOCX and received false from `CloseDocument`. A traced run observed a clean reopened model (generation and saved generation both zero), a selected embedded child window and a successful close. The archived failure screenshot showed the working status with no visible modal dialog. The original assertion recorded no engine exception. [Original failure](https://github.com/iegy/modocs/actions/runs/47078593236/job/144158959658) · [Traced comparison](https://github.com/iegy/modocs/actions/runs/47082084310/job/144168456168)

With tracing off, the isolated test reproduced `DisposedException` inside the direct UNO `frame.close(True)` call. The tab was available. Checking the desktop on a later reproduction also raised `DisposedException`. A retained Windows process handle then showed the engine PID had exited with code zero and the child window had disappeared. Windows recorded a soffice.bin application error. Those observations identify loss of the engine during native close. The available Windows evidence ends at the process-exit event. [First reproduction](https://github.com/iegy/modocs/actions/runs/47083751097/job/144174280381) · [Desktop check](https://github.com/iegy/modocs/actions/runs/47084537374/job/144179759805) · [Process exit](https://github.com/iegy/modocs/actions/runs/47086000149/job/144182163749)

The Python controller dispatches `.uno:CloseFrame` to the owned frame (`_self`) on LibreOffice's UI thread after the shell's save/discard decision. It acknowledges close only after dispatcher success, a live desktop query, removal of the frame from that desktop and destruction of its HWND. Listeners stay attached through the decision. If close fails, a surviving model recovers its modified state. A verified dead desktop disconnects the bridge so the shell can present its existing data-loss confirmation. [Controller](https://github.com/iegy/modocs/blob/4a344d97bd58e2354f5794cb0c3438356b465f2c/src/windows/shell/editor.py)

## Acceptance evidence

| Area | Observed result |
|---|---|
| Frame lifecycle | Five deterministic controller checks cover acknowledgement, a registered frame, a live HWND, connection loss and a close veto. The staged and installed apps each completed 64 immediate reopen/close cycles without tracing and 12 with tracing. |
| Documents and editing | The workspace created, saved, reopened and closed the Arabic meeting minutes, expense sheet and title slide. Independent OOXML reads found the expected Arabic paragraphs, expense formula and slide title. The native integration retained save-copy/conflict protection, embedded editing, cancellation and Mo Arabic insertion, selection clearing, confirmation, undo and redo. A real keystroke triggered the unsaved-changes prompt and cancelling retained the edit. |
| Workspace | Four Arabic/English and light/dark combinations, physical RTL ordering, keyboard template selection, Ctrl+K, result navigation, Escape, accessible control names/roles, recent-file policy and favorites passed. A second process restored language, theme, history policy and favorite, opened it and removed it. |
| Platform | Windows Server 2025 Datacenter x64, build 26100. The portable smoke opened the fixture and closed. The installed application ran with outbound executable rules enabled, then uninstalled and restored the previous desktop. Native Windows 10/11 x64 and the later security, performance and release gates remain mandatory. |

[Staged tests and packaging](https://github.com/iegy/modocs/actions/runs/47086753181/job/144184849688) · [Installed package](https://github.com/iegy/modocs/actions/runs/47086753181/job/144187689111) · [19 general regressions and relay validation](https://github.com/iegy/modocs/actions/runs/47086753095/job/144184771752)

## Downloads

| File | SHA-256 |
|---|---|
| MoDocs-setup-x64.exe | `cfc3d4050a1a0905ef71702ed8ae346177987ad1518f4b21658e8e59d744ba0d` |
| MoDocs-portable-x64.zip | `b93552d385cb614d129cbbac6b161bf1428cb9e5a59ed21b70ba9a4a88655852` |

The package archive contains both builds and SHA256SUMS. The installed GUI evidence includes the four screenshots under `workspace/`, the three saved OOXML templates, phase logs and engine traces. These are development artifacts for owner review. [EXE and portable ZIP](https://github.com/iegy/modocs/actions/runs/47086753181/artifacts/15709406391) · [GUI evidence and screenshots](https://github.com/iegy/modocs/actions/runs/47086753181/artifacts/15710361064)

Mohammed Hussein | iegy.net
