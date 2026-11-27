# ArchBench Team Evaluation & Pre-Paper Report

**Date:** 2026-11-27  
**Repository:** `d:\Github\archbench-plans`  
**Status:** Phases 0–5 complete and verified (`26/26` `pytest` checks passing; notebook executed end-to-end).

## Executive Summary

Frontier LLMs reliably generate syntactically valid JSON floor plans (`96.7–100%` schema validity), yet **94.6% (174/184)** of all evaluated plans violate at least one geometric, circulation, or typology rule. Strict 100%-valid plan pass rates drop from **housing** (`6.7–10.0%`) to **museum** (`0.0–6.7%`) and **mall** (`0.0%` across all 60 runs), while VLM rubric scoring of text-to-image baselines (`93.7%` mean) masks geometric and arithmetic defects caught by deterministic code checkers.

## 1. What We Built & Verified (Phases 0–5)

- **Schema & Pipeline (`schema/plan_schema.json`, `src/{parse,render,evaluate}.py`)**: Axis-aligned rectangular JSON format in metres, Shapely/BFS/typology verification, PNG/SVG rendering, and per-rule CSV export (`26/26` `pytest` checks passing).
- **30-Brief Suite & Multi-Model Generation (`briefs/`, `src/generate.py`)**: 10 housing, 10 museum, and 10 mall briefs; 3-style prompt pilot (`few_shot` selected at `99.4%` mean score and `14.74s` latency); `270` logged runs in `outputs/run_log.jsonl` (`90` `claude-sonnet-4-6`, `90` `gpt-4o`, `90` `gemini-3.5-flash` with `86` Free-Tier daily quota errors).
- **21–22 Programmatic Checks (`src/checks/`, `rules.md`)**: Validity (`P1`), Geometry (`G1`–`G6`), Circulation (`C1`–`C4`), Adjacency (`A1`–`A4` with ≥0.8 m shared walls), Housing (`H1`–`H7`), Museum (`M1`–`M7` incl. sequence & staff separation), and Mall (`ML1`–`ML8` incl. shop circulation & exit spacing).
- **Image-Generation Baseline (`baseline/`, `src/baseline_*.py`)**: 15 PNG plans generated with `gpt-image-1.5`, dual VLM rubric scoring (`82.7%` exact agreement, $\kappa = 0.253$, `93.7%` mean score), and explicit manual-vs-automated fairness documentation.
- **Automated Analysis (`analysis/make_tables.ipynb`)**: Executed via `jupyter nbconvert`, exporting 7 tables (`paper/tables/table1..7.{csv,md,tex}`) and 8 figures (`paper/figures/fig1..fig6_*.png`).

## 2. Key Decisions Needed Before Paper Writing

1. **Complete `gemini-3.5-flash` (`n=4` -> `n=90`) or Scope Main Tables to 2 Full Models:** Use `--resume` with a billed Google API key to finish the remaining 86 runs, or explicitly isolate the `n=4` Gemini Free-Tier runs from the `n=90` Claude/GPT-4o tables.
2. **Collect Human Scorer Ratings (`Her` & `Ruzina`):** Replace or supplement the VLM baseline scores in `baseline/scores_scorer1.csv` and `baseline/scores_scorer2.csv`, then run `python src/baseline_agreement.py`.
3. **Confirm Museum Sequence (`M5`) Brief Alignment:** Decide whether `M5`'s `91.7%` failure rate is reported as an implicit architectural failure under open-ended museum prompts or if `briefs/museum_*.json` should explicitly instruct ordered gallery progression and be re-run.
4. **Draft Manuscript (`paper/main.tex` / `paper/draft.md`):** Pull directly from `paper/tables/*.tex` and `paper/figures/*.png` after items 1–3 are finalized.
