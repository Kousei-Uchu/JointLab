# JointLab scene file, version 1

**Export scene** in the viewer (or `POST /api/models/<id>/scene`) writes a folder in `scenes/` holding
`scene.json` and `model.glb`. Forge needs nothing else and nothing about joints.

| Key | Meaning |
|---|---|
| `format`, `version` | `jointlab-scene`, `1`. Reject other versions. |
| `units`, `up` | Always `mm` and `Z`. |
| `model` | `file` (beside this one), its `sha256`, and the `source` 3MF name. |
| `parts[]` | `node` (a node name in the GLB) and `matrix`: 4x4, row-major, applied to that node's vertices. |
| `camera` | `position_mm`, `target_mm`, `focal_length_mm`, `sensor_mm` (width, height). Up is +Z. |
| `lights[]` | `type` (`spot`), `position_mm`, `target_mm`, `brightness` (0-3, relative), `softness` (0-1), `color` (sRGB hex). |
| `ambient` | Fill light strength, 0-1.5, relative. |
| `size` | Only in a size-picture request, in place of camera, lights and ambient: `length` (along X), `width` (Y), `height` (Z) in mm. |
| `hardware` | Confirmed `slots` and `magnets`; magnet `pos` and `axis` are in the part's GLB coordinates. |

For the importer:
- The GLB's numbers are already Z-up. glTF importers such as Blender's assume Y-up and rotate on import, so undo
  that before applying `matrix`.
- `brightness`, `softness` and `ambient` have no physical unit. Forge chooses the watts and light size.
- Filament and paint colours are vertex colours (linear, as glTF requires). A 3MF without filament settings has none.
