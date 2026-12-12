# FPro v0.3.1: Housing Scheme Planner (Rhino 8 + Grasshopper)

FYP: *Parametric Smart Zoning and Automated Master Plan Generation for Private Housing Schemes in Lahore*
Rules: LDA Private Housing Schemes Rules 2014 (amended 2017), Rule 9 and Rule 10.

## Two ways to work

**A. Urban Planner (main tool, like TestFit Urban Planner).** You draw road centrelines and
land-use zones in Rhino. FPro buffers roads to their widths, cuts blocks, fills every block with
plots (two rows back to back, facing the roads), cuts commercial zones into shop plots, and shows
the Rule 9(l) area statement with Rule 10 PASS/FAIL live. Move a road and everything re-solves.

**B. Option Generator (quick feasibility).** One click: dozens of grid layouts ranked by sellable land.

## Urban Planner setup

Components: `grasshopper/FPro_AutoStart.py` and `grasshopper/FPro_UrbanPlanner.py`
(both Script components, Python 3). The first run installs the `shapely` geometry library
automatically (the `# r: shapely==2.0.6` line); Rhino needs internet for that one time.

1. **Auto Start** inputs: `fpro_folder` (str), `site` (Curve), `plot_mix` (str), `spine_pos` (float),
   `block_length` (float), `turn` (float). Outputs: `major_roads`, `collector_roads`, `local_roads`,
   `commercial`, `parks`, `graveyard`, `public`, `summary`.
2. Right-click each Auto Start output > **Bake** (put roads on layers like `Roads Major`, zones on `Zone Park` etc.).
3. Edit the baked lines in Rhino however you like: move, curve, delete, add streets, draw new parks.
4. **Urban Planner** inputs (set Access = **List** for all curve inputs except `site`):
   `fpro_folder`, `site`, `major_roads`, `collector_roads`, `local_roads`, `commercial`, `parks`,
   `graveyard`, `public` (all Curve), `plot_mix` (str), `widths` (str, optional, e.g. `major:120,collector:50,local:40`;
   default local streets are 30 ft, the Rule 10 minimum).
   Reference your edited Rhino curves into the inputs (right-click > Set Multiple Curves),
   or use Grasshopper's **Geometry Pipeline** by layer so new lines are picked up automatically.
   Outputs: `report`, `blocks_table`, `plots`, `plot_colors`, `numbers`, `labels`, `roads`,
   `road_colors`, `zones`, `zone_colors`, `shops`, `no_frontage`.
5. Preview: `plots` + `plot_colors`, `roads` + `road_colors`, `zones` + `zone_colors` into
   **Custom Preview** components; `no_frontage` into a red Custom Preview to see problem plots.
6. **Bake & Export** works for both tools: it bakes the current plan to `FPro::` layers and exports
   DXF + CSV (area statement, plot schedule with frontage) + report.

Plot sizes (from Biasain / Nafeeshan): 25x45 (5M), 30x60 (8M), 35x65 (10M), 50x90 (1K).
Commercial plots: 18x25, 30x40, 40x60. Change them in `rules/lda_phs_2014.json` > `design_inputs`.

## What changed in v0.3.1 (sellable land fix)

v0.3 Urban Planner passed every Rule 10 check but only 31 to 34% of the site was plots.
v0.3.1 gives 52 to 57% on the same test sites, still passing every check:

| Site | v0.3 plots / roads | v0.3.1 plots / roads | plots (v0.3 -> v0.3.1) |
|---|---|---|---|
| irregular_150k | 33.6% / 40.4% | 52.0% / 28.2% | 142 -> 189 |
| tilted_250k | 34.0% / 35.6% | 54.5% / 27.6% | 234 -> 406 |
| lshape_120k | 30.6% / 46.3% | 52.4% / 29.4% | 105 -> 171 |
| large_420k | 32.4% / 39.0% | 53.2% / 28.4% | 387 -> 598 |
| subdivision_60k | 40.0% / 42.4% | 56.8% / 26.9% | 43 -> 110 |

What was wrong and what changed:
1. **Plot size picked for the mix, not the block.** A 120 ft deep block (made for two rows
   of 8 marla) often got 5 marla plots (90 ft), leaving a 30 ft empty strip. Now each block
   gets the plots that fill its depth best (same size both rows, or two sizes back to back,
   e.g. 5 marla + 10 marla in 110 ft); the mix only decides between fills that are about as good.
2. **Ring road around the whole boundary** took 11 to 25% of each site. Auto Start no longer
   draws one: the outer row of plots backs onto the boundary wall, as in most LDA schemes.
   (`auto_centrelines(..., ring_road=True)` still gives the old layout.)
3. **Street spacing did not match plot depths** and the last strip at the far edge was left
   deep and half empty. Row depths are now planned so they add up to the site depth
   (single row at each boundary, double rows between streets).
4. **Slanted streets and road ends.** Rows now follow a slanted street plot by plot, and a
   street ending on a slanted boundary is extended so it no longer leaves a thin neck that
   joined two blocks into one (which broke the depth reading).
5. **Rows facing no road.** A block with a road on one long side only gets one row, facing
   that road (v0.3 put two rows there, so the back row had no frontage). No plot in the
   tests lacks frontage now (v0.3 had up to 9).
6. **Zones over the minimum.** Auto zones took whole blocks and overshot (13 to 16% reserved
   against 11 to 12% needed). Parks now first use leftover land plots cannot use, and every
   zone is cut to the Rule 10 minimum + 0.15% (`ZONE_MARGIN_PCT` in planner.py).
7. **Local street default 40 ft -> 30 ft** (`design_inputs.road_widths_ft.local`), the Rule 10
   minimum and the same as v0.2. Type `local:40` in `widths` for wider streets.

No Grasshopper inputs or outputs changed. No LDA rule values changed.

## Option Generator: what it does (TestFit-style process)

| Step | What FPro does |
|---|---|
| 1. Site | Reads the site boundary you draw in Rhino (any units) |
| 2. Rules | Picks the LDA category from site size (Rule 10 table) |
| 3. Presets | Plot sizes and mix from `rules/lda_phs_2014.json` + your mix |
| 4. Generate | Builds up to ~48 layout options (direction, block length, spine position) |
| 5. Compare | Ranks options: rule-compliant first, then most sellable land |
| 6. Report | Area statement (Rule 9(l)), plot schedule, compliance PASS/FAIL |
| 7. Output | Bakes to Rhino layers; exports DXF (AutoCAD) + CSV + report |

## Folder layout

```
FPro/
  fpro/            the engine (Python). Do not rename.
  rules/           lda_phs_2014.json  (rules with clause references)
  grasshopper/     4 scripts: AutoStart, UrbanPlanner, Generate, Bake_Export
  tests/           run engine without Rhino: python tests/run_tests.py
  exports/         created when you export
```

## Option Generator setup (once, about 10 minutes)

1. Open **Rhino 8**. Type `Units` and set **Feet** (metres also works).
2. Draw your site as **one closed polyline** (`Polyline` command, close it with `C`).
3. Type `Grasshopper` to open it.
4. **Component 1: FPro Generate**
   - Double-click the empty canvas, type `Script`, add the **Script** component.
   - Double-click it, choose **Python 3**, delete everything, paste all of `grasshopper/FPro_Generate.py`.
   - Zoom in on the component. Use the **+** / right-click on the left side to make 5 inputs named exactly:
     `fpro_folder`, `site`, `plot_mix`, `option`, `only_passing`
   - On the right side make 10 outputs named exactly:
     `table`, `report`, `plots`, `colors`, `numbers`, `labels`, `blocks`, `reserved`, `spine`, `count`
   - Right-click `site` > Type hint > **Curve**. `option` > **int**. `only_passing` > **bool**. Others > **str**.
   - Connect:
     - `fpro_folder` ← Panel with: `D:\Fahad Data\UNI\Sem 7\FYP\Claude FYP\FPro`
     - `site` ← a **Curve** parameter (right-click > Set one Curve > click your site in Rhino)
     - `plot_mix` ← Panel: `5:40,10:40,20:20`
     - `option` ← Number Slider, integers 0 to 50
     - `only_passing` ← Boolean Toggle (True)
     - `table` and `report` → Panels
     - `plots` + `colors` → **Custom Preview** (geometry + material via `Create Material` from colours)
     - `numbers` + `labels` → **Text Tag**
5. **Component 2: FPro Bake & Export**
   - Add another Script (Python 3), paste `grasshopper/FPro_Bake_Export.py`.
   - Inputs: `bake` (bool), `export` (bool), `out_folder` (str), `name` (str). Output: `status`.
   - Connect a **Button** to `bake` and another to `export`, a Panel to `status`.
6. Move the slider to flip through options. Press **bake** to draw the chosen one into Rhino,
   **export** to save `exports\<name>_<date>.dxf / .csv / _report.txt`.

## Plot mix format

`marla:share` separated by commas, shares add to 100. Shares are **rows of blocks**, not plot counts.
Sizes must exist in `rules/lda_phs_2014.json` > `design_inputs` > `plot_dims_ft` (add 3, 7, 40 marla there).

## Known limits (v0.3.1)

- Not yet checked: solid waste site, service area, low-cost flats (Rule 10(1)(b)(viii)(b)), corner chamfers (Rule 9(e)).
- Option Generator keeps reserved land as one pool (Urban Planner splits it into zones).
- Roads are straight-buffered; roundabouts and dual carriageways with medians are drawn as plain road area.
- Plots are placed in straight rows; curved blocks lose plots at their bends.
- Auto zones sit only 0.15% above the Rule 10 minimums, so moving a road over a zone can
  turn a check to FAIL; redraw the zone or raise `ZONE_MARGIN_PCT`.
- The plot mix is followed approximately (by row); depth fit comes first.
- No site constraints yet (canals, HT lines, existing graveyard).
- No pro forma (PKR costs and sale rates) yet.
- Check for LDA amendments after 2017 before final submission.

## Changing the rules

Edit `rules/lda_phs_2014.json`. Grasshopper picks up changes automatically on the next run.
