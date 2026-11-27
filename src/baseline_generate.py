"""Generate plain-language image-generator baseline floor plans for 15 briefs."""

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.generate import _load_dotenv, load_brief

_load_dotenv()

# 5 briefs per typology (15 total)
BASELINE_BRIEF_IDS = [
    "housing_01", "housing_02", "housing_03", "housing_04", "housing_05",
    "museum_01", "museum_02", "museum_03", "museum_04", "museum_05",
    "mall_01", "mall_02", "mall_03", "mall_04", "mall_05",
]

DEFAULT_IMAGE_MODEL = "gpt-image-1.5"
BASELINE_DIR = ROOT_DIR / "baseline"
IMAGES_DIR = BASELINE_DIR / "images"
MANIFEST_JSON = BASELINE_DIR / "manifest.json"
MANIFEST_CSV = BASELINE_DIR / "manifest.csv"

RUBRIC_CRITERIA = [
    "scale_plausibility",
    "wall_continuity",
    "door_circulation_logic",
    "room_labels_readable_correct",
    "required_adjacencies_satisfied",
]

OBJECTIVE_CHECKLIST = [
    "obj_dims_add_up",
    "obj_no_unlabeled_rooms",
    "obj_doors_shown",
    "obj_visible_entrance",
    "obj_required_rooms_present",
]


def build_image_prompt(brief: dict) -> str:
    """Build a plain-language architectural floor-plan prompt from a brief."""
    w = brief["plot"]["width"]
    h = brief["plot"]["height"]
    typology = brief["typology"]
    title = brief["title"]
    req_parts = [f"{r['min_count']} {r['type'].replace('_', ' ')}" for r in brief["required_rooms"]]
    req_text = ", ".join(req_parts)
    constraints_text = "; ".join(brief.get("constraints", []))

    return (
        f"2D top-down architectural floor plan blueprint for a {typology} ({title}) "
        f"on a {w}m x {h}m rectangular plot. Clean technical CAD drawing style, "
        f"white background, crisp black walls, clear doorway gaps connecting rooms, "
        f"windows on exterior walls, and readable uppercase room labels with approximate dimensions. "
        f"Must include at least: {req_text}. "
        f"Layout requirements: {constraints_text}. "
        f"Orthographic top-down plan view only, no 3D perspective, no furniture clutter."
    )


def _generate_openai_image(prompt: str, model_name: str) -> bytes:
    """Call OpenAI Images API and return PNG bytes."""
    from openai import OpenAI

    client = OpenAI()
    resp = client.images.generate(
        model=model_name,
        prompt=prompt,
        size="1024x1024",
    )
    item = resp.data[0]
    if getattr(item, "b64_json", None):
        return base64.b64decode(item.b64_json)
    if getattr(item, "url", None):
        with urllib.request.urlopen(item.url, timeout=60) as r:
            return r.read()
    raise RuntimeError("Image response contained neither b64_json nor url.")


def generate_one(
    brief_id: str,
    *,
    model_name: str = DEFAULT_IMAGE_MODEL,
    dry_run: bool = False,
) -> dict:
    """Generate and save a single baseline image with prompt metadata."""
    brief = load_brief(brief_id)
    prompt = build_image_prompt(brief)
    out_img = IMAGES_DIR / f"{model_name}_{brief_id}.png"
    timestamp_utc = datetime.now(timezone.utc).isoformat()

    if dry_run:
        return {
            "tool": model_name,
            "brief_id": brief_id,
            "typology": brief["typology"],
            "title": brief["title"],
            "prompt": prompt,
            "image_path": str(out_img.relative_to(ROOT_DIR)),
            "timestamp_utc": timestamp_utc,
            "elapsed_s": 0.0,
            "status": "dry_run",
            "error": "",
        }

    print(f"[baseline] Generating {model_name} | {brief_id}...", flush=True)
    t0 = time.time()
    try:
        img_bytes = _generate_openai_image(prompt, model_name)
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        out_img.write_bytes(img_bytes)
        elapsed = round(time.time() - t0, 2)
        print(f"  OK {brief_id} saved ({len(img_bytes) // 1024} KB, {elapsed}s)", flush=True)
        return {
            "tool": model_name,
            "brief_id": brief_id,
            "typology": brief["typology"],
            "title": brief["title"],
            "prompt": prompt,
            "image_path": str(out_img.relative_to(ROOT_DIR)).replace("\\", "/"),
            "timestamp_utc": timestamp_utc,
            "elapsed_s": elapsed,
            "status": "ok",
            "error": "",
        }
    except Exception as exc:
        elapsed = round(time.time() - t0, 2)
        print(f"  FAIL {brief_id}: {exc}", flush=True)
        return {
            "tool": model_name,
            "brief_id": brief_id,
            "typology": brief["typology"],
            "title": brief["title"],
            "prompt": prompt,
            "image_path": str(out_img.relative_to(ROOT_DIR)).replace("\\", "/"),
            "timestamp_utc": timestamp_utc,
            "elapsed_s": elapsed,
            "status": "error",
            "error": str(exc),
        }


def init_scorer_templates(records: list[dict], *, overwrite: bool = False) -> None:
    """Create blank independent scoring CSVs for Scorer 1 (Her) and Scorer 2 (Ruzina)."""
    fieldnames = [
        "brief_id", "typology", "tool", "image_path", "scorer",
        *RUBRIC_CRITERIA, *OBJECTIVE_CHECKLIST, "notes",
    ]
    for scorer_name, filename in [("her", "scores_scorer1.csv"), ("ruzina", "scores_scorer2.csv")]:
        path = BASELINE_DIR / filename
        if path.exists() and not overwrite:
            # Only initialize if file has 0 data rows
            with open(path, "r", encoding="utf-8") as f:
                existing = list(csv.DictReader(f))
            if existing:
                continue
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for rec in records:
                row = {
                    "brief_id": rec["brief_id"],
                    "typology": rec["typology"],
                    "tool": rec["tool"],
                    "image_path": rec["image_path"],
                    "scorer": scorer_name,
                    "notes": "",
                }
                for crit in RUBRIC_CRITERIA + OBJECTIVE_CHECKLIST:
                    row[crit] = ""
                writer.writerow(row)


def run_baseline_generation(
    *,
    model_name: str = DEFAULT_IMAGE_MODEL,
    brief_ids: list[str] | None = None,
    resume: bool = True,
    dry_run: bool = False,
    workers: int = 3,
) -> list[dict]:
    """Generate baseline images for the 15-brief subset and save manifest + scorer templates."""
    targets = brief_ids or BASELINE_BRIEF_IDS
    existing_by_id: dict[str, dict] = {}
    if MANIFEST_JSON.exists():
        try:
            for item in json.loads(MANIFEST_JSON.read_text(encoding="utf-8")):
                existing_by_id[item["brief_id"]] = item
        except Exception:
            pass

    results_map: dict[str, dict] = dict(existing_by_id)
    todo: list[str] = []
    for bid in targets:
        img_path = IMAGES_DIR / f"{model_name}_{bid}.png"
        if resume and not dry_run and img_path.exists() and img_path.stat().st_size > 0 and bid in existing_by_id:
            print(f"[resume] skipping {bid} (already exists)", flush=True)
            continue
        todo.append(bid)

    if todo:
        if dry_run or workers <= 1:
            for bid in todo:
                rec = generate_one(bid, model_name=model_name, dry_run=dry_run)
                results_map[bid] = rec
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futs = {pool.submit(generate_one, bid, model_name=model_name): bid for bid in todo}
                for fut in as_completed(futs):
                    rec = fut.result()
                    results_map[rec["brief_id"]] = rec

    ordered = [results_map[bid] for bid in targets if bid in results_map]

    if not dry_run:
        BASELINE_DIR.mkdir(parents=True, exist_ok=True)
        MANIFEST_JSON.write_text(json.dumps(ordered, indent=2), encoding="utf-8")
        fieldnames = [
            "brief_id", "typology", "title", "tool", "image_path",
            "timestamp_utc", "elapsed_s", "status", "prompt", "error",
        ]
        with open(MANIFEST_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(ordered)
        init_scorer_templates(ordered)

    return ordered


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate Phase 4 image-generator baseline")
    parser.add_argument("--model", default=DEFAULT_IMAGE_MODEL, help="OpenAI image model name")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of briefs")
    parser.add_argument("--workers", type=int, default=3, help="Concurrent image API calls")
    parser.add_argument("--no-resume", action="store_true", help="Regenerate existing images")
    parser.add_argument("--dry-run", action="store_true", help="Print prompts without API calls")
    args = parser.parse_args()

    selected = BASELINE_BRIEF_IDS[: args.limit] if args.limit else BASELINE_BRIEF_IDS
    recs = run_baseline_generation(
        model_name=args.model,
        brief_ids=selected,
        resume=not args.no_resume,
        dry_run=args.dry_run,
        workers=args.workers,
    )
    if args.dry_run:
        for r in recs:
            print(f"[dry-run] {r['brief_id']} ({r['typology']}): {r['prompt'][:100]}...")
    else:
        ok = sum(1 for r in recs if r["status"] == "ok")
        print(f"[baseline] Completed {ok}/{len(recs)} images. Manifest saved to {MANIFEST_CSV}")
