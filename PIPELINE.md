# Build, test, security and deployment pipeline

## Scope

NSPTool. Native C CLI for TI-Nspire transfer, backup and OS package checks. CI verifies the build, package checks and output path protections on synthetic files without USB access.

Source of truth: [workflow](.github/workflows/check.yml), [README](README.md) and [agent guidance](AGENTS.md). Commands below are for a disposable development checkout unless marked as an approved user deployment.

## Triggers and checks

The workflow runs on every push, pull request, and manual workflow dispatch. `tests` (Ubuntu 24.04, 10 min): checkout, Gitleaks, SARIF self-test, install build dependencies, `bash -n build.sh ndless.sh && ./build.sh`, synthetic unittest suite. `static` / `CodeQL source analysis` (Ubuntu 24.04, 30 min): C/C++ CodeQL manual build, install build dependencies, traced `./build.sh`, security-extended analysis and local SARIF gate.

The default branch is `main`. GitHub's active Verified merge checks ruleset requires an up-to-date PR with `tests`, `CodeQL source analysis` successful and resolved review threads. Default branch deletion and non-fast-forward updates are blocked. The immutable version-tag ruleset blocks updates and deletion of tags matching `v*`, `rust-v*` and numeric-leading names. These rules have no bypass actors. Use the normal PR workflow; do not force-push or bypass a check.

## Prerequisites and local verification

Git, Bash, curl, tar, patch, pkg-config, GCC/G++, Python 3, libusb-1.0 development/runtime, sha256sum and public source/scanner access. CI installs `build-essential git pkg-config libusb-1.0-0-dev python3` for tests. Build unprivileged using [README.md](README.md). No calculator, firmware file or USB permission is needed for tests.

Use an isolated checkout at the reviewed commit, not the installed checkout. Install missing CI dependencies only in a disposable development environment, not on an active owner device. These checks are hardware-free; never run setup or live control commands as tests.

```bash
bash .github/ci/secret-scan.sh
python3 .github/ci/test-sarif.py
bash -n build.sh ndless.sh
./build.sh
./nsptool --help
python3 -m unittest discover -s tests -v
```

## What the checks establish

`bash .github/ci/secret-scan.sh` downloads Gitleaks 8.30.1 over HTTPS into a temporary directory, verifies its pinned SHA-256, scans the committed `git archive HEAD` snapshot with built-in rules and 100% redaction, then removes the temporary directory. It does not scan all Git history, ignored files or submodule contents. Never paste secret scanner output or add suppressions to clear a finding.

`build.sh` clones libnspire at the documented pinned commit 7d7d962ca49ff9017f6f146336c51ef7f2edf4e0 when cache is missing, rejects dirty cache, archives exact pinned code into a unique temporary build directory, applies local patches, compiles with GCC/G++ and links libusb; generated objects are not reused. Missing libusb development headers can be unpacked locally from a Debian package, requiring package-source access. The CI build dependency install normally provides them.

`CodeQL source analysis` initializes the pinned CodeQL Action with `security-extended`, `CODEQL_ACTION_DIFF_INFORMED_QUERIES=false`, and scans the full configured source scope. SARIF stays in the runner's temporary directory; upload and database upload are disabled. The gate in `.github/ci/check-sarif.py` rejects high severity (security severity ≥ 7.0), effective error-level findings, and invalid/unresolved scanner results. `test-sarif.py` tests the gate. No rule suppression or threshold reduction is a valid way to clear failure. Two deliberately operator-supplied path findings are allowed only at exact reviewed rule/result locations and whole-source SHA-256 in `.github/ci/reviewed-path-results.json`. Error-level, additional or duplicate results are blocked. A source change needs fresh review, not a broad exception. There is no package-manager/advisory graph for C, external source/runner OS advisory coverage is incomplete.

## Release and deployment

No repo-configured Actions secret is referenced in these workflows. Job permissions are `contents: read`; checkout does not persist credentials. The workflows fetch public CI tools and, where specified, runner packages. No release or deploy job, signing secret, publish credential, uploaded binary, or remote update is declared. Repository secret existence outside workflow references is not asserted.

A main merge publishes source only. Build locally on a supported platform and review `./nsptool --help`. The user must separately authorize any calculator access, backup, write, delete, OS transfer or optional Ndless staging. The OS checks are not a substitute for vendor install checks. No binary package, OS or Ndless installer is released by this pipeline.

## Failure handling and rollback

Inspect the failed job and its exact commit in Actions, fix the underlying issue on a branch, then rerun the full required checks. Scanner failures or missing output are not a pass; review any credential exposure outside logs and revoke compromised credentials if confirmed. A build refusing a dirty libnspire cache is intentional: preserve that cache, then build from a new isolated checkout. Output tests protect exact path containment and reject links/collisions; never bypass them. Revert source through PR, not tag/history changes. There is no OS rollback facility in the tool; Ndless `--remove` only removes staged files, not an installed OS update. See [PRIVACY.md](PRIVACY.md) before sharing diagnostics.

## Evidence and limits

Review the exact PR and main workflow runs when releasing or deploying. Green automation establishes only the checks described above, not a working installed device. No real hardware access, live service modification or private test data is required for this pipeline. This page describes the checked-in workflows and rules as reviewed on 2027-01-01; update it with changes to those contracts.
