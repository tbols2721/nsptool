# Agent instructions: NSPTool

## Scope
- Small native C command-line tool for TI-Nspire USB transfer, backup and OS package checks. Follow README.md and preserve calculator compatibility.
- Work in an isolated checkout with synthetic data. Do not connect, inspect, write to, delete from, or update a real calculator without explicit approval.
- Do not run installers, device firmware commands, or modify system packages on the user's machine during development.

## Build and validation
- Use the build dependencies documented in README.md and CI. Run bash -n build.sh ndless.sh, ./build.sh, and python3 -m unittest discover -s tests -v.
- The tests use synthetic packages and production output helpers without USB access. Verify path containment, directory-descriptor traversal, collision handling, owner-only permissions and refusal of symlinks, hard links and non-regular outputs.
- Preserve checksum and preflight checks before OS transfer. Never use real device data as a fixture.

## Security and change control
- The CI scans tracked files for secrets and runs CodeQL. The narrowly reviewed operator input paths are bound to the exact nsptool.c source digest; review any change to that file before updating the baseline. Never add broad suppressions to make CI green.
- Keep secrets and real device identifiers out of Git and test logs. Review the exact diff, record tests and limitations, and merge only tested changes.
