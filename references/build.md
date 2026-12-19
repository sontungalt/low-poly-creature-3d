# Blender recipe workflow

The tested environment is Python 3.11 for mesh and texture scripts and Blender 5.3.1 for assembly. The dedicated interpreter on the original PC is `~/.codex/venvs/low-poly-creature-3d/Scripts/python.exe`. On a new machine create a local Python 3.11 venv and install [the dependencies](../scripts/requirements.txt) there with `python -m pip install -r scripts/requirements.txt`. Blender uses its own Python and NumPy. Use fresh output directories.

From the skill directory with that Python, try the original example or substitute a trusted new local design file. Both Python inputs are executable.

```powershell
$python = Join-Path $HOME '.codex/venvs/low-poly-creature-3d/Scripts/python.exe'
& $python -B scripts/build.py assets/guardian.py --out "$project/anchor" --draft --views --glb --motion assets/biped_motion.py
& $python -B scripts/build.py "$project/design.py" --out "$project/final" --views --glb
```

Set `$project` to the allowed working folder. The builder uses Blender in a new background process with four threads. Pass `--blender "/path/to/blender"` if needed. Draft uses 768 px, 8+4 rays and a 640 px preview. Omit it for a 2048 px bake with 36+12 samples and a 1200 px portrait. The builder leaves the source design file in place. Where the job restricts temporary files, set TEMP, TMP and TMPDIR to a subfolder there first.

## Making a new design

Write a recipe in the project. The builder provides [shapes](../scripts/shapes.py) on the Python import path. Design for a 10-unit maximum dimension, feet at z=0, front toward −Y, +X on the character’s left. Scale to the requested game size at export or import. Work from a measured contour. Use distinct rings at bends, thin chamfer transitions at exposed lips and fewer vertices on hidden joints. Use [guardian.py](../assets/guardian.py) as a worked example of the methods below.

```python
from shapes import bone, form, oval, X, Y, Z, align
NAME = "Custom"
YAW, PITCH = 32, 8
bone("Root", (0,0,0), (0,0,.5))
bone("Chest", (0,0,3), (0,0,6), "Root")
# A shoulder section. Replace its dimensions and extend it into the subject.
form("Mantle", (0,0,5), [(-1,1.45,1),(-.93,1.6,1.18),(.1,1.66,1.22),
     (.79,1.4,1),(.96,.81,.7)], "ivory", "Chest", n=12, pow=.77)
```

- `bone(name,head,tail,parent)` defines rest axes in world space, parents first. Bind each shell to a declared driver. For a static prop omit bones and pass None for the driver throughout.
- `form(label,center,rows,material,driver,n,pow,R)` lofts rows of (height, X radius, Y radius, optional X shift, optional Y shift). Heights are local to center. Use nonzero end radii. Power 1 creates an ellipse, .6–.85 broader planar arcs. `R=align(end-start)` maps the local Z axis onto a limb. Use `skin(label,rings,material,driver)` for equally sampled cross sections along a curved centerline, with consistent winding and a clean cap at each end.
- `plate` bevels a convex outline. `axis` revolves a profile. `ring` builds a rolled lip. `bolt` projects a nearby fastener against surfaces on the same bone. Use `mesh` to supply custom triangulated closed pieces.
- Override `PALETTE` as a dictionary mapping material keys to (six hex digits without #, metallic, roughness). See [bake.py](../scripts/bake.py). Use `UV_WEIGHT` to give named pieces extra space. Optional `markings(x,y,z,tag)` returns a Boolean NumPy array for orange paint, `GLOWS` is a list of (center,radius,falloff) for reflected warmth, and `CAST=0` removes the directional pass. For creature-specific eyes, bands or cracks, copy the baker into the project and change the emission and paint masks as needed. Keep the skill templates unchanged.

## Motion and validation

A trusted `--motion` file supplies `animate(rig,ob,sc,effects)` in Blender. Use [biped_motion.py](../assets/biped_motion.py) specifically for Breakwater’s 54-bone proportions and names. It adds 28 vapor controls and Idle, Walk, Kick and Steam. A different skeleton needs its own controls and actions. Keep the root fixed for in-place clips. Use pelvis translation and per-leg targets, compensate stance by the stated travel distance, preserve quaternion sign across keys and add a matching loop key. Check ground clearance and stance drift at every integer frame.

The optional GLB captures the **rest pose before animation**. For animated delivery, export the requested actions from the finished rig, excluding the stage, cameras, volumes and any presentation reel. Re-import to verify names, movement and joint weights. The Blender preview alone cannot verify runtime playback.

Inspect Preview.png and the optional orthographic views. Read checks.json for atlas coverage, skipped bolts, self intersections and separated contact islands. The contact test uses triangle overlap. Inspect flagged components for intentional clearances versus visible gaps. One atlas supplies Color, Roughness, Metal and Light. Shadow is inspection only. Check the final .blend with packed maps. Treat a draft as proof of form only.
