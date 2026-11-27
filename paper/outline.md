# ArchBench Paper Outline

**Working Title:** *Floor Plans as Code: Evaluating Structured Spatial Reasoning in LLMs vs. Image Generation*

## 1. Research Question
Can frontier LLMs generate geometrically valid, code-compliant, and circulation-consistent architectural floor plans as structured JSON — and how do they compare against text-to-image baselines?

## 2. Benchmark Design
- **Format:** Axis-aligned rectangular floor plans (`schema/plan_schema.json`, units in metres).
- **Typologies:**
  1. Housing (`12 × 10 m`, 2-bedroom apartment)
  2. Museum (`20 × 15 m`, small art museum)
  3. Mall (`30 × 25 m`, neighborhood shopping mall)
- **Verification Suite (`rules.md`):**
  - Geometry (`G1`–`G5`)
  - Circulation (`C1`–`C4`)
  - Adjacency (`A1`–`A4`)
  - Typology (`H1`–`H5`, `M1`–`M4`, `ML1`–`ML5`)

## 3. Experimental Protocol
- **Structured JSON LLMs:** Gemini 2.5 Pro, GPT-4o, Claude Sonnet 4 (`N = 5` runs per typology).
- **Image-Generation Baseline:** Scored manually with `baseline/rubric.md` into `baseline/scores.csv`.
- **Reproducibility:** `src/generate.py` -> `src/evaluate.py` -> `analysis/make_tables.ipynb`.
