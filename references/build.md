# Blender recipe workflow

Read [quality and repair](quality.md) first. Prepare the reference plan and set `REVIEW_FOCUS = (x, y, z, width)` in the recipe for two head close-ups. `--views` on a color pass adds Neutral.png, Face.png and FaceFront.png when focus is set. The builder writes projections.npz from the actual render cameras for outline measurements. Use a fresh candidate directory. Even a directory named final contains unreviewed files until the separate quality decision passes.

Run from the folder containing SKILL.md. In Claude Code this is usually `~/.claude/skills/low-poly-creature-3d`. In Codex look under `~/.agents/skills/low-poly-creature-3d` or `~/.codex/skills/low-poly-creature-3d`. Choose an existing Python 3.11 environment with [the dependencies](../scripts/requirements.txt) or set one up in a separate virtual environment. Both installations can share the same interpreter. The clay pass only needs NumPy plus any imports in the design. The comparison tool needs Pillow. Blender runs its own Python.

Set `$project` to the current project directory. Save the design there and use fresh output folders. Only execute trusted recipes and motion files. These PowerShell examples use the existing interpreter on the original PC. On other machines substitute the chosen interpreter (on macOS or Linux, usually `<venv>/bin/python`).

```powershell
$python = Join-Path $HOME '.codex/venvs/low-poly-creature-3d/Scripts/python.exe'
& $python -B scripts/build.py "$project/design.py" --out "$project/clay01" --clay --views
# Inspect and correct the shape against the reference before continuing.
& $python -B scripts/build.py "$project/design.py" --out "$project/color01" --draft --views
& $python -B scripts/build.py "$project/design.py" --out "$project/final" --views --glb
```

The builder starts Blender in a new background process. Pass `--blender "/path/to/blender"` if needed. Where the job restricts temporary files, set TEMP, TMP and TMPDIR to a subfolder there first.

- `--clay` writes a transparent, non-emissive 768 px Preview.png and checks.json. It skips textures, Blend and animation. Use it without `--glb`, `--draft` or `--motion`.
- `--views` adds Front, Side (+X), Opposite (−X), Back, Top and Bottom to the portrait. Both plan views have the nose down. Bottom hides the stage to expose the underside. All modes write projected bounds and optional landmarks per view. See [matching a reference](matching.md) for the camera settings and how to read the offsets.
- `--draft` writes a 768 px bake with 8+4 rays and a 640 px preview. The full build uses a 2048 px bake with 36+12 samples and a 1200 px portrait.

## Render devices

`--device auto` selects the first backend with a detected GPU in the order OptiX, CUDA, HIP, Metal, oneAPI. Blender must expose the backend and have a compatible driver. Auto uses CPU if discovery fails or finds no GPU. On a recoverable GPU render error it retries that view once on CPU and stays there. A driver crash that terminates Blender requires a new run.

Use `--device cpu` to skip discovery. Force a specific backend with `--device metal`, `hip`, `oneapi`, `optix` or `cuda`. An unavailable forced device fails explicitly. `--threads 0` lets Blender choose the CPU thread count. Use a positive value such as `--threads 4` to limit it. See `render_device` and any `fallback_from` in `checks.json`. No user preferences are saved.

## Fast Mode

Use an existing Python environment with the [requirements](../scripts/requirements.txt). Run trusted Python recipes only. Use absolute project paths if the skill is installed elsewhere. Examples assume the project root. Use a fresh output path each time.

```sh
# Check the shape against the frozen plan first.
python -B scripts/build.py work/toad/design.py --plan work/toad/sheets/plan.json --outline --out work/toad/shape1
# After fixing outlines and checking clay views
python -B scripts/build.py work/toad/design.py --out work/toad/d1 --draft --views --quiet
# After correcting the draft
python -B scripts/build.py work/toad/design.py --plan work/toad/sheets/plan.json --out work/toad/final --views --quiet
python -B scripts/quality.py work/toad/final work/toad/sheets/plan.json --out work/toad/check1 --quiet
```

`--outline --plan` projects the recipe without Blender, UVs or baking. It writes `outline.json` and overlap images. Exit 1 means a projected view is below 0.90 or a part count or triangle budget failed. Exit 0 only clears these preliminary checks. Check deferred portraits with clay and the actual lens. A full build with `--plan` repeats the guard on the current geometry before baking. Clay and draft remain available for diagnosis. Existing manual builds without a plan still work. Only [final verification](quality.md) can issue PASS.

Use `--quiet` on fit and quality to keep full results in their JSON files. On build, `--quiet` saves verbose bake and Blender output to `build.log`. On failure inspect its tail. Check `checks.json` and the images themselves. Use `--clay --views --quiet` for a neutral preview before the texture draft. Keep requested motion and export checks in the final. The optional `--glb` is rest pose only.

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
- Override `PALETTE` as a dictionary mapping material keys to (six hex digits without #, metallic, roughness). See [bake.py](../scripts/bake.py). Use `UV_WEIGHT` to give named pieces extra space. Optional `markings(x,y,z,tag)` returns a Boolean NumPy array for paint, `GLOWS` is a list of (center,radius,falloff) for reflected color, and `CAST=0` removes the directional pass. If the hooks cannot express a special detail, copy the scripts folder into the project, customize its baker and run the copied build.py. Keep the installed skill unchanged.

## Match the palette

Choose explicit material roles from the image. Use new names for a clean hide or stone. The sample's `ivory` and `porcelain` roles apply brass-colored scuffs. For example, this recipe uses turquoise light, unlit eyes and nonmetallic markings.

```python
PALETTE = {"stone": ("BD8250", 0, .79), "crystal": ("087864", .08, .26), "eye": ("271D19", 0, .4)}
EMISSION = {"crystal": "11A781"}
HALO_COLOR = "35FFE2"
MARKING_COLOR, MARKING_METAL = "AF5238", 0
```

`EMISSION` replaces the sample's warm light, eye and ember defaults. Use only materials present in the mesh. For an unlit emission map, set `EMISSION = {}` and omit glow sources. If upgrading an older recipe that specified just one emission override, list every material that should glow. `HALO_COLOR` controls reflected color at any `GLOWS` or `halos` locations. `MARKING_COLOR` and `MARKING_METAL` control the optional `markings` mask. The existing `MARKING = (color, metalness)` also works. Individual settings override its values. These colors are six hex digits without a #. Compare the rendered palette under neutral light to avoid sampling a cast shadow as the base color.

## Motion and validation

A trusted `--motion` file supplies `animate(rig,ob,sc,effects)` in Blender. Use [biped_motion.py](../assets/biped_motion.py) specifically for Breakwater’s 54-bone proportions and names. It adds 28 vapor controls and Idle, Walk, Kick and Steam. A different skeleton needs its own controls and actions. Keep the root fixed for in-place clips. Use pelvis translation and per-leg targets, compensate stance by the stated travel distance, preserve quaternion sign across keys and add a matching loop key. Check ground clearance and stance drift at every integer frame.

The optional GLB captures the **rest pose before animation**. For animated delivery, export the requested actions from the finished rig, excluding the stage, cameras, volumes and any presentation reel. Re-import to verify names, movement and joint weights. The Blender preview alone cannot verify runtime playback.

Inspect Preview.png and the optional orthographic views. Read checks.json for atlas coverage, skipped bolts, self intersections and separated contact islands. The contact test uses triangle overlap. Inspect flagged components for intentional clearances versus visible gaps. One atlas supplies Color, Roughness, Metal and Light. Shadow is inspection only. Check the final .blend with packed maps. Treat a draft as proof of form only.
