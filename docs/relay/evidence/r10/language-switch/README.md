# R10 language switching

## Exact-package baseline

The owner reported that switching between Arabic and English could hang with a document open in the reviewed `c9ca2d2` Windows 10 package, and that Home lacked the command. The Windows Server 2025 x64 diagnostic ran the exact Setup and Portable hashes and clicked the visible editor control. [Owner report](https://github.com/iegy/modocs/issues/5#issuecomment-7442256071) · [Baseline job and traces](https://github.com/iegy/modocs/actions/runs/47548722444/job/145763286765) · [Baseline artifact and package manifest](https://github.com/iegy/modocs/actions/runs/47548722444/artifacts/15945585367)

Both distributions lacked the command on Home. Twenty-four live editor switches completed on Server across English and Arabic starts in 230–363 ms. The traces recorded ToolStrip handle destruction and recreation during the click path in both directions. On both distributions starting in English, Calc completed the switch back to English, and the ensuing close stopped in the shell even after the native trace recorded `frame-close-verified` and `frame-close-return`. The desktop harness timed out. The Arabic-start run reached the dirty multi-tab switches in both distributions. Its cleanup assertion used a single-tab helper, and the missing Home command also prevented the planned persistence checks. The baseline did not reproduce a freeze within the click itself in either direction on Server.

The shell now posts the direction change after the click handlers unwind and returns focus to the active embedded editor after the chrome refresh. A Home header control invokes the same command. An existing native Office session retains its configured native locale as its live frame persists, and a newly started session follows the workspace preference.


## First correction and remaining stall

The first candidate exposed the Home command and deferred mirroring after the click. Writer and Calc switched successfully, but the English-start case still stalled after closing Calc following the switch back to English, on both distributions and memory policies. Arabic-start live switches and restart checks completed in the corrected verifier. The next candidate leaves hidden Home controls in their current direction and rebuilds Home before showing it, after the editor host is hidden. The probe now includes an ordinary Writer/Calc close control before switching and records close milestones if a timeout recurs. [First candidate job](https://github.com/iegy/modocs/actions/runs/47549713948/job/145766438534)

The `229bd09` package completed the no-switch control in all eight cases. The four Arabic-start cases passed through restart. The four English-start cases completed the Home, Writer and Calc switches, then timed out closing Calc. The shell had already received the native close reply and released the editor. Its workspace refresh had yet to finish. The next diagnostic samples the UI stack and tracks the tab header, document surface and Home controls on those same package bytes. [Close watchdog and switch traces](https://github.com/iegy/modocs/actions/runs/47551188376/artifacts/15946277681)

The stack on the same bytes places the UI in `Application.ThreadContext.OnThreadException` and its modal dialog. `DocumentHost.Remove` disposed the hosted header, causing `SetParent`, `ToolStrip.SetVisibleCore`, `ClearAllSelectionsExcept` and synchronous painting. The label still referred to the bitmap that `Remove` had already disposed. The header now clears the image before unparenting and disposes the bitmap after teardown. The test reports WinForms exceptions directly, bypassing the diagnostic dialog. [Sampled UI stack and control events](https://github.com/iegy/modocs/actions/runs/47553013990/artifacts/15946008922)

## Corrected package

Product `4ea15a6243cf77fb810838a878e3a4dbdc502b1f` passed all eight Setup and Portable cases on Windows Server 2025 Datacenter x64, build 26100. The verifier starts independently in Arabic and English for each distribution and memory policy. It completed 88 actual pointer switches from Home, Writer, Calc, Impress and a dirty multi-tab workspace, with the original tab order, active page, embedded frames and source files intact. The close after switching Calc back to English completed in all four previously failing cases.

An independent parse of the evidence counted all 88 click callbacks before the first direction change, eight restart checks and eight saved DOCX copies containing the live Writer edit. The 88 measured switch intervals ranged from 112 to 406 ms on this host. Native Windows 10 confirmation remains open. [Desktop job](https://github.com/iegy/modocs/actions/runs/47553460418/job/145779885052) · [Traces, saved copies and package hashes](https://github.com/iegy/modocs/actions/runs/47553460418/artifacts/15946308814)

| Package | SHA-256 recorded by the language job |
| --- | --- |
| Setup EXE | `b70f2d79bda882baa1e0b5205bc1752ed76168adfad4a0aee2b9e7c1c66855e3` |
| Portable ZIP | `995ab5bc520f1ffeaa714402ebda034cc9fafd7c749365db9c2db91466a7d852` |

Verifier `729c700` reused the same binaries and repeated all 88 pointer switches, eight restarts, eight saved-edit checks and the previously stalled closes. The repeat language and full desktop manifests match the first language run byte for byte. The full Setup run timed out waiting for a return from an ODP slide show, and the separate slide gate passed. The combined build artifact contains both language-tested packages. [Repeat language evidence](https://github.com/iegy/modocs/actions/runs/47555516861/artifacts/15947991726) · [Full desktop result](https://github.com/iegy/modocs/actions/runs/47555516861/job/145784807471) · [Combined Setup and Portable archive](https://github.com/iegy/modocs/actions/runs/47553460418/artifacts/15946559323)
