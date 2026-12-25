"""Check a candidate against a frozen plan and independent reviews. Only PASS exits zero."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import re
from pathlib import Path
from statistics import median
import sys

import numpy as np
from PIL import Image

from silhouette import measure, thumbnails, STEMS

DEFAULT_TRIANGLE_LIMIT = 9000
MAX_TRIANGLE_LIMIT = 20000
# Front and side decide the shape. Other panels may disagree with them slightly. Bottom only warns.
OUTLINE_GATE = {"back": .85, "top": .85, "top_left": .85, "bottom": None, "bottom_left": None}
SMOOTH_GROUPS = ("Eye", "Iris", "Pupil", "Glint")
WEIGHTS = dict(V1=3, V2=2, V3=2, V4=2, V5=2, V6=1, V7=1, V8=1, V9=1)
INSPECTIONS = ("masks_and_cameras", "silhouette_and_gaps", "face_and_eyes", "mouth_and_contacts",
               "underside_and_sides", "color_and_studs", "mesh_uv_and_scale", "delivery")
RENDERS = ("Preview", "Front", "Side", "Opposite", "Back", "Top", "Bottom", "Neutral", "FaceFront", "Face")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def text(value):
    return isinstance(value, str) and bool(value.strip())


def triangle_limit(plan):
    limit = plan.get("triangle_limit", DEFAULT_TRIANGLE_LIMIT)
    if type(limit) is not int or limit <= 0:
        raise ValueError("triangle_limit must be a positive integer")
    return min(MAX_TRIANGLE_LIMIT, limit)


def budget(checks, plan, components=()):
    failures = []
    for label, count in plan.get("part_counts", {}).items():
        actual = checks.get("part_counts", {}).get(label, 0)
        if actual != count:
            failures.append(f"{label}: expected {count} components, observed {actual}")
    cap = triangle_limit(plan)
    count = checks.get("triangles")
    if type(count) is not int or count <= 0:
        failures.append("Expected a positive integer triangle count")
    elif count > cap:
        message = f"{count} triangles exceed {cap} by {count - cap}"
        costs = Counter()
        for name, _, _, _, size in components:
            costs[name] += size
        if costs:
            message += ". Largest parts " + ", ".join(f"{k} {n}" for k, n in costs.most_common(3))
        failures.append(message)
    return failures


def outline(view, iou):
    """Return (failure, warning) for one measured outline."""
    gate = OUTLINE_GATE.get(view, .90)
    if gate is None:
        return None, f"{view} outline {iou:.4f} (warning only)" if iou < .85 else None
    return (f"{view} overlap {iou:.4f} below {gate:.2f}" if iou < gate else None), None


def finish(g, plan):
    """The recipe must shade its surfaces the way the sheet was drawn."""
    wanted = plan.get("finish")
    if not wanted:
        return []
    allowed = set(plan.get("smooth_groups", SMOOTH_GROUPS))
    smooth = np.asarray(g["issmooth"], dtype=bool)
    names = np.array([re.sub(r"\.[LR]$", "", n) for n in g["groups"]])
    counted = ~np.isin(names, list(allowed))
    if wanted == "faceted":
        wrong = sorted(set(names[smooth & counted]))
        return [f"Finish is faceted but these groups are smooth: {', '.join(wrong)}"] if wrong else []
    share = smooth[counted].mean() if counted.any() else 1
    return [f"Finish is smooth but only {share:.0%} of the faces are"] if share < .5 else []


def geometry(checks, plan):
    failures = budget(checks, plan)
    for key in ("bad_edges", "degenerate_faces", "loose_vertices", "self_intersections",
                "inward_shells", "inspect_shells"):
        if key not in checks or checks[key] not in (0, []):
            failures.append(f"{key}: {checks.get(key, 'missing')}")
    if checks.get("contact_islands") != [checks.get("pieces")] or not checks.get("pieces"):
        failures.append(f"Unseated pieces: contact islands {checks.get('contact_islands')}")
    if checks.get("draft") is not False or checks.get("clay") is not False:
        failures.append("Only a final bake can pass")
    for key, value in (("uv_layers", 1), ("uv_in_bounds", True), ("material_count", 1), ("scale_applied", True)):
        if checks.get(key) != value:
            failures.append(f"Expected {key} = {value}")
    bake = checks.get("bake", {})
    if len(checks.get("packed_images", [])) < 4 or not bake.get("covered_pixels"):
        failures.append("Missing packed maps or empty bake")
    if plan.get("texture_size") and bake.get("size") != plan["texture_size"]:
        failures.append("Texture size mismatch")
    if plan["studs"] != (bake.get("stud_bevel_pixels", 0) > 0):
        failures.append("Stud bake differs from plan")
    if plan.get("glb") and checks.get("glb_rest_pose_reimport") is not True:
        failures.append("Missing GLB reimport")
    if (plan.get("rig") or plan.get("actions")) and not checks.get("blender_bones"):
        failures.append("Rig missing")
    for name in plan.get("actions", []):
        if name not in checks.get("actions", {}):
            failures.append(f"Missing action {name}")
    return failures


def rubric(studio):
    return {k: w for k, w in WEIGHTS.items() if k != "V9" or studio}


def grade(review, plan, token):
    if review.get("evidence_id") != token:
        raise ValueError("Stale review. Collect new observations and blind grades for this candidate.")
    if review.get("features") != plan["features"]:
        raise ValueError("Observed feature counts or attributes differ from the plan")
    for key in INSPECTIONS:
        row = review["inspections"][key]
        if row.get("pass") is not True or not text(row.get("evidence")):
            raise ValueError(f"Resolve or document {key}")
    judges = review["reviews"]
    if len(judges) != 3 or any(not text(j.get("reviewer")) for j in judges):
        raise ValueError("Three independent blind reviewers required")
    if len({j["reviewer"].strip().casefold() for j in judges}) != 3:
        raise ValueError("Duplicate reviewer")
    weights = rubric(plan.get("studio"))
    medians = {}
    for key in weights:
        pts = [j["scores"][key] for j in judges]
        if any(type(v) is not int or v not in (0, 1, 2) for v in pts):
            raise ValueError(f"Missing or invalid grade for {key}")
        if any(not text(j["evidence"].get(key)) for j in judges):
            raise ValueError(f"Missing reviewer evidence for {key}")
        if max(pts)-min(pts) == 2 and not text(review.get("rechecks", {}).get(key)):
            raise ValueError(f"Reinspect disputed criterion {key} and record evidence")
        medians[key] = median(pts)
    score = 5 * sum(weights[k]*v for k, v in medians.items()) / sum(weights.values())
    return score, medians


def template(plan, token):
    keys = rubric(plan.get("studio"))
    return dict(evidence_id=token, features=dict.fromkeys(plan["features"]),
                inspections={k: {"pass": False, "evidence": ""} for k in INSPECTIONS},
                reviews=[dict(reviewer="", scores=dict.fromkeys(keys), evidence=dict.fromkeys(keys, ""))
                         for _ in range(3)], rechecks={})


def validate(plan):
    triangle_limit(plan)
    if not isinstance(plan["views"], dict) or not plan["views"].keys() <= STEMS.keys():
        raise ValueError(f"List every governing view using {list(STEMS)}")
    if not isinstance(plan["features"], dict) or not plan["features"]:
        raise ValueError("Record the subject's distinguishing features before building")
    for k, value in plan["features"].items():
        if not text(k) or not (type(value) is int and value >= 0 or text(value)):
            raise ValueError("Features need a name and an exact count or description")
    if type(plan["studs"]) is not bool or not text(plan["brief"]):
        raise ValueError("Supply the brief and a boolean studs flag")
    if not isinstance(plan.get("actions", []), list):
        raise ValueError("List actions by name")
    if any(not text(k) or type(v) is not int or v < 0 for k, v in plan.get("part_counts", {}).items()):
        raise ValueError("Use exact component labels and nonnegative integer counts")
    if plan.get("finish") not in (None, "faceted", "smooth"):
        raise ValueError("finish must be faceted or smooth")
    if "parts" in plan:
        from regions import validate as check_parts
        check_parts(plan["parts"])
    if "exploded" in plan:
        from exploded import validate as check_exploded
        check_exploded(plan["exploded"])
    for key in ("studio", "rig", "glb"):
        if key in plan and type(plan[key]) is not bool:
            raise ValueError(f"{key} must be true or false")


def compact(report):
    """Keep raw measurements and review evidence on disk."""
    summary = {"status": report["status"],
               "iou": {k: round(v["iou"], 5) for k, v in report["views"].items()}}
    for key in ("failures", "warnings", "pending", "inspect", "deferred", "visual_score"):
        if report.get(key) or (key == "visual_score" and report.get(key) is not None):
            summary[key] = report[key]
    return json.dumps(summary, separators=(",", ":"), allow_nan=False)


def preflight(g, plan_path, out):
    """Rest geometry only. The actual render cameras still decide final quality."""
    from fit import VIEWS
    plan = read(plan_path)
    validate(plan)
    verts = np.asarray(g["verts"], dtype=float)
    projections = {"faces": np.asarray(g["faces"], dtype=np.int32)}
    counts = Counter(part[0] for part in g["components"])
    failures = budget(dict(triangles=len(g["faces"]), part_counts=counts), plan, g["components"]) + finish(g, plan)
    metrics, deferred, warnings = {}, [], []
    for key, spec in plan["views"].items():
        stem = STEMS[key]
        if stem == "Preview":
            deferred.append(key)
            continue
        # measure() rotates wide plan views after projection, exactly once.
        projections[stem] = verts @ np.asarray(VIEWS[stem.lower()][:2]).T
        value = measure(key, spec, plan_path.parent, projections, out)
        metrics[key] = value
        bad, note = outline(key, value["iou"])
        failures += [bad] if bad else []
        warnings += [note] if note else []
    if "parts" in plan:
        import regions
        inside = regions.compare(g, plan["parts"], {k: plan["views"][k] for k in metrics}, plan_path.parent, out,
                                 lambda view: OUTLINE_GATE.get(view, .90) is not None)
        inside.update(parts=plan["parts"], triangles=len(g["faces"]))
        (out / "regions.json").write_text(json.dumps(inside, indent=2)+"\n", encoding="utf-8")
        failures += inside["failures"]
        warnings += inside["warnings"]
    elif metrics:
        warnings.append("No part map. Nothing inside the outline was measured.")
    if "exploded" in plan:
        import exploded
        apart = exploded.compare(g, plan["exploded"], plan_path.parent, out)
        apart.update(exploded=plan["exploded"], triangles=len(g["faces"]))
        (out / "exploded.json").write_text(json.dumps(apart, indent=2)+"\n", encoding="utf-8")
        failures += apart["failures"]
        warnings += apart["warnings"]
    report = dict(status="OUTLINE_ONLY", views=metrics, deferred=deferred, warnings=warnings,
                  triangles=len(g["faces"]), triangle_limit=triangle_limit(plan), failures=failures)
    (out / "outline.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    return report


def evaluate(build, plan_path, out, review=None):
    plan = read(plan_path)
    validate(plan)
    root = plan_path.parent
    checks = read(build / "checks.json")
    name = checks["name"]
    if not text(name) or Path(name).name != name:
        raise ValueError("Invalid build name")
    failures = geometry(checks, plan)
    technical = bool(failures)
    pending, warnings = [], []
    if not plan["views"]:
        pending.append("No measurable reference. Supply the original or an approved turnaround.")
    token = sha256()
    files = [plan_path, build / "checks.json", build / "projections.npz", build / (name+".blend")]
    if plan.get("glb") or (build / (name+".glb")).exists():
        files.append(build / (name+".glb"))
        if checks.get("glb_rest_pose_reimport") is not True:
            failures.append("Unverified GLB")
    files.extend(root / path for path in plan.get("sources", []))
    if "fit_file" in plan:
        fit, source, results = root / plan["fit_file"], build / "pins/source.json", build / "pins/fit.json"
        files.extend([fit, source, results])
        if all(p.is_file() for p in (fit, source, results)):
            expected, measured = read(fit), read(results)
            if expected != read(source) or expected.keys() != measured.keys():
                failures.append("Landmarks changed since the build")
            else:
                for view, spec in expected.items():
                    pins = measured[view]["pins"]
                    if [p["pin"] for p in pins] != spec.get("pins", []) or not all(p["ok"] for p in pins):
                        failures.append(f"{view}: unverified landmarks")
    for key, record, label in (("parts", "regions.json", "Region check"), ("exploded", "exploded.json", "Part check")):
        if key not in plan:
            continue
        files.extend([root / plan[key]["image"], build / record])
        if (build / record).is_file():
            inside = read(build / record)
            if inside.get(key) != plan[key] or inside.get("triangles") != checks.get("triangles"):
                failures.append(f"{label} belongs to another model or drawing")
            failures += inside["failures"]
            warnings += inside["warnings"]
    for spec in plan["views"].values():
        files.append(root / spec["image"])
        if "mask" in spec:
            files.append(root / spec["mask"])
    for stem in RENDERS:
        path = build / (stem + ".png")
        files.append(path)
        if path.is_file():
            with Image.open(path) as pic:
                pic.verify()
    for path in dict.fromkeys(files):
        if not path.is_file() or not path.stat().st_size:
            pending.append(f"Missing {path.name}")
        else:
            token.update(sha256(path.read_bytes()).digest())
    identity = token.hexdigest()
    metrics = {}
    if (build / "projections.npz").is_file():
        with np.load(build / "projections.npz", allow_pickle=False) as bundle:
            faces = bundle["faces"]
            if len(faces) != checks["triangles"]:
                failures.append("Projection triangle count differs from checks.json")
            for stem in sorted(set(STEMS.values())):
                if stem not in bundle:
                    pending.append(f"Missing projection for {stem}")
                    continue
                thumbnails(stem, bundle[stem], faces, out)
            for key, spec in plan["views"].items():
                if STEMS[key] not in bundle:
                    continue
                result = measure(key, spec, root, bundle, out)
                metrics[key] = result
                bad, note = outline(key, result["iou"])
                failures += [bad] if bad else []
                warnings += [note] if note else []
    score, medians = None, {}
    if review:
        try:
            score, medians = grade(read(review), plan, identity)
        except (KeyError, ValueError, TypeError, AttributeError) as error:
            pending.append(f"Review incomplete or failed: {error}")
    else:
        pending.append("Independent review required")
    if score is not None and score < 8.5:
        failures.append("Weighted score below 8.5")
    passed = not failures and not pending and score is not None
    result = dict(status="PASS" if passed else "DRAFT", evidence_id=identity, views=metrics,
                  visual_score=score, medians=medians, failures=failures, warnings=warnings, pending=pending)
    if technical:
        result["technical_cap"] = 5.0
    for key in ("overdraw_pixels", "subpixel_triangles"):
        if checks.get("bake", {}).get(key):
            result.setdefault("inspect", {})[key] = checks["bake"][key]
    for filename, data in (("quality.json", result), ("review-template.json", template(plan, identity))):
        (out / filename).write_text(json.dumps(data, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("plan", type=Path, help="Frozen subject, references and required views")
    parser.add_argument("--quiet", action="store_true", help="Print only scores and outstanding issues")
    parser.add_argument("--review", type=Path, help="Completed review for this exact candidate")
    parser.add_argument("--out", type=Path, required=True, help="New evidence directory")
    args = parser.parse_args()
    try:
        args.out.mkdir(parents=True, exist_ok=False)
        report = evaluate(args.build, args.plan, args.out, args.review)
    except (KeyError, TypeError, AttributeError, ValueError, OSError, IndexError) as exc:
        parser.error(f"DRAFT. Check inputs: {exc}")
    print(compact(report) if args.quiet else json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
