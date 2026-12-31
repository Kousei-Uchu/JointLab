# How JointLab is put together

A Python package with a small standard-library web server and a three.js viewer that works offline. Sizes are millimetres, Z up.

3MF → `pick.py` (which plates and objects) → `analyze_to_glb.py` (split into parts, classify) → `solve_joints.py` (test motions) →
`pipeline.py` writes `rig.json`, `model.glb`, `joints.json` → `static/app.html` simulates and draws.

| File | Job |
|---|---|
| `connect_joints.py` | Reads 3MF files; ball-and-socket fitting |
| `classify.py`, `fuse.py`, `nest.py`, `barrel.py` | What shells are: pinned rings, fused shells, nested rings, long hinges |
| `magnets.py`, `mxswitch.py`, `hardware.py`, `holes.py` | Bought parts and peg fits |
| `assembly.py` | Assembly View positions |
| `paint.py` | Painted colours (drawing only) |
| `par.py` | Uses several cores (`JOINTLAB_WORKERS`) |
| `server.py` | HTTP API and files on disk |
| `scene.py` | Exported scene, see [scene-format.md](scene-format.md) |
| `static/*.js` | `assemble`, `poses`, `studio`, `size`, `live`, `switch` (Forge changes model), `hands`, `align` (AR) |

Where data goes: a source checkout uses its own folder; an installed copy uses `~/.jointlab`; `JOINTLAB_HOME` overrides.
Solved results are cached by version, file hash and plate choice, so **bump `jointlab/VERSION` whenever detection changes**.

## HTTP API
| Call | Does |
|---|---|
| `POST /api/models?name=x.3mf&pick=…` | Upload and solve; returns `id` |
| `GET /api/models/<id>` | `queued`, `analyzing`, `ready` or `failed` |
| `GET/POST /api/models/<id>/pose` | Current part matrices |
| `POST …/save`, `GET …/saved` | Saved poses |
| `POST …/scene`, `…/sizescene`, `…/preview` | Exports (preview only under Forge) |
| `GET/POST …/slots` | Bought parts confirmed or rejected |
| `GET/POST …/arrangement` | Saved assembly |
| `GET /api/posesets`, `/api/demos`, `/api/current`, `/api/live` | Shared pose sets, demo files, live view |
