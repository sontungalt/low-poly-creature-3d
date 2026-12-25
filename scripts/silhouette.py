"""Compare filled projected mesh triangles to the entire reference outline in a frozen panel."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import label

STEMS = {key.lower(): key for key in ("Front", "Side", "Back", "Opposite", "Top", "Bottom", "Preview")}
STEMS.update(top_left="Top", bottom_left="Bottom")


def target(spec, root):
    """Read a full-size reference and its foreground definition. Keep holes and detached details."""
    with Image.open(root / spec["image"]) as image:
        if image.getexif().get(274, 1) != 1:
            raise ValueError("Apply EXIF rotation before measuring a reference.")
        l, t, r, b = spec["box"]
        if not (0 <= l < r <= image.width and 0 <= t < b <= image.height and min(r-l, b-t) >= 8):
            raise ValueError("Bad full-resolution reference box")
        if "mask" in spec:
            with Image.open(root / spec["mask"]) as matte:
                if matte.size != image.size:
                    raise ValueError("The mask and the source must share one pixel grid")
                pixels = np.asarray(matte.crop((l, t, r, b)).convert("L")) >= 128
        elif "background" in spec:
            color = np.array(list(bytes.fromhex(spec["background"].lstrip("#"))), dtype=float)
            threshold = spec.get("threshold", 24)
            if color.shape != (3,) or not 0 < threshold < 442:
                raise ValueError("Expected an RGB background and a positive color distance")
            px = np.asarray(image.crop((l, t, r, b)).convert("RGB"))
            pixels = np.linalg.norm(px-color, axis=-1) > threshold
            # Keep genuine separated details by default. Single connected subjects can
            # explicitly exclude disconnected neighboring labels after visual confirmation.
            groups, _ = label(pixels, np.ones((3, 3)))
            counts = np.bincount(groups.ravel())
            if spec.get("connected") is True and len(counts) > 1:
                pixels = groups == 1 + counts[1:].argmax()
            else:
                pixels &= counts[groups] >= 4
        elif "A" in image.getbands():
            pixels = np.asarray(image.crop((l, t, r, b)).getchannel("A")) >= 128
        else:
            raise ValueError("Provide a white-on-black mask, alpha or an explicit flat background")
    if not pixels.any() or pixels.all():
        raise ValueError("Empty or solid-box reference. Check foreground extraction.")
    return pixels


def compare_mask(ref, xy, faces, clockwise=False):
    """Uniformly align centers and the longest reference axis. Include every outlying pixel."""
    coords = np.asarray(xy, dtype=float)
    if clockwise:
        coords = coords[:, ::-1] * [-1, 1]
    if coords.ndim != 2 or coords.shape[1] != 2 or not np.isfinite(coords).all():
        raise ValueError("Invalid mesh projection")
    low, high = coords.min(0), coords.max(0)
    span = high-low
    if min(span) <= 0:
        raise ValueError("Zero-area model projection")
    size = np.array(ref.shape[::-1])
    axis = int(size.argmax())
    scale = size[axis] / span[axis]
    centered = (coords - (low+high)*.5) * scale
    # Maintain margins around a wider/taller model. Never clip overhang to the reference box.
    margin = np.ceil(np.maximum(0, (span*scale-size)*.5)).astype(int)+2
    width, height = map(int, size+2*margin)
    if width*height > 32_000_000:
        raise ValueError("Check panel size and camera orientation")
    x, y = margin
    expected = np.zeros((height, width), bool)
    expected[y:y+size[1], x:x+size[0]] = ref
    # Rasterize above target resolution to reduce aliasing on sharp tips.
    factor = 3 if width*height < 4_000_000 else 1
    canvas = Image.new("L", (width*factor, height*factor))
    draw = ImageDraw.Draw(canvas)
    points = np.floor((centered + size*.5 + margin)*factor).astype(int)
    for triangle in points[faces].reshape(-1, 6).tolist():
        draw.polygon(triangle, fill=255)
    model = np.asarray(canvas.resize((width, height), Image.Resampling.BOX)) >= 128
    both = np.count_nonzero(model & expected)
    union = np.count_nonzero(model | expected)
    # Dark backdrop, orange missing, blue excess, white overlap.
    colors = np.array([[17, 25, 38], [255, 145, 40], [32, 172, 255], [231, 236, 242]], dtype=np.uint8)
    overlay = Image.fromarray(colors[expected.astype(np.uint8) + 2*model.astype(np.uint8)])
    return dict(iou=both/union, intersection=both, union=union,
                width_delta_percent=100*(span[0]*scale/size[0]-1),
                height_delta_percent=100*(span[1]*scale/size[1]-1)), overlay


def thumbnails(stem, xy, faces, out):
    """Show every projected silhouette, including inferred views without counterparts."""
    points = xy - xy.min(axis=0)
    span = points.max(axis=0)
    if not np.isfinite(span).all() or min(span) <= 0:
        raise ValueError(f"Invalid {stem} projection")
    points = np.rint((points - span/2) * (484 / max(span)) + 256).astype(int)
    outline = Image.new("L", (512, 512), 255)
    draw = ImageDraw.Draw(outline)
    for triangle in points[faces].reshape(-1, 6).tolist():
        draw.polygon(triangle, fill=0)
    for size in (64, 128):
        outline.resize((size, size), Image.Resampling.LANCZOS).save(out / f"{stem}-{size}.png")


def mirrored(first, second, vertical=False):
    """Opposite orthographic cameras must draw mirrored outlines. Score how well two panels do."""
    size, boards = 400, []
    for pixels in (first, second[::-1] if vertical else second[:, ::-1]):
        ys, xs = np.nonzero(pixels)
        tight = Image.fromarray(pixels[ys.min():ys.max()+1, xs.min():xs.max()+1])
        ratio = size / max(tight.size)
        tight = tight.resize([max(1, round(n*ratio)) for n in tight.size])
        board = Image.new("1", (size, size))
        board.paste(tight, ((size-tight.width)//2, (size-tight.height)//2))
        boards.append(np.asarray(board))
    return np.count_nonzero(boards[0] & boards[1]) / np.count_nonzero(boards[0] | boards[1])


def measure(view, spec, root, projections, out):
    stem = STEMS[view]
    ref = target(spec, root)
    metrics, overlay = compare_mask(ref, projections[stem], projections["faces"], view.endswith("_left"))
    overlay.save(out / (view + "-overlap.png"))
    return metrics
