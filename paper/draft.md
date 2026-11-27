# Floor Plans as Code: Evaluating Structured Spatial Reasoning in Language Models vs. Image Generation

**Authors:** Sherlyn Mohan, Ruzina, and Vishal S. Pandey  
**Repository:** `archbench-plans` (Apache 2.0)

---

## Abstract

Can language models generate architecturally valid floor plans when asked to emit structured coordinates rather than pixels? We introduce **ArchBench**, a reproducible benchmark of 30 architectural briefs spanning housing (`10`), museums (`10`), and shopping malls (`10`), evaluated deterministically across five layers: format validity, 2D Shapely geometry, door-graph circulation, boundary adjacency, and typology-specific rules. Across 180 full-sweep plans from the two models we tested (`claude-sonnet-4-6` and `gpt-4o`, 3 runs per brief), syntactic compliance is high (`98.3%` schema validity) and mean rule pass rates average `85.9%`, yet **only 3.9% (`7/180`, 95% CI `[1.9%, 7.8%]`) satisfy all applicable rules without error** (`96.1%` fail at least one check). Strict pass rates drop from housing (`6.7%–10.0%`) and museums (`0.0%–6.7%`) to malls (`0.0%` across all 60 runs), and fall to `0.0%` on every medium (`9–12` rooms) and hard (`13–20` rooms) brief. A rule-vs-brief audit shows that implicit conventions drive part of the gap: making museum gallery sequencing (`M5`) and staff separation (`M6`) explicit raises `M5` compliance from `6.7%–10.0%` to `56.7%–66.7%` and `M6` to `90.0%–93.3%`, yet strict full-plan pass rates remain capped at `10.0%` (`3/30`). Tolerance sensitivity analysis confirms that strict pass rates shift by at most `1.1` percentage points even under loose geometry thresholds. Finally, on a 15-brief qualitative comparison against `gpt-image-1.5`, visual rubric scores appear high (`9.37/10` VLM pre-score), illustrating how visual evaluation misses metric arithmetic and void-space errors exposed by deterministic code checks.

---

## 1. Introduction

Architectural floor-plan synthesis requires simultaneous adherence to geometric packing (non-overlapping rooms inside a plot), topological connectivity (every room reachable through valid doorways on shared walls), and domain-specific building codes (daylight walls, privacy, sequential exhibition flow, and back-of-house separation). Text-to-image generators produce visually persuasive blueprints at a glance, yet cannot guarantee exact room areas, wall alignment, or egress paths. Generating floor plans as structured code (JSON) makes every geometric and topological constraint machine-verifiable.

Rather than relying on qualitative visual impressions, ArchBench treats floor-plan generation as a deterministic verification problem. We evaluate the models we tested on 30 diverse briefs across three building types—housing, museums, and malls—and isolate *prompt underspecification* from *spatial reasoning limits* through a controlled implicit-vs-explicit museum study and a tolerance sensitivity sweep.

---

## 2. Benchmark Design & Rule-vs-Brief Audit

### 2.1 Plan Representation & 30-Brief Suite
Every plan is represented as a JSON object (`schema/plan_schema.json`) in metres on a rectangular plot `(width, height)`, containing axis-aligned rooms `(id, type, x, y, w, h)`, doors `(a, b, width)` linking rooms or `"outside"`, and optional exterior windows `(room, wall, width)`. Our benchmark suite comprises 30 briefs:
- **Housing (`housing_01`–`10`)**: `80–252 m²` plots requiring `5–12` rooms (from compact one-bedroom units to four-bedroom courtyard/penthouse layouts).
- **Museum (`museum_01`–`10`)**: `252–704 m²` plots requiring `6–17` rooms (lobbies, ordered galleries, exhibit halls, restrooms, offices, storage, mechanical spaces).
- **Mall (`mall_01`–`10`)**: `468–1,280 m²` plots requiring `9–20` rooms (entrances, corridors, retail units, anchor stores, food courts, restrooms, service routes).

### 2.2 Verification Layers
Each plan is checked across **21 rules (housing/museum)** or **22 rules (mall)** implemented in `src/checks/`:
1. **Validity (`P1`)**: Valid JSON matching `plan_schema.json`, unique room IDs, `"outside"` reserved.
2. **Geometry (`G1`–`G6`)**: Positive dimensions, zero Shapely overlap (`G2`), `plot.contains(room)` (`G3`), area sum ≤ plot area (`G4`), side ≥ `1.5 m` (`G5`, IBC §1208.3), and total area within `±15%` of plot area (`G6`).
3. **Circulation (`C1`–`C4`)**: BFS reachability of every room from `"outside"` (`C1`), valid door endpoints sharing a wall ≥ door width (`C2`), door width ≥ `0.8 m` (`C3`), and ≥ 1 exterior door (`C4`).
4. **Adjacency (`A1`–`A4`)**: Meaningful shared wall ≥ `0.8 m` (ignoring point touches) for kitchen–living/dining (`A1`), bathroom–kitchen door ban (`A2`), bedroom exterior wall (`A3`), and service–entrance separation (`A4`).
5. **Typology (`H1`–`H7`, `M1`–`M7`, `ML1`–`ML8`)**: Program minimums and areas (`H1`–`H5`, `M1`–`M2`, `ML1`–`ML3`), bedroom declared exterior window (`H6`) and bathroom privacy (`H7`), sequential shortest-path gallery order (`M5`) and staff/public door separation (`M6`), mall shop direct circulation access (`ML6`), back-of-house route separation (`ML7`), and door-graph centroid exit distance ≤ `60 m` (`M7`, `ML8`) plus multi-exit spacing ≥ `5 m` (`ML8`).

### 2.3 Rule-vs-Brief Audit
Auditing all 37 rules against the v0 briefs (`table0_rule_brief_audit.csv`) found **16 Explicit**, **5 Partial**, and **16 Implicit** rules. Notably, museum gallery sequencing (`M5`) and staff-to-public door bans (`M6`) were implicit in v0 museum briefs, motivating our controlled Phase B experiment.

---

## 3. Experimental Method

- **Models Tested:** We focus the main cross-typology evaluation on two models with complete 90-run sweeps (`temperature=0.2`, `max_tokens=16384` to prevent thinking/output truncation): `claude-sonnet-4-6` and `gpt-4o`. A third model (`gemini-3.5-flash`) was halted after 4 housing runs by the Free Tier `20 requests/day` cap (`86` API errors) and is excluded from main tables (noted only as a limited `n=4` pilot averaging `98.8%`, `3/4` strict pass).
- **Prompt Selection:** On a 3-brief × 3-model pilot (`n=9` per style), `few_shot` achieved `100%` schema validity, `99.4%` mean rule score, and `14.74 s` latency, outperforming `plain` (`93.8%`, `35.31 s`) and `plan_then_output` (`91.2%`, `20.76 s`), and was selected for all full sweeps. Invalid JSON/schema outputs were never retried.
- **Explicit Museum Study (Phase B):** Without altering v0 files (`v0-results`), we created `briefs/explicit/museum_01..10.json` stating `M5`, `M6`, `M2`, `M7`, `G4`/`G6`, `C3`, and `A4` explicitly, and ran 60 new generations (3 runs × 10 briefs × 2 models).
- **Sensitivity & Audit (Phase C):** We re-evaluated all 180 main plans under Moderate (`±20%` area, `0.25 m²` overlap, `0.5 m` adj) and Loose (`±25%` area, `1.0 m²` overlap, `0.2 m` adj) thresholds, and prepared a 20-plan rendered audit sheet (`outputs/audit/checker_audit_20.csv`).
- **Image Baseline (Phase 4):** We generated 15 images (5 per typology) using `gpt-image-1.5` from plain-language prompts, with blind human scoring templates (`0–2` rubric + 5 objective checks) and VLM pre-scores (`gpt-4o-vision` vs. `claude-sonnet-4-6-vision`).

---

## 4. Results

### 4.1 Overall Performance & Difficulty Scaling
Across 180 main evaluations (`Table 1`), `claude-sonnet-4-6` achieves `100.0%` schema validity (`87.3%` mean rule score) and `gpt-4o` achieves `96.7%` (`84.6%` mean rule score). Yet strict full-plan validity is only **2.2% (`2/90`, 95% CI `[0.6%, 7.7%]`)** for `claude-sonnet-4-6` and **5.6% (`5/90`, 95% CI `[2.4%, 12.4%]`)** for `gpt-4o` (`3.9%`, `7/180` combined). Performance degrades sharply with building complexity: strict pass rates fall from `6.7%` (`2/30`) and `16.7%` (`5/30`) on Easy (`5–8` rooms) briefs to **0.0% (`0/60` per model)** across all Medium (`9–12` rooms) and Hard (`13–20` rooms) briefs. On 3-run consistency, `80–100%` of briefs yield identical strict pass/fail outcomes across runs (`9–10/10` consistently failing on museums and malls), with low score standard deviation (`0.022–0.054`).

| Model | Typology | n | Schema Valid | Strict Pass (`k/n`) | Strict % (95% CI) | Mean Rule % |
|---|---|---:|---:|:---:|---:|---:|
| `claude-sonnet-4-6` | Housing | 30 | 100.0% | `2/30` | 6.7% `[1.8, 21.3]` | 89.7% |
| `claude-sonnet-4-6` | Museum | 30 | 100.0% | `0/30` | 0.0% `[0.0, 11.4]` | 83.6% |
| `claude-sonnet-4-6` | Mall | 30 | 100.0% | `0/30` | 0.0% `[0.0, 11.4]` | 88.5% |
| `gpt-4o` | Housing | 30 | 100.0% | `3/30` | 10.0% `[3.5, 25.6]` | 87.0% |
| `gpt-4o` | Museum | 30 | 100.0% | `2/30` | 6.7% `[1.8, 21.3]` | 84.4% |
| `gpt-4o` | Mall | 30 | 90.0% | `0/30` | 0.0% `[0.0, 11.4]` | 82.3% |
| **Combined (2 models)** | **ALL** | **180** | **98.3%** | **`7/180`** | **3.9% `[1.9, 7.8]`** | **85.9%** |

### 4.2 Failure Taxonomy & Sensitivity Analysis
Failure rates by layer are `1.7%` (Validity), `12.2%` (Adjacency), `53.3%` (Geometry), `66.1%` (Circulation), and `80.0%` (Typology). The dominant failure categories are museum gallery sequence `M5` (`91.7%`, `55/60`), housing bedroom windows / bathroom privacy `H6`–`H7` (`80.0%`, `48/60`), mall shop access / service route `ML6`–`ML7` (`63.3%`, `38/60`), invalid door wall-sharing `C2`–`C4` (`62.8%`, `113/180`), museum staff separation `M6` (`56.7%`, `34/60`), bounds/area/min-dim `G3`–`G6` (`44.4%`, `80/180`), and overlapping rooms `G2` (`35.0%`, `63/180`). Under tolerance sensitivity (`Table sensitivity`), loosening thresholds from Strict to Loose (`±25%` area, `1.0 m²` overlap, `0.2 m` adjacency) shifts strict pass rates only from `2.2%` to `3.3%` (`3/90`) for `claude-sonnet-4-6` and leaves `gpt-4o` unchanged at `5.6%` (`5/90`).

### 4.3 Implicit vs. Explicit Museum Briefs
Making `M5` and `M6` explicit (`n=30` per model) raised `M5` compliance from `6.7%` to `66.7%` (`claude-sonnet-4-6`) and `10.0%` to `56.7%` (`gpt-4o`), and `M6` from `33.3%` to `90.0%` and `53.3%` to `93.3%`. Mean scores climbed to `90.5%` and `88.7%`, yet strict 100%-valid pass rates still reached only **10.0% (`3/30`)** per model, confirming that geometric and door-wall failures persist even under explicit instructions.

---

## 5. Image Baseline Comparison & Limitations

On the 15-brief qualitative subset (`Figure 5`), `gpt-image-1.5` received high VLM rubric pre-scores (`9.80/10` housing, `9.10/10` museum, `9.20/10` mall; `82.7%` inter-VLM agreement, $\kappa=0.253$), pending blind human scoring by two independent raters using the 0–2 rubric plus 5 objective checks. Direct inspection of `gpt-image-1.5_housing_01.png` illustrates why images score higher visually: despite clean drafting, labeled room widths (`4.0m + 2.8m`) fail to sum to the `10.0m` plot width and leave an unlabeled sealed void room.

**Limitations:** We explicitly note six scope constraints: (1) axis-aligned rectangular rooms only; (2) 2D layouts only (no vertical circulation or MEP systems); (3) 30 briefs (10 per typology); (4) 2 models in the main comparison (`gemini-3.5-flash` excluded due to Free Tier quota); (5) a small qualitative 15-image baseline evaluated via manual/visual rubric rather than deterministic code checks (a cross-method fairness asymmetry); and (6) simplified exit-distance checks using door-graph centroid paths.
