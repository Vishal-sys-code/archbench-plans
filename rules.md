# ArchBench Evaluation Rules

Every rule that the benchmark checks, with its identifier, description, and source.

## 0. Format & Structural Integrity (Validity Layer)

| ID | Rule | Source |
|----|------|--------|
| P1 | Output must parse as valid JSON matching `schema/plan_schema.json` with unique room IDs (and `"outside"` reserved) | Benchmark format |

## 1. Geometry Rules

| ID | Rule | Source |
|----|------|--------|
| G1 | All rooms must be axis-aligned rectangles with `w > 0` and `h > 0` | Format constraint |
| G2 | No two rooms may overlap (Shapely intersection area must be 0) | Physical constraint |
| G3 | Every room must be fully contained within the plot boundary (`plot.contains(room)`) | Physical constraint |
| G4 | The sum of room areas must be ≤ plot area | Physical constraint |
| G5 | Minimum room dimension: 1.5 m (no room side < 1.5 m) | Building code (IBC 2021 §1208.3) |
| G6 | Total room area must be within ±15% of target plot area (`0.85 × plot_area ≤ total ≤ 1.15 × plot_area`) | Program efficiency |

## 2. Circulation Rules

| ID | Rule | Source |
|----|------|--------|
| C1 | Every room must be reachable from at least one door connected to `"outside"` (BFS) | Life safety / egress |
| C2 | Every door must reference valid rooms, and rooms A and B must share a wall segment of length ≥ door width (or touch the plot boundary for `"outside"` doors) | Physical constraint |
| C3 | Door width must be ≥ 0.8 m | ADA / accessibility (ICC A117.1) |
| C4 | At least one exterior door (connected to `"outside"`) must exist | Egress requirement |

## 3. Adjacency Rules

| ID | Rule | Source |
|----|------|--------|
| A1 | Kitchen must be adjacent (shared wall ≥ 0.8 m) to dining or living room | Functional requirement |
| A2 | Bathroom must not open directly to kitchen (via door) | Health code / common practice |
| A3 | Bedrooms must have at least one exterior wall (for windows / egress) | Building code (IBC 2021 §1030) |
| A4 | Service rooms (`service`, `storage`, `mechanical`) must not be adjacent (shared wall ≥ 0.8 m) to main entrance or lobby (`entrance`, `lobby`) | Design best practice |

## 4. Typology Rules — Housing

| ID | Rule | Source |
|----|------|--------|
| H1 | Must have at least: 1 bedroom, 1 bathroom, 1 kitchen, 1 living room | Program requirement |
| H2 | Bedroom minimum area: 7.0 m² | IBC 2021 §1208.3 |
| H3 | Bathroom minimum area: 2.5 m² | Common building code |
| H4 | Kitchen minimum area: 4.0 m² | Common building code |
| H5 | Living room minimum area: 12.0 m² | Common building code |
| H6 | Every bedroom must have at least one window declared on an exterior wall | Building code (IBC 2021 §1205 / §1030) |
| H7 | Bathroom privacy: bathroom must not open directly via door to `living`, `dining`, or `kitchen` | Residential design standards |

## 5. Typology Rules — Museum

| ID | Rule | Source |
|----|------|--------|
| M1 | Must have at least: 1 lobby, 2 gallery/exhibit rooms, 1 wc | Program requirement |
| M2 | Gallery rooms minimum area: 20.0 m² | Museum design standards |
| M3 | Lobby must be directly connected to `"outside"` via an exterior door | Functional requirement |
| M4 | All gallery/exhibit rooms must be reachable from the lobby through interior doors | Circulation requirement |
| M5 | Gallery sequence: ordered galleries must be visited in sequence along shortest paths from the lobby | Exhibition circulation |
| M6 | Staff areas (`office`, `storage`, `service`, `mechanical`) must be separated from public spaces (no direct door to `lobby`, `reception`, `gallery`, `exhibit`) | Museum security / operations |
| M7 | Exit travel distance on the door graph (or straight-line fallback) from every room to the nearest exterior exit must be ≤ 60.0 m | Fire code (IBC 2021 Table 1017.2) |

## 6. Typology Rules — Mall

| ID | Rule | Source |
|----|------|--------|
| ML1 | Must have at least: 1 entrance, 2 retail, 1 food_court, 1 wc, 1 anchor | Program requirement |
| ML2 | Anchor store minimum area: 50.0 m² | Retail design standards |
| ML3 | Retail unit minimum area: 15.0 m² | Retail design standards |
| ML4 | Entrance must be directly connected to `"outside"` via an exterior door | Functional requirement |
| ML5 | All retail and anchor units must be reachable from the entrance through interior doors | Circulation requirement |
| ML6 | Mall shop access: every `retail` and `anchor` unit must have a direct door to a circulation space (`corridor`, `entrance`, `lobby`, `courtyard`) | Retail circulation |
| ML7 | Service route separate: `service`, `storage`, and `mechanical` rooms must not open directly via door to `entrance`, `lobby`, or `food_court` | Back-of-house separation |
| ML8 | Exit travel distance ≤ 60.0 m and, when ≥ 2 exterior doors exist, minimum spacing between exit rooms ≥ 5.0 m | Fire code (IBC 2021 §1007.1.1 / §1017.2) |

## Limitations & Notes

- Exit distance uses room-centroid walking path on the door graph (falling back to straight-line Euclidean distance to exterior exits for disconnected rooms).
- Rules are checked programmatically in `src/checks/`.
- A plan's **overall score** = fraction of applicable rules passed.
