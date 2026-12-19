---
name: low-poly-creature-3d
description: Design and build Blender creatures, bosses, pets and articulated figures in a faceted low-poly style. Use for a Guardian-style production sheet, baked shadows, rigid rigs, or animals with optional square Roblox studs matching the supplied animal references.
---

# Low-Poly Creature 3D

Use [the finished model](references/finish.png) for surface quality and [the turnaround](references/turnaround.png) for the reference format. View both with the image viewer. Match the subject, anatomy, palette, proportions and requested outputs to the current brief. The Guardian demonstrates the finish. A living animal should retain its own hide, teeth, silhouette and gait.

## Surface studs

Default to clean, stud-free facets on both the reference sheet and the 3D model. Enable surface studs only for explicit requests such as “with stud”, “with studs” or “studded”. Measurements such as “30 studs long” specify size only. A negative instruction such as “no studs” keeps the clean finish.

For studded animals, read [the studded animal guide](references/studded-animals.md) and view the closest supplied examples before making the sheet or geometry. Use those images as the primary style reference for the animal. Keep the requested species, markings and eye rules. Use small, shallow, same-color **square** studs in rows following each surface. Match the sheet and the final bake. Keep studs fixed to their plates during animation.

## Start with the reference

- When the user supplies a production sheet or multiple images, identify which controls identity, layout, material finish and pose. Inspect the actual files. Preserve an approved drawing as the anchor. For a fresh design, create a consistent turnaround before geometry with the available image generator. Use [the sheet recipe](references/direction.md) for composition, palette and feature placement.
- For sheet-only requests deliver the image and prompt. For a model, check the side silhouette and front expression, then record height-normalized landmarks, negative space, colors, counts of paired features, foot plane and articulation centers. Resolve discrepancies across views explicitly. Let profile govern length and front/top govern width.
- Keep the subject legible with a flat clay material. Shape the skull, rib cage and pelvis first. Then place tapering limbs, extremities and appendages according to species. Inspect both sides, front, back and a thumbnail in a three-quarter view before fine decoration.

## Build the figure

Use [the local Blender workflow](references/build.md) and [the working biped recipe](assets/guardian.py) to reuse the actual profile functions, shadow baker and presentation lighting. Write each new creature in its own project folder. For free-form anatomy use custom closed ring lofts and fitted plates, or a custom Blender mesh with the same surface treatment.

- Build broad readable planes. Stagger the exposed plate boundaries, use one narrow bevel band, darker undersides and real overlap at moving seams. Keep faces flat except on polished glass and selectively curved features. Avoid voxel steps, automatic subdivision and uniform micro-noise unless the brief explicitly calls for them.
- Put high contrast into the primary feature. A readable eye, mouth or core and a few deliberately spaced markings carry the design. Map seams to visible changes in underlying mass. Spend triangles on the silhouette, toes, mouth, brows and functional joints.
- Keep the characteristic soft contact shadows. Unwrap one non-overlapping atlas, bake occlusion and a restrained broad directional pass in rest pose, mix them into color once, and retain a diagnostic shadow image. Include roughness, metallic and an emission map that is black outside chosen accents. Pack maps into the Blend. Match any requested map sizes and budgets.
- If articulated, define a skeleton for the actual animal. Nest solid joints inside neighboring plates. Bind each rigid shell 100% to its driver. Blend weights only on intentionally flexible tissue. For locomotion, solve contacts against planned travel and make the pelvis carry weight shifts. Retarget the sample actions only to a compatible biped. See [the steam example](references/steam.png) for an optional effect.

## Verify the result

Compare actual renders to the reference at the same orientation. Fix the largest differences in silhouette, proportions and feature placement before texture polish. Look for floating pieces, double eyes, holes at full gape, seams, foot sliding and clipped extremities. Sample loops and extreme poses and reopen exports. Report measured triangles, bones, material count, textures and what was tested. Distinguish the rest-pose GLB option from animated delivery. Only perform Studio work when requested.
