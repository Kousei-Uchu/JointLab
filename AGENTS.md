# Notes for coding agents (JointLab)

Read `docs/architecture.md` first. Forge (repo PrintForge) installs this package from `master` with pip, so
`master` must always install and run.

## Commands
    scripts\setup.ps1
    scripts\start.ps1
    scripts\check.ps1       # reference joint counts; there is no unit test suite

## Rules
- Bump `jointlab/VERSION` with every behaviour change; the solve cache depends on it.
- New files in `jointlab/static` need a route in `server.py`.
- `rig.json`, the scene format and the HTTP API are used by Forge. Change them compatibly, and update `docs/`.
- The viewer is plain JavaScript with no build step and must work offline.
- Detection is heuristic: test on a small made-up mesh and on real files, and say which you used.
- Never commit anyone's 3MF files, or data, logs or saves.
- Test in a browser for viewer changes. Say what was not tried on a headset.
- Deliver work as `git am` patches unless the owner asks otherwise.
