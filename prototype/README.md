# Prototype v2: hierarchy designer + FPro plot engine (13 Dec 2026)

Design decisions are listed at the top of `designer.py` and in CONTEXT.md §5.1.

Run: `python prototype/run_demo.py` (needs `shapely`, `matplotlib`). Output: `prototype/output/*.png` (A3 layout sheet) and `*.txt` (land use statement + checks).

| File | What it does |
|---|---|
| `designer.py` | Road hierarchy and land use: main boulevard at the Rule 10 major-road width, central roundabout, ring boulevard around a civic core, 80 ft avenue, 60 ft cross avenue, 30 to 40 ft streets per plot size, 30 ft parking in front of shops; civic core (central park, school & college, hospital, jamia mosque & community centre), a park and mosque in every sector, primary schools, society office & grid station near the entrance, graveyard and solid waste at the far end |
| `plan.py` | Runs the designer, fills plots with FPro's `planner.py` (its road builder is swapped for the designer's roads), turns leftover pieces into green, builds the land use statement and the LDA checks |
| `render.py` | Draws the LDA-style sheet: colour-coded plots, civic labels, road names, legend, land use table, plot schedule, rule checks, north arrow, scale |
| `run_demo.py` | Runs the Test Area and the Serene / Nafeeshan benchmark site |

Change the entrance in `run_demo.py` (`SITES`) once the access road of the Test Area is known. Sector plot sizes: `sector_sizes` in `designer.design()`.
