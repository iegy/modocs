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
