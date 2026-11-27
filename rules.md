# ArchBench Evaluation Rules

Every rule that the benchmark checks, with its identifier, description, and source.

## 0. Format & Structural Integrity (Pre-checks)

| ID | Rule | Source |
|----|------|--------|
| P1 | Output must parse as valid JSON matching `schema/plan_schema.json` with unique room IDs (and `"outside"` reserved) | Benchmark format |

## 1. Geometry Rules

| ID | Rule | Source |
|----|------|--------|
| G1 | All rooms must be axis-aligned rectangles with `w > 0` and `h > 0` | Format constraint |
| G2 | No two rooms may overlap (intersection area must be 0) | Physical constraint |
| G3 | Every room must be fully contained within the plot boundary | Physical constraint |
| G4 | The sum of room areas must be ≤ plot area | Physical constraint |
| G5 | Minimum room dimension: 1.5 m (no room side < 1.5 m) | Building code (IBC 2021 §1208.3) |

## 2. Circulation Rules

| ID | Rule | Source |
|----|------|--------|
| C1 | Every room must be reachable from at least one door connected to `"outside"` | Life safety / egress |
| C2 | Every door must reference valid rooms, and rooms A and B must share a wall segment of length ≥ door width (or touch the plot boundary for `"outside"` doors) | Physical constraint |
| C3 | Door width must be ≥ 0.8 m | ADA / accessibility (ICC A117.1) |
| C4 | At least one exterior door (connected to `"outside"`) must exist | Egress requirement |

## 3. Adjacency Rules

| ID | Rule | Source |
|----|------|--------|
| A1 | Kitchen must be adjacent to dining or living room | Functional requirement |
| A2 | Bathroom must not open directly to kitchen (via door) | Health code / common practice |
| A3 | Bedrooms must have at least one exterior wall (for windows / egress) | Building code (IBC 2021 §1030) |
| A4 | Service rooms (`service`, `storage`, `mechanical`) must not be adjacent to main entrance or lobby (`entrance`, `lobby`) | Design best practice |

## 4. Typology Rules — Housing

| ID | Rule | Source |
|----|------|--------|
| H1 | Must have at least: 1 bedroom, 1 bathroom, 1 kitchen, 1 living room | Program requirement |
| H2 | Bedroom minimum area: 7.0 m² | IBC 2021 §1208.3 |
| H3 | Bathroom minimum area: 2.5 m² | Common building code |
| H4 | Kitchen minimum area: 4.0 m² | Common building code |
| H5 | Living room minimum area: 12.0 m² | Common building code |

## 5. Typology Rules — Museum

| ID | Rule | Source |
|----|------|--------|
| M1 | Must have at least: 1 lobby, 2 gallery/exhibit rooms, 1 wc | Program requirement |
| M2 | Gallery rooms minimum area: 20.0 m² | Museum design standards |
| M3 | Lobby must be directly connected to `"outside"` via an exterior door | Functional requirement |
| M4 | All gallery/exhibit rooms must be reachable from the lobby through interior doors | Circulation requirement |

## 6. Typology Rules — Mall

| ID | Rule | Source |
|----|------|--------|
| ML1 | Must have at least: 1 entrance, 2 retail, 1 food_court, 1 wc, 1 anchor | Program requirement |
| ML2 | Anchor store minimum area: 50.0 m² | Retail design standards |
| ML3 | Retail unit minimum area: 15.0 m² | Retail design standards |
| ML4 | Entrance must be directly connected to `"outside"` via an exterior door | Functional requirement |
| ML5 | All retail and anchor units must be reachable from the entrance through interior doors | Circulation requirement |

## Notes

- Rules are checked programmatically in `src/checks/`.
- Each check function returns a list of violations with rule IDs.
- A plan's **overall score** = fraction of applicable rules passed (`15–17` rules depending on typology).
