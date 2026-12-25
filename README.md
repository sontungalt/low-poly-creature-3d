# Low-Poly Creature 3D

**[Blender builder ZIP](https://github.com/sontungalt/low-poly-creature-3d/releases/latest/download/low-poly-creature-3d.zip)** · **[Reference sheets ZIP](https://github.com/sontungalt/low-poly-creature-3d/releases/latest/download/low-poly-creature-3d-sheets.zip)** · [Install in Claude Code](#install-in-claude-code) · [Install in Codex](#install-in-codex) · [Fast Mode](#fast-mode) · [Dragon prompts](#copy-paste-prompts-for-an-ethereal-dragon)

Turn a creature brief into reference sheets, a low-poly Blender model and a rig that fits the animal. Build in one pass with Codex, or create the sheets in Astra 6.3 and give them to Claude Code for modeling, baking and animation.

![Steam Guardian venting two plumes of steam beside a yellow and white dragon with baked square studs](references/steam-guardian-and-dragon.png)

[Build the Breakwater Guardian](#build-the-example) to try its Steam action, or use the [dragon prompts](#copy-paste-prompts-for-an-ethereal-dragon) to recreate the dragon on the right. The baker adds the square studs to the skin texture without increasing the triangle count.

## How it works

You need three tools: **one coding agent** (Claude Code or Codex), **AI image generation** and **Blender**. Every agent follows the same path with the same four inputs.

| Input | What it is |
| --- | --- |
| One brief | The creature, its actions and its limits in a few sentences |
| One approved creature | A picture of a creature you already like, saved as `approved.png`. It sets the bar for finish and detail |
| One Blender kit | The shapes, baker and scene builder in this repository |
| One checker | The scripts that compare the model with the pictures |

![Exploded diagram of Emberback with each part drawn apart from the front and the left](references/exploded-example.png)

1. **ChatGPT draws the reference as an exploded diagram.** Picture a sword laid out as blade, guard, grip and pommel. Every part of the creature is drawn apart, from the front and the left, beside the normal six-view turnaround. The [prompt](references/production.md#exploded-diagram) works in Codex or a normal ChatGPT chat.
2. **A script writes the first draft.** `draft.py` measures the drawings and writes a complete model recipe in seconds, with every part sized, placed and colored.
3. **The agent repairs one part at a time.** It lays the outline of its part over the picture, fixes the part until it matches, then starts the next one.
4. **The checker compares the whole creature** with the turnaround before any texture is baked. Independent reviewers score the finished model.

```sh
python -B scripts/draft.py work/fox/sheets --name Fox --out work/fox/design.py
python -B scripts/exploded.py work/fox/design.py work/fox/sheets/exploded.json --out work/fox/parts-01
```

The second command prints the parts that match and the `next` one to build or fix.

## When is a model finished?

**Every model starts unreviewed.** The builder requires a full [review and repair loop](references/quality.md) in both standard and Fast Mode. Claude fixes failures, renders a new candidate and checks it again. A build is ready only when all of these hold.

- **Every part matched to its own drawing.** With an exploded diagram, each part needs 90% overlap with its picture before the bake.
- **Every part checked inside the outline.** Codex draws a flat part map with the turnaround. The builder compares each region with it before baking, so a wrong leg or belly cannot hide behind a good outline.
- **At least 90% silhouette overlap from the front, sides, back and top.** The bottom view only warns. The checker projects the actual triangles. Orange shows missing shape, blue shows excess. A few accurate landmarks cannot substitute for the full outline.
- **Correct features and clean geometry.** Inspect both sides, the underside, neutral colors, mouth, eyes, face close-ups and small silhouettes. Check exact counts, contacts, folded surfaces, maps and requested files.
- **At least 8.5/10 from independent review.** Three blind reviewers score the same evidence. The checker uses the median for each criterion. A missing reviewer, stale evidence or failed check keeps the candidate in DRAFT.

The scripts calculate overlap and enforce the recorded checks. Visual judgments and reviewer identities require genuine independent review. If references conflict or a tool or reviewer is unavailable, Claude reports the blocker and preserves the best draft.

```text
/low-poly-creature-3d Review and improve my existing model against the
full sheets folder. Preserve the original. Fix the model and recheck all
views until it passes the technical checks and independent 8.5/10 review.
```

## Triangle budgets

New plans default to **9,000 triangles for the whole creature** in every mode. Pick the lowest count that preserves shape and motion. Set `triangle_limit` in the [plan](references/quality.md) for a smaller budget or an explicitly requested exception up to 20,000. The outline check reports the excess and the three largest parts before baking.

| Creature complexity | Target triangles | Preserve first |
| --- | ---: | --- |
| Small pets | 2,000–4,000 | Eyes, ears and head shape |
| Standard animals | 4,000–6,000 | Leg bends, paws and body profile |
| Detailed creatures | 6,000–7,000 | Facial features and distinct markings |
| Dragons and large bosses | 7,000–8,000 | Wing edges, horns and tail curves |
| Highly detailed bosses | 8,000–9,000 | Moving jaws, multiple tails and joint loops |

For a nine-tailed Kitsune with an opening jaw, use the top tier. Keep the mouth and tail tips intact, simplify broad stretches of fur and bake the studs into the texture. Compare all six views and test the open jaw and spread tails before accepting the reduction.

## What Claude gets

![Emberback production sheet with a volcanic hero, six views, relative scale, mesh study, exploded parts, materials, poses, effects and four action frames](references/production-example.png)

The [full-size turnaround](references/orthographic-example.png) shows front, left, back, right, top and underside. Claude can measure proportions on the plain background. The [16:9 production sheet](references/production-example.png) shows how parts meet, which materials go where and how the creature reads in motion. The theme follows your creature.

Both sheets are concept art. The [worked handoff](references/production.md#worked-example-for-claude) shows how to resolve a conflict. Emberback has **three** crystal spikes along its back. Only two are apparent head-on, so the profile and top views govern the count. The bite illustration alone cannot establish teeth or add a clip to your brief.

In either mode, you get `turnaround.png`, `exploded.png`, `production.png` and `handoff.md` by default, plus `fit.json` for measurable views. The notes identify the source for each important feature and flag uncertain details. Already have an approved image or want a single sheet? Use just that.

## Make sheets in Astra 6.3 and build in Claude Code

[Install the two skills](#install) and open the same project folder in both tools. You can also use a [repository checkout](#use-a-repository-checkout).

**1. Create the references.** In Codex, select Astra 6.3 with image generation available. The skill uses the active session. No Blender installation is needed for this step.

```text
$low-poly-creature-3d-sheets Make a yellow and white ethereal dragon with
glowing gold eyes, long sweeping horns and a slender tail. Show shallow
square studs on the skin. Save both sheets and handoff.md in work/dragon/sheets/.
```

Review the turnaround and production sheet together. Ask for corrections here before starting the model. The handoff includes proportions, colors, surface details and the image prompts.

**2. Build the model.** In Claude Code, run the following from the same project after setting up the [Blender tools](#set-up-the-blender-tools).

```text
/low-poly-creature-3d Build from "work/dragon/sheets/". Match the wings,
face and tail. Bake the square studs and contact shadows. Save the packed
.blend, render all six orthographic views and a portrait, and compare them
with the reference.
```

Claude reads the images and notes directly. If you switch machines, transfer the entire sheets folder. A single existing image also works. Keep generated art in `work/` to exclude it from version control.

## Recreate a single reference in Claude Code

Attach your image or provide its path. Try this prompt in a new session.

> /low-poly-creature-3d Recreate the attached figure in Blender. Keep my original as the guide for visible shapes and colors. Compare a clay render from the same angle, fix the biggest mismatches and show the final render. Tell me which details you inferred.

The [matching guide](references/matching.md) covers lens settings, the six orthographic views and portrait from `--clay --views`, and the [comparison tool](scripts/compare.py). Its local overlay slider keeps the proportions intact and lists landmark offsets. Store reports in your project work folder. The HTML embeds both images.

Use [custom colors](references/build.md#match-the-palette) for markings, reflected light and glowing materials. If your v1.1 recipe used `EMISSION` to override one color, include all materials you want to glow in that dictionary. Recipes without an explicit `EMISSION` retain the default Guardian lighting.

## Portable rendering

The builder selects a Cycles device automatically. It checks which backends Blender exposes and looks for a usable GPU. Available options depend on your Blender build, hardware and drivers.

| Hardware | Cycles option |
| --- | --- |
| Mac with a supported GPU | Metal |
| AMD on Windows or Linux | HIP |
| NVIDIA | OptiX, then CUDA |
| Intel | oneAPI |
| No supported GPU | CPU with automatic thread count |

Keep the default for automatic fallback. Use `--device cpu` to skip GPU discovery or [choose a backend and thread count](references/build.md#render-devices). The build summary and `checks.json` record the selection. Device settings apply to this background process. The texture baker still runs separately on the CPU.

## Incremental builds

```text
/low-poly-creature-3d Balanced. Build from work/fox/sheets/.
Keep the approved references, reuse measurements and lighting, and check every view.
```

| Mode | Best for | Preview | Default final texture |
| --- | --- | ---: | ---: |
| Turbo (Claude Code default) | Rapid revisions | 512 px | 2K |
| Balanced (Codex default) | Regular builds | 640 px | 2K |
| Ultra | Detailed material work | 768 px | 4K |

The requested texture size in the plan wins. Every mode uses the same outline and region gates, technical checks and three blind reviews with an 8.5/10 threshold. The [build command](references/build.md#fast-mode) checks silhouettes and supplied pins before baking. It reuses UVs and lighting on paint edits, writes an inspection sheet and withholds review requests while technical failures remain.

On a Kitsune color edit, three paired trials reduced median **bake time from 38.85 to 7.37 seconds** with identical UVs and maps. The compact overview used an estimated **76% fewer image tokens**. These are individual stages. See the [benchmark method and limitations](references/performance.md), session usage tool and optional Studio playtest adapter. Run `python verify_release.py` in a checkout to test source and packaged builds. Set `TEST_BLENDER` to an absolute Blender executable to include the CPU render and export test.

## Fast Mode

Claude Code defaults to **Turbo**. Codex defaults to **Balanced**. Request **Fast Mode** for Turbo in either tool. Use the [measured handoff](references/build.md#measured-handoffs) to prepare six views at once and the [surface paint hook](references/build.md#surface-paint) to reuse unchanged maps. It works with existing sheets, including older handoffs. The builder includes the [geometry helpers](scripts/creature.py).

**Make the references in Astra 6.3**

```text
$low-poly-creature-3d-sheets Fast Mode. Make a moss-green toad in a red
cape holding a walnut staff in its left hand. Show shallow square studs
on skin only. Save both sheets and handoff.md in work/toad/sheets/.
```

**Build in Claude Code**

```text
/low-poly-creature-3d Fast Mode. Build from "work/toad/sheets/".
Match both sheets, including the grip and cape silhouette. Bake the
skin studs and contact shadows. Save the packed .blend and compare
the final renders with the references.
```

**Or do both in Codex**

```text
$low-poly-creature-3d Fast Mode. Make the reference sheets and build
a white dragon with glowing gold eyes in Blender. Bake soft shadows,
rig the wings, animate a looping hover and verify the final renders.
```

The sheets step keeps the full-resolution turnaround and production sheet. It reuses approved art and puts measurements, joint positions, colors and surface details before the image prompt history. Claude checks those measurements against the images and fills in gaps. It can reuse limb shapes and stud patterns, then adjust the parts that differ from the reference.

Before a full bake, the builder can [check orthographic silhouettes](references/build.md#fast-mode), part counts and triangle limits without launching Blender. Claude uses these checks in both modes. When a shape fails, it gets the affected views and overlap images immediately. A perspective portrait still needs the Blender camera.

The builder uses a 768 px draft for corrections. It still runs the full 2048 px bake with 36 ambient and 12 directional samples, checks the packed Blender file and reviews the requested views and animations. A failed check calls for another correction. Custom output requirements still apply.

Fast Mode changes the workflow without switching models or changing account settings. Savings depend on the design and revisions. For [manual builds](references/build.md#fast-mode), use `--quiet` with fit, build and quality to keep full evidence on disk and send short summaries to the agent. Only use `--draft` for previews.

### Fit the model to the reference before baking

Both modes check visible features on the actual mesh before spending time on UVs and textures. For orthographic sheets, the sheets skill saves `fit.json` with the subject bounds and visible landmarks. Claude can also measure older sheets once and keep the data beside the working recipe. Use this prompt to revise a previous build at your current Claude Code effort setting.

```text
/low-poly-creature-3d Fast Mode. Revise work/toad/design.py using
work/toad/sheets/. Keep the originals. Check the front, side and back
before baking. Match the eye opening, mouth, belly curve and cape folds.
Keep the fingers visible around the staff. Fix the biggest differences
together, then check the draft. Bake the skin studs and contact shadows
at full quality. Compare the final renders and report any remaining drift.
```

To run just the [geometry check](scripts/fit.py) with the builder's Python environment and a trusted recipe, use a fresh output folder.

```sh
python -B scripts/fit.py work/toad/design.py work/toad/sheets/fit.json --out work/toad/fit-01
```

The tool projects the mesh from each measured direction and reports the part visible at a missed point. If a collar covers a hand, for example, the report names the collar. A pin needs its target to cover at least a third of the sampled circle. Edge offsets are in image pixels, positive right or down. An offset over 3% of the longest reference span flags the outline. See the [measurement format](SKILL.md#fit-the-geometry-before-baking).

These measurements help locate problems. Review the previews and the final Blender renders for expression, pose, texture and lighting. A point count alone cannot establish a 1:1 match.

## Copy-paste prompts for an ethereal dragon

Attach the [banner](references/steam-guardian-and-dragon.png) and use only the dragon on the right as the visual reference. Use the first prompt for a complete build in Codex, or [review the sheets first](#review-the-sheets-first) before modeling.

### Build the dragon in one pass

```text
$low-poly-creature-3d Create an ethereal yellow and white dragon with a
long, slender body, sharp overlapping scales, glowing yellow eyes, sharp
claws and pointed fangs.

Make a six-view turnaround and a matching 16:9 production sheet.
Recreate the dragon 1:1 in Blender. Match the silhouette, proportions,
wing shape, scale patterns and colors in every view. Bake soft contact
shadows and subtle square studs into the skin textures. Keep the eyes,
fangs and claws clear.

Rig the dragon and create three separate Blender actions.
- In Hover Idle, loop slow wingbeats with a gentle rise and fall.
- In Forward Flight, loop stronger wingbeats. Extend the neck and trail
  the tail so the dragon looks longer without stretching the mesh.
- In Bite, draw the head back, open the jaws, snap forward and recover.

Leave fire breathing for a later update. Save the rigged .blend with all
three actions and packed textures. Render the model from the same angles
as the turnaround, compare the views side by side and correct any drift.
Include a three-quarter hero render and a preview of each action.
```

### Review the sheets first

**1. Generate the references in Astra 6.3.**

```text
$low-poly-creature-3d-sheets Design an ethereal yellow and white dragon.
Give it a long, slender body, sharp overlapping scales, glowing yellow
eyes, sharp claws and pointed fangs. Show subtle square studs following
the scales and soft contact shadows between them.

Show the whole dragon from the front, both sides, back, top and bottom
in the same neutral pose. Keep both wingtips and the tail in frame. On the
production sheet, show exploded wing joints, open jaws, claws, the stud
pattern and hover, flight and bite poses. Save both sheets and handoff.md in
work/ethereal-dragon/sheets/. Stop after the sheets.
```

**2. Build from the approved sheets in Claude Code.** Run this from the same project folder once you are happy with the design.

```text
/low-poly-creature-3d Open both images and handoff.md in
"work/ethereal-dragon/sheets/". Recreate the approved yellow and white
dragon 1:1 in Blender. Keep the original design. Use the side view for
body length and the front and top views for width and wingspan.

Overlay the rest-pose renders on the matching reference views at the same
scale. Correct the silhouette, joint positions, face and wing contours
before detailing. Match the scale rows, colors and glowing yellow eyes.
Bake soft contact shadows and same-color square studs into the skin
textures. Keep studs off the eyes, fangs and claws.

Rig the dragon for three separate actions. Loop gentle wingbeats in
Hover Idle. For Forward Flight, extend the neck and trail the tail to
lengthen the silhouette while keeping bone lengths fixed. Loop the
wingbeats smoothly. For Bite, pull back, snap the jaws shut and recover.
Leave fire breathing for a later update.

Save the rigged .blend with packed textures and all three actions. Render
the six matching views, a three-quarter hero shot and an action preview
for each clip. Show the comparisons and flag any remaining differences.
```

Ask for **square studs baked into the skin** to get the finish shown above. “30 studs long” specifies size alone. The [studded animal guide](references/studded-animals.md) shows how to place rows of studs along curved surfaces.

For a design review before modeling, ask for the sheets alone.

> $low-poly-creature-3d Make a production sheet and a matching six-view turnaround for a deep-sea turtle with an ivory shell and glowing amber eyes. Stop after the sheets.

## Install

| What you want to do | Download | Where to install |
| --- | --- | --- |
| Build, rig and render a creature from references | [low-poly-creature-3d.zip](https://github.com/sontungalt/low-poly-creature-3d/releases/latest/download/low-poly-creature-3d.zip) | Claude Code or Codex |
| Create just the turnaround, production sheet and handoff | [low-poly-creature-3d-sheets.zip](https://github.com/sontungalt/low-poly-creature-3d/releases/latest/download/low-poly-creature-3d-sheets.zip) | Codex with an image-capable session |

Each download contains one complete skill folder. Choose the named assets under [Releases](https://github.com/sontungalt/low-poly-creature-3d/releases/latest). The automatic source archives contain the whole repository. If upgrading, move the old skill folder aside first so local changes are preserved.

### Install in Claude Code

Download [low-poly-creature-3d.zip](https://github.com/sontungalt/low-poly-creature-3d/releases/latest/download/low-poly-creature-3d.zip). Extract the entire folder, including `scripts/`, `assets/` and `references/`. The following commands assume the browser saved the file in Downloads.

**macOS or Linux**

```sh
mkdir -p "$HOME/.claude/skills"
unzip -n "$HOME/Downloads/low-poly-creature-3d.zip" -d "$HOME/.claude/skills"
ls "$HOME/.claude/skills/low-poly-creature-3d/SKILL.md"
```

**Windows PowerShell**

```powershell
$skills = Join-Path $HOME '.claude/skills'
New-Item -ItemType Directory -Path $skills -Force | Out-Null
Expand-Archive -LiteralPath "$HOME/Downloads/low-poly-creature-3d.zip" -DestinationPath $skills
Test-Path "$skills/low-poly-creature-3d/SKILL.md"
```

For one project only, extract the ZIP into that project's `.claude/skills/` folder instead. Start `claude` from the folder that contains your work, type `/low-poly-creature-3d` and check that it appears. If it is missing, check for an extra nested folder. See [Claude Code skill locations](https://code.claude.com/docs/en/skills).

Set up [Blender and Python](#set-up-the-blender-tools) to run the builder. Use the [build prompt](#make-sheets-in-astra-63-and-build-in-claude-code) with your real sheets path. Creating fresh sheets requires an image-capable session. Claude Code can start directly from existing artwork.

### Install in Codex

Extract [low-poly-creature-3d-sheets.zip](https://github.com/sontungalt/low-poly-creature-3d/releases/latest/download/low-poly-creature-3d-sheets.zip) to `~/.agents/skills/` on macOS or Linux, or `%USERPROFILE%\.agents\skills\` on Windows. For a complete one-pass build in Codex, extract [low-poly-creature-3d.zip](https://github.com/sontungalt/low-poly-creature-3d/releases/latest/download/low-poly-creature-3d.zip) there too. For a project-only install use the project's `.agents/skills/` folder. See [Codex skill locations](https://developers.openai.com/codex/skills/).

Check for `low-poly-creature-3d-sheets/SKILL.md` directly inside the skills directory. Open a new session and type `$low-poly-creature-3d-sheets`. Use `$low-poly-creature-3d` for the full builder.

### Use a repository checkout

For the two-step workflow, you can skip both ZIP installs and run the tools from a shared checkout.

```sh
git clone https://github.com/sontungalt/low-poly-creature-3d.git
cd low-poly-creature-3d
```

Open this directory in Codex for [the sheets command](.agents/skills/low-poly-creature-3d-sheets/SKILL.md). Start `claude` here for [the build command](.claude/skills/low-poly-creature-3d/SKILL.md). Keep both hidden directories. The project commands use resources from the repository root.

To build both standalone archives and their checksums locally, run `python3 package_release.py` with Python 3.11+ from the checkout. The files appear under `build/release/`.

### Set up the Blender tools

Install Blender and Python 3.11. Run the commands from the repository root or the extracted builder folder, such as `~/.claude/skills/low-poly-creature-3d`. Use a separate Python environment for the geometry and texture tools. Blender runs its own Python interpreter.

On macOS or Linux, use the following commands if your platform supports the pinned packages.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r scripts/requirements.txt
```

On Windows, use PowerShell from the same location.

```powershell
py -3.11 -m venv "$HOME/.codex/venvs/low-poly-creature-3d"
$python = Join-Path $HOME '.codex/venvs/low-poly-creature-3d/Scripts/python.exe'
& $python -m pip install -r scripts/requirements.txt
```

If the pinned packages are unavailable, Claude can build directly using Blender Python and the same [modeling and verification rules](SKILL.md). Report any checks or bake passes that could not be reproduced.

Image generation for new reference sheets uses the image tools available in your Codex session. The included Guardian example runs locally without generating a new sheet.

## Build the example

<p align="center">
  <img src="references/finish.png" alt="Breakwater Guardian rendered in Blender with clean ivory armor and baked shadows" width="360">
</p>

From the skill directory, choose a fresh output folder and run the example. Only run recipes and motion files you trust. Both execute Python code.

```powershell
$python = Join-Path $HOME '.codex/venvs/low-poly-creature-3d/Scripts/python.exe'
$out = Join-Path $HOME 'CreatureBuilds/guardian-draft'
& $python -B scripts/build.py assets/guardian.py --out $out --draft --views --glb --motion assets/biped_motion.py
```

If Blender is outside the usual install location, add `--blender` followed by its executable path. For a 2048 px texture bake, remove `--draft` and pick a different output folder.

| Output | What to inspect |
| --- | --- |
| `Breakwater.blend` | Packed textures, rig, and Idle, Walk, Kick and Steam actions |
| `Breakwater.glb` | Rest-pose mesh and skeleton for import checks |
| `Preview.png`, `Front.png`, `Side.png`, `Opposite.png`, `Back.png`, `Top.png`, `Bottom.png` | Silhouette, proportions, seams and shading |
| `textures/` | Color, roughness, metalness, emission and a separate shadow pass |
| `checks.json` | Mesh diagnostics, bone counts, actions and GLB reimport result |
| `projections.npz` | Evaluated triangles projected through the actual cameras for silhouette checks |
| `Neutral.png`, `FaceFront.png`, `Face.png` | Neutral color and close-ups with `REVIEW_FOCUS` on a color build with `--views` |

Run the [quality checker](scripts/quality.py) separately using the [plan and review instructions](references/quality.md). It writes an overlap panel per target, small silhouettes, a blank review template and `quality.json`. Keep the plan, source art and completed review records in your work folder.

The sample motion file fits the Guardian skeleton. For another species, Codex uses the sheet to design its anatomy, joint placement and actions. Animated game exports and Studio imports are separate steps you can request.

The draft example was tested with Python 3.11.9 and Blender 5.3.1. It produced 18,792 triangles, 54 mechanical bones, 28 additional effect controls, and four actions. The rest-pose GLB reimport passed.

## Inside the skill

- [Skill instructions](SKILL.md) cover the workflow and visual checks.
- [Production guide](references/production.md) provides both sheet prompts, panel checks and a worked handoff. [Art direction](references/direction.md) covers lighting, materials and feature placement.
- [Blender guide](references/build.md) explains custom recipes, skeletons, relief and export checks.
- [Guardian geometry](assets/guardian.py) and [motion](assets/biped_motion.py) provide the working example.
- [Shape helpers](scripts/shapes.py), [texture baker](scripts/bake.py) and [scene builder](scripts/scene.py) provide the reusable tools.

## License

Released under the [MIT License](LICENSE).
