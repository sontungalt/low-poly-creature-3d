# Low-Poly Creature 3D

**[Download the skill (ZIP)](https://github.com/sontungalt/low-poly-creature-3d/releases/latest/download/low-poly-creature-3d.zip)** · [Installation](#install) · [Fast Mode](#fast-mode) · [Dragon prompts](#copy-paste-prompts-for-an-ethereal-dragon) · [Example build](#build-the-example) · [MIT License](LICENSE)

A Codex skill for turning a creature brief into reference sheets, a faceted Blender model, and a rig that fits the animal. It includes working Python tools for modeling, baking shadows, rendering turnarounds, and checking the result.

<p align="center">
  <img src="references/finish.png" alt="Breakwater Guardian, the included Blender example" width="45%">
  <img src="references/studs/Velociraptor.png" alt="Velociraptor reference with shallow square studs on its layered feathers" width="45%">
</p>

## Make sheets in Astra 6.3 and build in Claude Code

Open the **same repository folder** in both tools. Use a checkout containing [the sheets skill](.agents/skills/low-poly-creature-3d-sheets/SKILL.md) and [the Claude Code command](.claude/skills/low-poly-creature-3d/SKILL.md). Older release ZIPs may only contain the one-shot skill. Keep the hidden `.agents` and `.claude` folders with the repository.

**1. In Codex, select Astra 6.3 with image generation available.** The skill uses your active session. It cannot switch models for you.

> $low-poly-creature-3d-sheets Make an adult Triceratops with an orange-tan body, cream belly, teal frill edge, two long ivory brow horns and one short nose horn. Add subtle square studs. Save to work/triceratops/sheets/.

Expect a clean modeling turnaround, a matching production sheet and `handoff.md` with the design decisions and prompts. Inspect the images and request any corrections here. This step needs no Blender installation.

**2. In Claude Code, run the build from the same folder.** Set up [the Blender tools](#set-up-the-blender-tools) first if needed.

> /low-poly-creature-3d Build from "work/triceratops/sheets/". Match the face, horn count and frill width. Save the Blend and front, side, back and three-quarter renders. Compare them with the sheets.

Claude reads the files directly. If you use different machines, transfer the sheets folder with both images and the notes. An existing single image also works. The handoff needs no API keys, automatic chat transfer or image generation in Claude. Keep generated art in `work/` to exclude it from version control.

## Fast Mode

Add **Fast Mode** to either prompt to spend less time on setup and repeated work. Leave it out for the standard workflow. It works with existing sheets, including older handoffs. Use a checkout that includes [the geometry helpers](scripts/creature.py).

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

The builder uses a 768 px draft for corrections. It still runs the full 2048 px bake with 36 ambient and 12 directional samples, checks the packed Blender file and reviews the requested views and animations. A failed check calls for another correction. Custom output requirements still apply.

Fast Mode changes the workflow without switching models or changing account settings. Savings depend on the design and revisions. For [manual builds](references/build.md#fast-mode), `--quiet` keeps detailed logs on disk and prints a short summary. Only use `--draft` for previews.

## Copy-paste prompts for an ethereal dragon

Use the first prompt for a complete build in Codex. To review the design before modeling, skip to [the two-step workflow](#review-the-sheets-first).

### Build the dragon in one pass

```text
$low-poly-creature-3d Create an ethereal yellow and white dragon with a
long, slender body, sharp overlapping scales, glowing yellow eyes, sharp
claws and pointed fangs.

Make a front, side, back and top turnaround plus a production sheet.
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

Show the whole dragon from the front, side, back and top in the same
neutral pose. Keep both wingtips and the tail in frame. On the production
sheet, show a three-quarter view and close-ups of the head, open jaws,
wing joints, claws and stud pattern. Save both sheets and handoff.md in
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
the four matching views, a three-quarter hero shot and an action preview
for each clip. Show the comparisons and flag any remaining differences.
```

For a model with clean facets, omit the stud instructions. A request for a creature “30 studs long” sets its size and keeps the surface clean. The [studded animal guide](references/studded-animals.md) shows how to follow the curves of fur, wings, shells, and scales with small square details.

For a design review before modeling, ask for the sheets alone.

> $low-poly-creature-3d Make a production sheet and a matching front, side and top turnaround for a deep-sea turtle with an ivory shell and glowing amber eyes. Stop after the sheets.

## Install

### Download the ZIP

1. [Download the latest release](https://github.com/sontungalt/low-poly-creature-3d/releases/latest/download/low-poly-creature-3d.zip) and extract it.
2. Copy the extracted `low-poly-creature-3d` folder into your Codex skills directory. On Windows, open `%USERPROFILE%\.codex\skills` in File Explorer. On macOS or Linux, use `~/.codex/skills`. Create the directory if needed.
3. Check that `low-poly-creature-3d/SKILL.md` sits directly inside the skills directory, with no extra wrapper folder. Start a new Codex session and type `$low-poly-creature-3d`.

The download contains the skill, reference PNGs, guides, and runnable Python examples. Blender scenes, Roblox Studio places, and exported models are excluded. The example below generates a fresh model locally.

### Install with Git instead

If you prefer to pull updates with Git, clone the repository directly into your skills directory. Skip this step if you already installed the ZIP.

```powershell
git clone https://github.com/sontungalt/low-poly-creature-3d.git "$HOME/.codex/skills/low-poly-creature-3d"
```

### Set up the Blender tools

For the Blender workflow, install Blender and Python 3.11. Run the commands from the repository root or installed skill folder. Use a separate Python environment for the geometry and texture tools. Blender runs its own Python interpreter.

On macOS or Linux, use the following commands if your platform supports the pinned packages.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r scripts/requirements.txt
```

On Windows, use PowerShell. For a project checkout, skip the first line.

```powershell
Set-Location "$HOME/.codex/skills/low-poly-creature-3d"
py -3.11 -m venv "$HOME/.codex/venvs/low-poly-creature-3d"
$python = Join-Path $HOME '.codex/venvs/low-poly-creature-3d/Scripts/python.exe'
& $python -m pip install -r scripts/requirements.txt
```

If the pinned packages are unavailable, Claude can build directly using Blender Python and the same [modeling and verification rules](SKILL.md). Report any checks or bake passes that could not be reproduced.

Image generation for new reference sheets uses the image tools available in your Codex session. The included Guardian example runs locally without generating a new sheet.

## Build the example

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
| `Preview.png`, `Front.png`, `Side.png`, `Back.png` | Silhouette, proportions, seams and shading |
| `textures/` | Color, roughness, metalness, emission and a separate shadow pass |
| `checks.json` | Mesh diagnostics, bone counts, actions and GLB reimport result |

The sample motion file fits the Guardian skeleton. For another species, Codex uses the sheet to design its anatomy, joint placement and actions. Animated game exports and Studio imports are separate steps you can request.

The draft example was tested with Python 3.11.9 and Blender 5.3.1. It produced 18,792 triangles, 54 mechanical bones, 28 additional effect controls, and four actions. The rest-pose GLB reimport passed.

## Inside the skill

- [Skill instructions](SKILL.md) cover the workflow and visual checks.
- [Reference sheet guide](references/direction.md) covers layout, lighting, materials and feature placement.
- [Blender guide](references/build.md) explains custom recipes, skeletons, relief and export checks.
- [Guardian geometry](assets/guardian.py) and [motion](assets/biped_motion.py) provide the working example.
- [Shape helpers](scripts/shapes.py), [texture baker](scripts/bake.py) and [scene builder](scripts/scene.py) provide the reusable tools.

## License

Released under the [MIT License](LICENSE).
