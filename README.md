# ArchBench: Benchmarking LLM-Generated Floor Plans

> **Can LLMs generate valid architectural floor plans as structured JSON?**

ArchBench is a reproducible benchmark that tests whether large language models can produce
geometrically valid, code-compliant, and functionally correct floor plans — and compares
structured generation (JSON) against image-based generation.

## Overview

LLMs are increasingly used for creative and spatial reasoning tasks. This benchmark evaluates
their ability to generate floor plans that satisfy:

- **Geometric constraints** — no overlaps, rooms within bounds, minimum dimensions
- **Circulation rules** — all rooms reachable, valid door placement, accessibility
- **Adjacency requirements** — kitchens near dining, bathrooms not opening to kitchens
- **Typology programs** — housing, museum, and mall each have required room types and sizes

## Models Under Test

| Model | Provider | Version | Notes |
|-------|----------|---------|-------|
| Gemini 3.5 Flash | Google | `gemini-3.5-flash` | Fast multi-modal reasoning (free-tier eligible) |
| GPT-4o | OpenAI | `gpt-4o` | Multi-modal, general purpose |
| Claude Sonnet 4.6 | Anthropic | `claude-sonnet-4-6` | Strong at structured output |

## Building Typologies

| Typology | Plot Size | Required Rooms | Brief |
|----------|-----------|---------------|-------|
| Housing | 12×10 m | 2 bed, 1 bath, kitchen, living, hallway | `briefs/housing.json` |
| Museum | 20×15 m | lobby, 3 galleries, exhibit, WC, office, storage | `briefs/museum.json` |
| Mall | 30×25 m | entrance, corridor, 4 retail, anchor, food court, 2 WC | `briefs/mall.json` |

## Repository Structure

```
archbench-plans/
├── README.md
├── requirements.txt
├── briefs/                   # LLM prompt specifications
│   ├── housing.json
│   ├── museum.json
│   └── mall.json
├── rules.md                  # All evaluation rules with sources
├── schema/plan_schema.json   # JSON Schema for plan format
├── src/
│   ├── generate.py           # LLM calling and raw output saving
│   ├── parse.py              # JSON schema validation
│   ├── checks/
│   │   ├── geometry.py       # Overlap, bounds, area checks
│   │   ├── circulation.py    # Door graph, reachability
│   │   ├── adjacency.py      # Required/forbidden neighbors
│   │   └── typology.py       # Housing/museum/mall rules
│   ├── render.py             # JSON → SVG/PNG visualization
│   └── evaluate.py           # Run all checks, produce CSV
├── tests/                    # Hand-crafted good and bad plans
├── outputs/
│   ├── raw/                  # Raw LLM responses
│   ├── plans/                # Parsed plan JSONs
│   └── results.csv           # Evaluation results
├── baseline/                 # Image-generator outputs
├── analysis/                 # Notebooks and tables
└── paper/                    # Paper drafts
```

## Quick Start

```bash
# 1. Clone and install
git clone https://github.com/<your-org>/archbench-plans.git
cd archbench-plans
pip install -r requirements.txt

# 2. Run the sample evaluation and test suite (no API keys needed)
python src/evaluate.py --sample --render
python -m unittest discover -s tests -v

# 3. Preview prompts without calling LLM APIs
python src/generate.py --model all --typology all --dry-run

# 4. Generate plans across all 30 briefs (3 runs each) with the selected few-shot prompt style
python src/generate.py --model all --typology all --runs 3 --style few_shot --resume

# 5. Compute parse rates across raw outputs
python src/parse.py --dir outputs/raw --out outputs/parse_report.csv

# 6. Evaluate all parsed plans
python src/evaluate.py --input-dir outputs/plans --render --csv outputs/results.csv
```

## Plan Format

Plans are JSON objects with axis-aligned rectangles. Units are **metres**.

```json
{
  "plot": {"width": 12.0, "height": 10.0},
  "rooms": [
    {"id": "r1", "type": "living", "x": 0, "y": 0, "w": 5, "h": 4}
  ],
  "doors": [
    {"a": "outside", "b": "r1", "width": 1.0}
  ],
  "windows": [
    {"room": "r1", "wall": "south", "width": 1.5}
  ]
}
```

**Key rules:**
- Rooms are non-overlapping rectangles within the plot
- Doors connect rooms that share a wall (or `"outside"` for entrances)
- Door width on shared wall must be ≤ shared wall length
- Every room must be reachable from `"outside"` via door graph

## Evaluation Metrics

Each plan is scored on **21–22 rules** across four categories (21 for housing/museum, 22 for mall):

| Category | Rules | Description |
|----------|-------|-------------|
| Geometry | G1–G6 | Positive dims, no overlap, within bounds, area ≤ plot, min size, ±15% target area |
| Circulation | C1–C4 | Reachability (BFS), wall sharing, door width, exterior door |
| Adjacency | A1–A4 | Meaningful shared walls (≥ 0.8 m), kitchen–living, bathroom–kitchen, bedroom exterior, service–entry separation |
| Typology | H1–H7 / M1–M7 / ML1–ML8 | Program sizes, windows/privacy (housing), gallery sequence/staff/exit distance (museum), shop access/service route/exit spacing (mall) |

**Overall score** = fraction of applicable rules passed.

## Methodology

1. **Prompt**: Each LLM receives the same brief + schema + rules
2. **Generate**: N runs per model per typology (default N=5)
3. **Parse**: Extract JSON, validate against schema
4. **Check**: Run geometry, circulation, adjacency, typology checks
5. **Score**: Fraction of rules passed per category and overall
6. **Render**: Visualize plans for qualitative comparison
7. **Compare**: Structured JSON vs. image-generated baselines

## License

Apache 2.0
