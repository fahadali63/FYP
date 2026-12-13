# CONTEXT: Automated Master Plan Generator (FYP)

Single source of truth for Fahad, Turab and any Claude session working on this repo.
Read this first. At the end of every work session, add a line to the **Session log** and commit.

Last updated: 13 Dec 2026 (05:35 PKT)

---

## 1. Project

| | |
|---|---|
| Thesis | *Parametric Smart Zoning and Automated Master Plan Generation for Private Housing Schemes in Lahore* |
| Student | Fahad Ali, B.Sc. City & Regional Planning, UET Lahore (2023 to 2027) |
| Supervisor | Miss Saima Rafiq (housing) |
| Developer | Turab (CS background: C++, OOP, DSA, web) |
| FYP 1 | Working prototype due about one week from 13 Dec 2026 |
| FYP 2 | Same project continues next semester |
| Product idea | A Pakistani TestFit / Giraffe: bylaw-driven layout generation for developers and planning consultants |

**Goal of the generator:** take a site boundary in Lahore and produce several complete master plans that
1. follow LDA Private Housing Scheme Rules,
2. look like a real designed scheme (cul-de-sacs, loops, radial layouts, roundabouts, road hierarchy), not a plain grid,
3. maximise developer profit: most sellable plots, well-placed commercial, premium plots (corner, park-facing, main road).

## 2. Team split

| Turab (development) | Fahad (planning / CRP) |
|---|---|
| All code, setup, repo, web app | LDA rules, plot sizes, road hierarchy |
| Geometry engine and layout generators | Placement rules (where commercial, parks, mosque, school, graveyard go) |
| Scoring, optimizer, exports | Market inputs: land price, premiums, sale rate checks |
| Bug fixes from Fahad's reviews | Reviews every output from a planning view, logs issues |
| Demo video | Slides, viva answers, KIIs, thesis writing |

Task tracker (shared Claude Sheet, 37 tasks, owner and status per task):
https://claude.ai/artifact/RmfWsKkVAJuUipECbr2izg

## 3. Decisions

1. **Hybrid: our plan + FPro's engine parts** (recommended 13 Dec when Turab asked which is better). Our plan defines the product: web app, several generators (grid, cul-de-sac, loop, radial), optimizer, profit. FPro (`claude duet/FPro/`, runs without Rhino) supplies working starting code: `rules.py`, `report.py` (area statement + Rule 10 checks) and from `planner.py` the block-depth plot fitting and frontage check. Drop FPro's Rhino wrappers, grid-only skeleton and row-based mix. FPro on the demo site (375 plots, 8/8 rules) is the baseline to beat. See `docs/fpro_review.md`.
2. **Stack for FYP 1: Python, no Rhino.** This replaces decision 1 in `earlier_context.md` (Rhino + Grasshopper). Reasons: no licence, examiners can open a web link, everything is free.
3. **No AI model training.** No dataset of digitised Lahore layouts exists, and it is not needed. The method is rule-based layout generators plus an optimizer, which is also easier to defend in the viva.
4. **Demo site:** `data/sites/test_area.geojson` (from Fahad's `Test Area.kmz`), 272.3 kanal, so the PHS 100 to <300 kanal rules apply: open space ≥ 7 %, graveyard ≥ 2 %, commercial ≤ 5 %, public buildings 2 to 10 %, major road ≥ 80 ft.
5. **Plot sizes are flexible and priced by actual area:** plots are sold per square foot, so a stretched plot just earns more; no upper cap. A plot's class (for the schedule) is the largest standard size not above its area (25×50 is a 5 marla plot), with a floor of -5 %. See `data/plot_size_flex.json`. Confirmed by Fahad.
7. **Rules:** LDA PHS Rules 2014 (amended 2017) apply to the demo site. Confirmed by Fahad.
6. **Collaboration:** two separate Claude Pro accounts (Pro cannot share Claude Projects). This repo is the shared brain. Turab uses Claude Code on the repo; Fahad uses a Claude Project with this file and the rules PDF uploaded.

## 4. Stack

| Part | Tool |
|---|---|
| Language | Python 3.12 |
| Geometry | Shapely 2 |
| Site input | KML traced in Google Earth, read with GeoPandas (or fastkml) |
| Web app | Streamlit + streamlit-folium (satellite map, upload, options browser) |
| Drawing export | ezdxf (AutoCAD DXF, one layer per land use) |
| Report | Area statement (Rule 9(l)) + compliance + profit, as table and PDF |
| Hosting (demo) | Streamlit Community Cloud (free) or run locally |

## 5. Method

### Pipeline (shared by every layout type)
1. Load site, project to metres or feet, compute area in kanal.
2. Pick the LDA category from area (`data/lda_phs_2014.json` → `tiers`). This sets open space %, graveyard %, public building %, commercial cap, major road width.
3. A **layout generator** produces road centrelines by hierarchy (major / collector / local).
4. Buffer centrelines to widths → road polygons. Blocks = site minus roads.
5. **Land-use placement:** commercial on major-road frontage and entrance, park central or at the roundabout (more park-facing plots), graveyard at a back edge, public buildings near the entrance. Sized to Rule 10 minimums.
6. **Plot cutting:** best-fitting plot size per block from `design_inputs.plot_dims_ft`; leftover row length is spread over end and corner plots within the size band (`data/plot_size_flex.json`), then a smaller plot is tried, and only then the piece becomes green space (counts toward open space).
7. **Compliance:** PASS / FAIL per Rule 10 item. A FAIL rejects the option.
8. **Profit:** revenue (rate per sq ft × actual plot area, plus premiums, plus commercial) minus land cost minus development cost.
9. **Design score:** road hierarchy, cul-de-sac length, walking distance to a park, plot regularity, land wasted. Weights come from Fahad's checklist.

### Layout generators (one module each)
| Generator | Purpose | Target day |
|---|---|---|
| Gridiron | Baseline, most plots | Day 2 |
| Cul-de-sac clusters | Quiet pockets off a loop, higher-value plots | Day 4 |
| Curvilinear loop | Main loop with branches | Day 4 |
| Radial + roundabout | Central park / roundabout, radiating roads | Day 5 |
| Hybrid | Grid at the back, radial or cul-de-sac near entrance and park | FYP 2 |

### Optimizer
Generate 100+ options across generators and parameters (angle, spine position, block length, plot mix), drop non-compliant ones, rank by profit and design score, show the best trade-offs. Fallback if radial slips: present three generators plus the optimizer.

### 5.1 Prototype v2 (13 Dec): hierarchy designer (`prototype/`)
Fahad's reviews of v0 (FPro grid) and v1 led to these **design decisions**, now coded in `prototype/designer.py`:
1. **Road hierarchy by Rule 10:** main boulevard at the major-road minimum (80 ft under 300 kanal, 120 ft for 500 to 1000 kanal) → compact roundabout (60 ft carriageway, island with monument) → 80 ft avenue on the arm with the most land, 60 ft on the others → 50 ft civic loop → streets 30 ft (5 marla), 35 ft (8 marla), 40 ft (10 marla, 1 kanal) → 30 ft parking in front of shops.
2. **Civic centre is not "too simple":** four rectangular blocks round the roundabout, each with specific parcels: Jamia Mosque + Eidgah & Community Centre; Hospital + Hospital Garden; Central Park with walkways and a pond; Higher Secondary School + College + Playground. No pie-shaped ring (Fahad: "the roundabout things are very bad").
3. **Graveyard is one compact parcel**, reserved before streets are drawn, so no road crosses it.
4. **Society office and grid station are separate.** Society office at the entrance (admin). Grid station in a **utilities cluster at the far end** of the longest trunk road, on the road edge for power lines and service access, with the disposal station, solid waste site and tubewell & overhead reservoir behind it.
5. **More than the minimum green and public land**, plus institutional land: a park and a mosque in every sector, primary schools, playground, hospital garden.
6. **Test Area entrance is on the west (left) side** (confirmed by Fahad).

| | Serene site v2 | Serene (human) | Nafeeshan (human) | Test Area v2 | Test Area FPro grid |
|---|---|---|---|---|---|
| Residential plots | **588** | 571 | 501 | 141 | 375 |
| Residential land | 36.2 % | 41.7 % | 36.5 % | 20.6 % | 53.7 % |
| Parks | 16.2 % | 10.1 % | 12.2 % | 24.3 % | 7.2 % |
| Public + institutional | 9.2 % | 8.3 % | 5.0 % | 9.5 % | 2.3 % |
| Commercial | 2.5 % | 4.9 % | 6.7 % | 3.2 % | 3.0 % |
| Roads and parking | 31.7 % | 32.2 % | 36.9 % | 35.5 % | 28.0 % |
| LDA checks | 15 / 15 | | | 15 / 15 | 8 / 8 |

On the Serene land the generator now beats both human plans on plot count with more parks and as much public land. **The Test Area is still weak:** it is only about 700 ft wide and the entrance is on the long west side, so the civic centre takes most of the width and the angled north and east edges are left as green. Next step for narrow sites: a smaller civic centre at the T-junction near the entrance, plot rows along the long axis, and stretched plots on angled edges (`plot_size_flex.json`). Other gaps: commercial share low on the Serene site (2.5 %), labels of small utility parcels crowd, no curves or cul-de-sacs yet, no DXF / PDF export.

### 5.2 App and engine package (13 Dec, Turab's tasks)
`streamlit run app.py` (setup in `README.md`). The package `src/fyp/` wraps the prototype so the app, optimizer, exports and tests share one entry point, `engine.generate(site, entrance, mix)`. New generators (cul-de-sac, loop, radial) plug in behind it.

| Module | Does |
|---|---|
| `site.py` | KML / KMZ / GeoJSON loader, lon/lat → feet, kanal. Test Area: 272.3 kanal from both the GeoJSON and the KMZ |
| `profit.py` | Revenue = rate per marla / 225 x actual plot area, plus premiums; dev cost from `tools/dev_cost.py` with the layout's real road area, road length, open space and perimeter; optional land cost |
| `export.py` | DXF in feet (layers SITE, ROAD_*, PLOT_RESIDENTIAL, PLOT_COMMERCIAL, PARK, INSTITUTIONAL, HEALTH, RELIGIOUS, UTILITY, GRID_STATION, GRAVEYARD, plot numbers), 2-page PDF, plot schedule CSV with premiums and price per plot |
| `optimizer.py` | Entrance sides x plot mix presets (balanced, small plots, mid-market, upmarket); rank: all checks pass, then profit, then plots |

**Premium tests (Fahad to check):** corner = two neighbouring sides touch a road; park-facing = straight out from a road-facing side, a park is 15 to 70 ft away (across the street, not behind); boulevard = touches the main boulevard. Shops get "main road frontage" when within the 30 ft parking strip of the boulevard.

**First profit results (peri-urban test prices, placeholder premiums, land cost not set):**

| | Plots | Revenue | Dev cost | Profit before land |
|---|---|---|---|---|
| Test Area, west, balanced mix | 141 + 14 shops | Rs 77.2 cr | Rs 58.5 cr | Rs 18.7 cr (24 % margin) |
| Test Area, west, upmarket mix (best of 4) | 146 | | | Rs 20.1 cr |
| Serene site, real entrance | 588 + 29 shops | Rs 294.5 cr | Rs 119.6 cr | Rs 174.9 cr (59 %) |

The Test Area margin is low because only 21 % of it is plots (narrow-site problem, §5.1). Land price is still the biggest missing input.

### 5.3 Layout generators (13 Dec, Turab's tasks)
`src/fyp/generators/`. Each draws only the road skeleton; `base.py` places everything else the same way for all of them: graveyard (reserved first where needed) and the utilities cluster at the far end, society office at the entrance, central park, jamia mosque and school at the centre, then neighbourhood parks and mosques spread out, primary schools and a hospital in large schemes. Parcels are cut from blocks after the streets, so no road crosses a graveyard or park. Commercial always has 30 ft parking in front.

| Layout | Idea | Best for |
|---|---|---|
| `hierarchy` | prototype v2 (`prototype/designer.py`): civic centre round a roundabout, four sectors | wide, compact sites |
| `spine` | 60 ft spine along the long axis; boulevard meets it at a roundabout (or is the spine when the entrance is on a short side); civic block mosque / central park / school facing the roundabout; plot rows parallel to the spine | **narrow or long sites (the Test Area)** |
| `loop` | concentric loops one plot depth inside the boundary, straight sides with rounded corners, connectors along corner bisectors; street grid in a large core | regular sites; weak on jagged boundaries |
| `radial` | octagonal central park, octagonal ring roads, 8 radials through the corners (+ mid radials far out), bigger plots on inner rings | showcase / premium sectors |

**Plot stretching** (`src/fyp/stretch.py`): leftover slivers join the plot next to them when the merged plot is still a sensible shape; the class is relabelled by area (largest standard size, less 5 %, that fits).
**Bug fixed in `prototype/plan.py`:** leftover pieces used to be turned into green and then the whole plan was filled again, which reshaped blocks and lost plots (the white holes inside green areas on earlier sheets). Now the first fill is kept.

**Results (balanced mix, test prices, placeholder premiums, profit before land):**

| Site | Layout | Plots | Per kanal | Residential | Roads | Parks | LDA | Profit |
|---|---|---|---|---|---|---|---|---|
| Test Area | hierarchy | 144 | 0.53 | 22.6 % | 35.5 % | 24.3 % | 14 / 14 | Rs 24.0 cr |
| Test Area | **spine** | **219** | **0.80** | **36.9 %** | **29.5 %** | 20.7 % | 14 / 14 | **Rs 81.1 cr** |
| Test Area | loop | 183 | 0.67 | 27.7 % | 36.9 % | 25.2 % | 14 / 14 | Rs 42.9 cr |
| Test Area | radial | 164 | 0.60 | 31.3 % | 34.2 % | 25.2 % | 14 / 14 | Rs 46.2 cr |
| Serene site | hierarchy | 598 | 0.94 | 37.0 % | 31.7 % | 16.2 % | 14 / 14 | Rs 180.3 cr |
| Serene site | **spine** | **618** | 0.97 | 38.5 % | 31.7 % | 15.0 % | 14 / 14 | **Rs 215.5 cr** |
| Serene site | loop | 270 | 0.42 | 18.7 % | 41.5 % | 26.7 % | 14 / 14 | Rs 40.7 cr |
| Serene site | radial | 485 | 0.76 | 36.2 % | 30.9 % | 21.0 % | 14 / 14 | Rs 177.7 cr |

Humans on the Serene site: 571 (Serene), 501 (Nafeeshan). Best Test Area option from the optimizer (16 options, 20 s): spine with the upmarket mix, Rs 94.1 cr; spine with small plots gives 255 plots.
The narrow-site problem of §5.1 is solved by the spine layout (road share 29.5 %, target was 30 to 32 %). **Still open:** parks run 15 to 25 % because angled edge strips become green (more than the 7 % minimum, so it costs profit); plots per kanal (0.8) is below the LDA 2015+ median of 1.57, mainly because of that green and our 1 kanal share; the loop layout is weak on jagged boundaries.

**Demo video (backup):** `docs/demo/FYP_demo_backup.mp4` (1:54), recorded with `tools/record_demo.py` (Playwright on a local `streamlit run app.py`). The satellite map tile in the video is blank only because the recording machine had no internet access to the map tiles.

### Repo layout
```
CONTEXT.md            this file
README.md             how to run
app.py                Streamlit app
requirements.txt
src/fyp/              site, engine, profit, export, optimizer, stretch
src/fyp/generators/   base (amenities), spine, loop, radial
prototype/            layout generator (hierarchy designer + plan + render)
claude duet/FPro/     FPro plot engine used by prototype/plan.py
data/                 rules, prices, premiums, sites (Fahad owns the content)
docs/                 LDA rules PDF, reference scheme plans (PDF / DXF)
tools/dev_cost.py     development cost model
tests/test_engine.py  smoke tests
```

## 6. Data files

| File | What | Status |
|---|---|---|
| `data/lda_phs_2014.json` | LDA PHS Rules 2014 (amended 2017): Rule 10 tiers, low-income quota, units, plot and commercial dimensions, road widths, plus `additional_requirements` (chamfers, solid waste, society office, commercial parking, place of worship) | Checked against the rules PDF |
| `docs/rules/LDA_Private_Housing_Schemes_Rules_2014_amended_2017.pdf` | The rules themselves (53 pages) | Ready |
| `data/sites/test_area.geojson` / `.kmz` | **FYP 1 demo site**, 272.3 kanal, lon/lat and local feet | Ready |
| `data/sites/serene_nafeeshan_site.geojson` | **Benchmark site**: the real Serene / Nafeeshan boundary, rebuilt from both DXFs (99.6 % identical), feet | Ready |
| `data/plot_size_flex.json` | How real plots stretch (measured from Serene and Nafeeshan DXFs) and the rule for the generator | Draft rule, Fahad to confirm |
| `docs/references/biasain/dxf/` | Serene Residencia and Nafeeshan Ph-1 drawings as DXF (feet). Each file holds several design versions | Ready |
| `docs/fpro_review.md` | What FPro v0.3.1 contains and its baseline on the demo site | Ready |
| `docs/benchmarks/` | FPro baseline result on the demo site (PNG + area statement) | Ready |
| `prototype/` | **Prototype v1**: hierarchy designer + FPro plot engine + LDA-style sheet renderer. `python prototype/run_demo.py` | Working, see §5.1 |
| `data/pricing_reference.json` | Sale rates per marla: observed Zameen figures + 3 test scenarios | Test values. Default scenario `peri_urban_test` |
| `data/premiums.json` | Corner, park-facing, main-road premiums | **Placeholder** until Fahad's reference files |
| `tools/dev_cost.py` | Development cost per kanal, itemised | Test model, unit rates are assumptions |
| `data/lda_approved_schemes_100_300_kanal.csv` | 105 LDA-approved schemes of 100 to 300 kanal: area, residential and commercial plot counts, year | Ready, from lda.gop.pk |
| `data/plot_catalog.json` | Plot sizes (ft) seen in Serene, Nafeeshan, Central Park, Lake City, FA Avenue, Park View City | Ready. Fahad picks the default set |
| `data/sites/biasain_survey_site.geojson` | Real surveyed boundary (1,646.6 kanal, feet) with nala and HT line, from Biasain `Boundary.dxf` | Stress test for FYP 2 only (hilly, too big) |
| `docs/reference_layouts.md` | Design lessons from every reference plan, turned into generator rules | Ready |
| `docs/references/` | Reference PDFs and images: `biasain/`, `studio/` (FA Avenue), `market_maps/` (LDA City, Lake City, Central Park, Khayaban-e-Amin, Park View City, LDA Avenue 1) | Ready |

### 6.1 LDA rules (summary of `lda_phs_2014.json`)
Source: LDA Private Housing Schemes Rules 2014, amended by notification SO(H-II)3-2/2016 (Punjab Gazette 26 Oct 2017). 1 kanal = 20 marla, 1 marla = 225 sq ft. Private housing scheme minimum 100 kanal.

| Category | Open space min | Graveyard min | Commercial max | Public bldg | Major road min |
|---|---|---|---|---|---|
| < 40 kanal | 0 | 0 | 2 % | 0 to 10 % | 30 ft |
| 40 to < 100 | 5 % | 0 | 3 % | 2 to 10 % | 40 ft |
| 100 to < 300 | 7 % | 2 % | 5 % | 2 to 10 % | 80 ft |
| 300 to 500 | 7 % | 2 % | 5 % | 3 to 10 % | 100 ft |
| 500 to 1000 | 7 % | 2 % | 10 % | 4 to 10 % | 120 ft |
| > 1000 | 7 % | 2 % | 10 % | 4 to 10 % | 150 ft |

All: internal roads min 30 ft, largest plot 2 kanal, at least 10 % of plots 3 to 5 marla (Rule 10(1)(b)(viii)(a)).
Design defaults (not rules): local road 40 ft, collector 50 ft. Plots 5 M 25×45, 8 M 30×60, 10 M 35×65, 20 M 50×90 ft. Commercial 2 M 18×25, 5 M 30×40, 10 M 40×60 ft (from Biasain / Nafeeshan).
Also in the rules (now in `additional_requirements`): corner chamfer 5×5 ft up to 1 kanal and 10×10 ft above (Rule 9(e)); solid waste site min 10 marla (Rule 10 item 7); society office min 10 marla, 1 kanal above 500 kanal (item 10); grid station as the agency requires; 30 ft deep parking along commercial (10(1)(b)(ix)); a place of worship; HT-line green strip; 20 % low income = 10 % 3 to 5 marla plots + 10 % of the rest as low-cost flats.

**Which rules apply:** the LDA PHS Rules 2014 (amended 2017), confirmed for the demo site. The Punjab Private Housing Schemes Rules 2022 (amended June 2026) cover areas outside development authorities.

### 6.2 Sale rates (test pricing)
Observed (Zameen.com price index, PKR per marla):

| Area | Type | Per marla | Month |
|---|---|---|---|
| Johar Town | 5 M residential plot | 36.4 lakh | Aug 2026 |
| Johar Town Ph-1 F2 | 10 M residential plot | 29.3 lakh | Aug 2026 |
| Johar Town | 1 K residential plot | 31.4 lakh | Jan 2026 |
| Johar Town | 1 K commercial plot | 58.4 lakh | Oct 2025 |
| Gulberg | 2 K residential plot | 1.64 crore | Jan 2026 |
| Gulberg | 2 K commercial plot | 3.08 crore | Feb 2026 |
| LDA City (peri-urban) | 5 M plot file | 4.4 to 7 lakh | Dec 2025 (dealer) |

What this tells the model: small plots sell for more per marla; commercial is about 1.6× residential (Johar Town); a new peri-urban scheme sells at roughly a fifth to a sixth of Johar Town.
Test scenarios in `pricing_reference.json`: `peri_urban_test` (default, 5 M = 6 lakh / marla, commercial 9.6 lakh), `inner_city_test` (Johar Town rounded), `gulberg_upper_bound`.

### 6.3 Development cost (test model)
`python tools/dev_cost.py 200` → **about Rs 21.5 lakh per gross kanal** (range 16 to 28 lakh), or **Rs 47.7 lakh per saleable kanal**, for a 200 kanal scheme. Total about Rs 43 crore.

Per gross kanal: roads 5.5 lakh, sewerage 3.7, contingency 1.7, fees 1.6, boundary wall 1.5, electrification 1.5, water 1.5, earthwork 1.35, overheads 1.35, drainage 1.0, parks 0.5, street lights 0.25.

Sourced items: PHA NOC Rs 100,000 per kanal (Aug 2025), WASA sewerage trunk charge Rs 100,000 per saleable kanal (approved Dec 2023), LDA application and sanction fees (2021 regulations). **All construction unit rates are assumptions**: replace them with Punjab MRS rates or a contractor quote before the thesis.
Cross-check: LDA City charged Rs 23 lakh per 1 kanal plot for development in 2020 (halved to 11.5 lakh). Our Rs 47.7 lakh per saleable kanal in 2026 prices is about 2× that, which is in the right range given six years of inflation, but treat it as an order-of-magnitude figure.
The engine should call `estimate(site_kanal, layout={...})` with each option's real road area, road length, open space and perimeter.

Rough sanity check (200 kanal, peri-urban prices, 45 % saleable): revenue about Rs 99 crore, development about Rs 43 crore, so about Rs 56 crore before land cost.

### 6.4 Benchmarks
**LDA approved schemes, 100 to 300 kanal (105 schemes, lda.gop.pk/approved-schemes):**
- Residential plots per kanal: median 1.23 (quartiles 0.76 to 1.63).
- Approved since 2015 (28 schemes): median 1.57, quartiles 1.35 to 2.01. Commercial plots per kanal median 0.20.
- Use the 2015+ figures as the target the generator must beat or match.
- The page's "View Details" shows an approved layout image for some schemes (not all). It renders with JavaScript, so it can only be read in a browser.

**Same site, two human designs (524 kanal, off Maulana Hasrat Mohani Road):** Serene Residencia and Nafeeshan Phase 1 share the same 524 kanal total and 3.56 kanal water course, so they are two layouts of one site. This is the best benchmark we have.

| | Serene Residencia (Biasain) | Nafeeshan Ph-1 |
|---|---|---|
| Residential | 41.7 % | 36.5 % |
| Commercial | 4.9 % | 6.7 % |
| Public buildings | 8.3 % | 5.0 % |
| Open space | 10.1 % | 12.2 % |
| Graveyard | 2.0 % | 2.0 % |
| Roads and parking | 32.2 % | 36.9 % |
| Residential plots | 571 (1.09 per kanal) | 501 |
| Commercial plots | 48 | 81 |

**Why this boundary matters:** running the generator on the exact land that two human teams designed gives a like-for-like result for the thesis validation ("on the same land the tool gets X plots against 571 and 501"). It does not block the demo; any approved scheme with a clean boundary would do. Target for the generator on this site: at least 571 residential plots with road share at or under 32 %. The boundary is now rebuilt from the DXFs: `data/sites/serene_nafeeshan_site.geojson` (the two drawings give the same outline, 99.6 % overlap).

**Unit warning:** the site is 2,876,890 sq ft = **639.3 kanal in Lahore marla (225 sq ft)**, or 528 kanal at 272.25 sq ft per marla. The drawings' "524 kanal" matches the 272.25 sq ft marla (BiaSain is a Rawalpindi studio), while the plots use Lahore sizes (25×45 = 5 marla). Percentages in the land use tables are unaffected. Our engine works in sq ft and Lahore marla, so this site is a **500 to 1000 kanal** scheme under the LDA rules (commercial up to 10 %, public buildings 4 to 10 %, major road 120 ft).

**FPro baseline on this site** (`docs/benchmarks/serene_site_fpro_baseline.png`):

| | FPro v0.3.1 | Serene | Nafeeshan |
|---|---|---|---|
| Residential plots | 877 | 571 | 501 |
| Residential land | 48.2 % | 41.7 % | 36.5 % |
| Roads | 30.7 % | 32.2 % | 36.9 % |
| Open space | 7.2 % | 10.1 % | 12.2 % |
| Public buildings | 4.4 % | 8.3 % | 5.0 % |
| Commercial | 3.1 % | 4.9 % | 6.7 % |
| 5 marla share of plots | 62 % | 61 % | 53 % |

Not yet a fair comparison: FPro uses 30 ft streets (humans used 35 to 50 ft), gives open space and public uses only the legal minimum, ignores the water course along the north edge, and lays a plain grid. It shows the engine can find more sellable land; the FYP generator has to keep that advantage while matching the human plans' amenities and design quality. For the thesis, compare at equal open space, public building and street widths.

**Demo site baseline (FPro v0.3.1, 272.3 kanal):** 375 plots (1.38 per kanal), residential 53.7 %, roads 28.0 %, all Rule 10 checks pass, but plain grid, commercial only 3 % and in an inner block, 66 % of plots 5 marla. The FYP generator must beat this on plots per kanal and profit and look like a designed scheme. Target from LDA schemes approved since 2015: 1.57 plots per kanal.

### 6.5 Design references → generator rules
Full notes in `docs/reference_layouts.md`. The short version:
1. **Skeleton first:** entrance spine from the main road → central roundabout or park → civic uses on its edges (mosque, school, hospital, sports). Serene, Zeeshan's variant and Central Park HS all use this, so it is the template for the radial / roundabout generator.
2. **Commercial** on the spine near the entrance and on every 100 ft+ road, with a parking strip in front.
3. **Clusters of one plot size**, each with its own small park, rotated to follow the boundary or an arc.
4. **Back-edge utilities:** graveyard, solid waste, sewerage treatment together, far from the entrance.
5. **Cul-de-sacs and U-loops** off 40 ft streets (FA Avenue neighbourhood).
6. **Radial sector:** round park at the centre, ring roads, radial streets, plots in concentric rings (Lake City M-3, FA Avenue).
7. **Road types:** 150, 120, 100, 80, 60, 50, 40, 35, 30 ft. Cross-sections from the FA Avenue CBD sheet: 150 ft = 4.5 footpath + 12 service + 2 median + 55 + 3 median + 55 + 2 median + 12 service + 4.5 footpath; 100 ft = 5 + 12 + 2 + 30 + 2 + 30 + 2 + 12 + 5.
8. **Output sheet** in LDA format (copy Khayaban-e-Amin): plan, land use table, block-wise plot schedule, location plan, north arrow, scale.

## 7. Lessons from FPro (apply from day 1)
- Perimeter roads are the biggest land cost (a 60 ft ring took about 25 % of a 150 kanal site). Make them optional and narrow.
- Never drop a whole block clipped by the boundary; keep every plot that fits.
- Test every step on irregular, tilted and L-shaped sites, not only rectangles.
- Keep the engine independent of the UI so it can be unit-tested.
- Use raw strings for Windows paths in docstrings.

## 8. Open items

| Item | Owner | Needed by |
|---|---|---|
| ~~Demo site KML~~ Done: `data/sites/test_area.geojson` | Fahad | Done |
| Raw land price per kanal for that site | Fahad | Day 3 |
| Premium reference files → replace `premiums.json` | Fahad | Day 3 |
| ~~LDA rules PDF into `docs/`, confirm which rules apply~~ Done | Fahad | Done |
| Cul-de-sac specs: max length, turning circle, plots per cul-de-sac | Fahad | Day 4 |
| Design score checklist with weights | Fahad | Day 5 |
| ~~2 or 3 approved layout plans~~ Done (`docs/references/`) | Fahad | Done |
| Replace dev cost unit rates with MRS or quote | Fahad + CA partner | FYP 2 |
| ~~Repo structure, requirements.txt, site loader~~ Done (`src/fyp/`, `README.md`) | Turab | Done |
| ~~Export Serene / Nafeeshan to DXF, get the boundary~~ Done (rebuilt by Claude) | Fahad | Done |
| Pick the default plot size set from `data/plot_catalog.json` | Fahad | Day 2 |
| ~~Confirm the Test Area access road~~ West side | Fahad | Done |
| Review prototype v1 sheets (`prototype/output/`) and mark what to change | Fahad | Day 2 |
| Recheck the FA Avenue neighbourhood plot schedule (sheet says 1,174 total but 891 at 7 marla) | Fahad | Before slides |

## 9. Workflow
- **Morning:** Fahad's sheet or note for the day lands in `data/`. Turab codes from it.
- **Evening (15 min call):** Turab shares outputs, Fahad marks planning mistakes; the list becomes next morning's fixes.
- Fahad can upload files on github.com by drag and drop; no Git needed.
- End of every session: ask Claude to update this file (Session log, and any changed decision or open item), then commit.

## 10. Session log
- 2026-12-09 to 12: Fahad's earlier sessions: research, LDA rules extraction, FPro prototype. See `earlier_context.md`.
- 2026-12-13: Plan set with Turab. Python stack chosen, Rhino dropped for FYP 1. Seven-day plan and task sheet made. Added rules JSON, test pricing, placeholder premiums, dev cost model, LDA approved-scheme benchmarks.
- 2026-12-13 (later): Reviewed Biasain folders on Fahad's PC, FA Avenue studio sheets and 8 market / LDA layout maps. Added `docs/reference_layouts.md`, `docs/references/`, `data/plot_catalog.json`, survey site GeoJSON. Found that Serene Residencia and Nafeeshan Ph-1 are the same 524 kanal site (benchmark pair).
- 2026-12-13 (02:15): Added demo site (Test Area, 272.3 kanal), LDA rules PDF and checked the rules JSON against it (added chamfers, solid waste, society office, commercial parking, low-income detail), Serene and Nafeeshan DXFs, measured plot-size stretching from them (`data/plot_size_flex.json`), reviewed FPro and ran it on the demo site as the baseline (375 plots, 8/8 rules).
- 2026-12-13 (02:20): Decided hybrid (our plan + FPro engine parts). Plot sizes: no upper cap, price by actual sq ft. LDA 2014 rules confirmed for the demo site.
- 2026-12-13 (02:30): Rebuilt the Serene / Nafeeshan boundary from the DXFs (`data/sites/serene_nafeeshan_site.geojson`); found the 524 kanal figure uses 272.25 sq ft marla (639.3 Lahore kanal); FPro baseline on it: 877 plots vs 571 (Serene) and 501 (Nafeeshan), with minimum amenities and 30 ft streets.
- 2026-12-13 (03:00): Fahad rejected the FPro-style grid look. Built prototype v1 (`prototype/`): road hierarchy by Rule 10, civic core with roundabout, more parks and public / institutional land, LDA-style sheets for the Test Area (247 plots, 13/13 checks) and the Serene site (559 plots vs 571 human, 13/13 checks).
- 2026-12-13 (03:40): Prototype v2 after Fahad's review: rectangular civic centre with specific parcels, compact roundabout, graveyard as one parcel, grid station separate in a far-end utilities cluster, society office at entrance, Test Area entrance west. Serene site 588 plots (beats 571 / 501), Test Area 141 plots (narrow-site problem logged).
- 2026-12-13 (04:30, Turab): Built `src/fyp/` (site loader for KML / KMZ / GeoJSON, engine wrapper, profit with premiums and layout-based dev cost, DXF / PDF / CSV exports, optimizer over entrance sides and plot mixes), `app.py` (Streamlit: sample or uploaded site, one option or compare, downloads), `requirements.txt`, `README.md`, `tests/test_engine.py` (4 passing). Still open for Turab: narrow-site layout and road share (Test Area), cul-de-sac and loop generators (waiting on Fahad's cul-de-sac spec), radial plot rings, design score (waiting on Fahad's checklist), demo video.
- 2026-12-13 (05:35, Turab): Added the spine, loop and radial generators (`src/fyp/generators/`) with a shared amenity placer, plot stretching, and the optimizer over layout x entrance x plot mix (app updated). Fixed the re-fill bug in `prototype/plan.py`. Test Area: 219 plots with the spine layout (was 141), roads 29.5 %, all 14 checks pass for every layout on both sites. Backup demo video in `docs/demo/`. Tests: 6 passing. Waiting on Fahad: cul-de-sac spec (for the cul-de-sac generator), design score checklist (for ranking by design), land price, premium sources, review of the new layouts.

## 11. Update 13 Dec 2026 (Fahad's remaining tasks)
- Specs written: `docs/specs.md` (plot set and mix, road hierarchy, placement rules, cul-de-sac spec).
- Premiums now sourced (Park View City, Safari Garden): `data/premiums.json`.
- Land price proxy 25 lakh/kanal (Bedian Road agricultural land median, Zameen Dec 2026) in `data/pricing_reference.json`; used when the app's land box is empty. Fahad to replace with the site's mauza rate.
- Cul-de-sac spec `data/culdesac_spec.json` (no LDA clause exists; 400 ft max, 45 ft turning circle, 10 ft footpath links). New layout `culdesac` in the generator.
- Design score (0-100, weighted checklist) in `src/fyp/score.py`; optimizer can rank by profit, score or balanced.
- Planning review of all layouts on both sites with issue list: `docs/planning_review.md`. Sheets, DXF, PDF, CSV in `docs/results/`.
- Serene site: spine 714 plots (score 78.8), cul-de-sac 571, vs human Serene 571 and Nafeeshan 501. Test Area best: spine 219 plots.
- FA Avenue plot schedule recheck: total shows 1,174 plots but 10 M (1,174) + 7 M (891) = 2,065; 891 seven-marla plots need about 32 acres, sheet gives 12.8 acres (fits about 350). Parks 5.4 %, below the 7 % LDA minimum.
- Open: fix excess green (issue 1) and low commercial (issue 3); flats check; slides and viva Q&A.
