"""Compare independent Phase 4 scorer sheets (rubric 0-2 + objective checklist 0/1)."""

import csv
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.baseline_generate import BASELINE_DIR, OBJECTIVE_CHECKLIST, RUBRIC_CRITERIA

SCORER1_CSV = BASELINE_DIR / "scores_scorer1.csv"
SCORER2_CSV = BASELINE_DIR / "scores_scorer2.csv"
MERGED_CSV = BASELINE_DIR / "scores.csv"
AGREEMENT_MD = BASELINE_DIR / "agreement_report.md"


def _load_scorer_rows(path: Path) -> dict[str, dict]:
    with open(path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {r["brief_id"]: r for r in rows}


def _parse_int_score(val: object, valid_vals: tuple[int, ...]) -> int:
    s = str(val).strip()
    if s == "":
        raise ValueError("Missing score")
    num = int(float(s))
    if num not in valid_vals:
        raise ValueError(f"Score must be in {valid_vals}; got {val!r}")
    return num


def _cohens_kappa(y1: list[int], y2: list[int], *, labels: tuple[int, ...] = (0, 1, 2), quadratic: bool = False) -> float:
    """Compute unweighted or quadratic-weighted Cohen's kappa."""
    n = len(y1)
    if n == 0:
        return 0.0
    k = len(labels)
    idx_map = {v: i for i, v in enumerate(labels)}
    conf = [[0] * k for _ in range(k)]
    for a, b in zip(y1, y2):
        conf[idx_map[a]][idx_map[b]] += 1

    hist1 = [sum(conf[i][j] for j in range(k)) for i in range(k)]
    hist2 = [sum(conf[i][j] for i in range(k)) for j in range(k)]

    weights = [[0.0] * k for _ in range(k)]
    for i in range(k):
        for j in range(k):
            if quadratic and k > 1:
                weights[i][j] = ((i - j) ** 2) / ((k - 1) ** 2)
            else:
                weights[i][j] = 0.0 if i == j else 1.0

    observed = sum(weights[i][j] * conf[i][j] for i in range(k) for j in range(k)) / n
    expected = sum(weights[i][j] * (hist1[i] * hist2[j]) for i in range(k) for j in range(k)) / (n * n)
    if expected == 0.0:
        return 1.0 if observed == 0.0 else 0.0
    return 1.0 - (observed / expected)


def compute_agreement(
    scorer1_path: Path = SCORER1_CSV,
    scorer2_path: Path = SCORER2_CSV,
    *,
    merged_out: Path | None = MERGED_CSV,
    report_out: Path | None = AGREEMENT_MD,
) -> dict:
    """Compute inter-rater agreement on 0-2 rubric + optional 0/1 objective checklist."""
    rows1 = _load_scorer_rows(scorer1_path)
    rows2 = _load_scorer_rows(scorer2_path)
    common_ids = [bid for bid in rows1 if bid in rows2]
    if not common_ids:
        raise ValueError("No overlapping brief_id rows found between scorer1 and scorer2.")

    has_checklist = all(
        c in rows1[common_ids[0]] and c in rows2[common_ids[0]]
        for c in OBJECTIVE_CHECKLIST
    )

    all_s1: list[int] = []
    all_s2: list[int] = []
    per_crit_s1: dict[str, list[int]] = {c: [] for c in RUBRIC_CRITERIA}
    per_crit_s2: dict[str, list[int]] = {c: [] for c in RUBRIC_CRITERIA}
    obj_s1: dict[str, list[int]] = {c: [] for c in OBJECTIVE_CHECKLIST}
    obj_s2: dict[str, list[int]] = {c: [] for c in OBJECTIVE_CHECKLIST}
    merged_rows: list[dict] = []

    for bid in common_ids:
        r1 = rows1[bid]
        r2 = rows2[bid]
        row_out = {
            "plan_id": f"{r1['tool']}_{bid}",
            "brief_id": bid,
            "model": r1["tool"],
            "typology": r1["typology"],
            "image_path": r1["image_path"],
            "scorer1_name": r1.get("scorer", "scorer1"),
            "scorer2_name": r2.get("scorer", "scorer2"),
        }
        s1_sum = 0
        s2_sum = 0
        for crit in RUBRIC_CRITERIA:
            v1 = _parse_int_score(r1[crit], (0, 1, 2))
            v2 = _parse_int_score(r2[crit], (0, 1, 2))
            all_s1.append(v1)
            all_s2.append(v2)
            per_crit_s1[crit].append(v1)
            per_crit_s2[crit].append(v2)
            s1_sum += v1
            s2_sum += v2
            row_out[crit] = (v1 + v2) / 2.0
            row_out[f"{crit}_s1"] = v1
            row_out[f"{crit}_s2"] = v2

        obj1_sum = 0
        obj2_sum = 0
        if has_checklist:
            for item in OBJECTIVE_CHECKLIST:
                ov1 = _parse_int_score(r1[item], (0, 1))
                ov2 = _parse_int_score(r2[item], (0, 1))
                obj_s1[item].append(ov1)
                obj_s2[item].append(ov2)
                obj1_sum += ov1
                obj2_sum += ov2
                row_out[item] = (ov1 + ov2) / 2.0

        row_out["scorer1_total"] = s1_sum
        row_out["scorer2_total"] = s2_sum
        row_out["overall_score"] = round((s1_sum + s2_sum) / (2.0 * 2.0 * len(RUBRIC_CRITERIA)), 4)
        if has_checklist:
            row_out["objective_pass_rate"] = round(
                (obj1_sum + obj2_sum) / (2.0 * len(OBJECTIVE_CHECKLIST)), 4
            )
        row_out["notes"] = " | ".join(
            part for part in (r1.get("notes", "").strip(), r2.get("notes", "").strip()) if part
        )
        merged_rows.append(row_out)

    n_ratings = len(all_s1)
    exact_matches = sum(1 for a, b in zip(all_s1, all_s2) if a == b)
    within_one = sum(1 for a, b in zip(all_s1, all_s2) if abs(a - b) <= 1)

    per_criterion = {}
    for crit in RUBRIC_CRITERIA:
        c1, c2 = per_crit_s1[crit], per_crit_s2[crit]
        per_criterion[crit] = {
            "exact_agreement": round(sum(1 for a, b in zip(c1, c2) if a == b) / len(c1), 4),
            "kappa": round(_cohens_kappa(c1, c2, labels=(0, 1, 2), quadratic=False), 4),
            "mean_s1": round(sum(c1) / len(c1), 3),
            "mean_s2": round(sum(c2) / len(c2), 3),
        }

    obj_summary = {}
    if has_checklist:
        for item in OBJECTIVE_CHECKLIST:
            o1, o2 = obj_s1[item], obj_s2[item]
            obj_summary[item] = {
                "exact_agreement": round(sum(1 for a, b in zip(o1, o2) if a == b) / len(o1), 4),
                "pass_rate_mean": round((sum(o1) + sum(o2)) / (2.0 * len(o1)), 4),
            }

    summary = {
        "n_images": len(common_ids),
        "n_paired_ratings": n_ratings,
        "exact_agreement": round(exact_matches / n_ratings, 4),
        "within_one_agreement": round(within_one / n_ratings, 4),
        "cohens_kappa": round(_cohens_kappa(all_s1, all_s2, labels=(0, 1, 2), quadratic=False), 4),
        "weighted_kappa_quadratic": round(_cohens_kappa(all_s1, all_s2, labels=(0, 1, 2), quadratic=True), 4),
        "mean_overall_score": round(sum(r["overall_score"] for r in merged_rows) / len(merged_rows), 4),
        "per_criterion": per_criterion,
        "objective_checklist": obj_summary,
    }

    if merged_out is not None:
        merged_out.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "plan_id", "brief_id", "model", "typology", "image_path",
            "scorer1_name", "scorer2_name",
            *RUBRIC_CRITERIA,
            *(OBJECTIVE_CHECKLIST if has_checklist else []),
            *[f"{c}_s1" for c in RUBRIC_CRITERIA],
            *[f"{c}_s2" for c in RUBRIC_CRITERIA],
            "scorer1_total", "scorer2_total", "overall_score",
            *(["objective_pass_rate"] if has_checklist else []),
            "notes",
        ]
        with open(merged_out, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(merged_rows)

    if report_out is not None:
        lines = [
            "# Phase 4 Inter-Rater Agreement Report",
            "",
            f"- Images rated by both scorers: **{summary['n_images']}** ({summary['n_paired_ratings']} paired rubric ratings)",
            f"- **Exact agreement (identical 0–2 scores): {summary['exact_agreement']:.1%}** ({exact_matches}/{n_ratings})",
            f"- Within-1 agreement: **{summary['within_one_agreement']:.1%}**",
            f"- Unweighted Cohen's kappa: **{summary['cohens_kappa']:.3f}**",
            f"- Quadratic-weighted Cohen's kappa: **{summary['weighted_kappa_quadratic']:.3f}**",
            f"- Mean overall normalized baseline score: **{summary['mean_overall_score']:.1%}**",
            "",
            "## Per-Criterion Agreement (0–2 Rubric)",
            "",
            "| Criterion | Exact Agreement | Kappa | Mean (Scorer 1) | Mean (Scorer 2) |",
            "|-----------|-----------------|-------|-----------------|-----------------|",
        ]
        for crit, stats in per_criterion.items():
            lines.append(
                f"| `{crit}` | {stats['exact_agreement']:.1%} | {stats['kappa']:.3f} | "
                f"{stats['mean_s1']:.2f} | {stats['mean_s2']:.2f} |"
            )
        if obj_summary:
            lines.extend([
                "",
                "## Objective Checklist Agreement (0=No, 1=Yes)",
                "",
                "| Check | Exact Agreement | Mean Pass Rate |",
                "|-------|-----------------|----------------|",
            ])
            for item, stats in obj_summary.items():
                lines.append(f"| `{item}` | {stats['exact_agreement']:.1%} | {stats['pass_rate_mean']:.1%} |")
        report_out.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return summary


if __name__ == "__main__":
    try:
        res = compute_agreement()
    except ValueError as exc:
        print(f"[agreement] Pending human scoring: {exc}")
        print(
            "Fill in 0/1/2 rubric ratings and 0/1 objective checks for all 15 rows in "
            "baseline/scores_scorer1.csv and baseline/scores_scorer2.csv, then re-run python src/baseline_agreement.py."
        )
        sys.exit(0)

    print(
        f"[agreement] {res['n_images']} images | exact={res['exact_agreement']:.1%} | "
        f"kappa={res['cohens_kappa']:.3f} | weighted_kappa={res['weighted_kappa_quadratic']:.3f} | "
        f"mean_overall={res['mean_overall_score']:.1%}"
    )
