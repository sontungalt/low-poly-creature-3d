# Art direction

## References to build from

For a supplied design, attach the original to every new sheet generation. Describe what must stay unchanged, including silhouette, proportions, feature counts, expression, handedness and palette. Name requested edits separately. Keep the original camera angle available for comparison. When a generated panel contradicts the subject, correct the panel or explicitly use the original for that feature.

Use the [two-sheet prompts and checks](production.md) for new designs. Start with the [neutral six-view turnaround](orthographic-example.png). Carry that individual into the [production layout](production-example.png). Use the [older Guardian layout](turnaround.png) only for requests for that format. Save the final images, decisions and exact prompts together.

Keep the default animal stud-free. When surface studs are explicitly requested, apply [the studded animal references](studded-animals.md) to every view and the final model.

## Surface finish

The sheets and the build share one `finish` value. Record it in `parts.json`, copy it into the plan, and never let the two disagree. Settle a mismatch by redrawing the sheet or changing the value before geometry starts, never by asking reviewers to overlook it.

| `finish` | Say this in the sheet prompt | Build this |
| --- | --- | --- |
| `faceted` (default) | Flat-shaded low-poly game model. Every plane is one even tone with a crisp straight edge against its neighbor, like the attached finish example. Outlines are chains of short straight segments. About 5–12 planes across each main mass, larger on broad areas and smaller at bends. No smooth gradients, clay, vinyl, plush or rounded toy surfaces. | Flat faces on every shell. Smooth shading only on groups listed in `smooth_groups`, normally the eyes. Even, planar quads without long slivers. |
| `smooth` (only on request) | Smooth rounded surfaces with soft gradients and clean seams between parts. | Smooth faces on organic shells and hard edges between parts. |

Attach [finish.png](finish.png) to the turnaround prompt as a finish reference only for `faceted`. Studs sit on top of either finish and never replace it.

## Triangle budgets

Count the whole creature. Use the upper end of the appropriate range for `triangle_limit` unless the brief gives a budget. Smaller counts are fine when the shape and motion hold up.

| Creature complexity | Target triangles | Preserve first |
| --- | ---: | --- |
| Small pets | 2,000–4,000 | Eyes, ears and head shape |
| Standard animals | 4,000–6,000 | Leg bends, paws and body profile |
| Detailed creatures | 6,000–7,000 | Facial features and distinct markings |
| Dragons and large bosses | 7,000–8,000 | Wing edges, horns and tail curves |
| Highly detailed bosses | 8,000–9,000 | Moving jaws, multiple tails and joint loops |

For multi-tailed or articulated designs, choose a tier by the number of moving parts and the silhouettes they need. Keep joint loops and facial contours. Reduce segments on broad, nearly straight sections first. Bake surface studs and fine markings. Check the outline from all six sides and test extreme poses.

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

The original is roughly 10 units tall. Ankle, knee, hip, chest light and lens centers are at 8%, 33%, 53%, 75% and 91% of height. Those numbers apply only to this biped. The central circular grille uses a 24-sided rim and three diagonal bars. Its 278 connected or nested components form one body mesh with 18,792 triangles. To reproduce that original mesh with a plan, set `triangle_limit` to 18792. Use the table above for a new design.

The baker uses 36 ambient rays and 12 soft directional samples per occupied texel. The studio uses a broad warm key, a cooler fill, amber and blue rim lights and a very soft bounce. Inspect the materials in neutral lighting too. Keep recesses legible under shadow. Check moving pieces for shadows that should have been dynamic.
