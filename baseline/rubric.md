# Image-Generator Baseline Scoring Rubric

To compare structured JSON floor-plan generation against direct image generation (e.g., Imagen / GPT Image / Flux), generated floor-plan images in `baseline/` are manually scored against the same architectural criteria as the programmatic checks in `src/checks/`.

## Scoring Protocol

Each image is evaluated on a binary (`1` = pass, `0` = fail) scale for each applicable criterion:

1. **Program Completeness (`H1` / `M1` / `ML1`)**: Are all requested rooms present and legible?
2. **Geometric Consistency (`G2`–`G5`)**:
   - No impossible/overlapping room boundaries or Escher-like wall junctions
   - Plausible proportions and room dimensions
3. **Circulation & Doors (`C1`–`C4`)**:
   - At least one exterior entrance
   - Every enclosed room has a visible doorway connecting it to the circulation graph
4. **Adjacency (`A1`–`A4`)**:
   - Functional adjacencies respected (e.g., kitchen near living/dining, service away from main entrance)
5. **Dimensional Fidelity**:
   - Are drawn labels/scale consistent with the requested plot (`12×10m`, `20×15m`, `30×25m`)?

Record scores in `baseline/scores.csv` so `analysis/make_tables.ipynb` can compare image-generation baselines directly against structured JSON LLM results in `outputs/results.csv`.
