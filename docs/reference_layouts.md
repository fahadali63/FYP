# Reference layouts: what the generator should learn from them

Reviewed 13 Dec 2026. Files are in `docs/references/`. This note turns each reference into rules the generators can follow.

## 1. Serene Residencia (Biasain design studio internship)
File: `biasain/Serene_Residencia_layout_final.pdf`, land use table `biasain/Serene_land_use_table.pdf`.
Site: 524 kanal off Maulana Hasrat Mohani Road, Lahore. Same site as Nafeeshan Phase 1 (same 524 kanal total and 3.56 kanal water course), so these are two layouts of one site.

| Use | Kanal | % |
|---|---|---|
| Residential | 218.74 | 41.74 |
| Commercial | 25.90 | 4.94 |
| Public buildings | 43.57 | 8.31 |
| Open spaces | 52.90 | 10.10 |
| Graveyard | 10.58 | 2.02 |
| Water course | 3.56 | 0.68 |
| Roads and parking | 168.75 | 32.20 |

Plots: 571 residential (25×45: 349, 30×60: 109, 35×65: 64, 50×90: 49) and 48 commercial (18×25: 10, 40×60: 30, 80×60: 8). That is 1.09 residential plots per kanal.
Compared with Nafeeshan Ph-1 on the same land: Serene gives 70 more residential plots (571 vs 501) and 5 points more residential land (41.7 % vs 36.5 %) with less road (32.2 % vs 36.9 %). This pair is the best benchmark we have: **same site, two human designs, measurable difference.**

Design moves to copy:
- **One entrance spine** (80 ft) from the main road to a **central roundabout**. Commercial strips (40×60, 80×60) line both sides of the spine near the entrance.
- The roundabout is the civic heart: iconic mosque, hospital, primary school and sports ground sit on its edges.
- **Neighbourhood clusters of a single plot size**: 25×45 in the west grid, 30×60 in the north-east fan, 50×90 near the entrance, 35×65 to the south. Each cluster has its own park.
- Streets 35, 40 and 50 ft; 80 ft avenues; 120 ft access road.
- **Plot rows rotate per cluster** to follow the boundary, and the north-east cluster fans out around a triangular park.
- Utilities at the back edge: sewerage treatment plant, solid waste (3 kanal) and graveyard sit together in the far corner, away from the entrance.
- Small shop strips (18×25) inside residential clusters, next to parks.

## 2. Biasain Project 1 (Zeeshan's variant of the same site)
File: `biasain/Biasain_project1_Zeeshan_variant.pdf`.
Same structure with different civic choices: 120 ft access road and a north-south avenue both meet at a central roundabout; mosque (9.24 k), marquee (7.51 k), sports (9.12 k), primary school (6.59 k) on the roundabout quadrants; hospital and mixed-use commercial at the main-road entrance; apartments (9.29 k), botanical garden (10.05 k), evergreen park (10.55 k); two graveyards and solid waste at the edges; gas station and disposal station near the access road. Streets are numbered with widths (35, 40, 50, 60, 66, 80 ft).
Lesson: the same skeleton (entrance spine → roundabout → civic ring → single-size clusters) produced two credible plans. **That skeleton is the template for the radial / roundabout generator.**

## 3. FA Avenue Phase 1 (UET studio, Fahad and team, Jan 2026)
Files: `studio/FA_Avenue_zoning_plan.pdf`, `studio/FA_Avenue_CBD_design.pdf`, `studio/FA_Avenue_neighbourhood_design.pdf`.

**Zoning plan (2,828 acres):** radial plan with a circular CBD (168 A, 6 %) at the centre, ring roads and radial arterials meeting at roundabouts. Density gradient: high density in the west, low density and farm houses in the south-east, industrial and graveyard on the northern edge, a 58 A Miyawaki forest as the green lung around the existing village, future expansion reserve in the south.

**CBD design (168 A):** circular core with a town park in the centre and land uses in rings (hospital, schools, hyper market, cultural and sports complex, masjid). A 150 ft boulevard links it to Feroze Pur Road with commercial plots (35×60) on both sides and a park roundabout halfway.
Road cross-sections to reuse as standard road types:
- 150 ft boulevard: footpath 4.5 + service road 12 + median 2 + carriageway 55 + median 3 + carriageway 55 + median 2 + service road 12 + footpath 4.5.
- 100 ft road: footpath 5 + service 12 + median 2 + 30 + median 2 + 30 + median 2 + service 12 + footpath 5.
- Major 60 ft, minor 40 ft, pedestrian 20 ft.

**Neighbourhood design (157 A):** the best reference for curved and cul-de-sac layouts.
- Central **circular park** (3.1 A) with clinic (1.49 A) and school (1.49 A) tucked into it, ringed by a road with plots facing inward.
- Streets **follow the curve of the CBD ring**, so plot rows are arcs, not straight lines.
- Short **U-loops and cul-de-sacs** off 40 ft streets create quiet pockets.
- Commercial strips with parking along every 100 ft road edge.
- Masjids at neighbourhood corners, small parks in each pocket.
- Road hierarchy 150 / 100 / 60 / 40 / 30 ft; roads 33.7 % of area, covered area 66.25 %.
- Plots 10 marla (62 A, 39.5 %) and 7 marla 30×65 (12.8 A, 8.15 %). The plot schedule on the sheet is inconsistent (total 1,174 and 7 marla 891); Fahad should recheck it before quoting.

## 4. Market and LDA maps (images supplied 13 Dec)
Folder `market_maps/`.

| Map | What to take from it |
|---|---|
| `Khayaban_e_Amin_revised_layout_LDA.png` | An official LDA revised layout sheet. Copy its **sheet format** for our PDF output: land use table (plots 49.4 %, roads and parking 32 %, open space 7 %, public building 2 % + 2 % LDA, commercial 5.5 %, graveyard 2 %, solid waste 0.1 % of 2,323 kanal), block-wise plot schedule, mortgaged plots table, location plan, scale. Also shows a 130 ft and 150 ft spine through grid blocks. |
| `Central_Park_Housing_Scheme.png` | Closest match to our target: a mid-size scheme on Ferozepur Road. Curved collector, **large central park next to a roundabout**, small parks spread through blocks, one plot size per block, school and graveyard on the edge, commercial strip at the entrance. Plot legend 5 M 25×45, 10 M 35×65, 1 K 50×90, 2 K 75×120, commercial 4 M 30×30 and 8 M 30×60. |
| `Lake_City.png` | The clearest **radial sector** (M-3): a round park at the centre, concentric plot rings and radial streets, inside a 100 ft ring road. Also golf course clusters with curved streets, many roundabouts on 150 ft structure roads, and a long list of plot sizes (see `data/plot_catalog.json`). |
| `LDA_City_layout_Feb2023.png`, `LDA_City_Jinnah_Iqbal_sectors.png` | Large-scale hierarchy: 300 ft and 200 ft roads, sector parks, commercial blocks along arterials, graveyards at edges. Use for colour conventions and the road hierarchy, not for neighbourhood detail. |
| `LDA_Avenue_1_layout.png` | Curving arterials and irregular blocks laid over a khasra (land record) plan: shows how a plan bends around existing ownership. |
| `Park_View_City.png` | Mixed grid with diagonal boulevards and many small roundabouts; commercial on every boulevard. |
| `approved_layout_blue_scan.png` | Scan of an approved layout plan (title not legible) with long rows on a diagonal grid and a road-side green belt. |

## 5. Topographic survey (Biasain internship, "project 2")
`data/sites/biasain_survey_site.geojson`, preview `biasain/biasain_survey_site.png`. Extracted from `Biasain Internship/Boundary.dxf`.
- 1,646.6 kanal boundary, local coordinates in feet.
- About 32,900 ft of nala (seasonal stream) lines and 1,670 ft of HT power line inside the site.
- 7,658 spot levels from 1,387 to 1,635 ft: about 250 ft of relief, so this is a hilly site (consistent with BiaSain Design Studio being in Rawalpindi), not a flat Lahore site.
- Use only as a **stress test** for FYP 2 (constraints: nala buffers, HT green strip, slope). It is too big and too hilly for the FYP 1 demo.
- The 524 kanal Serene / Nafeeshan boundary is only in DWG files (`SERENE RESEDENCIA (BIASAIN).dwg`, `NAFSHAN HOUSING SCHEME PHASE 1.dwg`), which cannot be read here. Export them to DXF to get the real site and benchmark the generator on it.
- `BOUNDAR GE.kmz` holds only a picture overlay, not coordinates.

## 6. Rules for the generators (from all of the above)
1. **Skeleton first:** entrance spine from the main road → central roundabout or central park → civic uses on its edges (mosque, school, hospital, sports).
2. **Commercial** goes on the spine near the entrance and on every 100 ft+ road edge, with a parking strip in front.
3. **Clusters of one plot size**, each with its own small park, rotated to follow the boundary or the nearest arc.
4. **Back-edge utilities:** graveyard, solid waste, sewerage treatment together at the far edge from the entrance.
5. **Cul-de-sacs / U-loops** off 40 ft streets in residential pockets; keep loop streets short.
6. **Radial generator template:** round park at the centre, one or two ring roads, radial streets, plots in concentric rings (Lake City M-3, FA Avenue neighbourhood).
7. **Standard road types:** 150, 120, 100, 80, 60, 50, 40, 35, 30 ft with the cross-sections in §3.
8. **Benchmarks to beat:** residential share 41.7 % and 1.09 plots per kanal (Serene, 524 K); LDA schemes of 100 to 300 kanal approved since 2015: median 1.57 plots per kanal.
9. **Output sheet** should look like an LDA layout sheet (Khayaban-e-Amin): plan, land use table, plot schedule by block, location plan, north arrow, scale.
