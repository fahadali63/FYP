# Automated Master Plan Generator (FYP)

Site boundary in, LDA-compliant housing scheme layouts out, with area statement, rule checks, profit and AutoCAD export.
Project brief, decisions and session log: **[CONTEXT.md](CONTEXT.md)** (read it first).

## Run it on your PC

```bash
git clone https://github.com/fahadali63/FYP.git
cd FYP
python -m pip install -r requirements.txt
streamlit run app.py
```

The app opens in the browser. Pick a sample site or upload a KML / KMZ traced in Google Earth, choose the entrance side and plot mix, press **Generate**. Pick a layout type (spine suits narrow sites). "Compare options" runs several layout types, entrances and plot mixes and ranks them (LDA pass first, then profit). Each option downloads as DXF, PDF report, plot schedule CSV and a text report.

## New web frontend

```bash
python -m pip install -r requirements.txt
uvicorn web.server:app --reload
```

Open http://127.0.0.1:8000. Node-flow view of the selected option (site, roads, land use, plots, LDA checks, exports), ranked option list, zoomable plan with plot tooltips, layer filters, plot search, compare table and DXF / PDF / CSV / TXT downloads. Icons: Lucide (vendored in `web/static/vendor`). Shortcuts: G generate, / search, J / K next or previous option, P plan, C compare.

## Code map

| Path | What it does |
|---|---|
| `app.py` | Streamlit web app |
| `web/` | New frontend: FastAPI API (`server.py`) and the static UI (`static/`) |
| `src/fyp/site.py` | Loads KML, KMZ or GeoJSON, projects lon/lat to feet, area in kanal |
| `src/fyp/engine.py` | `generate(site, entrance, mix)` → one option: layout, area statement, LDA checks, profit |
| `src/fyp/profit.py` | Revenue by actual plot area x rate, corner / park-facing / boulevard premiums, development cost, land cost, profit |
| `src/fyp/export.py` | DXF (one layer per land use, plot numbers), PDF (sheet + statement + profit), CSV plot schedule |
| `src/fyp/optimizer.py` | Runs layout types x entrance sides x plot mixes, ranks the options |
| `src/fyp/generators/` | Layout types: `spine` (narrow / long sites), `loop`, `radial`; `base.py` places parks, mosques, schools, graveyard, utilities |
| `src/fyp/stretch.py` | Leftover slivers join the neighbouring plot |
| `prototype/` | The layout generator itself: hierarchy designer (`designer.py`), plot filling and checks (`plan.py`), sheet drawing (`render.py`) |
| `claude duet/FPro/` | FPro plot engine, used by `prototype/plan.py` |
| `tools/dev_cost.py` | Development cost model |
| `data/` | Rules, prices, premiums, sites (Fahad owns the content) |
| `tests/test_engine.py` | `python tests/test_engine.py` |
| `docs/demo/FYP_demo_backup.mp4` | Backup demo video; `tools/record_demo.py` records a new one |

Command line without the app:

```bash
cd src
python -m fyp.site ../data/sites/test_area.kmz           # area check
python -m fyp.optimizer ../data/sites/test_area.geojson west
```
