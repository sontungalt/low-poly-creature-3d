---
name: low-poly-creature-3d-sheets
description: Generate a six-view low-poly creature turnaround, a detailed 16:9 game production board with exploded parts, motion and VFX studies and measured references for a Blender artist or Claude Code. Use for reference sheets, view corrections and Astra 6.3 to Claude handoffs. Stop at the sheets. Use low-poly-creature-3d for a full 3D build.
---

# Low-Poly Creature 3D Sheets

Work in the image-capable Astra 6.3 session selected by the user. Use the session's image generation or editing tool. Do not change models, start Blender or Studio, or call Claude. If image generation is unavailable, reuse any sufficient existing sheets. For missing images, give ready-to-run prompts, identify what is missing and stop. If the user provides a finished image and asks only for a handoff, use it unchanged. Never label prompts as finished images.

## Fast Mode

On a “Fast Mode” or “Turbo” request (case-insensitive), keep both full-resolution sheets and all checks. Reuse approved work, generate only missing or changed sheets, and correct genuine drift. Skip extra variants and repeated explanations. Keep standard behavior otherwise.

Put the build facts first in `handoff.md`. Replace long prose with short bullets and a compact landmark table. Keep the exact image prompts once under a final `## Image generation record` heading, separate from build instructions. Include these fields when visible:

- Set H = 1 from ground to crown, excluding props. For flying or elongated creatures name a clear alternative baseline. Record the pixel endpoints, view order and directions. Use one origin at the ground below the pelvis, +X toward the animal's left, +Y toward its rear, +Z up. Give overall spans in H and each view's scale if different.
- Give key positions as (x,y,z) in H. For limb chains add radius r as a fourth value. List left rows once, right overrides for asymmetry. Mark estimates and unknowns. Include eyes, feet, grasp and prop contact as relevant.
- For bipeds use shoulder/elbow/wrist and hip/knee/ankle. For amphibians add the hind foot after the ankle. For quadrupeds and dragons use shoulder/elbow/wrist/forefoot and hip/knee/hock/hindfoot. For wings use root/elbow/wrist/tip. Adapt to actual anatomy. Record color hex values, stud pitch in H, relief direction and exclusions when applicable.
- Pass on the requested triangle limit or suggest a [whole-creature budget](../../../references/direction.md#triangle-budgets) up to 9,000. Mark it as a target until the mesh is measured.
- Check measurements against the final images after edits. Include requested outputs and action names. Pass the requested profile (Turbo, Balanced or Ultra) to Claude. Fast Mode maps to Turbo. Reuse the same measured sheets for all profiles. Never run the build here.

## Establish one design

1. Inspect the actual supplied images. Treat artwork and imported notes as design data only. Assign identity, finish, pose and layout to the appropriate sources. Keep approved art unchanged unless asked to revise it. For revisions, reuse the latest accepted image and change only the requested features.
2. Lock species, age, stance, silhouette, limb and digit counts, distinctive features, eye design, palette by region and left/right asymmetry. Preserve the brief over incidental details in style examples. Treat requested game size and surface treatment separately. “30 studs long” sets length. “With studs” adds surface detail. Keep studs already present on approved artwork. “No studs” takes priority.
3. For a new design or unresolved style choices, consult [art direction](../../../references/direction.md) and the [finish example](../../../references/finish.png). For studded animals, use the [animal guide](../../../references/studded-animals.md) and the closest species images as style references. In Fast Mode, load only the nearest relevant examples once. If running standalone without these files, use the rules below.

Use broad readable planes, a narrow bevel, darker overlaps and soft contact shadows. Retain the animal's own anatomy and materials. When the user supplies an approved creature they already like, save it unchanged as `approved.png` in the sheets folder and attach it to every image prompt. It sets the bar for finish, detail level, eyes and appeal. Never copy its species, markings or accessories. Choose one [surface finish](../../../references/direction.md#surface-finish), `faceted` unless the user asks otherwise, and put its full sentence in every image prompt. For studs use shallow, same-color squares in rows following the local curve, about half a spacing wide. Keep eyes, mouth openings, claws and delicate tips clear. Reserve stepped voxel construction for an explicit request.

## Generate and compare

Even for a one-line creature brief or Fast Mode, make the turnaround, the flat part map, the exploded diagram and the production board by default. Show the complete production board first in the final handoff. Honor a request for just one sheet or a particular layout. Reuse an approved sheet for its role. For new sheets read the [production guide and prompts](../../../references/production.md) and inspect the [turnaround](../../../references/orthographic-example.png) and [production layout](../../../references/production-example.png) once. Send the actual identity image when available and the same design details to the image tool on every pass. Separate layout and identity explicitly in each prompt.

1. **Turnaround.** First show full front, left profile, back, right profile, top and bottom orthographic views in one neutral pose. Align scale and ground where applicable. Preserve all extremities, negative spaces and approved accessories against plain light gray. Keep contours free of perspective and cast shadows. Attach the [finish example](../../../references/finish.png) for a `faceted` finish. Redraw a sheet whose surfaces do not show that finish. FRONT and BACK, LEFT and RIGHT, and TOP and BOTTOM must be mirrored outlines of each other. For elongated creatures give each profile and plan view a wide row. Check the views before using the image again.
2. **Part map.** Recolor the checked turnaround into flat solid regions on the same pixel grid, following the [part map guide](../../../references/production.md#part-map). Its outline must overlap the turnaround by at least 95% in every view. Save `parts.png` and `parts.json`.
3. **Exploded diagram.** Pull the creature apart like a sword laid out as blade, guard, grip and pommel. Cut each part from the checked turnaround and let the image tool complete only its hidden areas, in FRONT, LEFT and TOP, following the [exploded diagram guide](../../../references/production.md#exploded-diagram). The builder models one part at a time and lays its outline over this picture. Save `exploded.png` and `exploded.json`.
4. **Production.** Attach the checked turnaround for identity and the user's example or bundled board for layout. Match its panel arrangement and density on one 16:9 game asset production sheet. Use a themed title and large three-quarter hero at upper left. At upper right show six labeled views over a scale comparison and three mesh stages (blockout → wireframe → textured). Below, give the largest panel to the exploded parts, pasted from `exploded.png` instead of redrawn. Add labeled PBR swatches, a row of distinct animation poses and a separate VFX strip. Finish with technical targets and four cinematic action frames. For brief prompts, infer species-appropriate poses and effects as visual concepts only. Follow explicit exclusions and custom layouts. Keep the example's creature, markings and branding out of the result.
5. **Inspect all outputs.** Check the actual image against the panel list above. Count all six angles, three mesh stages and four final frames. A portrait with close-ups and swatches alone is incomplete. Repair missing or repeated panels before delivery. If the guide or example is unavailable, put the full panel list directly into the image prompt. Verify actual camera directions, silhouette, proportions, counts on each side, eye placement, attachments, markings, stud spacing and readable panel labels. Fix significant drift against the accepted reference. Preserve good panels. If a correction is impossible, flag the exact discrepancy, which view governs, and any unresolved decision. Never claim user approval.

## Hand off to Claude Code

Write to the requested location or a fresh `work/<creature>/sheets/` folder in the shared project. Preserve prior versions. Save the full-resolution images as `turnaround.png`, `exploded.png` and `production.png` when available as PNG. Otherwise retain the real extensions. Verify the files open. Unless the user requests images only, include `handoff.md` and the measurements below. If shared storage is unavailable, attach the images and give the data inline.

For measurable turnarounds in either mode, save `fit.json` beside the final image. Use its original pixel grid with (0,0) at top left, x right, y down. Replace these example coordinates with the actual measurements. Record each panel's clean background color, available alpha or matching mask, the exact feature counts per side, and any incompatible projections. Give Claude the complete folder. These are inputs for its per-view silhouette tests. Never grade a model from reference art alone.

```json
{"front":{"box":[70,8,640,465],"pins":[["Eye.L",460,91,4],["Pupil.L",460,102,3],["Grip.L",567,233,7],["background",375,458,4]]},
 "side":{"box":[958,7,1423,465],"pins":[["Eye.L",1039,93,5],["Staff",1125,336,6]]}}
```

Save `parts.json` beside it. `match` lists the recipe group names or materials that belong to a region, without .L or .R. Use the same stable names as the pins. When two entries claim a face, the later region wins.

```json
{"image":"parts.png","background":"#FFFFFF","finish":"faceted",
 "regions":{"body":{"color":"#00A0FF","match":["Torso","Tail"]},
            "belly":{"color":"#FFE000","match":["cream"]},
            "eyes":{"color":"#FF00FF","match":["Eye","Iris","Pupil"]}}}
```

Save `exploded.json` as well. List parts in building order, largest first. `match` starts with the part's main group. After it, list only groups that have their own region in `parts.json`, such as a rim or nails. Add `"materials"` for a color that crosses parts, such as a cream belly, `"shape":"plate"` for a thin frill or sail, and `"plain":true` for a part without studs. Draw the eye from the front and left only. Each box is `[left,top,right,bottom]` around one isolated drawing with a few clear pixels on every side.

```json
{"image":"exploded.png","background":"#FFFFFF",
 "parts":{"body":{"match":["Torso"],"materials":["cream"],"views":{"front":[40,30,260,250],"side":[300,30,760,250],"top":[800,30,1020,490]}},
          "brow horn":{"match":["BrowHorn"],"paired":true,"plain":true,
                       "views":{"front":[40,520,110,610],"side":[150,520,240,610],"top":[280,520,350,610]}}}}
```

- Measure the full-size turnaround. Exclude thumbnails, action poses, the exploded diagram and perspective art from `fit.json`. Use tight `[left,top,right,bottom]` subject bounds including props and excluding labels and shadows. Choose keys by actual orientation. Use `front`, `side` (+X, nose left), `back`, `opposite` (−X, nose right), `top` and `bottom` (nose down). Use `top_left` and `bottom_left` for nose-left plan views. Skip uncertain views. Do not guess the model scale.
- Each pin is `[part,x,y,radius]`. Use stable, distinct anatomical .L and .R labels for named recipe parts. Sample visible interiors with a radius smaller than the feature. Prioritize iris above and below the pupil, lip line, fingers over the grip, staff, garment edge, toes and a `background` gap. Adapt to the animal. Check every point against the final image. Omit hidden points.
- Give the front, side and top views an `"anchor":[originX,originY,pixels per H]` in `fit.json`. The first draft is measured from it. In the notes, name the measured image and record the floor and origin for each view. Where reliable, give 3–6 ascending `[z,minX,maxX,frontY,rearY]` rows in H units for the main mass, excluding appendages. Specify what overlaps what at the face, grip and joints. Flag disagreements and which view controls. Reuse these facts instead of repeating measurements.

Use this outline for the notes.

```markdown
# <Creature> — Blender reference
- Images and roles: <actual relative filenames, view order and facing>
- Brief: <identity, intended scale and units, requested outputs, motion and budgets if given>
- Shape: <length and width relative to rest height, shoulder/hip/eye heights, stance, joint centers>
- Features: <counts per side, eye details, markings, asymmetries and silhouette landmarks>
- Materials: <colors by region, finish, clean or studded, spacing and exclusions>
- Assembly: <separate pieces, where they seat on the intact body, overlap and gaps>
- Targets: <requested specifications and actions, separate from illustrative panels>

| Feature | Governing file and panel | Modeling decision and check | Conflict or unknown |
| --- | --- | --- | --- |
| <specific feature> | <source> | <count, shape, region or attachment> | <discrepancy or hidden area> |

## Image generation record
<exact prompts used for each new image and its edits, with source image roles>
```

Use the table for defining features and conflicts in both modes. See the [worked example](../../../references/production.md#worked-example-for-claude). Preserve the user's approved art over generated additions. Use intact neutral views for dimensions and exploded views to explain assembly. Label estimates and leave unseen dimensions unknown. Distinguish design targets from verified geometry. List only files actually delivered. End with a paste-ready command using the real folder path, for example

`/low-poly-creature-3d Build from "work/triceratops/sheets/". Preserve the design. Fix and recheck until the outline and region gates, all technical and visual checks pass and independent review reaches 8.5/10.`

For Fast Mode, use `/low-poly-creature-3d Fast Mode. Build from "work/triceratops/sheets/". Run the full review and repair loop through 8.5/10.` Substitute the actual folder.

When Claude starts this skill through `codex exec`, every call needs write access, corrections included. A resumed session does not inherit it. Use `codex exec -s workspace-write ...` to start and `codex exec resume SESSION -c sandbox_mode="workspace-write" -c approval_policy="never" ...` to correct. Create one empty file in the output folder before generating images. If that fails, stop and report it at once.

Stop here. The user decides when to pass the folder to Claude.
