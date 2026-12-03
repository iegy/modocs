# R00 baseline · 3 December 2026

The checkout and remote `develop` both resolved to `e5ab6bc2abfccd7a09aaceb277e9899889109f8f`. Its parent is the historical `main` at `6b32be2628886d78bc88d8b5fac329bf9d617c85`. At shift start, Issue #5 had no shift comments. The only open PR was the superseded team plan targeting main. [Base tree](https://github.com/iegy/modocs/tree/e5ab6bc2abfccd7a09aaceb277e9899889109f8f) · [Issue #5](https://github.com/iegy/modocs/issues/5) · [PR #1](https://github.com/iegy/modocs/pull/1)

## What the repository can demonstrate

| Area | Implementation and evidence |
| --- | --- |
| Windows | `src/windows/pipeline-probe/` contains a C# launch-marker executable. The PowerShell packager, manifest template and identity validator support the MSIX packaging test. The probe installed, launched and uninstalled in CI. WACK reported **WARNING**. Product UI, editing and Store acceptance remain unverified. [MSIX run](https://github.com/iegy/modocs/actions/runs/46560462586) |
| Android | The feasibility workflow configured Collabora for ARM64. Three builds failed on missing build-host tools, first `svidl`, then `concat-deps` / `unoidl-write`. Lower parallelism and running `cross-toolset` first both failed to resolve it. The tree contains no Android application module. [Configure](https://github.com/iegy/modocs/actions/runs/46542730031) · [Build 1](https://github.com/iegy/modocs/actions/runs/46544299622) · [Build 2](https://github.com/iegy/modocs/actions/runs/46548234493) · [Build 3](https://github.com/iegy/modocs/actions/runs/46554375155) |
| Engine | The historical ADR proposes Collabora. Neither target has an embedded editor with independently verified edit/save/reopen output. The upstream inspection captured separate build-host settings and a stable branch ref. R01 can use that log to compare the pinned recipe with upstream before spending runner time. [Archived inspection](https://github.com/iegy/modocs/blob/ab776590b36fd1b2530b4050974899f6691781e5/results/upstream-inspect/latest.md) |
| Project assets | `brand/` holds vector originals and generated platform assets. `website/` contains the static site. `packaging/store-identity.json` supplies the registered identity. `LICENSE` and `THIRD-PARTY-LICENSES.md` record MPL-2.0 and candidate component obligations. Credit is Mohammed Hussein · iegy.net · info@iegy.net. |

## Checks on the base

| Command | Observed result on Linux, Python 3.12.14 |
| --- | --- |
| `python3 tools/relay.py validate` | Valid graph of 20 tasks. |
| `python3 tools/relay.py status` and `python3 tools/relay.py next` | All 20 pending. R00 selected without dependencies. |
| `python3 -I -m unittest discover -s tests -v` | All six Store identity tests passed. They cover a matching manifest, derived package family name, and rejection of an incorrect name, publisher, display name or version suffix. |

## Automation

CI listens to pull requests and pushes to main. Opening a PR against develop runs CI. A feature-branch push without a PR and a push to develop alone do not trigger it. There were no Actions runs for the develop setup commit at shift start. Prior CI ran successfully on the historical main and team PR. [Main CI](https://github.com/iegy/modocs/actions/runs/46562078879) · [Team PR CI](https://github.com/iegy/modocs/actions/runs/47030098642)

In the base CI step, a successful final command in the group piped to `tee` can hide an earlier unit-test failure. The R00 workflow runs the relay validator, unit tests, package setup and asset generation as individual logged pipelines under GitHub Actions' explicit Bash shell (`-e -o pipefail`). A failure stops the step and preserves the failing command's output for the existing push-result publisher.

Two negative checks ran the PR workflow’s Bash block in disposable copies under the same shell flags. Changing the task schema to 99 stopped the block at relay validation with exit 1. Changing the expected package family name stopped it at the unit tests with exit 1. Both failures appeared in `ci.log`, and neither execution reached package installation.

The Android feasibility and upstream inspection workflows respond to manual dispatch and their respective `feasibility/**` and `inspect/**` push branches. MSIX and Website use manual dispatch or path-filtered pushes to main. The archived Actions history also records a Pages deployment on main. This shift requires only the standard Linux PR check. [Baseline workflows](https://github.com/iegy/modocs/tree/e5ab6bc2abfccd7a09aaceb277e9899889109f8f/.github/workflows) · [Pages run](https://github.com/iegy/modocs/actions/runs/46562076562)
