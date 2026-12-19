# Studded animals

Use this finish only when the user asks for visible surface studs. View the nearest animal reference and one detail reference below. Carry the treatment through the production sheet, modeling, texture bake and preview.

## Pick the closest reference

| User-supplied image | What to match |
| --- | --- |
| [Velociraptor](studs/Velociraptor.png) | Default relief and spacing. Follow the swept brow, cheek plates, feathers, thigh and tail. |
| [Woolly Mammoth](studs/WoollyMammoth.png) | Quiet squares in overlapping fur, along trunk segments and around pale tusks. |
| [Titanoboa](studs/Titanoboa.png) | Wrap the pattern around the coils and broad belly scales. Rotate with the bends. |
| [Ammonite](studs/Ammonite.png) | Denser rows following the shell spiral and alternating bands. |
| [Tapejara](studs/Tapejara.png) | Low relief on wing panels, beak and crest. Keep the contrasting eyes clean. |
| [Stygimoloch](studs/Stygimoloch.png) | Fine square rims on the dome, horns, red plates and limbs. |
| [Stegosaurus](studs/Stegosaurus.png) | More pronounced, individually raised square tabs on the broad plates and hide. Use for a requested raised treatment or a close match to this animal. |
| [Qianzhousaurus](studs/Qianzhousaurus__old_rebuilding.png) | Recessed squares along a long snout. The large orange ridge blocks are distinct anatomy. |
| [Therizinosaurus](studs/Therizinosaurus__old_rebuilding.png) | Subtle stamped detail around the neck and belly. Keep the long claws visually clean. |

## Shape and placement

- Use strong species silhouettes, broad beveled facets, overlapping tufts or scales, solid color groups and soft baked contact shadows. Keep the underlying animal legible at thumbnail size. Preserve any explicit face or glow design. The examples vary in pupil shape, brow shape and eye color.
- Space small flat-centered squares in even rows that turn with the local surface. Start with a square about half the center-to-center spacing. Match the count across a comparable cheek, plate or limb in the selected image. Maintain a similar physical spacing across neighboring surfaces. Use fewer rows as a part narrows.
- Tint each square with the color beneath it. A thin light bevel and an opposing shadow give the rim its relief. Keep subtle stamped detail as the usual finish. Use the stronger Stegosaurus relief selectively. Avoid round pegs, bright rivets, outlined checkerboards and whole-body voxel steps.
- Follow the reference on crests, tusks, shells, wings, muzzle, flanks, underside and tail. Protect eyes, pupils, highlights, nostril openings and mouth interiors. Keep narrow teeth, claws and delicate tips clear unless the selected example specifically shows detail there.

## Sheet and Blender

For image generation, supply the relevant animal images as style references alongside the identity reference. Describe the square shape, local color, spacing, relief and exclusions directly. Keep the requested sheet layout. Use a pale gray background and soft diffuse lighting for a standalone matching preview unless the brief specifies a different presentation.

For a subtle stamped effect, the [baker](../scripts/bake.py) accepts an optional recipe function. This example applies relief to a vertical side facing along X. Replace labels and coordinates to suit the actual mesh.

```python
from bake import square_studs

def stud_relief(x, y, z, tag):
    mask = tag("Flank", "Cheek")
    return mask * square_studs(y, z, pitch=0.38)
```

Choose the pitch in model units. For a horizontal surface use two horizontal coordinates. For a tube use longitudinal distance and distance around the cross-section with a whole number of repeats. Follow arc length around a spiral. Compose disjoint masks to keep each part's grid aligned. Use `inset=True` to reverse bevel lighting for recessed squares. The baked pattern adds no triangles. Leave the callback out for a clean animal.

For raised physical studs, use thin beveled square pads oriented to the local tangent and seated in the surface. Give them the host color and bone weights. Include their shadows in the bake and triangles in the budget. Use a single relief treatment on each patch.

Check the three-quarter view beside the chosen image, then inspect the underside and a bent pose. Correct stretched diamonds, seams, floating pads, texture sliding, cluttered faces or detail that overwhelms the animal.
