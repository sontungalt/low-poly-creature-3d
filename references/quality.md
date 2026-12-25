# Required model review and repair

Apply to every new or revised model, including Fast Mode. A request for sheets, a critique, a preview or a specific stop point ends at that boundary. Keep any ungraded asset labeled **DRAFT**. Respect the requested scope, files and approval stops. Do not change a Studio place or publish an asset to obtain a grade.

## Lock the evidence before building

Read the handoff’s build facts and feature decisions once. Inspect all current subject images and measurable views. Skip prompt history unless needed to resolve a conflict. Record identity, counts per side, relative heights and widths, visible gaps, palette by region, intended expression, stud treatment, scope and budgets. Save a fixed `plan.json` alongside the references. Transfer tight view boxes from fit.json and include **every** usable angle. Assign every remaining panel a role in the notes. For conflicting views, document the contradiction and governing dimension before fitting. Compare the disputed view too. Never discard a low result, distort a mask or quietly revise the target to pass.

Example plan for a hypothetical creature with two usable panels. Replace every value with observations from the actual brief. Paths resolve from the plan.

```json
{
  "brief": "Blue coastal glider, bright slit eyes, clean skin, static model and GLB",
  "sources": ["production.png", "handoff.md"],
  "views": {
    "side": {"image":"turnaround.png","box":[32,90,1232,400],"background":"E5E7EC"},
    "top_left": {"image":"turnaround.png","box":[32,470,1232,920],"mask":"top-mask.png"}
  },
  "features": {"gills.L":3,"gills.R":3,"eye shape":"angled slit","dorsal fins":2},
  "part_counts": {"Gill":6},
  "studs": false, "glb": true, "rig": false, "actions": [], "studio": false,
  "triangle_limit": 7000, "texture_size": 2048
}
```

- Pick a [whole-creature budget](direction.md#triangle-budgets). With no `triangle_limit`, the outline and final checks allow up to 9,000 triangles in every mode. An explicit positive integer overrides this default up to the existing 20,000 ceiling. This also applies to older plans. Keep explicit limits fixed during repairs. If over budget, inspect the largest part totals in the outline failure, simplify low-curvature sections and repeat the outline check.
- Use the [matching guide](matching.md) for view names and camera choice. The keys are `front`, `side`, `opposite`, `back`, `top`, `bottom`, `top_left`, `bottom_left` and `preview`. For a single portrait use `preview`, match the pose and lens, and mark unseen angles as inferred. Keep all six model views for inspection. For a text-only design with no authorized target, collect critique and report reference fidelity as unverified. Do not use a candidate as its own reference.
- Each box is [left, top, right, bottom] in original pixels. Include the entire subject and exclude labels, shadows and scenery. Use the image alpha for transparent art, a sampled hex background for plain sheets (RGB distance threshold defaults to 24), or a hand-checked binary mask on the full original pixel grid, white subject on black. Keep internal gaps and delicate teeth. Inspect boundaries against the source. Reject contaminated extractions. Correct genuine measurement errors with an explanation and recompute earlier comparisons consistently.
- On a flat background with a single continuous silhouette, `"connected": true` keeps only its largest connected region to remove neighboring labels. Check the resulting overlap against the artwork. Use a separate checked mask if valid details disappear.
- Use `features` for exact observed counts and identifying attributes. Add `part_counts` when individual recipe components have stable names. Count named components only if one component equals one intended feature. Verify both sides visually. Record expected requested clips, rig, files and applicable limits before work. Set `studio` only for an explicitly requested Studio delivery.
- Set `REVIEW_FOCUS = (x, y, z, width)` in the trusted recipe. Use a world-space center midway between the eyes and jaw with enough width for the full head, both brow tips and the mouth. Use the main focal feature for faceless subjects. Check the actual framing and adjust if clipped.

## Measure, inspect, fix, repeat

Use a new output folder each time. Keep the originals, the best valid pass and a short history of what changed. The normal [build commands](build.md) run from the skill directory.

1. Run the geometry pins and [outline check](build.md#fast-mode) first for orthographic views. Fix failed silhouettes before baking. If scores stall, check orientation, mask edges and incompatible reference dimensions. Preserve every view and record conflicts. Match the camera and render `--clay --views --quiet`. Run the first command below against the clay directory. This provides early outline and mesh checks. Clay and draft always return DRAFT. Resolve the largest silhouette errors, negative spaces and contacts before baking.
2. Run `--draft --views --quiet` and review the face, materials and feature list. Fix the design or recipe itself, then regenerate. Keep changes targeted. For each final candidate run a full bake with `--views --quiet --plan PATH_TO_PLAN` and requested outputs. Reopen files, check requested poses and motion extremes, and check the actual candidate. With `--mode` the technical check is automatic. Read `evidence/quality.json` and copy `evidence/review-template.json` for this candidate. Skip the separate first command on that candidate.
3. Check the summary and inspect the corresponding fields in `quality.json` and `checks.json` as needed. Inspect all overlap images, rendered angles, 64 and 128 px silhouettes, neutral and close-up views. Confirm every mask before trusting its score. Record intersection over union (IoU) for each measured view against its [gate](#outline-gates). Orange means missing model area, blue means excess and white means agreement. The tool fits bounding centers and one uniform scale using the longer reference span. It includes model overhangs. Inspect actual outline changes and gaps even above 0.90. A few accurate landmarks cannot establish a percentage match for the whole model.
4. Repair hard failures first. For a clear mesh, correct the worst high-weight visual discrepancy. Re-render, remeasure all views for regressions and obtain fresh feedback. Keep looping until all requirements pass. A failed review is a request to improve the model, never an invitation to raise the grades. If blocked by irreconcilable references, unavailable tools or review access, a user stop or a real resource limit, retain the best **DRAFT**, state the exact blocker and remaining errors and resume from there. Never call a draft final.

```sh
python -B scripts/quality.py work/candidate01 work/sheets/plan.json --quiet --out work/check01
python -B scripts/quality.py work/candidate01 work/sheets/plan.json --review work/review01.json --quiet --out work/decision01
```

The first command intentionally returns exit 1. Copy `check01/review-template.json` to `review01.json` outside the build. Complete it from real observations and fresh independent responses. The second command recomputes the checks. Exit 0 means PASS, 1 means DRAFT, and 2 means invalid input. Inspect the output even when a command returns nonzero. An empty `"views": {}` enables diagnostics and thumbnails for a missing reference and always blocks approval. The evidence ID changes when the build, plan, measured views, supporting sources or required renders change. Re-run the decision on the unchanged files immediately before delivery. Only the current decision counts.

## Outline gates

| Views | Required IoU |
| --- | --- |
| front, side, opposite, back, top, top_left, preview | 0.90 |
| bottom, bottom_left | Warning only |

Front and side decide the shape, because generated sheets rarely agree perfectly from every angle. `prepare.py` reports panels that cannot all be satisfied. Opposite cameras must draw mirrored outlines, and the top view's width over length must agree with the front and side. Ask for one sheet correction. If a conflict remains, follow front and side, and record it.

## One part at a time

With `exploded.json` beside `fit.json`, `prepare.py` adds the exploded diagram to the plan. `exploded.py` then compares each recipe part with its own drawing, in the listed order, and stops at the first part that is missing or below 0.90 overlap. It fits one uniform scale per part, so this step judges shape alone. A failure gives the width or height error at equal length. Orange is missing area, blue is excess and the red line is the model's outline.

The outline cannot judge everything. Also look for buried eyes, lumpy horns, ragged color borders and missing small details in the draft views.

Preparation first slides every drawn part over the turnaround. Areas hidden by other parts are free, but visible edges must agree by 0.90, or the diagram needs a correction before building. The `exploded` output gives the box each whole part fills on the turnaround, including its hidden end. Use those boxes for size and position.

The diagram draws all parts at one scale, so the check also warns when a part is more than 15% larger or smaller than the others suggest. The assembled outline and region checks decide final size and position. `--outline` and the final build repeat every part check and block the bake on a miss. Paired parts are checked on the `.L` side. Never crop a box, merge parts or edit the drawing to pass.

## Inside the outline

A perfect outline can still hide a wrong leg, frill or belly. With a part map in the plan, every outline run also casts the recipe's faces onto the sheet and scores each region against the map. A region needs a match of at least 0.90 in every gated view. Misses in the bottom view only warn. Shifts under 1% of the span are ignored, and regions under 2% of a view are left to pins and inspection.

Each `*-regions.png` shows the sheet on the left and the model on the right, with misplaced areas in red stripes. A failure also gives the built area relative to the drawing. `regions.json` adds `move_percent`, the shift [right, down] that would align the region's center. Without a part map the run warns that nothing inside the outline was measured. Never recolor the map or widen a region's `match` list to pass.

The check also enforces the plan's `finish`. A `faceted` plan rejects smooth-shaded faces outside `smooth_groups` (default Eye, Iris, Pupil and Glint).

Front, Side, Opposite, Back, Top and Bottom use flat white light and no display curve, so their colors compare directly with the sheet. Preview keeps the studio lighting. Judge color on the even views.

## Required evidence

For each inspection, set `pass` true only after checking the evidence. Cite actual filenames, angles, observations and measurements in `evidence`. Any unresolved defect stays false. Record the observed `features` from the model independently, then compare to the plan.

| Inspection | Check and repair |
| --- | --- |
| masks_and_cameras | Account for every reference. Check pose, lens, handedness, crop, mask, axes and scale. Resolve any omitted or misaligned view. |
| silhouette_and_gaps | Inspect all six straight-on views and the hero at full size and thumbnail scale. Check height/length, span/length, landmark offsets, readable cutouts and taper. |
| face_and_eyes | Compare FaceFront.png and Face.png to the original face at matching scale. Check eye spacing as a fraction of head width, angle, brow convergence, dark socket, iris, pupil or requested emission and small highlight. Preserve the expression. |
| mouth_and_contacts | Inspect open and closed jaws when applicable, count exposed teeth and gills per side, and inspect grip, seams and attachments. Seat roots, remove floating parts and pull back surfaces hiding the teeth. |
| underside_and_sides | Open Bottom.png with the floor hidden, Top.png, both profiles, Front.png and Back.png. Check belly boundaries, fin thickness, foot contact, symmetry, paired positions and intentional asymmetry. |
| color_and_studs | Compare Neutral.png, Preview.png and packed maps against the swatches and source. Match hue, emission, occlusion, stud pitch, curvature and exclusions. Inspect seams and worn edges under diffuse light. |
| mesh_uv_and_scale | Inspect bad edges, winding, loose vertices, degenerate faces, self-intersections, disconnected pieces, folded caps, transforms, documented pivot, dimensions, materials and UVs. Investigate overdraw and subpixel faces in the actual maps. Repair visible artifacts. A folded fin needs ordered contours and clean triangulation. |
| delivery | Reopen the packed file. Verify required exports, weights, requested actions, planted contacts, loops and extreme poses. Check Studio flags and collision only when requested and actually tested. Record skipped or out-of-scope work honestly. |

For a custom Blender build, supply equivalent mesh diagnostics, projections and renders to the checker, or perform and document the same measurements and independent grading manually when the helper cannot represent the asset. Never substitute a manual pass for a failed check. Distinguish intentional separate objects from accidental detachment. An exception needs evidence of the requested separation. Never modify geometry reports to suppress a failure.

## Blind scoring

Resolve known hard failures before requesting reviews. The mode runner only writes `evidence/blind.json` for a technically ready candidate. Use its blank ballot and evidence paths after your own inspections. The contact sheets help prioritize details. Inspect originals for every final criterion. Consolidate feedback into one repair pass. Seek fresh feedback on a corrected candidate. For final acceptance get **three independent blind reviewers**. Where delegation is available and authorized, use separate fresh contexts. Otherwise use actual independent human reviews. Give them the original brief, images, intended scale, current renders, contact evidence, overlap panels and rubric. Withhold the maker's conclusions, earlier scores, other votes and desired score. Have each inspect the image files directly and return their own V scores, evidence per criterion and defects. Never invent a reviewer, manufacture votes or treat repeated self-reviews as independent. The helper validates the record, it cannot authenticate a reviewer or judge an expression.

| Key | Weight | 0 | 1 | 2 |
| --- | ---: | --- | --- | --- |
| V1 silhouette | 3 | Unrecognizable | Reads from some angles | Clear from all angles at 64 px |
| V2 hierarchy | 2 | Noise | Uneven grouping | Focal feature, masses and accents separate |
| V3 proportions | 2 | Wrong character | Partial likeness | Distinctive shape and expression match |
| V4 edges | 2 | Broken or soft | Uneven bevels | Clean highlights and intentional taper |
| V5 shading | 2 | Obvious errors | Minor marks | Clean close-ups |
| V6 palette | 1 | Off brief | Partial | Accurate region colors and contrast |
| V7 economy | 1 | Wasteful or over ceiling | Over target | Within target with silhouette preserved |
| V8 style | 1 | Clashes | Small differences | Matches the approved finish and detailing |
| V9 Studio | 1 | Incorrect | One issue | Verified setup, flags and collisions |

Omit V9 for files-only work. Each reviewer supplies integers from 0 to 2. Take the median per criterion. For a spread of two, inspect the disputed evidence again and enter a finding in `rechecks` under that key. A visible shading artifact caps V5 at 1. Visible centering, seating or symmetry defects cap V1, V3 and V5 at 1. Any hard mesh failure caps the technical result at 5/10. The weighted score is five times the weighted mean of the medians. Compare the unrounded value against 8.5. No averaging across camera angles and no overriding failures with a good score.

Report the current status, per-view IoU, feature differences, fixes, checks, reviewer medians, final score, remaining uncertainty and paths. Keep review records and source images local.
