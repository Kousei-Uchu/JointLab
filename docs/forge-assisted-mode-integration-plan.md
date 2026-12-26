# JointLab × Forge: Assisted Mode Integration Plan

## Goal
Make **Assisted Mode** Forge's primary print-file processing mode, using **JointLab** as the joint/segment-solving backbone.

JointLab already solves the hard part from a 3MF: it identifies separate mesh segments, detects physical joints (ball/socket, captive hinge, chainmail/tangle), and computes joint data (`pivot`, `axis`, `motion`, `kind`, `clearance`, radii). Forge should consume that solved output instead of maintaining a separate/partial joint-detection path.

## What JointLab provides (backbone)
- Input: `.3mf` (plate-aware) + optional plate selection.
- Segment extraction: split into disconnected mesh pieces; merge only physically fused/intersecting pieces.
- Joint detection/solving:
  - ball/socket feature detection + matching (Forge-style geometric fit)
  - captive/clearance joint detection (bbox overlap/touch + measured surface clearance)
  - chainmail/interlock detection
  - tree-skeleton selection (with single-loop exception for rings like infinity cube)
- Per-joint output (`joints.json`): `piece`, `piece_b`, `kind`, `motion`, `pivot` (x,y,z), `axis` (when applicable), `clearance`, `radius`/feature metadata, `center`/`center_b`.
- Also outputs: `segments` (idx/center/bounds), `bones`, `model.glb`, and a viewer for visual verification/simulation.

## Current Forge touchpoints (to replace/align)
- `app/services/assisted/connect_joints.py` / `connect_service.py` — current joint detection/solve/connection persistence.
- `app/services/assisted/geometry.py` — mesh/paint helpers (split paint decode, etc.).
- `app/services/render/blender_scripts/build_scene.py` + `scene_spec.py` — rig/pose/render consumption of connections (bone direction, pivot frame, hinge axis, paint, origin).
- Rendered/printed-look flow uses Forge render service + layer data (`PrintStatistics.layer_heights_json`, `render_svc.render(... printed_look ...)`).

## Integration plan

### Phase 1 — Adopt JointLab as the solver (no UX change yet)
1. Package JointLab engine as an importable module/service (stable CLI + Python API): `analyze(model_path, plate) -> JointSolveResult`.
2. In Forge Assisted Mode, replace/route joint detection through JointLab solver (keep Forge DB/object IDs mapping layer).
3. Define a versioned result schema (segments, joints, pivots, axes, motion, confidence/clearance, solver version).
4. Persist solver output alongside the asset/model so results are reproducible and cacheable (keyed by file hash + plate + solver version).

### Phase 2 — Make Assisted Mode the main print-file processing mode
1. Route normal 3MF import/processing through Assisted Mode by default: load → segment/joint solve → preview/simulate → confirm.
2. Keep a fallback/manual mode for unsupported/ambiguous cases (user can edit joints in viewer, then save).
3. Auto-apply solved skeleton to generate rig/pose/render assets (printed-look render + interactive preview).
4. Treat manual edits as overrides layered on top of solver output (never discard user corrections).

### Phase 3 — Unify rig/render consumption
1. Map JointLab joint records to Forge connection/rig primitives:
   - `ball_3dof` → ball-socket pivot (3DOF)
   - `hinge_1dof` → revolute joint with `pivot` + `axis`
   - `tangle_limited`/captive → constrained joint (limit metadata as available)
2. Use `pivot`/`axis` directly in `build_scene.py` (no re-guessing from bboxes when solver provides them).
3. Keep render fixes: center on origin, correct bone direction, bake joint frame, 1-DOF hinge around axis, intersecting-mesh merge, split-paint decode.

### Phase 4 — Verification & confidence
1. Add a "joint confidence" signal (feature-match score, clearance, overlap ratio) and flag low-confidence joints for review.
2. Regression suite: golden 3MFs (chainmail, infinity cube, snake, crystal dragons, dog minis, etc.) compared against reference skeletons.
3. Viewer/simulation in Assisted Mode for quick human verification before publish.

## Data contract (minimum)
```json
{
  "solver_version": "0.9.7",
  "plate": 1,
  "segments": [{"idx": 0, "center": [x,y,z], "bounds": [[min],[max]]}],
  "joints": [{
    "piece": 0, "piece_b": 1,
    "kind": "ball_socket|captive_hinge|chainmail_link",
    "motion": "ball_3dof|hinge_1dof|tangle_limited|captive_unknown",
    "pivot": [x,y,z],
    "axis": [x,y,z],
    "clearance": 0.0,
    "radius": 0.0
  }]
}
```

## Key risks / notes
- **Ambiguous geometry**: some false-positive/false-negative joints remain possible; require confidence + manual override.
- **ID stability**: segment indices must map deterministically to Forge object/mesh IDs across re-solves.
- **Print-in-place vs separated layout**: solver must handle both (clearance joints and feature-matched separated parts).
- **Non-goal (for now)**: full physics simulation; current simulation is visual verification only.
- **Spinner/ring mechanisms**: keep as known complex case; validate with reference before auto-applying.

## Definition of done
- A 3MF dropped into Forge is processed by Assisted Mode by default.
- JointLab solver produces pivots/axes/types for supported models without manual setup.
- Solver output drives Forge rig/render (correct pivot/axis/motion) with manual override available.
- Golden-model regression tests pass against reference skeletons.
