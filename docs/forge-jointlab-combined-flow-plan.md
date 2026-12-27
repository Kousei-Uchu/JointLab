# Forge + JointLab Combined Flow Plan (Draft)

## Status
Draft captured from discussion on 2026-12-27. This document records the intended flow and integration direction. It is not an implementation spec and it does not include Forge-specific joint schema decisions beyond the interface boundary described here.

## Core direction
- Use two web pages/apps: one for **Forge**, one for **JointLab**.
- **JointLab owns** all joint detection, physical posing, and spatial interaction.
- **Forge does not need to know about joints** (it does not care about joint logic). Forge receives ready-to-render scene/pose output.
- **JointLab handles** posing, camera positioning, and light positioning, then sends the scene to Forge ready to save and render.

## End-goal UX
- One fluid flow that requires no page refreshing/opening/closing.
- All interactions can be completed either on the PC alone, or entirely inside the Quest 3 using its 4-browser-window layout option in passthrough mode while connecting to the server on the PC.
- Because pages stay open in different tabs/windows the whole time, Forge should connect to and update open windows directly (no navigation/refresh/load/unload flow).
- Slicers cannot be loaded on a Quest 3, and all processing is meant to happen on the PC. When the flow is being completed on Quest, Forge uses OBS to capture the PC display and stream it to the Quest. If the flow is being completed on PC, OBS is not needed.
- Four windows/tabs:
  - Forge
  - JointLab UI
  - JointLab camera preview (if popped out, and if on PC)
  - PC Cast page (if on Quest)
- If on Quest, the user remains in AR mode and can minimise portable windows when it is time to use AR. AR mode must support models being loaded into it remotely on demand.

## Flow (target)

### 1. Pick Product
- User picks the product in Forge.

### 2. Find File (or Files)
- User selects one file, or multiple files if a product is split across files.
- UI is basically "add as many files as you want", then click **Confirm** when finished selecting files.

### 3. Build/prepare the print project in the slicer (replaces earlier object-selection draft)
This replaces the earlier draft step 3 (JointLab object-selection screen). The slicer-based flow is preferred.

- Ask which slicer to use for this product.
- Intelligently combine the 3MF files (using per-object or per-plate settings to maintain settings from any 3MF files being merged into the main 3MF file).
- Main 3MF file is identified as the one with the most plates/objects within it; all other 3MFs are merged into it.
- Plates from the 3MFs being merged are appended onto new plates in the main file, and new filaments are appended.
- Save the combined 3MF to a specified folder location, set in config.
- Use the chosen slicer's CLI to open a window at the file's location, loading the project.
- User tweaks settings, adds/removes items, groups items, assembles items, and whatever else, ending up with a 3MF project containing all objects and parts required to assemble one unit of the product.
- When ready, user clicks Save (because it was loaded as a project, default Save/Ctrl+S overwrites the version Forge saved; this is intentional).
- Forge detects this save and waits for the save to complete before continuing.

Notes:
- This handles multiple complex steps in a familiar slicer UI.
- OBS/Quest display handling applies here when the flow is running on Quest (see "OBS / Quest PC cast" below).

### 4a. Solve using JointLab (background)
- JointLab solves joints while the user does step 4b.

### 4b. Colours and Filaments
- Current Forge step 5 (colours and filaments) happens while solve runs.

### 5a. Slice the file (background)
- Slice the file while the user does step 5b.

### 5b. Pose and Light in JointLab
- Pose and light in JointLab.
- User can make as many poses as they want.
- When finished, JointLab sends back to Forge as a `.blend` or a custom `.pose` file format (or a different extension if a custom JSON or `.blend`-based format is chosen) to store all registered poses and camera/lighting data.
- User can press a button to queue a render to preview what the final render will look like before committing to the pose.

### 6. Render
- Current Forge step 7.

### 7. Done, move on to next
- Current Forge step 8.

## Earlier draft (kept for context): object-selection step
The following was the initial idea for step 3 before the slicer-based replacement above:

- Select objects in a new object-selection screen in JointLab like the current Blender flow, physically selecting objects.
- Perhaps deduplicate objects (including paint checking, so objects using different filaments or paints do not get marked as duplicates).
- Then ask how many of each object make up one product (for things like chess sets) so the user can say that x amount of this object are included in this white filament, x of them are in this filament, this object has count 0 so it should not be included.

## JointLab scene controls (first implementation slice)

### Studio lights
- Pose little studio lights.
- Adjust brightness.
- Change softness.
- VR: grab and move lights.
- VR: physically put little white haze-discs in front of lights; putting more makes the light softer.
- Brightness is controlled by a physical slider in the space that you can pinch the little knob on and drag through space.

### Camera
- Literal video-camera-looking thing you position in the space.
- Little resizable display of the camera's view.
- On web: camera view is displayed in the corner of the view and can be dragged around the UI or popped out to a separate tab or window.
- In VR: displayed as a little floating display of the model from the camera's view, with an outline of the edge of the camera's view, and a togglable black background.

### AR/VR model loading
- AR mode can have models loaded into it remotely on demand (so the user can stay in AR and minimise portable windows while flow progresses).

## OBS / Quest PC cast (for slicer step on Quest)
- Use a custom OBS extension to programmatically control the scene and stream.
- Instead of manually managing capture, Forge interacts with OBS via that custom plugin.
- OBS automatically captures the PC display (automatically detecting which display the slicer is open on, not just capturing the slicer window) and streams it over RTMP to the Quest browser's PC cast tab.
- Only start/use OBS if the flow is being completed on Quest.
- If completing the flow on PC, OBS is not needed.
- User is in passthrough and can still use the PC mouse to navigate the slicer; Quest controls can be used for other webpages.

## Data/hand-off ideas (to be decided)
- JointLab -> Forge scene handoff: `.blend` or custom `.pose` format (or another extension), JSON or `.blend`-based, storing all registered poses and camera/lighting data.
- "Queue a render to preview" should produce a preview render without committing the pose.
- Combined 3MF save location is configured in Forge config.

## Open questions / risks to resolve later
- Exact custom pose/scene file format and schema.
- How Forge detects slicer save completion reliably (file lock/write-complete/watch strategy).
- How 3MF merge preserves per-object/per-plate settings across Orca/Bambu variants.
- How to identify "main" 3MF when plate/object counts tie or when files represent different assembly parts.
- OBS custom plugin scope (scene selection, display detection, RTMP target, start/stop lifecycle, Quest cast page URL/protocol).
- Security/auth for remote model loading and cross-window live updates.
- How camera preview pop-out stays synced (same session/state channel) on PC and Quest.

## Appendix: Agent Notes (2026-12-27)

These notes are implementation/risk judgement points recorded after drafting the plan.

- **The boundary is good.** "JointLab owns joints/posing/spatial interaction; Forge owns product/catalog/slicing/render pipeline and receives ready-to-render output" is clean. It matches what the code already is: JointLab has the solver + viewer/AR posing (`static/app.html`, `server.py` pose flow), while PrintForge has products, filaments, slicing, costs, and render.
- **The "no refresh, live connected windows" goal is an architecture decision, not just UI polish.** It means a shared session/state channel (WebSocket or SSE) between Forge, JointLab, and later the AR session. Worth designing early as a small protocol (session id, active product/file, model loaded, pose/light/camera state, render preview status), otherwise the flow will drift into page-refresh glue.
- **The slicer-based step 3 is the highest-risk/highest-value step.** It is smart because it reuses the slicer UI instead of rebuilding object assembly/editing. The hard parts are 3MF merge fidelity (per-object/per-plate settings, filament mapping/appending, relationships, Bambu/Orca differences), the "main file = most plates/objects" rule (needs tie-break/override), and reliable save-complete detection (temp file/atomic replace/partial write). Prototype merge + save detection as its own spike before wiring it into the full flow.
- **OBS/Quest PC cast should be isolated as an optional transport, not baked into core logic.** The core flow should be "open slicer project, user edits, save detected". Quest streaming is then a layer: start OBS plugin, detect slicer display, stream RTMP to a cast page. That layer is environment-specific (OBS plugin API, display detection on macOS, RTMP target, Quest browser cast page) and will be the most brittle part. Keep PC-only flow fully working without it.
- **The first JointLab implementation slice described in this plan is the right place to start.** It is JointLab-only and does not depend on Forge schema, 3MF merge, or OBS. The current viewer is small enough to iterate on (`static/app.html` is ~549 lines and already has AR/VR entry/controller handling), but adding physical light/camera props will still be real 3D interaction work.
- **Scope the first slice carefully.** For a first pass, define concrete objects/behaviors: a light prop (position/rotation), brightness slider, softness control (haze discs count or a numeric softness value visualized as discs), a camera prop, camera-view inset/poppable preview on web, and a floating preview panel in AR. The "physically put haze discs in front of lights" and "pinch slider knob in space" interactions are doable but need clear interaction rules (grab targets, snap/stack behavior, slider range, persistence in saved pose). Otherwise it can become a UX experiment that blocks the core handoff.
- **Data handoff should be settled early, but kept simple.** Since Forge should not know about joints, the JointLab-to-Forge payload should be a scene package: model reference(s), transforms/poses, camera(s), lights, and preview render settings. A custom JSON sidecar (with optional `.blend` export later) is probably easier to version/debug than making `.blend` the only contract.
- **Main risk to avoid:** combining 3MF merge, OBS streaming, live multi-window sync, AR controls, and Forge integration into one pass. Land it as thin vertical slices: (1) JointLab scene controls/camera/light/pose export, (2) live Forge<->JointLab session channel, (3) slicer merge+save-detect, (4) Quest/OBS cast path.
