"""Evaluate floor plans: run all checks and produce a results CSV."""

import csv
import json
import re
import sys
from pathlib import Path
from typing import Optional

# Ensure the project root is on the path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.parse import parse_plan, load_plan
from src.checks.geometry import check_geometry
from src.checks.circulation import check_circulation
from src.checks.adjacency import check_adjacency
from src.checks.typology import check_typology
from src.render import render_plan

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# Every rule ID, grouped by category (synchronized with rules.md)
ALL_RULES = {
    "geometry":    ["G1", "G2", "G3", "G4", "G5", "G6"],
    "circulation": ["C1", "C2", "C3", "C4"],
    "adjacency":   ["A1", "A2", "A3", "A4"],
    "housing":     ["H1", "H2", "H3", "H4", "H5", "H6", "H7"],
    "museum":      ["M1", "M2", "M3", "M4", "M5", "M6", "M7"],
    "mall":        ["ML1", "ML2", "ML3", "ML4", "ML5", "ML6", "ML7", "ML8"],
}

ALL_RULE_COLUMNS = [
    "G1", "G2", "G3", "G4", "G5", "G6",
    "C1", "C2", "C3", "C4",
    "A1", "A2", "A3", "A4",
    "H1", "H2", "H3", "H4", "H5", "H6", "H7",
    "M1", "M2", "M3", "M4", "M5", "M6", "M7",
    "ML1", "ML2", "ML3", "ML4", "ML5", "ML6", "ML7", "ML8",
]


def _can_run_geometric_checks(plan: object) -> bool:
    """Return True if plan has enough structure for geometric/graph checks without KeyError."""
    if not isinstance(plan, dict):
        return False
    plot = plan.get("plot")
    rooms = plan.get("rooms")
    doors = plan.get("doors")
    if not isinstance(plot, dict) or not isinstance(rooms, list):
        return False
    if not isinstance(plot.get("width"), (int, float)) or not isinstance(plot.get("height"), (int, float)):
        return False
    if doors is not None and not isinstance(doors, list):
        return False
    for r in rooms:
        if not isinstance(r, dict):
            return False
        for key in ("id", "type"):
            if not isinstance(r.get(key), str):
                return False
        for key in ("x", "y", "w", "h"):
            if not isinstance(r.get(key), (int, float)):
                return False
    for d in (doors or []):
        if not isinstance(d, dict) or not isinstance(d.get("a"), str) or not isinstance(d.get("b"), str):
            return False
    return True


def _zero_scores(typology: str) -> dict:
    """Return 0.0 scores for all applicable rule categories."""
    scores = {}
    total_all = 0
    for category, rules in ALL_RULES.items():
        if category in ("housing", "museum", "mall") and category != typology:
            continue
        total = len(rules)
        total_all += total
        scores[category] = {"passed": 0, "total": total, "score": 0.0}
    scores["overall"] = {"passed": 0, "total": total_all, "score": 0.0}
    return scores


def _relevant_rule_ids(typology: str) -> list[str]:
    rules_list: list[str] = []
    for category, rules in ALL_RULES.items():
        if category in ("housing", "museum", "mall") and category != typology:
            continue
        rules_list.extend(rules)
    return rules_list


def evaluate_plan(
    plan_data: dict | str,
    typology: str,
    *,
    plan_id: str = "unknown",
    model: str = "unknown",
    run_id: int = 1,
    render_path: Optional[str | Path] = None,
    area_tolerance: float = 0.15,
    overlap_tolerance: float = 1e-6,
    min_adjacency_length: float = 0.8,
) -> dict:
    """Evaluate a single plan against all checks.

    Returns:
        Result dict with metadata, violations, and scores.
    """
    relevant_rules = _relevant_rule_ids(typology)
    result = {
        "plan_id": plan_id,
        "model": model,
        "typology": typology,
        "run_id": run_id,
        "valid_json": False,
        "valid_schema": False,
        "violations": [],
        "scores": _zero_scores(typology),
        "rule_pass": {r: False for r in relevant_rules},
    }

    # Parse JSON
    try:
        plan = json.loads(plan_data) if isinstance(plan_data, str) else plan_data
        result["valid_json"] = True
    except json.JSONDecodeError as e:
        result["error"] = f"Invalid JSON: {e}"
        result["violations"] = [{"rule": "P1", "message": result["error"]}]
        return result

    # Validate schema & semantics
    try:
        plan = parse_plan(plan)
        result["valid_schema"] = True
    except Exception as e:
        msg = getattr(e, "message", None) or str(e)
        result["error"] = f"Schema validation failed: {msg}"

    if not _can_run_geometric_checks(plan):
        result["violations"] = [{"rule": "P1", "message": result.get("error", "Malformed plan structure")}]
        return result

    # Run checks
    all_violations = (
        check_geometry(
            plan,
            area_tolerance=area_tolerance,
            overlap_tolerance=overlap_tolerance,
        )
        + check_circulation(plan)
        + check_adjacency(plan, min_adjacency_length=min_adjacency_length)
        + check_typology(plan, typology)
    )
    if not result["valid_schema"] and "error" in result:
        all_violations.insert(0, {"rule": "P1", "message": result["error"]})
    result["violations"] = all_violations

    # Calculate scores
    violated_rules = {v["rule"] for v in all_violations}
    scores = {}
    for category, rules in ALL_RULES.items():
        if category in ("housing", "museum", "mall") and category != typology:
            continue
        passed = sum(1 for r in rules if r not in violated_rules)
        total = len(rules)
        scores[category] = {
            "passed": passed,
            "total": total,
            "score": passed / total if total > 0 else 1.0,
        }

    relevant_rules = []
    for category, rules in ALL_RULES.items():
        if category in ("housing", "museum", "mall") and category != typology:
            continue
        relevant_rules.extend(rules)
    total = len(relevant_rules)
    passed = sum(1 for r in relevant_rules if r not in violated_rules)
    scores["overall"] = {
        "passed": passed,
        "total": total,
        "score": passed / total if total > 0 else 1.0,
    }
    result["scores"] = scores

    result["n_rooms"] = len(plan.get("rooms", []))
    result["n_doors"] = len(plan.get("doors", []))
    result["n_windows"] = len(plan.get("windows", []))
    result["rule_pass"] = {
        rule: (rule not in violated_rules) for rule in relevant_rules
    }

    # Render
    if render_path:
        try:
            fig = render_plan(plan, render_path, title=f"{model} / {typology} (run {run_id})")
            plt.close(fig)
        except Exception as e:
            print(f"[evaluate] Render error: {e}")

    return result


def infer_metadata_from_filename(
    path: Path, default_model: str, default_typology: str, *, root_dir: Path | None = None
) -> tuple[str, str, int]:
    """Infer (model, typology, run_id) from nested or flat plan paths."""
    stem = path.stem
    run_match = re.match(r"^(.+)_run(\d+)$", stem)
    run_id = int(run_match.group(2)) if run_match else 1
    prefix = run_match.group(1) if run_match else stem

    model = default_model
    if root_dir is not None:
        try:
            rel = path.relative_to(root_dir)
            if len(rel.parts) >= 2:
                model = rel.parts[0]
        except ValueError:
            pass

    flat_match = re.match(r"^(.+)_(housing|museum|mall)(?:_\d+)?_run(\d+)$", stem)
    if flat_match:
        if model == default_model:
            model = flat_match.group(1)
        return model, flat_match.group(2), int(flat_match.group(3))

    for typo in ("housing", "museum", "mall"):
        if typo in prefix:
            return model, typo, run_id
    return model, default_typology, run_id


def results_to_csv(results: list[dict], output_path: str | Path) -> None:
    """Write evaluation results to a CSV file."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "plan_id", "model", "typology", "run_id",
        "valid_json", "valid_schema",
        "n_rooms", "n_doors", "n_windows",
        "geometry_score", "circulation_score", "adjacency_score",
        "typology_score", "overall_score",
        *ALL_RULE_COLUMNS,
        "n_violations", "violations",
    ]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for r in results:
            scores = r.get("scores", {})
            typo_key = r.get("typology", "housing")
            rule_pass = r.get("rule_pass", {})
            row = {
                "plan_id": r["plan_id"],
                "model": r["model"],
                "typology": r["typology"],
                "run_id": r["run_id"],
                "valid_json": r["valid_json"],
                "valid_schema": r["valid_schema"],
                "n_rooms": r.get("n_rooms", 0),
                "n_doors": r.get("n_doors", 0),
                "n_windows": r.get("n_windows", 0),
                "geometry_score": round(scores.get("geometry", {}).get("score", 0.0), 4),
                "circulation_score": round(scores.get("circulation", {}).get("score", 0.0), 4),
                "adjacency_score": round(scores.get("adjacency", {}).get("score", 0.0), 4),
                "typology_score": round(scores.get(typo_key, {}).get("score", 0.0), 4),
                "overall_score": round(scores.get("overall", {}).get("score", 0.0), 4),
                "n_violations": len(r.get("violations", [])),
                "violations": "; ".join(
                    f"{v['rule']}: {v['message']}" for v in r.get("violations", [])
                ),
            }
            for col in ALL_RULE_COLUMNS:
                row[col] = rule_pass.get(col, "")
            writer.writerow(row)

    print(f"[evaluate] Results written to {output_path}")


def print_report(result: dict) -> None:
    """Print a human-readable evaluation report."""
    print("=" * 60)
    print(f"Plan: {result['plan_id']}")
    print(f"Model: {result['model']} | Typology: {result['typology']} | Run: {result['run_id']}")
    print(f"Valid JSON: {result['valid_json']} | Valid Schema: {result['valid_schema']}")
    print(f"Rooms: {result.get('n_rooms', '?')} | Doors: {result.get('n_doors', '?')} | Windows: {result.get('n_windows', '?')}")
    print("-" * 60)

    scores = result.get("scores", {})
    for category, score_data in scores.items():
        bar = "\u2588" * score_data["passed"] + "\u2591" * (score_data["total"] - score_data["passed"])
        print(f"  {category:15s} {bar} {score_data['passed']}/{score_data['total']} ({score_data['score']:.0%})")

    violations = result.get("violations", [])
    if violations:
        print(f"\nViolations ({len(violations)}):")
        for v in violations:
            print(f"  [{v['rule']}] {v['message']}")
    else:
        print("\n  No violations found!")

    print("=" * 60)


def evaluate_directory(
    input_dir: str | Path,
    *,
    default_model: str = "unknown",
    default_typology: str = "housing",
    render: bool = False,
    render_ext: str = "png",
    csv_path: Optional[str | Path] = None,
    quiet: bool = False,
) -> list[dict]:
    """Evaluate all JSON plans in a directory (recursively) and write a combined CSV."""
    input_dir = Path(input_dir)
    json_files = sorted(input_dir.rglob("*.json"))
    results = []

    for path in json_files:
        model, typology, run_id = infer_metadata_from_filename(
            path, default_model, default_typology, root_dir=input_dir
        )
        with open(path, "r", encoding="utf-8") as f:
            raw_text = f.read()
        render_path = path.with_suffix(f".{render_ext}") if render else None
        result = evaluate_plan(
            raw_text,
            typology,
            plan_id=path.stem,
            model=model,
            run_id=run_id,
            render_path=render_path,
        )
        if not quiet:
            print_report(result)
        results.append(result)

    if csv_path and results:
        results_to_csv(results, csv_path)

    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate floor plans")
    parser.add_argument("plan", nargs="?", help="Path to a plan JSON file")
    parser.add_argument("--input-dir", "-d", default=None, help="Directory of plan JSONs to batch evaluate")
    parser.add_argument("--typology", "-t", default="housing", choices=["housing", "museum", "mall"])
    parser.add_argument("--model", "-m", default="handcrafted")
    parser.add_argument("--render", "-r", action="store_true", help="Render plan(s)")
    parser.add_argument("--format", default="png", choices=["png", "svg"], help="Render format")
    parser.add_argument("--csv", default=None, help="Output CSV path")
    parser.add_argument("--quiet", "-q", action="store_true", help="Suppress per-plan report output in batch mode")
    parser.add_argument("--sample", action="store_true", help="Run on the built-in sample plan")
    args = parser.parse_args()

    if args.input_dir:
        csv_out = args.csv or str(Path(__file__).resolve().parent.parent / "outputs" / "results.csv")
        evaluate_directory(
            args.input_dir,
            default_model=args.model,
            default_typology=args.typology,
            render=args.render,
            render_ext=args.format,
            csv_path=csv_out,
            quiet=args.quiet,
        )
    elif args.sample or args.plan is None:
        sample_plan = {
            "plot": {"width": 12.0, "height": 10.0},
            "rooms": [
                {"id": "r1", "type": "living",   "x": 0,  "y": 5, "w": 6, "h": 5},
                {"id": "r2", "type": "kitchen",  "x": 6,  "y": 5, "w": 4, "h": 3},
                {"id": "r3", "type": "dining",   "x": 6,  "y": 8, "w": 4, "h": 2},
                {"id": "r4", "type": "hallway",  "x": 0,  "y": 3, "w": 10, "h": 2},
                {"id": "r5", "type": "bedroom",  "x": 0,  "y": 0, "w": 5, "h": 3},
                {"id": "r6", "type": "bedroom",  "x": 5,  "y": 0, "w": 5, "h": 3},
                {"id": "r7", "type": "bathroom", "x": 10, "y": 0, "w": 2, "h": 5},
            ],
            "doors": [
                {"a": "outside", "b": "r1", "width": 1.0},
                {"a": "r1", "b": "r4", "width": 0.9},
                {"a": "r2", "b": "r3", "width": 0.9},
                {"a": "r1", "b": "r3", "width": 0.9},
                {"a": "r4", "b": "r5", "width": 0.9},
                {"a": "r4", "b": "r6", "width": 0.9},
                {"a": "r4", "b": "r7", "width": 0.9},
                {"a": "r4", "b": "r2", "width": 0.9},
            ],
            "windows": [
                {"room": "r1", "wall": "west",  "width": 1.5},
                {"room": "r1", "wall": "north", "width": 2.0},
                {"room": "r5", "wall": "south", "width": 1.2},
                {"room": "r5", "wall": "west",  "width": 1.0},
                {"room": "r6", "wall": "south", "width": 1.2},
                {"room": "r3", "wall": "east",  "width": 1.0},
            ],
        }

        sample_path = Path(__file__).resolve().parent.parent / "tests" / "sample_housing.json"
        sample_path.parent.mkdir(parents=True, exist_ok=True)
        with open(sample_path, "w", encoding="utf-8") as f:
            json.dump(sample_plan, f, indent=2)

        render_path = None
        if args.render:
            render_path = (
                Path(__file__).resolve().parent.parent
                / "outputs" / "plans" / f"sample_housing.{args.format}"
            )

        result = evaluate_plan(
            sample_plan, "housing",
            plan_id="sample_housing",
            model="handcrafted",
            render_path=render_path,
        )
        print_report(result)

        csv_path = args.csv or str(
            Path(__file__).resolve().parent.parent / "outputs" / "results.csv"
        )
        results_to_csv([result], csv_path)
    else:
        plan_path = Path(args.plan)
        with open(plan_path, "r", encoding="utf-8") as f:
            raw_text = f.read()
        render_path = str(plan_path.with_suffix(f".{args.format}")) if args.render else None

        result = evaluate_plan(
            raw_text, args.typology,
            plan_id=plan_path.stem,
            model=args.model,
            render_path=render_path,
        )
        print_report(result)

        if args.csv:
            results_to_csv([result], args.csv)
