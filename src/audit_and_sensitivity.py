"""Phase C: Generate 20-plan manual checker audit pack and tolerance sensitivity table."""

import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.evaluate import evaluate_plan
from src.render import render_plan

AUDIT_DIR = ROOT_DIR / "outputs" / "audit"
AUDIT_PLANS_DIR = AUDIT_DIR / "plans"
SENSITIVITY_CSV = ROOT_DIR / "outputs" / "sensitivity_results.csv"
TABLE_OUT_DIR = ROOT_DIR / "paper" / "tables"

TOLERANCE_PROFILES = [
    {"profile": "Strict (Default)", "area_tolerance": 0.15, "overlap_tolerance": 1e-6, "min_adjacency_length": 0.8},
    {"profile": "Moderate",         "area_tolerance": 0.20, "overlap_tolerance": 0.25, "min_adjacency_length": 0.5},
    {"profile": "Loose",            "area_tolerance": 0.25, "overlap_tolerance": 1.00, "min_adjacency_length": 0.2},
]


def _find_plan_file(model: str, plan_id: str) -> Path | None:
    p1 = ROOT_DIR / "outputs" / "plans" / model / f"{plan_id}.json"
    if p1.exists():
        return p1
    p2 = ROOT_DIR / "outputs" / "plans" / f"{plan_id}.json"
    return p2 if p2.exists() else None


def build_audit_pack(results_csv: Path = ROOT_DIR / "outputs" / "results.csv") -> Path:
    """Select 20 failing plans across layers/typologies and render PNGs for human audit."""
    df = pd.read_csv(results_csv)
    df = df[df["model"].isin(["claude-sonnet-4-6", "gpt-4o"]) & df["valid_schema"].astype(bool)].copy()

    # Sample up to 20 failing plans spread across layers and typologies
    targets = [
        ("G2", "geometry"), ("G3", "geometry"), ("G4", "geometry"), ("G5", "geometry"),
        ("C1", "circulation"), ("C2", "circulation"), ("C2", "circulation"), ("C3", "circulation"),
        ("A1", "adjacency"), ("A3", "adjacency"), ("A4", "adjacency"),
        ("H6", "housing"), ("H7", "housing"), ("H2", "housing"),
        ("M5", "museum"), ("M6", "museum"), ("M2", "museum"),
        ("ML6", "mall"), ("ML7", "mall"), ("ML8", "mall"),
    ]

    picked_rows = []
    used_keys: set[tuple[str, str]] = set()
    for rule, layer_label in targets:
        if rule not in df.columns:
            continue
        failing = df[df[rule].notna() & (df[rule].astype(str).str.lower() == "false")]
        for _, row in failing.iterrows():
            key = (row["model"], row["plan_id"])
            if key in used_keys:
                continue
            pfile = _find_plan_file(row["model"], row["plan_id"])
            if pfile is None:
                continue
            used_keys.add(key)
            plan = json.loads(pfile.read_text(encoding="utf-8"))
            eval_res = evaluate_plan(plan, row["typology"], plan_id=row["plan_id"], model=row["model"])
            matching_msgs = [v["message"] for v in eval_res["violations"] if v["rule"] == rule]
            png_out = AUDIT_PLANS_DIR / f"{row['model']}_{row['plan_id']}.png"
            fig = render_plan(plan, png_out, title=f"{row['model']} | {row['plan_id']} | Flag: {rule}")
            plt.close(fig)

            picked_rows.append({
                "audit_id": f"AUD-{len(picked_rows) + 1:02d}",
                "model": row["model"],
                "typology": row["typology"],
                "plan_id": row["plan_id"],
                "focus_layer": layer_label,
                "focus_rule": rule,
                "flagged_message": " | ".join(matching_msgs[:2]),
                "all_failed_rules": ", ".join(sorted({v["rule"] for v in eval_res["violations"]})),
                "overall_score": round(eval_res["scores"]["overall"]["score"], 4),
                "json_path": str(pfile.relative_to(ROOT_DIR)).replace("\\", "/"),
                "render_png": str(png_out.relative_to(ROOT_DIR)).replace("\\", "/"),
                "human_verdict": "",
                "human_notes": "",
            })
            break

    # Top up to 20 distinct failing plans if any specific rule had 0 failures
    if len(picked_rows) < 20:
        any_failing = df[df["overall_score"] < 0.9999]
        for _, row in any_failing.iterrows():
            if len(picked_rows) >= 20:
                break
            key = (row["model"], row["plan_id"])
            if key in used_keys:
                continue
            pfile = _find_plan_file(row["model"], row["plan_id"])
            if pfile is None:
                continue
            used_keys.add(key)
            plan = json.loads(pfile.read_text(encoding="utf-8"))
            eval_res = evaluate_plan(plan, row["typology"], plan_id=row["plan_id"], model=row["model"])
            if not eval_res["violations"]:
                continue
            first_v = eval_res["violations"][0]
            png_out = AUDIT_PLANS_DIR / f"{row['model']}_{row['plan_id']}.png"
            fig = render_plan(plan, png_out, title=f"{row['model']} | {row['plan_id']} | Flag: {first_v['rule']}")
            plt.close(fig)
            picked_rows.append({
                "audit_id": f"AUD-{len(picked_rows) + 1:02d}",
                "model": row["model"],
                "typology": row["typology"],
                "plan_id": row["plan_id"],
                "focus_layer": row["typology"],
                "focus_rule": first_v["rule"],
                "flagged_message": first_v["message"],
                "all_failed_rules": ", ".join(sorted({v["rule"] for v in eval_res["violations"]})),
                "overall_score": round(eval_res["scores"]["overall"]["score"], 4),
                "json_path": str(pfile.relative_to(ROOT_DIR)).replace("\\", "/"),
                "render_png": str(png_out.relative_to(ROOT_DIR)).replace("\\", "/"),
                "human_verdict": "",
                "human_notes": "",
            })

    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    out_csv = AUDIT_DIR / "checker_audit_20.csv"
    if picked_rows:
        with open(out_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(picked_rows[0].keys()))
            writer.writeheader()
            writer.writerows(picked_rows)
    return out_csv


def run_sensitivity(results_csv: Path = ROOT_DIR / "outputs" / "results.csv") -> pd.DataFrame:
    """Re-evaluate main models under Strict, Moderate, and Loose checker tolerances."""
    df = pd.read_csv(results_csv)
    df = df[df["model"].isin(["claude-sonnet-4-6", "gpt-4o"])].copy()

    # Pre-load raw text or JSON per plan
    plan_inputs = []
    for _, row in df.iterrows():
        pfile = _find_plan_file(row["model"], row["plan_id"])
        raw_text = pfile.read_text(encoding="utf-8") if pfile else "{}"
        plan_inputs.append((row["model"], row["typology"], row["plan_id"], int(row["run_id"]), raw_text))

    sens_rows = []
    for prof in TOLERANCE_PROFILES:
        for model, typo, pid, run_id, raw_text in plan_inputs:
            res = evaluate_plan(
                raw_text,
                typo,
                plan_id=pid,
                model=model,
                run_id=run_id,
                area_tolerance=prof["area_tolerance"],
                overlap_tolerance=prof["overlap_tolerance"],
                min_adjacency_length=prof["min_adjacency_length"],
            )
            overall = res["scores"]["overall"]["score"]
            strict_pass = bool(res["valid_schema"]) and overall >= 0.9999
            sens_rows.append({
                "profile": prof["profile"],
                "area_tol_pct": int(prof["area_tolerance"] * 100),
                "overlap_tol_m2": prof["overlap_tolerance"],
                "min_adj_m": prof["min_adjacency_length"],
                "model": model,
                "typology": typo,
                "plan_id": pid,
                "valid_schema": res["valid_schema"],
                "overall_score": overall,
                "strict_pass": strict_pass,
                "n_violations": len(res["violations"]),
            })

    sdf = pd.DataFrame(sens_rows)
    SENSITIVITY_CSV.parent.mkdir(parents=True, exist_ok=True)
    sdf.to_csv(SENSITIVITY_CSV, index=False)

    summary = sdf.groupby(["profile", "area_tol_pct", "overlap_tol_m2", "min_adj_m", "model"]).agg(
        n=("plan_id", "count"),
        strict_pass_count=("strict_pass", lambda s: int(s.sum())),
        strict_pass_rate=("strict_pass", lambda s: round(s.mean() * 100, 1)),
        mean_overall_score=("overall_score", lambda s: round(s.mean() * 100, 1)),
    ).reset_index()

    TABLE_OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary.to_csv(TABLE_OUT_DIR / "table_sensitivity.csv", index=False)
    (TABLE_OUT_DIR / "table_sensitivity.md").write_text(summary.to_markdown(index=False) + "\n", encoding="utf-8")
    (TABLE_OUT_DIR / "table_sensitivity.tex").write_text(summary.to_latex(index=False), encoding="utf-8")
    return summary


if __name__ == "__main__":
    audit_csv = build_audit_pack()
    print(f"[audit] Wrote 20-plan manual audit worksheet to {audit_csv}")
    summary = run_sensitivity()
    print("\n[sensitivity] Summary across tolerance profiles:")
    print(summary.to_string(index=False))
