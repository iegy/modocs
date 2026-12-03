# R07 · Closing a saved Mo Arabic document

On Windows Server 2025 Datacenter x64 build 26100, run 47072866475 wrote the marked DOCX. The last completed step in the GUI log was “Marked OOXML verified; closing marked document”. The captured foreground window belonged to the smoke process and asked whether to save before closing. Its modal message loop waited for a user choice until the test timeout. The independently inspected OOXML contains the nine inserted marks. [Original job](https://github.com/iegy/modocs/actions/runs/47072866475/job/144136532875) · [Captured prompt](evidence/r07/dirty-close-prompt.png)

## Cause and correction

The old save path cleared the dirty state only if the UNO modify generation was identical before and after publication. The isolated trace at implementation commit `2940e28fe85d08a6480377c13306dcfe8b1fbad6` measured generation 8 before the first store of the new document and 9 after it. The engine still reported modified. The storage callback itself invalidated the old equality check. A saved file could therefore trigger the unsaved-changes prompt.

Save disables input to the saving tab, drains pending native input, publishes the new copy, drains callbacks, then marks the document clean and records the resulting generation. A publication failure exits before marking the document clean. In the isolated run, the close query saw generation and saved generation both equal to 10, with modified false. Frame close returned in 22 ms. Shell PID 8660 hosted the editor window owned by PID 6696; the UNO controller was PID 6028. On a later edit in the reopened tab, the query saw generation 1 against saved generation 0, and the shell displayed the real #32770 confirmation. Cancelling kept the document open. Saving the new edit allowed the next close to return. These are single diagnostic samples. [Engine trace](evidence/r07/close-engine.jsonl) · [Window and process trace](evidence/r07/close-windows.txt)

## Separate tests and integration

| Isolated process | Observed result |
|---|---|
| Close | Saved document closed directly. A subsequent real keystroke triggered the prompt. Cancel preserved the edit, which was then saved to a new file. |
| Insert | All nine marks survived in the expected sequence in a Writer DOCX. |
| Clear | The real confirmation dialog supported cancel and confirm. The UTF-8 copy kept the outside fatha, unrelated U+0301, base letters and English text. The source hash stayed unchanged. |
| Undo/redo | Undo of insertion restored the base text and redo restored the marked text in separate saved DOCX files. |

The integration test ran after all four isolated processes passed. It reopened a marked DOCX, selected a passage with native keyboard input, cancelled and confirmed removal, then undid and redid that removal. Independent OOXML parsing confirmed the four outputs exactly, including the outside fatha and the unrelated combining acute. The full GUI check also retained the existing save/conflict, tab, cancellation, export and responsiveness assertions. The target job used the checksum-verified runtime from the successful R05 portable archive. It compiled the changed shell and packaged it only after these tests passed. The GUI timeout remained 150 seconds. [Isolated tests and integration](https://github.com/iegy/modocs/actions/runs/47074707695/job/144142948788) · [Evidence archive](https://github.com/iegy/modocs/actions/runs/47074707695/artifacts/15702304532) · [EXE and portable](https://github.com/iegy/modocs/actions/runs/47074707695/artifacts/15704460804)

| Verified artifact | SHA-256 |
|---|---|
| GUI evidence ZIP | `a66d4674ecebf9d50055683b6a616b72f72554b0e3e255ef7b029a46631dae00` |
| MoDocs-setup-x64.exe | `251feb05d4224e8b737f8998ff5544b2dba0a3d41bd028e3c7f971bd6df21f7d` |
| MoDocs-portable-x64.zip | `e71951d931455d64c87e74c1636dca43aa52e05db7944c63b2b45b00ba66273e` |

The package job retains its historical R05 artifact label. The contents above were built on R07. R23 retains native Windows 10/11 x64 acceptance. [Home](evidence/r07/home.png) · [Arabic workspace](evidence/r07/workspace.png) · [Mo Arabic palette](evidence/r07/mo-arabic.png)

The packaged run passed on the isolated Server desktop, including portable launch/close, installed GUI under 47 outbound block rules, uninstall and desktop restoration. The installer registered the opt-in command while preserving the existing Windows user choice. The downloaded packaged evidence matched SHA-256 `f6cca1e4ef78d839487931bd156a305f6ad08fea4a7f7fe76d7e217567ad4c2d`, and its four DOCX copies passed the same independent XML checks. [Packaged GUI](https://github.com/iegy/modocs/actions/runs/47074707695/job/144145153126) · [Packaged evidence](https://github.com/iegy/modocs/actions/runs/47074707695/artifacts/15704212620)
