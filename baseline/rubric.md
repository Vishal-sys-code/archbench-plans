# Image-Generator Baseline Scoring Rubric (Phase 4)

To compare plain-language image generation against structured JSON floor-plan generation, a 15-brief subset (**5 briefs per typology**: `housing_01`–`05`, `museum_01`–`05`, `mall_01`–`05`) is generated with an image model (`gpt-image-1.5`) and saved under `baseline/images/` alongside its exact prompts in `baseline/manifest.json`.

## Scoring Rubric (0–2 per criterion, 10 points max per image)

Two independent scorers (**Scorer 1: Her** in `scores_scorer1.csv`, **Scorer 2: Ruzina** in `scores_scorer2.csv`) rate every image blindly and independently on each of the five criteria below:

| Criterion | `0` (Fail) | `1` (Partial) | `2` (Pass) |
|-----------|------------|---------------|------------|
| `scale_plausibility` | Proportions clearly impossible or wildly mismatched to the requested plot (`12×10m`, `20×15m`, etc.) | Minor distortion or missing/inconsistent dimension cues, but roughly plausible footprint | Room sizes and overall aspect ratio are plausible and faithful to the briefed dimensions |
| `wall_continuity` | Broken/floating walls, overlapping/Escher-like room boundaries, or illegible partitions | Mostly closed rooms with occasional ambiguous gaps or doubled wall artefacts | Crisp, continuous exterior perimeter and well-defined interior room partitions |
| `door_circulation_logic` | Missing exterior entrance, trapped/isolated rooms, or nonsensical door placements | Exterior entry exists and most rooms connect, but ≥1 room lacks a clear doorway or path | Clear exterior entry and every room logically accessible via visible doorway openings |
| `room_labels_readable_correct` | Gibberish text, missing labels, or missing/duplicated requested rooms | Labels mostly readable, but some garbled text or minor missing/extra room types | Every required room from the brief is clearly labeled with legible, accurate text |
| `required_adjacencies_satisfied` | Key functional/typology rules clearly broken (e.g., bathroom inside kitchen, service at lobby, shops disconnected) | Most adjacencies satisfied with 1 minor placement flaw | All brief-specific adjacencies and separations (e.g., kitchen–living, staff/service separation) satisfied |

Normalized image score: $\text{overall\_score} = \frac{\sum_{i=1}^{5} \text{criterion}_i}{10}$.

## Part 2: Objective Checklist (`0` = No, `1` = Yes)

In addition to the 0–2 rubric, both scorers rate 5 objective binary checks on every image (`0` = fail/no, `1` = pass/yes):
- `obj_dims_add_up`: Do the labeled room dimensions / exterior plot dimensions add up consistently?
- `obj_no_unlabeled_rooms`: Are all enclosed spaces labeled (`1` = no unlabeled/void rooms, `0` = unlabeled voids exist)?
- `obj_doors_shown`: Are doorway openings/swings shown clearly between rooms?
- `obj_visible_entrance`: Is there a visible exterior entrance into the building?
- `obj_required_rooms_present`: Are all required rooms from the brief visually present?

## How the Rubric Is Applied & Agreement Calculated

1. Scorer 1 (`her`) fills in `baseline/scores_scorer1.csv` (`0`/`1`/`2` rubric + `0`/`1` objective checklist) **blindly** without viewing VLM scores (`baseline/vlm_scores.csv`) or Scorer 2's ratings.
2. Scorer 2 (`ruzina`) fills in `baseline/scores_scorer2.csv` independently.
3. Run `python src/baseline_agreement.py` to:
   - Validate all `15 × 5 = 75` paired rubric ratings and `15 × 5 = 75` objective checklist ratings are complete.
   - Compute **percentage of identical scores** (exact agreement), within-1 agreement, unweighted Cohen's $\kappa$, and quadratic-weighted Cohen's $\kappa$.
   - Merge consensus mean scores into `baseline/scores.csv` and write `baseline/agreement_report.md`.

## Fairness & Methodological Limitation

> [!IMPORTANT]
> **Manual vs. Automated Scoring Asymmetry:** The image-generator baseline is evaluated **manually** by two human scorers on a 0–2 visual rubric, whereas the structured-code (JSON) approach is evaluated **automatically** by deterministic Shapely geometry and NetworkX/BFS graph checkers. Because visual inspection cannot verify exact millimetre overlaps or strict walking-path distances while automated checks cannot forgive minor coordinate slips, this evaluation asymmetry is a methodological limitation and must be stated plainly in the paper rather than treated as an apples-to-apples metric.
