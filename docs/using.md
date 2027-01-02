# Using JointLab

JointLab opens a 3MF, finds its joints and lets you pose it. Forge runs it for you. To use it alone on Windows:

    scripts\setup.ps1
    scripts\start.ps1        # http://127.0.0.1:8765

| Script | Does |
|---|---|
| `setup.ps1` | Install into `.venv` |
| `start.ps1 [-Port n] [-NoBrowser]` | Start the viewer |
| `solve.ps1 model.3mf out [-Choice p1] [-KeepCopies]` | Solve without the viewer |
| `check.ps1 [-Update]` | Reference joint counts |
| `update.ps1` | Newest code |
| `quest.ps1 [-Port n]` | Quest over USB |

If Windows blocks them: `powershell -ExecutionPolicy Bypass -File scripts\start.ps1`. Forge uses port 8765 too, so give the viewer another `-Port` if Forge is running.

## Opening a file
Pick a file, then a plate, an object, all parts together, or **As assembled in Assembly View**. Identical copies are solved once unless you tick **Keep every copy** (needed to set up a chess set). Large or very detailed plates can take many minutes and several GB of memory.

## Posing
| Action | How |
|---|---|
| Move a part / orbit / zoom | drag the part / drag the background / wheel |
| Push and pull, or tip, while holding | wheel (R switches which) |
| Freeze / pin | A / P, or Shift-drag for a pin that stays; right-click removes it |
| Gizmo: move, rotate, scale, off | 1, 2, 3, 0 |
| Remove the selected handle | Del |

**Reset**, **Save pose**, **Load last save**, **Pose sets**, **Studio** (lights and camera), **Export scene** (for Forge), **Size picture**.
**Settings** holds friction. The **Scale** slider resizes the model.

## Exploded view and assembling
- **Explode** spreads the parts. Set it back to zero to move them again.
- **Assemble**: tap a face on one part, then the face it goes against. Or drag a part over a spot and let go.
- **Turn 90°**, **Turn 15°**, **Flip**, **Undo** adjust the last step.
- **Repeat**: after placing one, tap other spots to place its copies.
- **Save arrangement** keeps it for this file; **Forget saved** removes it.

## In the headset
The wrist menu has **Snap**, **Repeat**, **Undo** and **Keep setup** (saves the arrangement).
Turn **Snap** on, pinch a part, and let go just above a square: it levels, squares up and drops in. Let go higher than about 4 cm and it falls or throws as usual.
After placing one, turn **Repeat** on and pinch each other square to bring in a copy. Pinch a placed part to lift it again.
Not yet tried on a real headset.

## Magnets and bought parts
Confirm or reject each part the print needs. A magnet does nothing until you say which pole faces out. Red is north, blue south. Three ways to say it:
- the list in the **Parts** panel;
- **Magnets** on the desktop: click a magnet to step through north out, south out, not a magnet, not set;
- **Magnets** in the headset: pinch a magnet from the tray under the menu (one red side up, one blue side up), turn it if you like, and let go at a pocket. Pinch a set magnet to take it out. Not yet tried on a real headset.

## Known limits
- Joint and magnet detection are guesses; check them (**Debug joints**, **Joint list**).
- Magnet pockets: round 5x3 and 6x2 only.
- Headset features are largely untried on a real Quest.
