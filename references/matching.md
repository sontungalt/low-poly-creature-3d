# Matching a reference in Blender

Run the [full silhouette and independent review](quality.md) alongside the point checks. Use all measurable views. A small alignment error on selected landmarks can coexist with a wrong outline, clipped teeth or a different expression.

For measured orthographic views, use [fit.py](../scripts/fit.py) with the handoff’s `fit.json` to check which parts are visible. For a perspective image or a final Blender comparison, use [compare.py](../scripts/compare.py) with a separate per-view target as described below. A visibility pin names a mesh group. A comparison point names a location on the visible surface. Keep the two formats separate.

## Decide what the images actually establish

Use the user's latest correction and approved view. Distinguish a subject reference from an example of an art style or sheet layout. Look at each image at native resolution when possible. If a viewer scales it, convert measured points to original pixels. For a sheet, work on one panel at a time. Keep the image and surrounding labels out of the mesh. Use the same landmarks and same pose across compatible views. Never average a profile, a perspective portrait and a running pose into a single contour.

Write a short project note before modeling. Include the controlling image and intended changes, pose, camera side and projection, color regions, distinctive shapes, feature counts and uncertain areas. Record the gaps that must stay open, such as a forearm against the ribs, light between horns or a hole through an emblem. Count rays, claws, segments and paired marks on each side. Record which patterns repeat and which mirror. A single picture cannot establish exact depth or the hidden back.

## Read a production sheet

Open the user's actual images and keep the supplied subject and latest decisions in control. If you only have a board, inspect its panels individually at original resolution. Use a clearly readable neutral panel for a coarse proportion check, omit unreliable pins, and match the hero in its own camera. Do not invent a missing view.

| Question | Source to use | Check in the build |
| --- | --- | --- |
| What defines the mass? | Full neutral profiles for length and height, front and back for widths, top for sweep | Fix the rest silhouette and gaps in clay before adding detail. Check asymmetric markings on each actual flank. |
| Where do parts meet? | Exploded shapes and detail crops, then their seats on the intact animal | Reassemble the pieces. Verify overlaps at rest and clearance at a motion extreme. |
| Which regions glow or carry studs? | Neutral material boundaries, named swatches and approved close-ups | Compare under diffuse light first. Keep rim light, bloom and scenery out of base color. |
| Which details are uncertain? | Conflicts between panels, cropped parts and hidden surfaces | Pick the strongest evidence for each feature and state the remaining uncertainty. See the [worked example](production.md#worked-example-for-claude). |
| What must be delivered? | User's brief and confirmed scale or budget | Treat wireframes, action poses, effects, scale mascots and story frames as illustrative. Verify counts and exports on the real asset. |

For the geometry check, `side` maps to Side.png (nose left) and `opposite` to Opposite.png (nose right). Top.png and Bottom.png both point nose down. The underside reverses horizontal handedness. For wide nose-left panels, use `top_left` or `bottom_left` directly in fit.json. When comparing those panels to Top.png or Bottom.png, add `--nose-left` to compare.py. It turns the render and its landmarks clockwise a quarter turn in the overlay and offset calculations. Keep the reference and all input measurements in their original orientations. Never mirror the top to approximate the underside.

## Turn the drawing into editable shapes

- Anchor the ground and centerline. Use several identifiable heights or positions along the spine. On an upright, unforeshortened drawing with top pixel T and ground B, the height fraction of a point at pixel y is `(B-y)/(B-T)`. For a long animal, sample stations along its body from snout to tail. Measure head size relative to the trunk, leg lengths, joint angles and stance separately.
- On aligned front and side orthographics, sample the outline at the same stations. Half the distance between the two edges gives the local radius. Their midpoint gives the local offset. Use front for width, side for depth and top to check sweep. Convert every value using one pixels-per-unit scale per view. Retain actual taper and changing offsets. In a perspective view, treat distances as projected constraints and infer depth conservatively.
- Build a profile loft or connected skin for continuous anatomy. Insert rings where the direction, plane or volume changes. Fit plates to its curvature. Carve deep apertures and seat teeth, brows, claws, sockets and other defining shapes. Do not scatter disconnected spheres, boxes or repeated trim as a substitute for a continuous form.
- Match the face as its own drawing. Compare brow slope, eye spacing, pupil shape, muzzle projection, cheek width, mouth corners and the direction of the gaze. Check the outer contour and the internal light and dark shapes. A character can match the bounding box and still have the wrong expression.

## Make an early comparison

Use the [builder setup](build.md). Choose a fresh folder per iteration. Blender faces the creature toward −Y with Z up. `YAW = 0` looks from the front, positive yaw moves the camera toward +X, positive `PITCH` looks down. `LENS_MM = 0` selects orthographic. Use perspective for a portrait with near and far size differences. A longer lens flattens that difference as the camera refits. Compare relative ear sizes, shoulder overlap and visible foot tops before changing the mesh. Keep those camera settings stable between passes.

For each view save a small JSON file in the project. Use the tight visible subject bounds in **left, top, right, bottom** order. Exclude cast shadows, labels, scenery and effects. Pixel coordinates start in the top left of the full image. Include only visible, corresponding points. Choose landmarks spread over the figure, including off-center features and the face. For example, a single 620 × 656 portrait might have the following measurements.

```json
{
  "size": [620, 656],
  "bounds": [28, 25, 578, 638],
  "points": {"core": [344, 194], "nose": [346, 74], "near_cuff": [122, 318]}
}
```

In the recipe, expose the corresponding world positions on the actual geometry. Use the same variables that drive the build after applying transforms. The following names are illustrative.

```python
YAW, PITCH, LENS_MM = -22, 3.2, 93
LANDMARKS = {"core": core_center, "nose": nose_tip, "near_cuff": cuff_face_center}
```

Use the visible feature on the rendered surface. For instance, measure the notch on a wrist plate in both views, not the joint inside the wrist. A hidden center can project away from its surface in a three-quarter view. Never tune a marker independently to improve the numbers. Projected points do not test visibility. Verify the largest offsets against the rendered pixels before moving geometry. When a marker falls off its feature or the recipe has moved into an animated pose, use visible measurements from that frame instead. Omit features invisible in either image.

Run from the skill folder with `$python` and `$project` set as in [build.md](build.md).

```powershell
& $python -B scripts/build.py "$project/design.py" --out "$project/clay01" --clay --views
& $python -B scripts/compare.py "$project/original.png" "$project/clay01/Preview.png" --target "$project/portrait.json" --out "$project/review01"
```

The [comparison tool](../scripts/compare.py) reads the adjacent checks.json. To measure a custom Blender render, pass `--observed "$project/observed.json"` with the same schema as the target, measured on the render. For an outline-only comparison, omit points. Use the correct matching view, such as Front.png against the front panel. Repeat per supplied angle.

Open the original and rendered PNGs with vision. Read offsets.json. The local overlay.html slider aligns the centers and fits the longer reference dimension with **uniform** scaling. It contains copies of both images, so keep it in the project. A positive X means the rendered point lies to the right, a positive Y means lower. Point offsets use the aligned reference span. The width or height difference uses the other reference span. These diagnostics measure selected locations only. They cannot rate likeness or prove a 1:1 match.

## Correct what the images show

| Observation | Next change to test |
| --- | --- |
| The near and far sides drift in opposite directions | Recheck yaw, lens, pose and visible side before reshaping either limb. |
| Both elbows sit too high but wrists align | Reposition the elbows and rebalance both segments. Keep wrists fixed. |
| Bounds match but the waist gap disappears | Check torso taper, arm angle and silhouette in front and side views. |
| All face points drift together | Move or rotate the skull, then refine the facial planes. |
| Flat clay matches but the painted face reads differently | Check the dark eye surround, texture boundaries and emission before moving vertices. |

Fix the largest meaningful difference, then repeat the same comparison. Check the other views for regressions. Record the change and what improved. Prefer physical landmarks and visual judgment over a universal numeric cutoff. If the fit is convincing, proceed to color and pose checks. Report unresolved conflicts or invisible surfaces plainly. Without a runnable comparison tool, use equal-scale side-by-side views and the same normalized measurements by hand.

Further reading for this workflow in the LihFolk library includes *Matching a Concept Sheet - Boss Creature Case Study* and *Low-Poly Creature From a Flat Reference Sheet*. The skill runs independently of that library.
