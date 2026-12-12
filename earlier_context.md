# Earlier Context: Handoff (as of 13 Dec 2026)

Handoff from Fahad's Claude sessions (9 to 12 Dec 2026) so a new session, or Turab, can pick up without re-reading the chats.

## 1. Project at a glance

- **Student:** Fahad Ali, B.Sc. City & Regional Planning, UET Lahore (2023 to 2027)
- **Thesis topic:** *Parametric Smart Zoning and Automated Master Plan Generation for Private Housing Schemes in Lahore*
- **Supervisor:** Miss Saima Rafiq
- **Timeline:** FYP 1 this semester, with about one week (from ~12 Dec) to deliver a working prototype. The same project continues as FYP 2 next semester.
- **Team split:** Turab (CS) does all development. Fahad owns the CRP side: LDA rules, plot logic, planning review.
- **Ambition beyond the thesis:** a local Pakistani product in the spirit of TestFit / Giraffe that can generate business.

## 2. Key decisions

1. **Engine:** Rhino 8 + Grasshopper is the backend for now. Fahad was explicit about this.
2. **Product model:** TestFit **Urban Planner** (https://www.testfit.io/product/urban-planner). The user draws or edits roads, then blocks and plots re-solve live with a running area statement and compliance check.
3. **Minimum quality bar:** real approved scheme layouts (Biasain, Nafeeshan Phase 1, see section 5). A plain gridiron is not enough. Wanted: cul-de-sacs, radial layouts, roundabouts, hierarchy of roads, and developer-profit-aware plot and commercial allocation.
4. **FPro vs the FYP generator:** in a later chat Fahad said FPro (the prototype built in these sessions) is a separate thing, and that the FYP master plan generator starts from scratch. Treat FPro as **reference code and lessons**, not the FYP codebase.
5. **Cost:** everything must be free (student). Rhino licence: check UET lab or student licence.

## 3. Market gap (researched 9 Dec 2026)

No Pakistani tool does bylaw-driven generative site feasibility. Nearest local things:
- **Thekaydaar.com** (Karachi): single-house visualisation and cost, plans per KDA/SBCA bylaws. Status unknown.
- **Musavir.AI:** 3D digital twin of Islamabad and Rawalpindi, site selection. No generative design.
- **LDA + UET AI building plan approval** (reported Dec 2025): automates map scrutiny, pilot for residential plans up to 5 marla. Checks plans, does not generate them.

Position the thesis as "the first bylaw-driven generative layout tool built for Punjab regulations", not "a new kind of software".

## 4. LDA rules extracted (source of truth for the rules engine)

Source: **LDA Private Housing Schemes Rules 2014**, as amended by notification SO(H-II)3-2/2016 (Punjab Gazette, 26 Oct 2017). Official copies: https://lda.gop.pk/downloads (item 5) and punjablaws.punjab.gov.pk. **Check for amendments after 2017 before final submission** (LDA drafted new regulations in 2021).

- Rule 2: 1 kanal = 20 marla; 1 marla = 225 sq ft in Lahore district
- Rule 3(a): private housing scheme minimum 100 kanal
- Rule 9(l): layout must carry an **area statement** (residential, commercial, open spaces, roads, graveyard, public buildings, other)
- Rule 9(e): corner plot chamfers (not modelled yet)
- Rule 10(1)(a) planning standards:

| Category | Open space min | Graveyard min | Commercial max | Public bldg | Major road min |
|---|---|---|---|---|---|
| Land sub-division < 40 kanal | - | - | 2% | 0 to 10% | 30 ft |
| Land sub-division 40 to < 100 kanal | 5% | - | 3% | 2 to 10% | 40 ft |
| PHS 100 to < 300 kanal | 7% | 2% | 5% | 2 to 10% | 80 ft |
| PHS 300 to 500 kanal | 7% | 2% | 5% | 3 to 10% | 100 ft |
| PHS 500 to 1000 kanal | 7% | 2% | 10% | 4 to 10% | 120 ft |
| PHS > 1000 kanal | 7% | 2% | 10% | 4 to 10% | 150 ft |

All categories: internal roads min 30 ft, largest residential plot 2 kanal.
- Rule 10(1)(b)(viii)(a): at least **10% of plots must be 3 to 5 marla** (low income). Part (b), low-cost flats, not modelled yet.
- Also in Rule 10(1)(b): green strip along HT lines, solid waste site, master plan road alignment. Not modelled yet.

A machine-readable version with clause references is in the FYP Claude Project as `prototype/rules.json` and on Fahad's PC at `FPro\rules\lda_phs_2014.json`.

## 5. Reference schemes (benchmarks)

**Nafeeshan Housing Scheme Phase 1**, Wahdat Road, Lahore. 524 kanal (internship project). Land use matrix:

| Use | Kanal | % |
|---|---|---|
| Residential | 191.40 | 36.53 |
| Commercial | 35.20 | 6.72 |
| Open spaces | 63.65 | 12.15 |
| Water course | 3.56 | 0.68 |
| Public buildings | 26.35 | 5.03 |
| Graveyard | 10.49 | 2.00 |
| Roads / parking | 193.35 | 36.90 |

501 residential plots: 25x45 (266), 30x60 (98), 35x65 (80), 50x90 (57). 81 commercial / mixed-use plots: 18x25 (15), 30x40 (51), 40x60 (15).

**Biasain housing scheme.** 571 residential plots: 25x45 (349), 30x60 (109), 35x65 (64), 50x90 (49). Design features worth reproducing: a 120 ft dual carriageway with green median and a roundabout, 80 ft road, 50 ft and 40 ft streets, commercial strips (40x60, 80x60) along the main road, neighbourhood clusters of one plot size, named parks with areas, school, iconic mosque, hospital, graveyard, sewerage treatment plant, solid waste site, curved perimeter road following the boundary.

Reference files Fahad shared (PDF plots and AutoCAD 2018 DWGs): Nafeeshan Phase 1, Serene Residencia Biasain, IT, Zoning, CBD, Neighbourhood Model, Master Plan. Biasain source data on his PC: `D:\Fahad Data\Projects\Biasain Design Anas\Data` and `D:\Fahad Data\Projects\Zeeshan's Biasain Work`.
**DWG files could not be read in the cloud workspace.** Export them as DXF from AutoCAD (`SAVEAS` > AutoCAD 2018 DXF) to use them for benchmarking.

## 6. What was built: FPro (reference prototype)

Location: `D:\Fahad Data\UNI\Sem 7\FYP\Claude FYP\FPro` (README inside). Engine in plain Python (runs inside Grasshopper's Python 3); Grasshopper components are thin wrappers.

```
FPro/
  fpro/geometry.py   2D helpers: area, point-in-polygon, rect clipping, rotation
  fpro/rules.py      loads rules JSON, picks Rule 10 tier from site area, plot mix parsing
  fpro/layout.py     v0.2 grid generator: rows of blocks, spine road, reserved land
  fpro/generate.py   runs ~36-48 variations (direction, block length, spine position), ranks them
  fpro/planner.py    v0.3 Urban Planner: centrelines -> road polygons -> blocks -> zones -> plots
  fpro/report.py     area statement (Rule 9(l)), compliance, CSV plot schedule
  fpro/dxf.py        DXF R12 writer, one layer per land use / plot size
  rules/lda_phs_2014.json
  grasshopper/       FPro_AutoStart, FPro_UrbanPlanner, FPro_Generate, FPro_Bake_Export
  tests/             runs the engine without Rhino, renders previews
```

**v0.3 Urban Planner pipeline** (`fpro/planner.py`, uses shapely):
1. Road centrelines by type (major / collector / local) are buffered to widths (major width defaults to the Rule 10 tier minimum, collector 50 ft, local 40 ft).
2. Blocks = site minus roads.
3. Zone curves (commercial, park, graveyard, public) take land first.
4. Each block is oriented by its parent block's long axis; plot size chosen to fit block depth (two rows back to back if depth >= 2 x plot depth) and to balance the requested mix by area. Rows may slide inward on slanted blocks, preferring placements whose plots touch a road.
5. Commercial zones are cut into shop plots.
6. Area statement + per-category Rule 10 checks; plots without road frontage reported as warnings.
- `auto_centrelines()` proposes a starter network (ring road inside boundary, major spine, streets between rows, cross streets). `auto_zones()` places parks near the centre, public buildings next, graveyard at the edge, commercial along the major road, sized to the Rule 10 minimums.

**Test results (synthetic sites, mix 5:45, 8:20, 10:20, 20:15):** 420 kanal site gave 395 plots + 16 shop plots, 8/8 Rule 10 checks, 33% residential, 37% roads. Nafeeshan's approved split (36.5% / 36.9%) is in the same range. Each solve takes under 0.5 s.

**Status and caveats:**
- Tested in the cloud against a mock of the Rhino API, **never run in real Rhino**. First Rhino run needs internet once to install shapely via the `# r: shapely==2.0.6` header (Rhino 8 Python 3.9; a Windows wheel exists).
- Gaps vs Biasain-level output: no roundabouts or dual carriageways with medians, straight plot rows only (curved blocks lose plots), no corner chamfers, auto street spacing sometimes mismatches the chosen plot depth (single-row blocks), ring road is expensive on small sites, no site constraints (canals, HT lines), no PKR pro forma, no solid waste or low-cost flats checks.

## 7. Lessons learned (apply to the new generator)

- **Perimeter roads are the biggest land cost.** A 60 ft road around a 150 kanal site took ~25% of the land by itself. Make perimeter roads optional and narrower.
- Never discard a whole block clipped by the boundary; keep every plot that fits.
- Test every geometry step on irregular, tilted and L-shaped sites, not rectangles.
- **Windows paths in Python docstrings** (`D:\...\UNI\...`) crash Python 3 (`\U` escape). Use raw strings `r"""..."""`.
- Grasshopper Python 3 components: reload engine modules with `importlib.reload` each solve, and cache heavy results in `scriptcontext.sticky` so sliders stay instant.
- Convert model units to feet internally (`Rhino.RhinoMath.UnitScale`) so sites drawn in metres work.
- Keep the geometry engine independent of Rhino so it can be unit-tested and later moved to a web app.
- The LDA downloads page renders with JavaScript; plain fetches return nothing.

## 8. Suggested next steps

1. Fahad: export the reference DWGs to DXF, and supply the real Biasain site boundary.
2. Load the Biasain boundary and roads into the generator and compare plot counts with the approved 571 plots (thesis Objective 4 benchmark).
3. Road hierarchy and non-grid forms: roundabouts, dual carriageways with medians, cul-de-sacs, radial patterns.
4. Curved and irregular block subdivision; corner chamfers (Rule 9(e)).
5. Developer-profit objective: PKR land and development cost, plot and commercial sale rates per marla, to rank options by profit as well as compliance.
6. Site constraints: canals / water courses, HT line green strips, existing graveyards, master plan roads.

## 9. Concept note feedback (given 9 Dec)

Add a 2 to 3 line gap statement (section 3), replace "100% compliance" and "hours rather than weeks" with measured results, cite the exact regulation title and amendment year, name the source of the benchmark scheme, give a number of key informant interviews (e.g. 6 to 8), and name sources for cost rates.
