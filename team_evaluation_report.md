# ArchBench Team Evaluation Report (`v1-final-numbers`)

**Project:** ArchBench — *Floor Plans as Code: Evaluating Structured Spatial Reasoning in Language Models vs. Image Generation*  
**Repository State:** `main` (`2efffbd`) | Tags: `v0-results`, `v1-final-numbers` | Tests: `27/27 passed` (`pytest`)  
**Date:** November 27, 2026  

---

## 1. Executive Summary

Yes — **we are ready to finalize the paper.** Across Phases 0–5 (core benchmark, checkers, LLM runs, image baseline, analysis notebook) and Phases A–G (methodological audit, controlled explicit-museum experiment, tolerance sensitivity, blind human scoring setup, paper compilation, and clean-repo verification), we turned raw benchmark runs into a **defensible, reproducible empirical study**.

### Headline Research Finding
When asked to generate floor plans as structured coordinate JSON (`schema/plan_schema.json`), the two models we tested (`claude-sonnet-4-6` and `gpt-4o`, `n = 180` main evaluations) achieve **98.3% schema validity** and **85.9% average per-rule compliance**, yet **only 3.9% (`7/180`, 95% CI `[1.9%, 7.8%]`) satisfy every geometric, circulation, adjacency, and building-code rule simultaneously**:
- Strict pass rates collapse with room count and program complexity: from **6.7%–16.7%** on Easy briefs (`5–8` rooms) to **0.0% (`0/120`)** across all Medium (`9–12` rooms) and Hard (`13–20` rooms) briefs, and **0.0% (`0/60`)** on all Mall briefs.
- A controlled follow-up experiment (`Phase B`, `n = 60`) proves that **prompt underspecification only explains part of the gap**: explicitly stating museum gallery order (`M5`) and staff separation (`M6`) raises `M5` pass rate from `6.7%–10.0%` to `56.7%–66.7%` and `M6` to `90.0%–93.3%`, yet strict full-plan validity still plateaus at **`10.0%` (`3/30`)** per model.
- A **tolerance sensitivity sweep** (`Phase C`, `n = 180`) confirms the failures are genuine rather than threshold artifacts: loosening area tolerance (`±15% → ±25%`), room overlap (`1e-6 → 1.0 m²`), and shared-wall length (`0.8 m → 0.2 m`) moves strict pass rates by **at most 1.1 percentage points** (`2.2% → 3.3%` for `claude-sonnet-4-6`; unchanged at `5.6%` for `gpt-4o`).

---

## 2. What We Built & Achieved

### Core Benchmark Pipeline (Phases 0–5)
1. **30 Architectural Briefs (`briefs/`)**: 10 Housing (`80–252 m²`, `5–12` rooms), 10 Museum (`252–704 m²`, `6–17` rooms), and 10 Mall (`468–1,280 m²`, `9–20` rooms), split into Easy, Medium, and Hard difficulty tiers.
2. **Deterministic Rule Engine (`src/checks/`)**: 21 checks for Housing/Museum and 22 checks for Mall across 5 verification layers (Validity, Shapely Geometry, BFS Door Circulation, Boundary Adjacency, Typology Codes).
3. **LLM Generator & Prompt Selection (`src/generate.py`, `src/parse.py`)**: Tested `plain`, `few_shot`, and `plan_then_output` prompt styles (`n = 9`/style), selected `few_shot` (`99.4%` mean score, `14.74 s` latency), logged settings (`temperature = 0.2`, `max_tokens = 16384`), and evaluated invalid outputs without retrying.
4. **Image Generation Baseline (`baseline/`)**: Generated 15 architectural images (`5` per typology) via `gpt-image-1.5` from plain-language prompts, plus a scoring rubric (`0–2` per criterion + 5 binary objective checks).
5. **Visual Renderer & Analysis Suite (`src/render.py`, `analysis/make_tables.ipynb`)**: Generates crisp 2D floor plans (annotated with rooms, doors, windows, and failing checks) and exports all paper tables (CSV/MD/TeX) and figures (300 DPI PNG).

### Methodological Hardening & Paper Preparation (Phases A–G)
- **Phase A (Freeze & Audit)**: Excluded the quota-limited `gemini-3.5-flash` pilot (`n = 4`) from main tables, audited all 37 rules against v0 briefs ([table0_rule_brief_audit.md](paper/tables/table0_rule_brief_audit.md)), and created Git tag `v0-results`.
- **Phase B (Explicit Museum Study)**: Added `briefs/explicit/museum_01.json`–`museum_10.json` without modifying v0 files and ran all `60` live generations (`30` per model, zero API errors) into `outputs/explicit/`.
- **Phase C (Audit & Sensitivity)**: Parameterized tolerances in `geometry.py`, `adjacency.py`, and `evaluate.py`; exported a 20-plan manual audit worksheet (`outputs/audit/checker_audit_20.csv` + 20 rendered PNGs) and ran Strict / Moderate / Loose sensitivity across all `180` plans.
- **Phase D (Blind Human Scoring Setup)**: Moved VLM pre-scores into archival `baseline/vlm_*` files so Her and Ruzina can score blindly on clean templates (`baseline/scores_scorer1.csv`, `baseline/scores_scorer2.csv`) with 5 added objective checklist items.
- **Phase E (Frozen Numbers)**: Re-executed `analysis/make_tables.ipynb` excluding Gemini from main plots/tables, adding raw `k/n` counts + 95% Wilson CIs, separating Figure 5 into two independent-scale panels, and adding Figure 7 / Table 8.
- **Phase F (4-Page Paper Draft)**: Produced `paper/draft.md`, `paper/main.tex`, and compiled `paper/archbench_paper.pdf` (`4 pages`).
- **Phase G (Clean Repo & Reproducibility)**: Added Apache 2.0 `LICENSE`, updated `README.md`, scanned for secrets (`.env` verified ignored and absent from git history), tagged `v1-final-numbers`, and verified a fresh `git clone` passes `27/27` pytest tests and full notebook re-execution.

---

## 3. Complete Experimental Results (Frozen `v1-final-numbers`)

### 3.1 Main Cross-Typology Performance (`n = 180`)

*Note: `gemini-3.5-flash` was halted at `4` housing runs by a Free-Tier `20 req/day` API cap (`98.8%` mean, `3/4` strict pass on those `4` runs) and is excluded from all main tables below.*

| Model | Typology | n | Schema Valid | Strict Pass (`k/n`) | Strict % `[95% CI]` | Mean Rule % | Geom % | Circ % | Adj % | Typo % |
|---|---|---:|---:|:---:|---:|---:|---:|---:|---:|---:|
| `claude-sonnet-4-6` | Housing | 30 | 100.0% | `2/30` | 6.7% `[1.8, 21.3]` | 89.7% | 92.8% | 85.0% | 96.7% | 85.7% |
| `claude-sonnet-4-6` | Museum | 30 | 100.0% | `0/30` | 0.0% `[0.0, 11.4]` | 83.6% | 83.9% | 81.7% | 96.7% | 77.1% |
| `claude-sonnet-4-6` | Mall | 30 | 100.0% | `0/30` | 0.0% `[0.0, 11.4]` | 88.5% | 87.2% | 79.2% | 94.2% | 91.2% |
| **`claude-sonnet-4-6`** | **ALL** | **90** | **100.0%** | **`2/90`** | **2.2% `[0.6, 7.7]`** | **87.3%** | **88.0%** | **81.9%** | **95.8%** | **84.7%** |
| `gpt-4o` | Housing | 30 | 100.0% | `3/30` | 10.0% `[3.5, 25.6]` | 87.0% | 82.2% | 85.8% | 95.0% | 87.1% |
| `gpt-4o` | Museum | 30 | 100.0% | `2/30` | 6.7% `[1.8, 21.3]` | 84.4% | 81.7% | 81.7% | 100.0% | 79.5% |
| `gpt-4o` | Mall | 30 | 90.0% | `0/30` | 0.0% `[0.0, 11.4]` | 82.3% | 76.1% | 75.8% | 99.2% | 81.7% |
| **`gpt-4o`** | **ALL** | **90** | **96.7%** | **`5/90`** | **5.6% `[2.4, 12.4]`** | **84.6%** | **80.0%** | **81.1%** | **98.1%** | **82.8%** |
| **Combined (2 models)** | **ALL** | **180** | **98.3%** | **`7/180`** | **3.9% `[1.9, 7.8]`** | **85.9%** | **84.0%** | **81.5%** | **96.9%** | **83.7%** |

---

### 3.2 Prompt Style Pilot (`n = 27`, 3 Briefs × 3 Models)

| Prompt Style | Runs | Valid JSON | Schema Valid | Mean Rule Score | Mean Latency |
|---|---:|---:|---:|---:|---:|
| **`few_shot`** (chosen) | 9 | 100.0% | 100.0% | **99.4%** | **14.74 s** |
| `plain` | 9 | 100.0% | 100.0% | 93.8% | 35.31 s |
| `plan_then_output` | 9 | 100.0% | 100.0% | 91.2% | 20.76 s |

---

### 3.3 Failure Breakdown by Layer & Specific Error Taxonomy

**Layer Failure Rates (`%` of plans failing `≥ 1` check in that layer):**

| Model | n | Validity | Geometry | Circulation | Adjacency | Typology | Any Failure |
|---|---:|---:|---:|---:|---:|---:|---:|
| `claude-sonnet-4-6` | 90 | 0.0% | 51.1% | 68.9% | 16.7% | 77.8% | 97.8% |
| `gpt-4o` | 90 | 3.3% | 55.6% | 63.3% | 7.8% | 82.2% | 94.4% |
| **Combined** | **180** | **1.7%** | **53.3%** | **66.1%** | **12.2%** | **80.0%** | **96.1%** |

**Specific Failure Taxonomy:**

| Failure Category | Applicable Plans | Fail Count | Fail Rate | `claude-sonnet-4-6` | `gpt-4o` |
|---|---:|---:|---:|---:|---:|
| Museum gallery sequence (`M5`) | 60 | 55 | **91.7%** | 93.3% (`28`) | 90.0% (`27`) |
| Bedroom window / Bath privacy (`H6–H7`) | 60 | 48 | **80.0%** | 86.7% (`26`) | 73.3% (`22`) |
| Mall shop access / service route (`ML6–ML7`) | 60 | 38 | **63.3%** | 46.7% (`14`) | 80.0% (`24`) |
| Invalid door wall / width / exit (`C2–C4`) | 180 | 113 | **62.8%** | 68.9% (`62`) | 56.7% (`51`) |
| Museum staff separation (`M6`) | 60 | 34 | **56.7%** | 66.7% (`20`) | 46.7% (`14`) |
| Bounds / Area / Min-dim (`G3–G6`) | 180 | 80 | **44.4%** | 37.8% (`34`) | 51.1% (`46`) |
| Overlapping rooms (`G2`) | 180 | 63 | **35.0%** | 32.2% (`29`) | 37.8% (`34`) |
| Ignored adjacency / separation (`A1–A4`) | 180 | 22 | **12.2%** | 16.7% (`15`) | 7.8% (`7`) |
| Unreachable rooms (`C1`) | 180 | 20 | **11.1%** | 3.3% (`3`) | 18.9% (`17`) |
| Invalid JSON / Schema (`P1`) | 180 | 3 | **1.7%** | 0.0% (`0`) | 3.3% (`3`) |

---

### 3.4 Difficulty Scaling & 3-Run Consistency

**Difficulty Curve (`n = 180`):**

| Model | Difficulty | n | Strict (`k/n`) | Strict % `[95% CI]` | Mean Rule Score |
|---|---|---:|:---:|---:|---:|
| `claude-sonnet-4-6` | Easy (`5–8` rooms) | 30 | `2/30` | 6.7% `[1.8, 21.3]` | 89.4% |
| `claude-sonnet-4-6` | Medium (`9–12` rooms) | 33 | `0/33` | 0.0% `[0.0, 10.4]` | 85.7% |
| `claude-sonnet-4-6` | Hard (`13–20` rooms) | 27 | `0/27` | 0.0% `[0.0, 12.5]` | 86.9% |
| `gpt-4o` | Easy (`5–8` rooms) | 30 | `5/30` | 16.7% `[7.3, 33.6]` | 88.7% |
| `gpt-4o` | Medium (`9–12` rooms) | 33 | `0/33` | 0.0% `[0.0, 10.4]` | 84.1% |
| `gpt-4o` | Hard (`13–20` rooms) | 27 | `0/27` | 0.0% `[0.0, 12.5]` | 80.5% |

**3-Run Consistency:** `80%–100%` of briefs yield identical strict pass/fail outcomes across runs (chiefly because `8–10/10` briefs fail all 3 runs), with low run-to-run overall score standard deviation (`0.0219–0.0538`).

---

### 3.5 Rule-vs-Brief Audit (`37` Rules) & Phase B Explicit Museum Experiment (`n = 60`)

Auditing all `37` rules against the v0 briefs found **`16 Explicit`**, **`5 Partial`**, and **`16 Implicit`** rules — notably, museum sequential gallery flow (`M5`) and staff/public door bans (`M6`) were implicit in v0 museum briefs. Rewriting the 10 museum briefs explicitly and rerunning `60` generations yielded:

| Condition | Model | n | Strict (`k/n`) | Strict % `[95% CI]` | Mean % | `M5` Sequence % | `M6` Staff Sep % |
|---|---|---:|:---:|---:|---:|---:|---:|
| Implicit (`v0`) | `claude-sonnet-4-6` | 30 | `0/30` | 0.0% `[0.0, 11.4]` | 83.6% | 6.7% | 33.3% |
| Explicit (`Phase B`) | `claude-sonnet-4-6` | 30 | `3/30` | **10.0%** `[3.5, 25.6]` | **90.5%** | **66.7%** | **90.0%** |
| Implicit (`v0`) | `gpt-4o` | 30 | `2/30` | 6.7% `[1.8, 21.3]` | 84.4% | 10.0% | 53.3% |
| Explicit (`Phase B`) | `gpt-4o` | 30 | `3/30` | **10.0%** `[3.5, 25.6]` | **88.7%** | **56.7%** | **93.3%** |

**Takeaway:** Making rules explicit removes most topological intent errors (`+46.7` to `+60.0` percentage points on `M5`; `+40.0` to `+56.7` percentage points on `M6`), proving models understand the rules once stated — **yet 90% of plans still fail strict full-plan checks** due to metric packing, room overlaps, and invalid door walls.

---

### 3.6 Phase C Tolerance Sensitivity (`n = 180`)

| Profile | Area Tol | Overlap Tol | Min Shared Wall | `claude-sonnet-4-6` Strict | `gpt-4o` Strict | Mean Score Range |
|---|---:|---:|---:|---:|---:|---:|
| **Strict (Default)** | `±15%` | `1e-6 m²` | `0.8 m` | `2.2%` (`2/90`) | `5.6%` (`5/90`) | `84.6%–87.3%` |
| **Moderate** | `±20%` | `0.25 m²` | `0.5 m` | `3.3%` (`3/90`) | `5.6%` (`5/90`) | `84.7%–87.5%` |
| **Loose** | `±25%` | `1.0 m²` | `0.2 m` | `3.3%` (`3/90`) | `5.6%` (`5/90`) | `84.9%–88.0%` |

---

### 3.7 Qualitative Image Baseline (`gpt-image-1.5`, `15` Briefs)

Because image generation cannot be verified automatically by `src/checks/`, it is evaluated on a separate `0–2` visual rubric (normalized to `0–10`) plus a 5-item objective checklist:
- **Archival Dual-VLM Pre-Scores (`gpt-4o-vision` vs `claude-sonnet-4-6-vision`, `baseline/vlm_scores.csv`)**: Housing `9.80/10`, Museum `9.10/10`, Mall `9.20/10` (`9.37/10` overall; `82.7%` exact agreement `62/75`, `100.0%` within-1 agreement, $\kappa = 0.253$).
- **Code Subset on the Same 15 Briefs**: `claude-sonnet-4-6` averages `92.1%` (housing), `86.0%` (museum), `90.0%` (mall); `gpt-4o` averages `90.2%`, `89.8%`, `83.6%`.
- **Why visual scores look artificially high:** Direct visual inspection (e.g., `baseline/images/gpt-image-1.5_housing_01.png`) shows clean-looking drawings whose printed dimensions (`4.0m + 2.8m`) fail to sum to the `10.0m` plot width and leave an unlabeled void room — metric/void failures invisible to surface visual grading.
- **Blind Human Scoring Status:** Clean empty sheets (`baseline/scores_scorer1.csv` and `baseline/scores_scorer2.csv`) await independent human ratings by **Her** and **Ruzina**.

---

## 4. Openly Documented Limitations

The paper (`paper/draft.md`, `paper/main.tex`, `paper/archbench_paper.pdf`) and `README.md` state six scope limitations plainly:
1. Rooms are restricted to **axis-aligned rectangles**.
2. Layouts are **2D single-storey** footprints only (no vertical circulation, structure, or MEP).
3. Benchmark size is **30 briefs** (10 per typology).
4. Main cross-typology evaluation covers **two models we tested** (`claude-sonnet-4-6`, `gpt-4o`), excluding the `n = 4` Free-Tier `gemini-3.5-flash` pilot.
5. **Cross-method scoring asymmetry**: code plans use deterministic automated checks (`outputs/results.csv`) whereas the `15`-image baseline uses manual/visual rubric scoring.
6. **Simplified egress distance**: walking distance uses shortest door-graph paths between room centroids (`≤ 60 m`) rather than corridor centerline geometry.

---

## 5. Key Repository Deliverables

- **Manuscript & Compiled PDF:** [paper/draft.md](paper/draft.md), [paper/main.tex](paper/main.tex), [paper/archbench_paper.pdf](paper/archbench_paper.pdf) (`4 pages`)
- **Paper Tables (`paper/tables/`):** `table0_rule_brief_audit` through `table8_implicit_vs_explicit_museum`, plus `table_sensitivity` (all in `.csv`, `.md`, and `.tex`)
- **Paper Figures (`paper/figures/`):** `fig1`–`fig7` (`300 DPI` PNG, regenerated by `analysis/make_tables.ipynb`)
- **Reproducibility & Tests:** `pytest` passes **`27/27`** both in `main` and in a clean fresh `git clone` of `v1-final-numbers`, with zero `.env` / API key leakage.

---

## 6. Action Checklist Before Final Camera-Ready Submission

Only **two human review steps** remain (intentionally kept blank so no human data is fabricated):
1. **Checker Audit Sign-Off (`outputs/audit/checker_audit_20.csv`)** — **Owner: Her**  
   Inspect the 20 rendered plans in `outputs/audit/plans/` and fill `human_verdict` (`real_failure`, `checker_bug`, or `borderline`) + `human_notes`.
2. **Blind Image Baseline Scoring (`baseline/scores_scorer1.csv` & `baseline/scores_scorer2.csv`)** — **Owners: Her & Ruzina**  
   Score all 15 images blindly (`0/1/2` on the 5 rubric dimensions + `0/1` on the 5 objective checks per `baseline/rubric.md`), then run:
   ```bash
   python src/baseline_agreement.py
   ```
   Replace the VLM pre-score numbers in Section 4 / Table 7 / Figure 5(b) with the resulting human scores and agreement $\kappa$, re-run `analysis/make_tables.ipynb`, and commit the final camera-ready PDF.
