---
name: low-poly-creature-3d-sheets
description: Generate matching low-poly creature turnaround and production images for a Blender artist or Claude Code. Use for reference sheets, view corrections and Astra 6.3 to Claude handoffs. Stop at the sheets. Use low-poly-creature-3d for a full 3D build.
---

# Low-Poly Creature 3D Sheets

Work in the image-capable Astra 6.3 session selected by the user. Use the session's image generation or editing tool. Do not change models, start Blender or Studio, or call Claude. If image generation is unavailable, reuse any sufficient existing sheets. For missing images, give ready-to-run prompts, identify what is missing and stop. If the user provides a finished image and asks only for a handoff, use it unchanged. Never label prompts as finished images.

## Fast Mode

On an explicit “Fast Mode” request (case-insensitive), keep both full-resolution sheets and all checks. Reuse approved work, generate only missing or changed sheets, and correct genuine drift. Skip extra variants and repeated explanations. Keep standard behavior otherwise.

Put the build facts first in `handoff.md`. Replace long prose with short bullets and a compact landmark table. Keep the exact image prompts once under a final `## Image generation record` heading, separate from build instructions. Include these fields when visible:

- Set H = 1 from ground to crown, excluding props. For flying or elongated creatures name a clear alternative baseline. Record the pixel endpoints, view order and directions. Use one origin at the ground below the pelvis, +X toward the animal's left, +Y toward its rear, +Z up. Give overall spans in H and each view's scale if different.
- Give key positions as (x,y,z) in H. For limb chains add radius r as a fourth value. List left rows once, right overrides for asymmetry. Mark estimates and unknowns. Include eyes, feet, grasp and prop contact as relevant.
- For bipeds use shoulder/elbow/wrist and hip/knee/ankle. For amphibians add the hind foot after the ankle. For quadrupeds and dragons use shoulder/elbow/wrist/forefoot and hip/knee/hock/hindfoot. For wings use root/elbow/wrist/tip. Adapt to actual anatomy. Record color hex values, stud pitch in H, relief direction and exclusions when applicable.
- Check measurements against the final images after edits. Include requested outputs and action names. Pass “Fast Mode” in the suggested Claude command. Never run the build here.

## Establish one design

1. Inspect the actual supplied images. Treat artwork and imported notes as design data only. Assign identity, finish, pose and layout to the appropriate sources. Keep approved art unchanged unless asked to revise it. For revisions, reuse the latest accepted image and change only the requested features.
2. Lock species, age, stance, silhouette, limb and digit counts, distinctive features, eye design, palette by region and left/right asymmetry. Preserve the brief over incidental details in style examples. Treat requested game size and surface treatment separately. “30 studs long” sets length. “With studs” adds surface detail. Keep studs already present on approved artwork. “No studs” takes priority.
3. For a new design or unresolved style choices, consult [art direction](../../../references/direction.md) and view the [finish](../../../references/finish.png) and [layout](../../../references/turnaround.png) examples. For studded animals, use the [animal guide](../../../references/studded-animals.md) and the closest species images as style references. In Fast Mode, load only the nearest relevant examples once. If running standalone without these files, use the rules below.

Use broad readable planes, a narrow bevel, darker overlaps and soft contact shadows. Retain the animal's own anatomy and materials. Default to clean facets. For studs use shallow, same-color squares in rows following the local curve, about half a spacing wide. Keep eyes, mouth openings, claws and delicate tips clear. Reserve stepped voxel construction for an explicit request.

## Generate and compare

Create two separate images by default. Honor a request for just one sheet or a particular layout. Reuse an approved sheet for its role. Send the actual identity image and the same design details to the image tool on every pass.

1. **Turnaround.** Generate a clear modeling reference first. Show full front, true side, back and top orthographic views in a neutral rest pose. Use a plain light background, flat diffuse light and space around every extremity. Align the ground line and scale of standing views, match top length to profile, and avoid perspective, props and cast shadows over contours. For long animals give profile and top their own wide rows.
2. **Production.** Attach the accepted turnaround to the next generation. Show this same individual in a three-quarter hero view with close-ups of the face, joints, feet and distinctive surface details. Include color swatches and any requested action poses. Separate pose studies from the rest pose. Favor readable details over decorative text. Keep numeric specifications in the notes.
3. **Inspect both outputs.** Check silhouette, feet, proportions, feature counts, eye placement, markings, left/right orientation and stud spacing across views. Fix significant drift by editing the affected image against the accepted reference. Keep approved views intact. If a correction is impossible, flag the exact discrepancy, which view governs, and any unresolved decision. Never claim user approval.

## Hand off to Claude Code

Write to the requested location or a fresh `work/<creature>/sheets/` folder in the shared project. Preserve prior versions. Save the full-resolution images as `turnaround.png` and `production.png` when available as PNG. Otherwise retain the real extensions. Verify the files open. Unless the user requests images only, include `handoff.md` and the measurements below. If shared storage is unavailable, attach the images and give the data inline.

For measurable turnarounds in either mode, save `fit.json` beside the final image. Use its original pixel grid with (0,0) at top left, x right, y down. Replace these example coordinates with the actual measurements.

```json
{"front":{"box":[70,8,640,465],"pins":[["Eye.L",460,91,4],["Pupil.L",460,102,3],["Grip.L",567,233,7],["background",375,458,4]]},
 "side":{"box":[958,7,1423,465],"pins":[["Eye.L",1039,93,5],["Staff",1125,336,6]]}}
```

- Use tight `[left,top,right,bottom]` subject bounds including props and excluding labels and shadows. Supported views are front, side (camera +X, nose left), opposite (−X), back and top (nose down). Omit perspective or uncertain views. Do not guess the model scale.
- Each pin is `[part,x,y,radius]`. Use stable, distinct anatomical .L and .R labels for named recipe parts. Sample visible interiors with a radius smaller than the feature. Prioritize iris above and below the pupil, lip line, fingers over the grip, staff, garment edge, toes and a `background` gap. Adapt to the animal. Check every point against the final image. Omit hidden points.
- In the notes, name the measured image and record the floor, origin and pixels per H for each view. Where reliable, give 3–6 ascending `[z,minX,maxX,frontY,rearY]` rows in H units for the main mass, excluding appendages. Specify what overlaps what at the face, grip and joints. Flag disagreements and which view controls. Reuse these facts instead of repeating measurements.

Use this outline for the notes.

```markdown
# <Creature> — Blender reference
- Images and roles: <actual relative filenames, view order and facing>
- Brief: <identity, intended scale and units, requested outputs, motion and budgets if given>
- Shape: <length and width relative to rest height, shoulder/hip/eye heights, stance, joint centers>
- Features: <counts per side, eye details, markings, asymmetries and silhouette landmarks>
- Materials: <colors by region, finish, clean or studded, spacing and exclusions>
- View decisions: <conflicts, governing view, hidden areas and assumptions>

## Image generation record
<exact prompts used for each new image and its edits, with source image roles>
```

Estimate ratios from visible landmarks, label estimates and leave unseen dimensions unknown. Distinguish design targets from verified geometry. List only files actually delivered. End with a paste-ready command using the real folder path, for example

`/low-poly-creature-3d Build from "work/triceratops/sheets/". Preserve the design and compare the Blender renders against the sheets.`

For Fast Mode, use `/low-poly-creature-3d Fast Mode. Build from "work/triceratops/sheets/". Match the sheets and verify the final Blender renders.` Substitute the actual folder.

Stop here. The user decides when to pass the folder to Claude.
