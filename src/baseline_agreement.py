"""Compare independent Phase 4 human scorer sheets and compute inter-rater agreement."""

import csv
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.baseline_generate import BASELINE_DIR, RUBRIC_CRITERIA

SCORER1_CSV = BASELINE_DIR / "scores_scorer1.csv"
SCORER2_CSV = BASELINE_DIR / "scores_scorer2.csv"
MERGED_CSV = BASELINE_DIR / "scores.csv"
AGREEMENT_MD = BASELINE_DIR / "agreement_report.md"


def _load_scorer_rows(path: Path) -> dict[str, dict]:
    with open(path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {r["brief_id"]: r for r in rows}


def _parse_score(val: object) -> int:
    s = str(val).strip()
    if s == "":
        raise ValueError("Missing score")
    num = int(float(s))
    if num not in (0, 1, 2):
        raise ValueError(f"Score must be 0, 1, or 2; got {val!r}")
    return num


def _cohens_kappa(y1: list[int], y2: list[int], *, quadratic: bool = False) -> float:
    """Compute unweighted or quadratic-weighted Cohen's kappa for 0..2 ratings."""
    n = len(y1)
    if n == 0:
        return 0.0
    labels = (0, 1, 2)
    k = len(labels)
    conf = [[0] * k for _ in range(k)]
    for a, b in zip(y1, y2):
        conf[a][b] += 1

    hist1 = [sum(conf[i][j] for j in range(k)) for i in range(k)]
    hist2 = [sum(conf[i][j] for i in range(k)) for j in range(k)]

    weights = [[0.0] * k for _ in range(k)]
    for i in range(k):
        for j in range(k):
            if quadratic:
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
    """Compute inter-rater agreement and merge scorer tables into baseline/scores.csv.

    Raises ValueError if any required score cell is blank or out of range (0-2).
    """
    rows1 = _load_scorer_rows(scorer1_path)
    rows2 = _load_scorer_rows(scorer2_path)
    common_ids = [bid for bid in rows1 if bid in rows2]
    if not common_ids:
        raise ValueError("No overlapping brief_id rows found between scorer1 and scorer2.")

    all_s1: list[int] = []
    all_s2: list[int] = []
    per_crit_s1: dict[str, list[int]] = {c: [] for c in RUBRIC_CRITERIA}
    per_crit_s2: dict[str, list[int]] = {c: [] for c in RUBRIC_CRITERIA}
    merged_rows: list[dict] = []

    for bid in common_ids:
        r1 = rows1[bid]
        r2 = rows2[bid]
        crit_means = {}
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
            v1 = _parse_score(r1[crit])
            v2 = _parse_score(r2[crit])
            all_s1.append(v1)
            all_s2.append(v2)
            per_crit_s1[crit].append(v1)
            per_crit_s2[crit].append(v2)
            s1_sum += v1
            s2_sum += v2
            mean_v = (v1 + v2) / 2.0
            crit_means[crit] = mean_v
            row_out[f"{crit}_s1"] = v1
            row_out[f"{crit}_s2"] = v2
            row_out[crit] = mean_v

        row_out["scorer1_total"] = s1_sum
        row_out["scorer2_total"] = s2_sum
        row_out["overall_score"] = round((s1_sum + s2_sum) / (2.0 * 2.0 * len(RUBRIC_CRITERIA)), 4)
        row_out["notes"] = " | ".join(
            part for part in (r1.get("notes", "").strip(), r2.get("notes", "").strip()) if part
        )
        merged_rows.append(row_out)

    n_ratings = len(all_s1)
    exact_matches = sum(1 for a, b in zip(all_s1, all_s2) if a == b)
    within_one = sum(1 for a, b in zip(all_s1, all_s2) if abs(a - b) <= 1)
    mad = sum(abs(a - b) for a, b in zip(all_s1, all_s2)) / n_ratings

    per_criterion = {}
    for crit in RUBRIC_CRITERIA:
        c1 = per_crit_s1[crit]
        c2 = per_crit_s2[crit]
        c_exact = sum(1 for a, b in zip(c1, c2) if a == b)
        per_criterion[crit] = {
            "exact_agreement": round(c_exact / len(c1), 4),
            "kappa": round(_cohens_kappa(c1, c2, quadratic=False), 4),
            "mean_s1": round(sum(c1) / len(c1), 3),
            "mean_s2": round(sum(c2) / len(c2), 3),
        }

    summary = {
        "n_images": len(common_ids),
        "n_paired_ratings": n_ratings,
        "exact_agreement": round(exact_matches / n_ratings, 4),
        "within_one_agreement": round(within_one / n_ratings, 4),
        "cohens_kappa": round(_cohens_kappa(all_s1, all_s2, quadratic=False), 4),
        "weighted_kappa_quadratic": round(_cohens_kappa(all_s1, all_s2, quadratic=True), 4),
        "mean_abs_diff": round(mad, 4),
        "mean_overall_score": round(
            sum(r["overall_score"] for r in merged_rows) / len(merged_rows), 4
        ),
        "per_criterion": per_criterion,
    }

    if merged_out is not None:
        merged_out.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "plan_id", "brief_id", "model", "typology", "image_path",
            "scorer1_name", "scorer2_name",
            *RUBRIC_CRITERIA,
            *[f"{c}_s1" for c in RUBRIC_CRITERIA],
            *[f"{c}_s2" for c in RUBRIC_CRITERIA],
            "scorer1_total", "scorer2_total", "overall_score", "notes",
        ]
        with open(merged_out, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(merged_rows)

    if report_out is not None:
        lines = [
            "# Phase 4 Inter-Rater Agreement Report",
            "",
            f"- Images rated by both scorers: **{summary['n_images']}** ({summary['n_paired_ratings']} paired criterion ratings)",
            f"- **Exact agreement (identical 0–2 scores): {summary['exact_agreement']:.1%}** ({exact_matches}/{n_ratings})",
            f"- Within-1 agreement: **{summary['within_one_agreement']:.1%}**",
            f"- Unweighted Cohen's kappa: **{summary['cohens_kappa']:.3f}**",
            f"- Quadratic-weighted Cohen's kappa: **{summary['weighted_kappa_quadratic']:.3f}**",
            f"- Mean overall normalized baseline score: **{summary['mean_overall_score']:.1%}**",
            "",
            "## Per-Criterion Agreement",
            "",
            "| Criterion | Exact Agreement | Kappa | Mean (Scorer 1) | Mean (Scorer 2) |",
            "|-----------|-----------------|-------|-----------------|-----------------|",
        ]
        for crit, stats in per_criterion.items():
            lines.append(
                f"| `{crit}` | {stats['exact_agreement']:.1%} | {stats['kappa']:.3f} | "
                f"{stats['mean_s1']:.2f} | {stats['mean_s2']:.2f} |"
            )
        report_out.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return summary


if __name__ == "__main__":
    try:
        res = compute_agreement()
    except ValueError as exc:
        print(f"[agreement] Pending human scoring: {exc}")
        print(
            "Fill in 0/1/2 ratings for all 15 rows in baseline/scores_scorer1.csv "
            "and baseline/scores_scorer2.csv, then re-run python src/baseline_agreement.py."
        )
        sys.exit(0)

    print(
        f"[agreement] {res['n_images']} images | exact={res['exact_agreement']:.1%} | "
        f"kappa={res['cohens_kappa']:.3f} | weighted_kappa={res['weighted_kappa_quadratic']:.3f} | "
        f"mean_overall={res['mean_overall_score']:.1%}"
    )
