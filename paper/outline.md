# ArchBench Paper Outline

**Working Title:** *Floor Plans as Code: Evaluating Structured Spatial Reasoning in LLMs vs. Image Generation*

## 1. Research Question
Can frontier LLMs generate geometrically valid, code-compliant, and circulation-consistent architectural floor plans as structured JSON — and how do they compare against text-to-image baselines?

## 2. Benchmark Design
- **Format:** Axis-aligned rectangular floor plans (`schema/plan_schema.json`, units in metres).
- **Brief Suite:** 30 diverse briefs (10 housing, 10 museum, 10 mall) with 3 runs per model (`few_shot` selected from 3-style pilot).
- **Automated Verification Suite (`rules.md`):**
  - Validity (`P1`): JSON parse + schema + unique IDs
  - Geometry (`G1`–`G6`): non-overlap, plot containment, min side, ±15% target area
  - Circulation (`C1`–`C4`): BFS reachability, door wall-sharing, min width, exterior exit
  - Adjacency (`A1`–`A4`): shared walls ≥ 0.8 m, functional neighbor & separation rules
  - Typology (`H1`–`H7`, `M1`–`M7`, `ML1`–`ML8`): windows/privacy, gallery sequence & staff separation, shop circulation access, service route & exit spacing

## 3. Image-Generation Baseline (Phase 4)
- **Subset:** 15 briefs (5 per typology: `housing_01`–`05`, `museum_01`–`05`, `mall_01`–`05`), generated with `gpt-image-1.5` using plain-language prompts (`baseline/manifest.json`).
- **Scoring Protocol:** Two independent human scorers (Scorer 1 and Ruzina) rate each image 0–2 across 5 criteria (`scale_plausibility`, `wall_continuity`, `door_circulation_logic`, `room_labels_readable_correct`, `required_adjacencies_satisfied`), reporting exact agreement % and Cohen's kappa (`baseline/agreement_report.md`).

## 4. Limitations & Fairness
- **Manual vs. Automated Evaluation Asymmetry:** The image baseline is scored manually by human raters on a 0–2 rubric, whereas structured JSON outputs are evaluated automatically with deterministic geometric/graph checks. We state this explicitly as a methodological limitation.
- **Rectangular Geometry & Exit Distance:** Plans are restricted to axis-aligned rectangles, and exit distance uses room-centroid walking paths on the door graph (falling back to straight-line Euclidean distance when disconnected).
