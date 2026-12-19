# Low-Poly Creature 3D

**[Download the skill (ZIP)](https://github.com/sontungalt/low-poly-creature-3d/releases/latest/download/low-poly-creature-3d.zip)** · [Installation](#install) · [Example build](#build-the-example) · [MIT License](LICENSE)

A Codex skill for turning a creature brief into reference sheets, a faceted Blender model, and a rig that fits the animal. It includes working Python tools for modeling, baking shadows, rendering turnarounds, and checking the result.

<p align="center">
  <img src="references/finish.png" alt="Breakwater Guardian, the included Blender example" width="45%">
  <img src="references/studs/Velociraptor.png" alt="Velociraptor reference with shallow square studs on its layered feathers" width="45%">
</p>

## Try it in Codex

After installation, start a new Codex session and try a prompt like this one.

> $low-poly-creature-3d Design a white and gold ethereal dragon with studs, a long slim body, sharp overlapping scales, glowing yellow eyes, hooked claws and fangs. Make a turnaround and production sheet first. Build it in Blender with baked shadows. Animate a hovering idle, forward flight with the neck extended, and a bite.

For a model with clean facets, leave out “with studs.” A request for a creature “30 studs long” sets its size and keeps the surface clean. The [studded animal guide](references/studded-animals.md) shows how to follow the curves of fur, wings, shells, and scales with small square details.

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

For the Blender workflow, install Blender and Python 3.11. The commands below use Windows PowerShell. Use a separate Python environment for the geometry and texture tools. Blender runs its own Python interpreter.

```powershell
Set-Location "$HOME/.codex/skills/low-poly-creature-3d"
py -3.11 -m venv "$HOME/.codex/venvs/low-poly-creature-3d"
$python = Join-Path $HOME '.codex/venvs/low-poly-creature-3d/Scripts/python.exe'
& $python -m pip install -r scripts/requirements.txt
```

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
