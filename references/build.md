# Blender recipe workflow

The tested environment is Python 3.11 for mesh and texture scripts and Blender 5.3.1 for assembly. The dedicated interpreter on the original PC is `~/.codex/venvs/low-poly-creature-3d/Scripts/python.exe`. On a new machine create a local Python 3.11 venv and install [the dependencies](../scripts/requirements.txt) there with `python -m pip install -r scripts/requirements.txt`. Blender uses its own Python and NumPy. Use fresh output directories.

From the skill directory with that Python, try the original example or substitute a trusted new local design file. Both Python inputs are executable.

```powershell
$python = Join-Path $HOME '.codex/venvs/low-poly-creature-3d/Scripts/python.exe'
& $python -B scripts/build.py assets/guardian.py --out "$project/anchor" --draft --views --glb --motion assets/biped_motion.py
& $python -B scripts/build.py "$project/design.py" --out "$project/final" --views --glb
```

Set `$project` to the allowed working folder. The builder uses Blender in a new background process with four threads. Pass `--blender "/path/to/blender"` if needed. Draft uses 768 px, 8+4 rays and a 640 px preview. Omit it for a 2048 px bake with 36+12 samples and a 1200 px portrait. The builder leaves the source design file in place. Where the job restricts temporary files, set TEMP, TMP and TMPDIR to a subfolder there first.

## Fast Mode

Use an existing Python environment with the [requirements](../scripts/requirements.txt). Run trusted Python recipes only. Use absolute project paths if the skill is installed elsewhere. Examples assume the project root. Use a fresh output path each time.

```sh
python -B scripts/build.py work/toad/design.py --out work/toad/d1 --draft --views --quiet
# After correcting the draft
python -B scripts/build.py work/toad/design.py --out work/toad/final --views --quiet
```

`--quiet` saves verbose bake and Blender output to `build.log`. On failure inspect its tail. Check `checks.json` and the images themselves. `--views` adds front, side and back. Render any extra required views separately. Keep requested motion and export checks in the final. The optional `--glb` is rest pose only.

Start a recipe with the relevant parts below. Use the handoff's origin and facing. For H-normalized rows, use `S = 10 / longest_span_in_H` to get model units. Pass raw rows with `scale=S` to limbs. Scale other coordinates once. Keep physical size separate. Fit the proportions to the artwork.

```python
from shapes import oval
from creature import limbs, stamps

NAME = "Toad"
S = 7  # example units per H
PALETTE = {"skin": ("908337", 0, .78)}
oval("Belly", (0, 0, 3), (2, 1.5, 2.8), "skin", None)
arms = [(.20, 0, .54, .09), (.33, 0, .40, .08), (.34, -.12, .29, .06)]
axes = limbs("amphibian", {"arm": arms}, "skin", scale=S)
# Only for requested baked studs. Only include eligible groups.
stud_relief = stamps({**axes, "Belly": ((0,0,0), (0,0,5), 1.8)}, pitch=.08*S, inset=True)
```

- Use `bone(name, head, tail, parent=None)`, `oval(label, center, xyz_radii, material, driver)` and `form(label, center, rows, material, driver, n=12, pow=1)` from shapes. Form rows are local (z, x_radius, y_radius[, dx, dy]). Use nonzero radii. Front is −Y and +X is anatomical left.
- [limbs](../scripts/creature.py) takes measured left chains of (x,y,z,radius). Supply any subset. `biped` uses arm and leg (3 rows each). `amphibian` uses arm (3), hind (4). `quadruped` uses fore and hind (4 each). `dragon` also allows wing (4). Order joints outward from the body. Use `"arm.R"` alongside `"arm"` for a right-side override in actual coordinates. Add hands, feet, membranes and distinct contours separately.
- Omit parents for static meshes. For a rig pass e.g. `parents={"arm":"Chest"}` after defining the parent. Keys follow `chain.segment.L` or `.R` for both groups and bones. Arm uses upper/fore, leg uses thigh/shin, fore uses upper/fore/pastern, hind uses thigh/shin/hock (tarsus for amphibians) and wing uses upper/fore/spar. Bind the rest of the body too. Check pivots and overlaps in motion. Use custom lofts where the shapes demand them.
- `stamps` accepts group names mapped to `"xy"`, `"xz"`, `"yz"` or a tube (start, end, radius) in model units. It uses the existing baker. Default fill .48, contrast .14, raised lighting. Use disjoint labels, exclude sensitive details and verify nonzero stud pixels and visible rims. Use custom masks for irregular surfaces.
- To recolor `markings`, set `MARKING = ("415130", 0.0)` (sRGB hex and metalness). Set e.g. `EMISSION = {"gem": "167868"}` for a material used by the mesh. Other recipes keep the original paint and lighting.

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
