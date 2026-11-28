# ArchBench: Floor Plans as Code

> **Can language models generate architecturally valid floor plans as structured JSON?**

ArchBench is a reproducible benchmark for evaluating structured architectural floor-plan synthesis across 30 design briefs (`housing_01`–`10`, `museum_01`–`10`, `mall_01`–`10`) and comparing deterministic coordinate generation against pixel-based image generation (`gpt-image-1.5`).

ArchBench Live Link: [archbench](https://archbench-nu.vercel.app)

---

## Overview

Each generated plan is represented as axis-aligned 2D rectangles in metres (`schema/plan_schema.json`) and evaluated deterministically in `src/checks/` across **21–22 rules** (5 verification layers):

1. **Validity (`P1`)** — valid JSON matching `schema/plan_schema.json`, unique room IDs, `"outside"` reserved.
2. **Geometry (`G1–G6`)** — positive dimensions, zero Shapely overlaps (`G2`), `plot.contains(room)` (`G3`), room area sum ≤ plot area (`G4`), minimum room side ≥ `1.5 m` (`G5`), and area within `±15%` of plot area (`G6`).
3. **Circulation (`C1–C4`)** — BFS reachability from `"outside"` (`C1`), connected door endpoints sharing a wall ≥ door width (`C2`), door width ≥ `0.8 m` (`C3`), and ≥ 1 exterior door (`C4`).
4. **Adjacency (`A1–A4`)** — meaningful shared wall ≥ `0.8 m` (excluding corner point touches): kitchen–living/dining (`A1`), bathroom–kitchen door ban (`A2`), bedroom exterior wall (`A3`), service–entrance separation (`A4`).
5. **Typology (`H1–H7`, `M1–M7`, `ML1–ML8`)** — room counts/areas, bedroom exterior windows (`H6`), bathroom privacy (`H7`), sequential museum gallery order (`M5`), staff/public separation (`M6`), mall shop circulation access (`ML6`), back-of-house service route (`ML7`), and centroid door-graph exit distance / exit spacing (`M7`, `ML8`).

---

## Results Summary (`v1-final-numbers`)

Across **180 full-sweep plans** (`30 briefs × 3 runs × 2 models`, `temperature=0.2`, `max_tokens=16384`, `few_shot` prompting):

| Model | Typology | n | Schema Valid | Strict Pass (`k/n`) | Strict % `[95% CI]` | Mean Rule % |
|---|---|---:|---:|:---:|---:|---:|
| `claude-sonnet-4-6` | Housing | 30 | 100.0% | `2/30` | 6.7% `[1.8, 21.3]` | 89.7% |
| `claude-sonnet-4-6` | Museum | 30 | 100.0% | `0/30` | 0.0% `[0.0, 11.4]` | 83.6% |
| `claude-sonnet-4-6` | Mall | 30 | 100.0% | `0/30` | 0.0% `[0.0, 11.4]` | 88.5% |
| `gpt-4o` | Housing | 30 | 100.0% | `3/30` | 10.0% `[3.5, 25.6]` | 87.0% |
| `gpt-4o` | Museum | 30 | 100.0% | `2/30` | 6.7% `[1.8, 21.3]` | 84.4% |
| `gpt-4o` | Mall | 30 | 90.0% | `0/30` | 0.0% `[0.0, 11.4]` | 82.3% |
| **Combined (2 models)** | **ALL** | **180** | **98.3%** | **`7/180`** | **3.9% `[1.9, 7.8]`** | **85.9%** |

Key findings:
- **Difficulty scaling:** Strict full-plan pass rates drop to **0.0%** across all Medium (`9–12` rooms) and Hard (`13–20` rooms) briefs, and across all 60 Mall runs.
- **Implicit vs. Explicit Museum Study (`n=60`):** Making `M5` (gallery order) and `M6` (staff separation) explicit in `briefs/explicit/` raises `M5` pass rate from `6.7%–10.0%` to `66.7%` (`claude-sonnet-4-6`) and `56.7%` (`gpt-4o`), and `M6` to `90.0%–93.3%`, yet strict 100% plan pass rates remain capped at `10.0%` (`3/30`) per model.
- **Tolerance Sensitivity:** Loosening thresholds from Strict (`±15%` area, `1e-6 m²` overlap, `0.8 m` adj) to Loose (`±25%` area, `1.0 m²` overlap, `0.2 m` adj) shifts strict pass rates only from `2.2%` to `3.3%` (`3/90`) for `claude-sonnet-4-6` and leaves `gpt-4o` unchanged at `5.6%` (`5/90`).
- **Pilot note:** `gemini-3.5-flash` hit a Free-Tier `20 req/day` quota after `4` housing runs (`n=4` pilot, `98.8%` mean) and is excluded from the main cross-typology tables.
- **Image Baseline:** 15 `gpt-image-1.5` images (`5` per typology) are included with VLM pre-scores (`baseline/vlm_scores.csv`) and clean blind human scoring templates (`baseline/scores_scorer1.csv`, `baseline/scores_scorer2.csv`).

---

## Repository Structure

```text
archbench-plans/
├── LICENSE                       # Apache License 2.0
├── README.md
├── requirements.txt
├── rules.md                      # Canonical rule specifications (P1, G1-G6, C1-C4, A1-A4, H1-H7, M1-M7, ML1-ML8)
├── schema/plan_schema.json       # JSON Schema for axis-aligned floor plans
├── briefs/
│   ├── housing_01.json..10.json  # 10 housing briefs
│   ├── museum_01.json..10.json   # 10 v0 museum briefs (implicit M5/M6)
│   ├── mall_01.json..10.json     # 10 mall briefs
│   └── explicit/                 # 10 explicit museum briefs (Phase B)
├── src/
│   ├── generate.py               # LLM runner (--briefs-dir / --output-dir support)
│   ├── parse.py                  # JSON extraction & schema validation
│   ├── evaluate.py               # Rule engine producing results.csv
│   ├── audit_and_sensitivity.py  # 20-plan human audit exporter + tolerance sensitivity sweep
│   ├── baseline_generate.py      # 15-brief image baseline generator + blind CSV init
│   ├── baseline_vlm_score.py     # Archival dual-VLM scorer (writes baseline/vlm_*)
│   ├── baseline_agreement.py     # Blind human agreement + 5-item checklist calculator
│   ├── render.py                 # Floor-plan PNG/SVG renderer
│   └── checks/                   # geometry.py, circulation.py, adjacency.py, typology.py
├── tests/                        # Pytest verification suite
├── outputs/
│   ├── raw/ & plans/             # v0 raw outputs, parsed plans, and results.csv
│   ├── explicit/                 # Phase B explicit museum runs and results.csv
│   ├── audit/                    # 20-plan manual audit worksheet & PNGs
│   └── sensitivity_results.csv   # Strict / Moderate / Loose sweep across 180 plans
├── baseline/                     # 15 baseline images, blind human CSVs, rubric, VLM archive
├── analysis/
│   └── make_tables.ipynb         # Reproducible tables (1-8, sensitivity) & figures (1-7)
└── paper/
    ├── draft.md                  # Markdown manuscript
    ├── main.tex                  # LaTeX manuscript
    ├── archbench_paper.pdf       # Compiled 4-6 page paper
    ├── tables/                   # CSV / MD / TeX paper tables (including rule audit table0)
    └── figures/                  # Publication figures (300 DPI PNG)
```

---

## How to Run

### 1. Setup & Tests (no API keys required)

```bash
git clone <repo-url>
cd archbench-plans
pip install -r requirements.txt
python -m pytest -v
```

### 2. Re-evaluate Plans, Audit Pack, & Sensitivity

```bash
# Re-evaluate all main plans
python src/evaluate.py --input-dir outputs/plans --render --csv outputs/results.csv

# Re-evaluate Phase B explicit museum plans
python src/evaluate.py --input-dir outputs/explicit/plans --briefs-dir briefs/explicit --csv outputs/explicit/results.csv

# Export 20-plan audit pack & run Strict/Moderate/Loose sensitivity
python src/audit_and_sensitivity.py
```

### 3. Regenerate Paper Tables & Figures

```bash
jupyter nbconvert --to notebook --execute --inplace analysis/make_tables.ipynb
```

### 4. Generate Plans (requires `.env` API keys — never commit `.env`)

```bash
python src/generate.py --model all --typology all --dry-run
python src/generate.py --model claude-sonnet-4-6 gpt-4o --briefs-dir briefs/explicit --output-dir outputs/explicit --runs 3 --style few_shot --resume
```

### 5. Baseline Human Agreement

Once both human scorers fill `0/1/2` ratings and binary checklist items in `baseline/scores_scorer1.csv` and `baseline/scores_scorer2.csv`, run:

```bash
python src/baseline_agreement.py
```

---

## Limitations

1. **Axis-aligned rectangular rooms only** (`x, y, w, h`), excluding L-shaped or diagonal geometry.
2. **2D single-storey footprints only**, omitting stairs, elevators, structural grids, and MEP systems.
3. **30-brief suite** (`10` per typology).
4. **Two models in the main comparison** (`claude-sonnet-4-6` and `gpt-4o`; `gemini-3.5-flash` excluded from main tables after `n=4` Free-Tier quota limit).
5. **Qualitative 15-image baseline** scored on a visual rubric rather than deterministic code checks (explicit cross-method fairness asymmetry).
6. **Simplified egress distance**, computed via shortest door-graph room-centroid paths (`≤ 60 m`) rather than corridor centerline geometry.

---

## License

Released under the [Apache License 2.0](LICENSE).
