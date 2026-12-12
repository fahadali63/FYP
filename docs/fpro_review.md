# What is in `claude duet/FPro` (v0.3.1)

Reviewed 13 Dec 2026. FPro is Fahad's earlier prototype. It was built for Rhino 8 + Grasshopper, but its engine (`fpro/`) is plain Python + Shapely and runs without Rhino. That makes it a working starting point for the FYP engine, not just reference reading.

## Files

| File | Lines | What it does | Reuse in the FYP engine? |
|---|---|---|---|
| `fpro/planner.py` | 850 | Urban Planner: road centrelines (major / collector / local) → road polygons → blocks → zones (commercial, park, graveyard, public) → plots fitted to each block's depth, both rows facing roads → area statement. `auto_centrelines()` proposes a grid skeleton; `auto_zones()` places zones at Rule 10 minimum + 0.15 %. | **Yes.** Best part. Port into `src/` and split into roads / blocks / plots / landuse modules. |
| `fpro/layout.py` | 207 | v0.2 grid generator (rows of blocks, spine road, one reserved pool) | Superseded by planner.py |
| `fpro/generate.py` | 50 | Runs ~36 to 48 grid variants (direction, block length, spine position) and ranks them | Idea reused by the optimizer |
| `fpro/geometry.py` | 114 | Area, point-in-polygon, rectangle clipping, rotation (no libraries) | Yes, small helpers |
| `fpro/report.py` | 147 | Rule 9(l) area statement, Rule 10 PASS / FAIL, CSV plot schedule | **Yes.** Extend with profit and new rules |
| `fpro/dxf.py` | 98 | DXF R12 writer, one layer per land use / plot size | Yes, or replace with ezdxf |
| `fpro/rules.py` | 57 | Loads rules JSON, picks the Rule 10 tier, parses plot mix like `5:45,8:20,10:20,20:15` | Yes |
| `grasshopper/*.py` | | Rhino wrappers (AutoStart, UrbanPlanner, Generate, Bake_Export) | No (not using Rhino in FYP 1) |
| `tests/` | | Runs the engine on 5 synthetic sites, renders PNG previews, exports DXF / CSV | Yes, as the test harness pattern |

## v0.3.1 results on synthetic sites (from its README)
Plots 52 to 57 % of site, roads 27 to 29 %, all 8 Rule 10 checks pass, no plot without frontage, each solve under 1 s.

## Baseline on the real demo site (run 13 Dec 2026)
`data/sites/test_area.geojson`, 272.3 kanal, mix `5:45,8:20,10:20,20:15`. Output in `docs/benchmarks/test_area_fpro_baseline.png/.txt`.

| | FPro v0.3.1 on Test Area |
|---|---|
| Plots | 375 (5 M 248, 8 M 34, 10 M 45, 1 K 48) + 14 commercial 40×60 |
| Plots per kanal | 1.38 |
| Residential land | 53.7 % |
| Roads | 28.0 % |
| Open space / graveyard / public / commercial | 7.2 / 2.2 / 2.3 / 3.0 % |
| Rule 10 checks | 8 / 8 PASS |

**This is the number to beat.** Gaps visible in the picture:
- Pure gridiron, parallel streets only: no roundabout, no cul-de-sacs, no curves.
- Commercial is an inner block, not on the main road frontage; only 3 % used against a 5 % cap (lost revenue).
- One long park strip in the middle instead of a central park with civic uses around it.
- 66 % of plots are 5 marla (the mix is followed by rows, depth fit wins).
- Leftover edge pieces (3.6 %) at the angled north and east edges, where stretched plots (`data/plot_size_flex.json`) would sell.
- Missing checks: solid waste site, society office, chamfers, 30 ft commercial parking, low-cost flats.

## Baseline on the benchmark site (Serene / Nafeeshan land, 639.3 Lahore kanal)
877 residential plots (5 M 546, 8 M 185, 10 M 98, 1 K 48), residential 48.2 %, roads 30.7 %, all rules pass. Human designs on the same land: Serene 571, Nafeeshan 501. FPro gets more because it uses 30 ft streets, legal-minimum amenities and ignores the water course; see CONTEXT.md §6.4. Picture: `docs/benchmarks/serene_site_fpro_baseline.png`.

## Decision (13 Dec 2026): hybrid
Turab starts by copying `rules.py`, `report.py` and parts of `planner.py` (block depth fitting, frontage check) into `src/` as a starting point and rewrites the rest. This saves about two days, which go into the non-grid generators, smart land-use placement, flexible plot sizes, profit and the web app. Either way, use the FPro baseline above as the benchmark.
