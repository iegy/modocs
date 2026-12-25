# R21 — Android application

Branch `feature/r21-phone-tools`. Evidence: the runs of `android-apk.yml` on that branch.

## Parts

- **Documents**: the Collabora Online Android application, tag `co-26.04-2026-10-13`, built from source with the patches in `tools/android/patches/`. The engine itself is built once by `android-engine.yml`; `packaging/android/engine.json` names the runs whose artifacts are used.
- **Home, tools and PDF pages**: `src/phone/`, plain HTML and JavaScript inside the application. `HomeActivity.java` serves them from the package and gives them the phone's files. No page can reach a network address.
- **Mo Drop**: `DropRoom.java` is the computer's room written again for the phone, with the same requests, limits and guest page. It opens only on a private address of the phone and only while its screen is open. `room-test.sh` builds it for a computer and attacks it: 27 checks.
- **TMO Studio**: the Studio's own pages and engines from the pinned commit, in a frame. `studio-bridge.js` gives them the host functions the Studio has on a computer; `studio.js` answers.
- **Tools**: the same files as on Windows (`src/tools/`), run by Pyodide in a worker. `src/phone/python/phone.py` supplies what a phone lacks. Screens are generated from the tools' own declarations.
- **Other engines**: Tesseract and 7-Zip built for browsers, loaded when a tool first needs them. pikepdf and the TMO engine have no ready build for this Python, so `python-wasm.sh` builds them from source.

- **Files of others**: the upstream application asks for every file on the phone when a document was lent for reading only. MoDocs removes that permission and offers a copy to edit in Documents/MoDocs.

## Things that are easy to get wrong

- Closing a document ends the engine's whole process. The editor therefore has a process of its own (`:editor`) and its own browser data folder.
- The editor opens `content://` addresses only.
- Python in a browser has one thread. Threads run their work at once, and `asyncio.run` uses a small loop of its own.
- One archive engine runs one command, so several stand ready before Python is called.
- A touch that opens a sheet is followed by a click on whatever is now under the finger. `sheet()` ignores the first 400 ms.

## Tests

`room-test.sh` runs in every build. `tools/android/emulator-test.sh` installs the application on Android 16 and uses it with real touches: page dragging, signing, saving, thirteen tools, text recognition, the vault, compare, earlier versions, a Mo Drop room joined from outside the emulator, a TMO Studio document, Word to PDF, word selection three ways, pulling a selection handle, moving a picture, and editing a copy of a document lent for reading only. Any crash in the system log fails the run.

## Not on the phone yet

Watched folders and schedules. Android stops an application that is not on the screen, and the tools need its page, so a promise to work in the background would not hold. "Steps in a row" takes a whole folder at once instead.

## Open

Real phones and tablets, a release signing key held by the owner, Google Play preparation.
