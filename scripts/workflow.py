"""Mode-aware checks, reusable geometry evidence and compact review handoff."""
import json
from pathlib import Path
import time

import numpy as np
import PIL
import scipy

from build_cache import key, publish, restore
from contact import build_sheet, sheet
from metrics import image_tokens
from quality import compact, evaluate, preflight, read, validate

# Hero preview width, draft atlas, default final atlas, repair budget.
MODES = {"turbo": (512, 512, 2048, 1), "balanced": (640, 768, 2048, 2),
         "ultra": (768, 1024, 4096, 4)}
BAKES = 3  # full bakes per creature before stopping to report
ROOT = Path(__file__).resolve().parent


class Run:
    def __init__(self, args, out, start):
        self.out = out
        self.start = start
        self.cache = (args.cache or out.parent / ".creature-cache").expanduser().resolve()
        self.mode = args.mode
        self.plan_path = args.plan.expanduser().resolve(strict=True)
        self.plan = read(self.plan_path)
        validate(self.plan)
        self.preview, self.atlas, default, self.budget = MODES[self.mode]
        self.atlas = self.atlas if args.draft else self.plan.get("texture_size", default)
        if not args.clay and not args.outline and self.atlas not in (512, 768, 1024, 2048, 4096):
            raise ValueError("Choose an atlas size of 512, 768, 1024, 2048 or 4096")
        self.stage = ("outline" if args.outline else "clay" if args.clay
                      else "draft" if args.draft else "final")
        self.info = dict(mode=self.mode, stage=self.stage, repair_budget=self.budget,
                         timings={}, cache_hits=[], status="DRAFT", review_ready=False)
        self.last = start
        self.bakes = args.bakes

    def mark(self, label):
        now = time.perf_counter()
        self.info["timings"][label] = round(now-self.last, 4)
        self.last = now

    def check(self, g, recipe, targets):
        from silhouette import STEMS
        from fit import compare
        paths = {self.plan_path.parent / spec[k] for spec in self.plan["views"].values()
                 for k in ("image", "mask") if k in spec}
        paths.update(self.plan_path.parent / p for p in self.plan.get("sources", []))
        if "parts" in self.plan:
            paths.add(self.plan_path.parent / self.plan["parts"]["image"])
        if "exploded" in self.plan:
            paths.add(self.plan_path.parent / self.plan["exploded"]["image"])
        if "fit_file" in self.plan:
            linked = (self.plan_path.parent / self.plan["fit_file"]).resolve(strict=True)
            if targets and targets.resolve() != linked:
                raise ValueError("Use the pin file linked by the frozen plan")
            targets = linked
            paths.add(linked)
        self.plan_key = key(self.plan, *sorted(paths))
        shape = key(self.plan_key, np.__version__, scipy.__version__, PIL.__version__,
                    g["verts"], g["faces"], g["components"], g["groups"], g["mats"], g["issmooth"],
                    *(ROOT / f for f in ("exploded.py", "regions.py", "quality.py", "silhouette.py", "fit.py", "workflow.py")))
        names = ["outline.json"] + [view+"-overlap.png" for view in self.plan["views"]
                                   if STEMS[view] != "Preview"]
        if "parts" in self.plan:
            names += ["regions.json"] + [view+"-regions.png" for view in self.plan["views"]
                                         if STEMS[view] != "Preview"]
        if "exploded" in self.plan:
            names += ["exploded.json", "exploded-overlay.png"] + [f"part-{part}-{view}.png" for part, row in self.plan["exploded"]["parts"].items()
                                          for view in row["views"]]
        if restore(self.cache, "outline", shape, self.out, names):
            self.info["cache_hits"].append("outline")
            report = read(self.out / "outline.json")
        else:
            report = preflight(g, self.plan_path, self.out)
            if all((self.out / name).is_file() for name in names):  # Unbuilt parts leave no overlay.
                publish(self.cache, "outline", shape, self.out, names)
        measurements = {}
        if targets:
            measurements = read(targets)
            from fit import VIEWS
            if not isinstance(measurements, dict) or not measurements or not measurements.keys() <= VIEWS.keys():
                raise ValueError("Choose supported pin views from fit.py")
            if "fit_file" in self.plan and set(measurements) != set(report["views"]):
                raise ValueError("Keep the measured views in the linked fit file")
        if self.stage == "outline":
            # Fill missing camera previews only. A box alone never certifies any landmark.
            for view in report["views"]:
                measurements.setdefault(view, {"box": self.plan["views"][view]["box"]})
        if measurements:
            folder = self.out / "pins"
            folder.mkdir()
            token = key(shape, measurements, g["groups"], g["mats"], recipe.get("PALETTE", {}),
                        ROOT / "bake.py")
            files = ["fit.json"] + [view + ".png" for view in measurements]
            if restore(self.cache, "pins", token, folder, files):
                self.info["cache_hits"].append("pins")
                pins = read(folder / "fit.json")
            else:
                pins = compare(g, recipe, measurements, folder)
                (folder / "fit.json").write_text(json.dumps(pins, indent=2))
                publish(self.cache, "pins", token, folder, files)
            if "fit_file" in self.plan:
                (folder / "source.json").write_text(json.dumps(measurements, sort_keys=True))
            for view, check in pins.items():
                misses = sum(not pin["ok"] for pin in check["pins"])
                if misses:
                    report["failures"].append(f"{view}: {misses} missed pins")
        self.info.update(iou=json.loads(compact(report))["iou"], triangles=report["triangles"],
                         failures=report["failures"], warnings=report["warnings"],
                         deferred=report["deferred"])
        if self.stage == "final":
            if not self.plan["views"]:
                report["failures"].append("No measurable reference")
            if recipe.get("REVIEW_FOCUS") is None:
                report["failures"].append("Set REVIEW_FOCUS for the two head close-ups")
            if (self.plan.get("rig") or self.plan.get("actions")) and not g["bones"]:
                report["failures"].append("Rig missing")
        self.mark("preflight")
        if report["failures"] or self.stage == "outline":
            if self.stage == "outline" and report["views"]:
                panels = []
                for view, result in report["views"].items():
                    panels.append((view + " / flat", self.out / "pins" / (view + ".png")))
                    panels.append((f"{view} / IoU {result['iou']:.3f}", self.out / (view + "-overlap.png")))
                    if "parts" in self.plan:
                        panels.append((f"{view} / parts: sheet, model", self.out / (view + "-regions.png")))
                sheet(panels, self.out / "overlays.png", columns=6 if "parts" in self.plan else 4, size=240)
            else:
                build_sheet(self.out, self.out)
            self.finish("fix_geometry" if report["failures"] else "inspect_outline")
            return False
        if self.stage == "final":
            used = sum(row.get("stage") == "final" and "bake" in row.get("timings", {}) for row in self.history())
            if used >= self.bakes:
                self.info["failures"].append(f"{used} full bakes used, limit {self.bakes}. "
                                             "Keep the best DRAFT and report before raising --bakes.")
                self.finish("stop_and_report")
                return False
        return True

    def history(self):
        path, rows = self.cache / "history.jsonl", []
        if path.is_file():
            with path.open(encoding="utf-8") as stream:
                for line in stream:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(row, dict):
                        rows.append(row)
        return rows

    def verify(self):
        if self.stage != "final":
            build_sheet(self.out)
            self.finish("inspect_" + self.stage)
            return
        evidence = self.out / "evidence"
        evidence.mkdir()
        report = evaluate(self.out, self.plan_path, evidence)
        build_sheet(self.out, evidence)
        self.info.update(json.loads(compact(report)))
        self.mark("verification")
        ready = not report["failures"] and report["pending"] == ["Independent review required"]
        self.info["review_ready"] = ready
        if ready:
            # Blind reviewers get the same evidence and rubric, never another judge's vote.
            packet = dict(evidence_id=report["evidence_id"],
                          plan=str(self.plan_path), candidate=str(self.out),
                          rubric=str(ROOT.parent / "references" / "quality.md"),
                          instructions="Inspect originals, renders and overlays. Give one short observation per criterion.",
                          ballot=read(evidence / "review-template.json")["reviews"][0])
            (evidence / "blind.json").write_text(json.dumps(packet, indent=2))
        self.finish("inspect_then_review" if ready else "fix_candidate")

    def finish(self, next_step):
        contacts = [p for p in (self.out / "contact.png", self.out / "overlays.png",
                                self.out / "evidence" / "overlays.png") if p.is_file()]
        self.info["estimated_sheet_tokens"] = image_tokens(contacts)
        self.info["seconds"] = round(time.perf_counter()-self.start, 4)
        self.info["next"] = next_step
        self.info["plan_key"] = self.plan_key
        history = self.cache / "history.jsonl"
        if self.info["failures"] and next_step != "stop_and_report":
            previous = []
            for row in self.history():
                if row.get("plan_key") == self.plan_key and "iou" in row:
                    if row.get("failures"):
                        previous.append(row)
                    else:
                        previous.clear()
            if previous and (previous[-1]["iou"] == self.info["iou"]
                             or len(previous) >= self.budget):
                self.info["next"] = "inspect_blockers_before_retry"
        (self.out / "run.json").write_text(json.dumps(self.info, indent=2))
        with history.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(self.info, separators=(",", ":")) + "\n")
        short = {k: v for k, v in self.info.items()
                 if k in ("status", "seconds", "next", "failures", "warnings", "iou", "cache_hits",
                          "pending", "device", "fallback_from", "review_ready", "triangles") and v != []}
        print(json.dumps(short, separators=(",", ":")))
