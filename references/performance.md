# Measure build time and usage

Run from the builder root with the [recipe environment](build.md). Use a single asset and identical requirements. Record the mode, device, input files and starting cache state. Compare at least three runs per variant on the same machine. Time a cold build separately from changes to an existing model.

## Bake comparison

```sh
python -B scripts/benchmark.py work/fox/design.py --revision work/fox/recolor.py --repeat 3
```

Both files must be trusted local recipes. The benchmark primes a temporary cache with the first recipe, then alternates cached and uncached production bakes of the revision in fresh Python processes. Omit the revision for identical repeats. The timer includes process startup, recipe, UVs, lighting, painting and map writes. It excludes Blender, rendering, file hashing for comparison and review. The script checks exact bytes for UVs, all five PNGs and bake statistics. A geometry change or mismatched output invalidates this comparison. No candidate is approved by this test.

## Measure actual session usage

```sh
python -B scripts/metrics.py --runs work/fox/shape1/run.json work/fox/final/run.json
python -B scripts/metrics.py --images work/fox/final/contact.png
python -B scripts/metrics.py --logs SESSION.jsonl REVIEW1.jsonl REVIEW2.jsonl REVIEW3.jsonl
```

Only provide local Claude Code JSONL files you own. The tool makes no network calls and prints aggregate counts. Pass `--since` and `--until` as ISO timestamps with a timezone for a shared session. The first endpoint is inclusive and the second exclusive. Include review-agent logs. Response IDs are deduplicated. Input, generated output, cache reads and cache writes have different costs. Compare these separately. Time from first request through delivery separately from summed stage times.

The image estimate counts 28 × 28 pixel patches at the [high-resolution vision tier](https://platform.claude.com/docs/en/build-with-claude/vision). It rejects images beyond that tier's native limits. A client may resize images before sending them. These estimates exclude prompts, reasoning, full-resolution follow-up inspections and reviewer output.

## Kitsune case study

A saved nine-tailed fox had 11,384 triangles and a 2048 atlas. The test changed only red paint. Three uncached bakes took 38.847, 38.083 and 40.284 seconds. Cached bakes took 9.930, 7.365 and 6.838 seconds. The median fell from **38.85 s to 7.37 s** (81%). Priming took 32.65 s. UVs, the five maps and statistics matched byte for byte between both paths for the revision. Only the color map differed from the original paint.

For intermediate inspection, the old two sheets (1950 × 1300 and 1950 × 650) contained nine views. The new 1440 × 624 sheet includes ten views. Estimated image input fell from 4,970 to 1,196 visual tokens (76%). The overview saves work during iteration. Full originals remain required for final inspection.

A replay of the seven archived candidates retained DRAFT. The last candidate's back, top and underside overlapped at 87.82%, 66.93% and 65.57%. Reference measurements conflicted. The checks retained every view and stopped before another bake. This measures stage savings only. There is no verified whole-session speedup, new visual grade or device comparison.

## Optional Studio playtest

Use only when the user requests Studio work. The [adapter](../assets/vfx_playtest.luau) is an optional ModuleScript for an isolated Play client. Supply nonblocking local cosmetic callbacks. It runs one charge and release, records six actual timestamps, captures up to ten Output errors and calls reset even on failure. It makes no remote calls. A callback test supplements a real input test.

```lua
local playtest = require(script.Parent.VFXPlaytest)
local report, captures = playtest({
    start = function() effect:BeginCharge() end,
    release = function() effect:Release() end,
    reset = function() effect:Reset() end,
}, { hold = 1.25, sustain = 1.5, fade = 0.8, capture = true })
```

Bind the callbacks to your local controller. Optional CaptureService IDs arrive asynchronously in the returned table. They are temporary. For an offline sheet, record a single local clip, save the printed JSON as `timeline.json`, and set the offset to the recording time of the first callback. FFmpeg is needed only for video. Inspect original frames at any unclear moment.

```sh
python -B scripts/contact.py --video cast.mp4 --timeline timeline.json --offset 0.2 --out cast.png
python -B scripts/contact.py --video cast.mp4 --times 0.2 0.8 1.4 2 3 4 --out sequence.png
python -B scripts/contact.py charge.png release.png impact.png --out stages.png
```

In a new session, carry only the trusted recipe, source folder, current plan, latest run location and outstanding defects. Keep unrelated animation and Studio history outside the modeling prompt. Use the host application's effort settings when supported. Reserve high effort for anatomy, complex articulation or unresolved discrepancies. The builder never changes account settings or switches models.
