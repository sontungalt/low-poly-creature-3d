# Creature production sheets

Give the modeler a [full-size turnaround](orthographic-example.png) for shape and a [16:9 production sheet](production-example.png) for construction, finish and motion. These Emberback examples show the same original concept. Use them for composition only. The user’s design sets anatomy, color, emblem, habitat, props and finish.

## 1. Make the modeling views first

Look at the subject and write down its identifying features before generating. Specify exact counts per side and the locations of asymmetric marks. Keep the prompt and source roles for the handoff. Supply actual subject images to the image tool. When the brief supplies only text, the first consistent turnaround establishes the design.

> Make six full-body orthographic renders of ONE [name and species]. Surface finish: [the full sentence for the chosen `finish` from the art direction table]. [Finish example] shows the finish only, never the subject. Preserve [silhouette, ratios, counts, L/R differences, face, material boundaries, surface treatment] in every view. Even diffuse light with gentle contact shading on plain pale gray. One neutral [pose], no cropping, cast shadows, perspective, scenery or effects. Leave clear gutters. In a wide 3×2 layout show FRONT head-on, LEFT true profile with nose to screen left, BACK directly from behind, then RIGHT true profile nose right, TOP directly overhead, BOTTOM directly underneath showing [belly, soles or ventral features]. Nose down in both plan views. Show the opposite flank accurately. Match the standing baselines and the view scales. Use only short labels beneath the views.

For long bodies, give each profile and plan view a wide row, with the two end views together. Point both plan views left. Make the saw, tail, wings and other extremes readable. If space forces different scales, calibrate each panel separately from a common span. Never stretch a view to fill a box.

Check the finish at full size first. A `faceted` sheet with airbrushed gradients or curved outlines fails and needs a redraw, because the builder will make flat planes. Opposite cameras must draw mirrored outlines: FRONT with BACK, LEFT with RIGHT, TOP with BOTTOM. Inspect silhouettes, count visible features and verify the camera by anatomy before continuing. A rear view must show the back. The underside must show the belly. Correct wrong views against the accepted ones. Preserve any original image that establishes identity.

## Part map

The turnaround shows shape and finish. The part map tells the builder where each part begins and ends, so it can be measured inside the outline. Save it as `parts.png` on the same pixel grid as the checked turnaround.

> Recolor this exact turnaround as a flat part map. Keep every outline, position and scale pixel for pixel. Fill each region with one solid color from this list: [region = hex]. No shading, facets, studs, highlights, outlines, gradients, labels or antialiased glow. Plain white background.

Use 6–12 regions with a visible border in at least one view, such as head, body, belly, each kind of leg, frill, rim, horns, beak, nails and eyes. Split a leg from the body even when they share a color. Left and right copies share one region. Choose saturated, widely separated hex colors that do not have to resemble the animal.

An image model may move edges. Compare the map's filled outline to the turnaround's in every view. Below 95% overlap, redraw the map. When a script is available, snap the map to the turnaround: clear pixels outside its outline and give uncovered pixels the nearest region. Snapping fixes edges only, so check that inner borders still follow the drawing. Record the colors in `parts.json`.

## Exploded diagram

A whole creature hides where its parts begin. The exploded diagram pulls it apart, like a sword laid out as blade, guard, grip and pommel, so the builder can model and check one simple shape at a time. The model can only be as close as this drawing, so every visible edge must come from the checked turnaround.

1. **Cut.** With a script and the part map, cut each part's visible pixels out of the turnaround's FRONT, LEFT and TOP views. Lay the cutouts out on a plain flat background, one row per part or tidy columns, with wide empty gaps. Use one scale for the whole sheet. Keep the final image between 1800 and 3000 px on its longest side, since more only slows every check. Bring the TOP view to the same scale as FRONT first. Take a hidden body front from the BACK view, mirrored. Cut a paired part once, as the animal's own left one.
2. **Complete.** Give the image tool this layout, the turnaround, the approved board for the look and the [exploded example](exploded-example.png) for spacing only.

> Complete this exploded parts diagram. Each drawing is a real part cut from the attached turnaround. Keep every visible edge, position, scale, color, facet and stud exactly as it is. Only fill in what other parts used to cover: continue the surface naturally and close the hidden end with a short, simple stub where it joins the body. FRONT, LEFT profile with the nose end to screen left, and TOP with the nose end down. Straight-on orthographic views, no perspective. Every part complete, in one piece and separate from the others. Plain flat background. No guide lines, arrows, shadows, labels or numbers.

3. **Restore.** Paste the original visible pixels back over the result, so only the hidden areas are new. Smooth any step at the join. If the tool moved a part, align it first.
4. **Check.** The three views of a part must agree in height, width and length within 8%. Every part must appear once per view, as one connected shape. Record the boxes in `exploded.json`, with `"paired": true` for left and right copies.

Use 7–12 parts, such as body with tail, head, frill, foreleg, hindleg, brow horn, nose horn, beak and eye. Always draw the eye as its own part. The eye needs only FRONT and LEFT. Fuse other small details into the part that carries them, such as nails into a foot, and keep them clearly visible in FRONT. Use a pale blue or gray background when the creature is white or cream, and record it in `exploded.json`. The turnaround decides size and position, and the diagram decides the hidden end. In a normal ChatGPT chat without scripts, attach the turnaround and board and ask for the same drawing in one step, then expect more corrections.

## 2. Build the production sheet

Attach the identity art and the checked turnaround. Attach the user's layout example if supplied, otherwise the [production example](production-example.png). State the role of each attachment explicitly. Use a creature-specific palette, environment and motif. For instance a navy sawfish can use sky-blue edges, a rostrum emblem and underwater shafts of light. Keep the body’s colors legible without the environmental lighting. Follow a requested layout over this default.

Use the full layout even when the brief names only a creature. Replace the brackets with specific visual directions. Match the reference panel for panel, including its information density. A close-up belongs inside the relevant panel or on an explicitly requested extra sheet.

> Design a polished 16:9 game creature production sheet at the highest useful landscape resolution. [Subject image] determines identity. [Turnaround] determines the rest views. Use [layout image] only for panel arrangement. Preserve [feature counts, side-specific details, scale ratios, palette and finish]. Design the board around [theme], a dark ink background, thin clipped corners in [accent], bold readable titles and short labels. Give each silhouette breathing room. No tiny prose, fictitious stats or extra accessories.
>
> **Header** — Large [name], small species, theme and role, original emblem. **Upper left** — Give roughly 38% of the width and 54% of the height to one dramatic three-quarter hero in [habitat]. Keep [face and defining feature] clear.
>
> **Upper right** — A single row of six isolated thumbnail views labeled FRONT, LEFT, BACK, RIGHT, TOP, BOTTOM in that order. Directly below, put RELATIVE SCALE with [known reference or an unnumbered normalized ruler] next to MESH STUDY with matching clay blockout → polygon wireframe → textured silhouette. Same pose throughout.
>
> **Lower left** — EXPLODED PARTS is the largest panel after the hero, about 60% of the width and 45% of the height. Leave its inside empty and dark for the measured parts.
>
> **Lower right** — PBR MATERIALS with labeled swatches for [named regions]. Below it, put ANIMATION STUDIES with distinct silhouettes for [species-specific actions] beside a separate VFX panel with [themed effects]. Give each pose and effect a short caption. Show [stud pitch or pattern] at a readable scale if present.
>
> **Footer** — A compact TECHNICAL TARGETS panel with [supplied targets or qualitative finish goals] followed by four cinematic thumbnails of the same creature [four beats]. Keep the overall silhouette and markings consistent in every frame.

Fill the EXPLODED PARTS and view panels by script, never by redrawing. Paste the cutouts from `exploded.png`: the LEFT drawings pulled apart around the body at one scale, each with a dashed line from its hidden end to its seat, and beside them a labeled FRONT and TOP of each part. Paste the six views from the checked turnaround. The board then shows exactly the shapes the builder is measured against. Give PBR materials, poses and effects the remaining space. Drop a scale or light panel before shrinking the parts.

When the brief leaves motion and effects open, propose roughly six poses and three effects that suit the subject. For example, a crow might idle, hop, glide, cast, flinch and bow, with lantern wisps, a pulse and a trail. For a natural animal, try dust, displaced water or moving leaves. Keep suggested studies separate from requested rig work and clips in the handoff. If the user explicitly requests a static study or excludes effects, use the affected slots for joint range, contact details or lighting comparisons. Respect custom panel counts. If space gets tight, shorten labels first. Keep exact dimensions, hex values, budgets and clip names in the handoff. A scale silhouette needs a known size to establish units. A generated wireframe, technical label or pose is concept art. Only the actual build can verify topology, files or animation.

## 3. Check both sheets before delivery

- Compare the rendered board with the supplied layout at full resolution. Check the title, hero, six distinct angles, scale comparison, three mesh stages, exploded assembly, labeled materials, action silhouettes, VFX, technical targets and four different story frames. Require visible artwork in each requested slot. A heading by itself does not count. If a section is missing, edit that region using the identity and layout images again. Keep any explicit user overrides.
- Check the native images. Compare the two sides, count major repeated features from root to tip, and trace the boundary between color regions. Look for a mirrored scar, missing fin, duplicate limb, changed muzzle, obscured joint or new studs. Verify the exploded pieces can seat on the intact animal.
- Repair a faulty panel against the original and the checked views. Preserve good panels. Inspect the result again. When the same failure persists, record the specific conflict and governing source in the notes. Do not extract measurements from a decorative strip. Measure the final full-size image again after revisions.
- For each important feature, record **source and panel → decision → check**. Name a visible attachment point and the overlapping part for any separated piece. Flag hidden faces, incidental art and unsupported dimensions. The approved subject or latest user correction always wins.

### Worked example for Claude

On the bundled 1536 × 1024 [Emberback turnaround](orthographic-example.png), use the left profile's foot line to tallest fixed crystal as H. The span is about 360 px (y = 388 to 28). The profile is about 578 px long, or 1.61 H. The front is about 375 px wide, or 1.04 H. Top and bottom are drawn smaller. Each is about 499 px long, so calibrate them at 499 / 1.61 ≈ 310 px per H. The top width of about 316 px then gives 1.02 H, close to the front. Keep the front for width and the left profile for length. The right profile gives about 1.57 H, so use it to check the other flank and flag that small difference. These estimates describe this illustration alone.

| Feature | Governing evidence | Decision and check |
| --- | --- | --- |
| Crest | Left profile and top | Three amber spikes on one centerline, tallest in the middle. Front and rear hide a spike. Count in plan view. |
| Shell | Top, profile and exploded shell | Rest the domed basalt scutes over the ochre torso. Follow the intact silhouette for spacing. The gap in the exploded view illustrates assembly. |
| Underside | Bottom and front | Keep the segmented ochre plates inside the shell rim. Check all four feet and three ivory claws per foot against the unobstructed views. |
| Mouth | Neutral head and beak close-up | Keep the hooked ivory beak. Teeth visible only in the cinematic bite are unconfirmed. Leave them out unless requested or established by the subject. |
| Scale and action | Relative scale and pose thumbnails | No absolute height or finished clips are established. Use proportional measurements and the user's actual action list. |
