# Test results
| Test | Result | Environment |
| --- | --- | --- |
| Store identity validator unit tests | see CI / local run below | Python 3 |
Everything else: not implemented.

## CI run 46542298394 (commit 1c19499, ubuntu-latest, 4 cpu/15 GB)
Store identity unit tests: 6 passed. Brand asset generation: OK. Source: branch `ci-results`, `results/ci/latest.md`.

## Android engine configure (run 46542730031, commit cfbb4de, ubuntu-latest 4 cpu/15 GB)
Collabora online monorepo @ d99c9ebd557bebc1055c48d4955073bcfda87e67, `--with-distro=CPAndroidAarch64`, NDK 29.0.14206865:
`./autogen.sh` completed successfully. Not a build: no engine binary was produced. First attempt (run 46542556874) failed on the
workflow's own NDK install step (SIGPIPE under pipefail), fixed in cfbb4de.

## Android engine full build, attempt 1 (run 46544299622, commit 4bf658e, `make -j4`)
FAILED after 12m38s: host tool `svidl` not found while generating `svx/sdi/svxslots` (make error 127), preceded by
"Circular ... zxcvbn-c ... dependency dropped". Suspected parallel-build ordering race in the cross-compile
(unconfirmed). Retry strategy: fall back to `-j2` then `-j1` (make resumes). See branch `ci-results`.

## Android engine full build, attempt 2 (run 46548234493, commit d10d1e5, -j4 → -j2 → -j1)
FAILED after 12m00s with the same class of error: build-host executables `concat-deps` / `unoidl-write` not found under
`workdir/LinkTarget/Executable`. Same failure at -j4/-j2/-j1, so likely deterministic (cross-build host tools not produced
before use), not a race. Next: a cheap `diagnose` stage (no make) to inspect the cross-build setup.

## Android engine diagnose (run 46553187535, commit 6482471)
Success (no make). Finding: engine `Makefile` defines target `cross-toolset` (`bootstrap fetch install-gdb-printers`), consistent with
the missing build-host tools. Attempt 3 runs `make cross-toolset` before `make`.

## Android engine full build, attempt 3 (run 46554375155, commit c6690c2, `make cross-toolset && make`)
FAILED after 12m11s, identical error: `concat-deps` / `unoidl-write` not found under `workdir/LinkTarget/Executable`.
Running `cross-toolset` first did not change the outcome. Three attempts, three identical failures at ~12 min: the recipe as
written in the public build page does not work on a stock `ubuntu-latest` runner at this revision. Root cause unknown.
Next (not done): read the monorepo's own CI/build scripts for its Android job (the upstream recipe may differ from the community page),
try a stable branch (`distro/collabora/co-26.04`) instead of `main`, or use the project's published prebuilt Android artifacts
if their licence allows redistribution.

## Windows MSIX pipeline probe (run 46559994857, commit bbe9df4, windows-latest, SDK 10.0.26100, .NET 11.0.100)
Package contents: a **pipeline probe** (`src/windows/pipeline-probe`), NOT the MoDocs product. Verified in CI:
manifest identity matches the registered Partner Center values (before and after packing); `makeappx pack` succeeded;
test-signed copy (throwaway cert, Subject = registered Publisher) installed with `Add-AppxPackage`; installed Package Family Name
equals `iegy.netMOHAMMEDHUSSEIN.MoDocs_g4tsa1896qc42`; launched via `shell:AppsFolder`; the packaged process wrote its marker in the
per-user package data location; uninstall succeeded. App Certification Kit (`appcert.exe`) is present on the runner but **WACK has not been run yet**.
Not proven: any document engine inside MSIX, file associations, Arabic/RTL, printing, upgrade-without-data-loss.

WACK on the probe package (run for commit 4682bca): overall **WARNING** (probe app is a stub; individual warnings not yet triaged — see `ci-results`).
WACK must be re-run and every warning/failure resolved on the real product package before any Store submission.
