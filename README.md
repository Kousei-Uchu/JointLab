# JointLab engine

Docs: [using it](docs/using.md) · [architecture and API](docs/architecture.md) · [scene format](docs/scene-format.md) · [AGENTS.md](AGENTS.md). Windows shortcuts are in `scripts/`.

macOS / Linux:
    python3 -m pip install -r requirements.txt
    python3 server.py

Windows (PowerShell):
    pip install -r requirements.txt
    python server.py

| Call | Does |
|---|---|
| `POST /api/models?name=x.3mf` (file as body) | starts analysis, returns `id` and `poser` URL. Add `&pick=o<id>`, `p<plate>`, `all` or `asm`; without it the first plate is solved |
| `GET /api/models/<id>` | `queued`, `analyzing`, `ready` or `failed` (see data/<id>/log.txt) |
| `GET /api/models/<id>/pose` | per-part 4x4 matrices (mm, Z up), available once the poser window has opened |

Apply each matrix to that part's vertices as they appear in data/<id>/model.glb.
The viewer serves its own copy of three.js, so it works offline.

## Negative parts
Bambu/Orca negative parts are cut out of every normal part of the same object. Modifiers and support blockers/enforcers are ignored. A part that gets cut loses its paint (only the command-line export uses paint).

## Detail
Meshes are shown at full resolution. Part clicks are picked on the GPU; the joint solver and physics run on the CPU.

## Detection speed
Joint detection runs on up to 12 CPU cores. Set the environment variable `JOINTLAB_WORKERS` to change the number (`1` turns it off).

## Painted colours
A painted 3MF is drawn in its filament colours, with split triangles subdivided along the paint (`paint.py`).
Colours are for the viewer only: joints, physics and `model.glb` are unchanged.

## Posing
**Settings > Friction** sets how much parts grip the desk and each other, and how firmly joints keep their pose (0 = floppy).
The **Scale** slider (0.25x to 8x) enlarges the whole model; in AR use **Bigger** and **Smaller**. Saved and posted matrices include the scale.
**Lifting:** pick a model up and the joints you lift hang under their own weight. Set it down and they hold again, in the pose they ended up in.
**Throwing:** let go of a part while it is still moving to throw it, along with everything jointed to it. It flies, spins, bounces and stays within reach of the grid. Catch it to stop it. Anything pinned or fixed cannot be thrown.
Ball joints stop dead at their limits, and a diagonal swing is limited the same as a straight one.

## Assembly View
If the parts were put together in Bambu Studio or Orca Slicer's Assembly View and the project saved, the plate picker offers **As assembled in Assembly View** (`pick=asm`). It takes every copy, across all plates, where you put it. The choice is only shown when the assembly differs from the plate layout. It is also hidden when the parts are too far apart there to be one assembly. Ball joints that are not already seated are ignored when the ball is no more than about half a sphere, as dimpled surfaces produce those. Tested with made-up files that follow Bambu Studio's format, not yet with a slicer's own file.

## Nested rings
Sets of loose rings around one centre get no joints. Each ring is held only by its neighbours' walls.

## Key switches
A 14 mm square pocket gets the switch in `assets/box_bamboo.npz`; a part with a cross socket goes on its stem. Choose "All parts together", then press and hold the cap.

Parts printed with the switch pocket or the keycap's cross facing the other way are turned over. Parts with three or more peg holes that match a face of the base or keycap are placed against it, and those on the keycap move with it. Lettering made with the slicer's text tool stays on its part and is never treated as a moving piece.

## Magnets
JointLab finds round pockets made for 5x3 and 6x2 mm magnets (diameter and depth with printing clearance), including
pockets sealed inside a part. Hex pockets and through holes are not detected. In the viewer each magnet starts with
**pole not set** and does nothing. Say which pole faces out of the pocket and it pulls or pushes: red is north out,
blue is south out. The pull is for posing, not a measurement of holding strength.

## Part slots
When a print needs bought parts (MX switch, 5x3 or 6x2 magnets, 608 bearing), `rig.json` gets `slots` (and `magnets`)
and the viewer asks you to confirm or reject each. Answers are remembered for that file in `confirmed/`.
`GET /api/models/<id>/slots` returns them; `POST` the same path with
`{"slots": {"magnet-6x2": "confirmed"}, "magnets": {"0": "N"}}`. Saved and posted poses include both.

## Keeping every copy
Identical copies are normally solved once. For sets (chess pieces and the like) tick **Keep every copy**, pass
`--keep-copies`, or call `analyze(..., keep_copies=True)`.

## Reference checks
    python check.py
Put your test models in `reference_3mfs/`. Expected counts are in `references.json`; `python check.py --update` records any other model.

## Standalone
    python standalone.py
Opens the UI: pick a file or a demo, watch progress, pose, save (to `saves/`).
Logs go to `logs/<version>/<time>_<model>/` and are zipped when you leave the model (10 s), after 3 minutes without the page, or on Ctrl+C.

## Quest 3 passthrough (stages 1 and 2)
With the headset in developer mode and plugged in: `adb reverse tcp:8765 tcp:8765`, then open
`http://localhost:8765` in the Quest browser, load a model and press **Enter AR**. A white dot
follows your fingertip; pinch on the desk to place the model. Leave with the headset's menu gesture.
Close the desktop tab first, so two pages don't post poses.

Pinch to grab, both hands work. The panel over your left wrist has Pin, Freeze, Reset, Save pose, Move model and Exit; press it with a right-hand pinch.

## Using it as a module
    pip install /path/to/JointLab

    from jointlab import analyze, AnalysisError
    result = analyze("model.3mf", "out_dir", choice="all")   # writes rig.json, model.glb, joints.json

`jointlab serve` and `jointlab analyze` work from any folder once installed.
From a source folder, data, logs and saves stay in that folder. An installed copy uses `~/.jointlab`.
Change either with `JOINTLAB_HOME`, `serve(home=...)` or `jointlab serve --home`. Demo models go in `demo_3mfs/` there.

## Pose sets
**Pose sets** saves the current pose, camera and lights under a set name and a pose name. They are offered on any model with the same skeleton: the same branching of joints, with any number of parts in each limb. Each limb takes the saved limb's shape, and the camera and lights are placed relative to the model's size. **Apply** shows one pose; **Export as scenes** exports every pose in the set that fits. Tested with made-up skeletons and jointed chains, not yet with a real print. Not in the headset menu.

## Studio
**Studio** adds up to four lights and a camera with a live preview. They are kept with **Save pose**.

In AR, press **Studio** on the menu. Pinch a light or the camera and drag it; the buttons change brightness, softness, fill, colour and lens, and **Camera here** puts the camera at your head. A screen above the menu shows what the camera sees. Not yet tried on a headset.

**Export scene** writes what Forge needs; see [docs/scene-format.md](docs/scene-format.md).
