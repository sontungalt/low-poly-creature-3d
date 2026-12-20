# Art direction

## Sheet to build from

For a supplied design, attach the original to every new sheet generation. Describe what must stay unchanged, including silhouette, proportions, feature counts, expression, handedness and palette. Ask for the original camera view alongside the other angles. Name requested edits separately. Keep the main figure uncropped, leave clear space between views and align ground planes. Use a second detail sheet for hard-to-read features if helpful. When a generated panel contradicts the subject, correct the panel or explicitly use the original for that feature. For a Blender build, carry the visible decisions into the matching guide in the builder skill.

Adapt this starting prompt to the requested subject. Supply the relevant images through the image tool. Save the chosen sheet and exact prompt with the model.

Keep the default animal stud-free. When surface studs are explicitly requested, apply [the studded animal references](studded-animals.md) to every view and the final model.

> Create a 16:9 art director’s turnaround sheet of [subject] as a polished stylized polygonal 3D figurine. Keep [distinctive anatomy and counts], [material zones] and [silhouette] identical across all views. Broad individually modeled facets, thin beveled edges, darker recessed joints, baked soft contact shadows and a warm key against a cool rim. Dark charcoal-navy background, fine brass rules, restrained cream type. Left 38 percent, a close three-quarter hero view in [habitat]. Right 62 percent, full-length orthographic FRONT, SIDE and BACK in a relaxed neutral pose at one scale. Align feet and head, leave clearance for the entire tail and horns. Title [name]. No extra writing.

For a multi-panel production sheet, match the provided example panel for panel. A useful default is a top title and subtitle, left hero, a six-view turnaround on the right over scale and blockout/wireframe/textured progression, exploded parts at lower left beside labeled PBR swatches, action silhouettes and effects icons. Finish with technical targets and a four-shot action strip. Treat figures on a concept sheet as design targets. Verify actual geometry and clips separately.

## Guardian example palette

These values describe the included Guardian only. For a different subject derive colors and materials from its own reference.

| Role | Original sRGB | Metalness | Roughness |
| --- | --- | --- | --- |
| Primary ivory shell | #F2DBAC | .12 | .42 |
| Warm overlapping edge | #E0BB86 | .15 | .39 |
| Deep petrol panels | #254B55 | .56 | .41 |
| Recessed joint | #192833 | .39 | .54 |
| Brass | #C08443 | .69 | .35 |
| Polished band | #F5B35B | .70 | .34 |
| Lens | #FFEA90 | .10 | .24 |
| Furnace | #FFBE46 | .10 | .25 |

For a mechanical sibling, repeat these roles, put a supporting dark ring behind bright glass and aim the lens to read from two views. Restrict orange stripes to selected plates. Use small, slightly inset fasteners placed on surfaces. The original has 10–12 sides for larger arm shells and 16–24 for circular focal pieces. Use one chamfer and a narrow undercut to make an edge catch light.

For an organic animal substitute its own back, flank, underside, horn and accent palette. Use nonmetallic matte hide. Follow muscles with scutes. Paint marks in 3D coordinates so they align across UV seams. Teeth emerge from fleshy gum lines. Make lids hug the skull so the same eye reads from both the front and side. Keep joint sockets and most creases dark. Preserve the species' stance. A theropod, for example, needs a forward lean, three load-bearing toes on each foot, short forelimbs, a large head and a long balancing tail.

## Scale and lighting

The original is roughly 10 units tall. Ankle, knee, hip, chest light and lens centers are at 8%, 33%, 53%, 75% and 91% of height. Those numbers apply only to this biped. The central circular grille uses a 24-sided rim and three diagonal bars. Its 278 connected or nested components form one body mesh with 18,792 triangles. Choose a triangle count that fits the new brief.

The baker uses 36 ambient rays and 12 soft directional samples per occupied texel. The studio uses a broad warm key, a cooler fill, amber and blue rim lights and a very soft bounce. Inspect the materials in neutral lighting too. Keep recesses legible under shadow. Check moving pieces for shadows that should have been dynamic.
