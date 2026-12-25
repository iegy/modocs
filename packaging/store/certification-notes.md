# Notes for certification

Paste this into **Submission options → Notes for certification**.

> MoDocs is a desktop document editor. It needs no account, sign-in or internet connection. To test it: open the app, press "Create a document", type, and save. "Mo Tools" at the top lists the file tools. The language button at the top switches between Arabic and English.
>
> The document engine is LibreOffice 26.8.3 (MPL-2.0), included unmodified inside the package and started only by MoDocs.

## Why runFullTrust is declared

Paste this where Partner Center asks about the restricted capability.

> MoDocs is a Win32 desktop application packaged as MSIX. It needs runFullTrust to run its included Win32 document engine as a local process, show the engine's editing window inside its own window, and open and save the documents the user chooses. It installs no driver or service, asks for no administrator rights and changes no system setting.

## Network use

The app makes no internet connection. **Mo Drop** opens a temporary encrypted connection on the local network only while the user keeps its page open, and every device must be allowed by the user on the PC.
