"""Mode-aware checks, reusable geometry evidence and compact review handoff."""
import json
from pathlib import Path
import time

from build_cache import key, publish, restore
from contact import build_sheet
from quality import compact, evaluate, preflight, read, validate

# Hero preview width, draft atlas, default final atlas, repair budget.
MODES = {"turbo": (512, 512, 2048, 1), "balanced": (640, 768, 2048, 2),
         "ultra": (768, 1024, 4096, 4)}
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
        self.plan_key = key(self.plan, *sorted(paths))
        shape = key(self.plan_key, g["verts"], g["faces"], g["components"],
                    *(ROOT / f for f in ("quality.py", "silhouette.py", "fit.py", "workflow.py")))
        names = ["outline.json"] + [view+"-overlap.png" for view in self.plan["views"]
                                   if STEMS[view] != "Preview"]
        if restore(self.cache, "outline", shape, self.out, names):
            self.info["cache_hits"].append("outline")
            report = read(self.out / "outline.json")
        else:
            report = preflight(g, self.plan_path, self.out)
            publish(self.cache, "outline", shape, self.out, names)
        if targets:
            measurements = read(targets)
            (self.out / "pins").mkdir()
            pins = compare(g, recipe, measurements, self.out / "pins")
            (self.out / "fit.json").write_text(json.dumps(pins, indent=2))
            for view, check in pins.items():
                misses = sum(not pin["ok"] for pin in check["pins"])
                if misses:
                    report["failures"].append(f"{view}: {misses} missed pins")
        self.info.update(iou=json.loads(compact(report))["iou"], triangles=report["triangles"],
                         failures=report["failures"], deferred=report["deferred"])
        if self.stage == "final" and not self.plan["views"]:
            report["failures"].append("No measurable reference")
        self.mark("preflight")
        if report["failures"] or self.stage == "outline":
            build_sheet(self.out, self.out)
            self.finish("fix_geometry" if report["failures"] else "inspect_outline")
            return False
        return True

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
        self.info["seconds"] = round(time.perf_counter()-self.start, 4)
        self.info["next"] = next_step
        self.info["plan_key"] = self.plan_key
        history = self.cache / "history.jsonl"
        if self.info["failures"] and history.is_file():
            previous = []
            with history.open(encoding="utf-8") as stream:
                for line in stream:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if row.get("plan_key") == self.plan_key:
                        if row["failures"]:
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
                 if k in ("status", "seconds", "next", "failures", "iou", "cache_hits",
                          "pending", "device", "fallback_from", "review_ready") and v != []}
        print(json.dumps(short, separators=(",", ":")))
