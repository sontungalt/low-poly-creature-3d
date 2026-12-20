"""Compare a single reference view with a matching Blender render. All coordinates are pixels."""
import argparse
import base64
from html import escape
import json
import math
from pathlib import Path

from PIL import Image


def read_view(image, spec):
    """Require deliberate framing for opaque images, busy backgrounds and sheet panels."""
    with Image.open(image) as src:
        if src.format not in ("PNG", "JPEG", "WEBP"):
            raise ValueError("Use PNG, JPEG or WebP.")
        w, h = src.size
        if src.getexif().get(274, 1) != 1:
            raise ValueError("Use an upright image with the rotation applied.")
        mime = Image.MIME[src.format]
    if spec.get("size", [w, h]) != [w, h]:
        raise ValueError(f"{image.name} has a different pixel size than its measurements.")
    x0, y0, x1, y1 = spec["bounds"]
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        raise ValueError(f"Check left, top, right, bottom of the subject in {image.name} ({w} x {h}).")
    points = spec.get("points", {})
    for label, (x, y) in points.items():
        if not label or not (0 <= x <= w and 0 <= y <= h):
            raise ValueError(f"Invalid pixel coordinates for {label} in {image.name}.")
    return dict(path=image, mime=mime, size=(w, h), points=points, center=((x0+x1)/2, (y0+y1)/2),
                span=(x1-x0, y1-y0), bounds=(x0, y0, x1, y1))


def nose_left(model):
    """Roll a nose-down render clockwise for a wide plan panel, keeping the original file."""
    w, h = model["size"]
    x0, y0, x1, y1 = model["bounds"]
    cx, cy = model["center"]
    return dict(model, bounds=(h-y1, x0, h-y0, x1), span=model["span"][::-1],
                center=(h-cy, cx), points={k: (h-y, x) for k, (x, y) in model["points"].items()},
                clockwise=True)


def compare(ref, model):
    """Align bbox centers and one axis only, preserving silhouette aspect and internal offsets."""
    axis = int(ref["span"][1] >= ref["span"][0])
    unit = ref["span"][axis]
    scale = unit / model["span"][axis]
    def mapped(view, point, factor):
        return tuple((a-b) * factor for a, b in zip(point, view["center"]))
    rows = []
    for name, point in ref["points"].items():
        if name not in model["points"]:
            raise ValueError(f"Missing model landmark {name!r}. Check LANDMARKS or --observed.")
        target = mapped(ref, point, 1)
        actual = mapped(model, model["points"][name], scale)
        dx, dy = [(a-b) * 100 / unit for a, b in zip(actual, target)]
        rows.append(dict(name=name, dx=round(dx, 3), dy=round(dy, 3), distance=round(math.hypot(dx, dy), 3)))
    other = 1-axis
    delta = 100 * (model["span"][other] * scale / ref["span"][other] - 1)
    return dict(aligned_axis=("width", "height")[axis], compared_axis=("width", "height")[other],
                span_change_percent=round(delta, 3), render_scale=scale,
                units="Point offsets are percentages of the reference's aligned span. Positive is right or down.",
                offsets=sorted(rows, key=lambda item: -item["distance"]))


def page(ref, model, result):
    # No network or external paths. Crop each view in SVG to exclude other panels.
    scale = result["render_scale"]
    sizes = [max(a, b*scale)*1.08 for a, b in zip(ref["span"], model["span"])]
    def layer(v, k, label, color):
        uri = base64.b64encode(v["path"].read_bytes()).decode("ascii")
        w, h = v["size"]
        transform = f'transform="translate({h} 0) rotate(90)"' if v.get("clockwise") else ""
        x, y, _, _ = v["bounds"]
        sw, sh = v["span"]
        dots = "".join(
            f'<circle cx="{px}" cy="{py}" r="{max(sizes)*.006/k}" fill="{color}" stroke="#121722" '
            f'stroke-width="{max(sizes)*.001/k}"><title>{escape(name)}</title></circle>'
            for name, (px, py) in v["points"].items() if name in ref["points"])
        return f"""<g id="{label}" transform="scale({k}) translate({-sw/2} {-sh/2})">
        <svg width="{sw}" height="{sh}" overflow="hidden"><g transform="translate({-x} {-y})">
        <image {transform} width="{w}" height="{h}" href="data:{v['mime']};base64,{uri}"/></g></svg>
        <g class="dots" transform="translate({-x} {-y})">{dots}</g></g>"""
    rows = "".join(f"<tr><th>{escape(p['name'])}</th><td>{p['dx']:+.2f}</td><td>{p['dy']:+.2f}</td></tr>"
                   for p in result["offsets"])
    w, h = sizes
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Reference comparison</title>
<style>body{{background:#121722;color:#f8f7f2;font:16px system-ui;margin:3vw auto;width:min(94%,960px)}}
svg#frame{{display:block;width:100%;height:60vh;background:#414851}} input[type=range]{{flex:1}}
label{{display:flex;align-items:center;gap:1em;margin:1em 0}}table{{width:100%;text-align:right}}
th:first-child{{text-align:left}}td,th{{padding:.4em;border-bottom:1px solid #435060}}</style>
<h2>Reference comparison</h2><p>Aligned by {result['aligned_axis']}. Render {result['compared_axis']}
differs by {result['span_change_percent']:+.2f}%.</p>
<svg id="frame" viewBox="{-w/2} {-h/2} {w} {h}" xmlns="http://www.w3.org/2000/svg">
{layer(ref, 1, "reference", "#ffb84c")}{layer(model, scale, "model", "#53e9ff")}</svg>
<label><span style="color:#ffb84c">Reference</span><input id="mix" type="range" min="0" max="100"
value="50" aria-label="Render opacity"><span style="color:#53e9ff">Render</span></label>
<label><input type="checkbox" checked id="marks">Show landmarks</label>
<p>{result['units']}</p><table><tr><th>Feature</th><th>X</th><th>Y</th></tr>{rows}</table>
<script>const mix=document.querySelector('#mix');
function update(){{document.querySelector('#model').style.opacity=mix.value/100;
document.querySelector('#reference').style.opacity=Math.min(1,2-mix.value/50)}}
mix.oninput=update;update();document.querySelector('#marks').onchange=e=>
document.querySelectorAll('.dots').forEach(g=>g.style.display=e.target.checked?'':'none')</script></html>"""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference", type=Path)
    cli.add_argument("render", type=Path)
    cli.add_argument("--target", type=Path, required=True, help="Reference bounds and visible points JSON")
    cli.add_argument("--observed", type=Path, help="Manual render measurements instead of sibling checks.json")
    cli.add_argument("--nose-left", action="store_true",
                     help="Rotate a nose-down top or bottom render and its points clockwise in the comparison")
    cli.add_argument("--out", type=Path, required=True, help="New local review folder")
    args = cli.parse_args()
    def load(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))
    try:
        ref = read_view(args.reference, load(args.target))
        observed = (load(args.observed) if args.observed else
                    load(args.render.with_name("checks.json"))["views"][args.render.stem])
        model = read_view(args.render, observed)
        if args.nose_left:
            model = nose_left(model)
        result = compare(ref, model)
        if args.nose_left:
            result["render_rotation_clockwise_degrees"] = 90
        html = page(ref, model, result)
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out / "overlay.html").write_text(html, encoding="utf-8")
        data = json.dumps(result, indent=2, allow_nan=False)
        (args.out / "offsets.json").write_text(data + "\n", encoding="utf-8")
        print(data)
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        cli.error(f"{exc}. Check the selected view, bounds, points and output path.")


if __name__ == "__main__":
    main()
