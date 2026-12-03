# Staged Windows retry at e832f5c

The first run stopped in the pre-package regression before any image or preview test. The capture shows the full Writer text burst in the active document, but Ctrl+S did not produce the shell's Save dialog. The exact build uses the same editor input code and Writer data path as f500ee0, whose staged Ctrl+S passed. The app diff affects only the isolated print helper. The e832f5c workflow is rerunning its failed jobs with the same SHA. Retain the real shortcut and saved-file assertions and diagnose the input route if it reproduces.

Artifact SHA-256 `f6bbde3361ed027d2839afb3046861b4782a481c35f9c451df70a15d64c7dcf2`. [Original staged result](https://github.com/iegy/modocs/actions/runs/47223109516/attempts/1) · [Staged artifact](https://github.com/iegy/modocs/actions/runs/47223109516/artifacts/15783195664) · [Retry](https://github.com/iegy/modocs/actions/runs/47223109516)
