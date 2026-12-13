"""Web frontend for the master plan generator: a JSON API around src/fyp plus the static UI.

Run from the repo root:
    uvicorn web.server:app --reload
then open http://127.0.0.1:8000
"""
import os
import sys
import threading
import uuid
from collections import OrderedDict

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from shapely.ops import unary_union

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))

from fyp import engine as EN, export as EX, optimizer as OP   # noqa: E402
from fyp.site import load_site                                # noqa: E402

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

SAMPLES = {
    "test_area": {"label": "Test Area", "path": "data/sites/test_area.geojson", "entrance": "west"},
    "serene": {"label": "Serene / Nafeeshan", "path": "data/sites/serene_nafeeshan_site.geojson",
               "entrance": "west", "real_entrance": [2110.0, 1360.0]},
}
SCENARIOS = {"peri_urban_test": "Peri-urban (new scheme)", "inner_city_test": "Inner city (Johar Town)",
             "gulberg_upper_bound": "Gulberg (upper bound)"}
LAYOUT_NAMES = {"hierarchy": "Hierarchy", "spine": "Spine", "loop": "Loops", "radial": "Radial"}
LAYOUT_NOTES = {"hierarchy": "Civic centre round a roundabout", "spine": "Narrow or long sites",
                "loop": "Loops that follow the boundary", "radial": "Rings round a central park"}

app = FastAPI(title="Master Plan Generator")
_sites = {}                       # site id -> Site
_opts = OrderedDict()             # option id -> Option (most recent 60 kept for downloads)
_lock = threading.Lock()


def _keep(opt):
    oid = uuid.uuid4().hex[:10]
    with _lock:
        _opts[oid] = opt
        while len(_opts) > 60:
            _opts.popitem(last=False)
    return oid


def _site_json(sid, site, extra=None):
    x0, y0, x1, y1 = site.poly_ft.bounds
    d = {"id": sid, "name": site.name, "kanal": round(site.kanal, 1),
         "is_phs": site.kanal >= 100, "bounds": [x0, y0, x1, y1],
         "outline": [[round(x, 1), round(y, 1)] for x, y in site.poly_ft.exterior.coords]}
    d.update(extra or {})
    return d


def _get_site(sid):
    if sid not in _sites:
        if sid in SAMPLES:
            _sites[sid] = load_site(os.path.join(REPO, SAMPLES[sid]["path"]))
        else:
            raise HTTPException(404, "Unknown site. Upload it again.")
    return _sites[sid]


# ---------- geometry for the browser: SVG path strings in feet (y up, the UI flips it) ----------
def _ring(coords):
    pts = list(coords)
    return "M" + "L".join("%.1f %.1f" % (x, y) for x, y in pts[:-1]) + "Z"


def _path(g):
    return " ".join(_ring(p.exterior.coords) + "".join(_ring(h.coords) for h in p.interiors)
                    for p in EX._polys(g))


def geometry(opt):
    D, P = opt.design, opt.plan
    out = {"site": _path(P.site), "roads": [], "zones": [], "plots": [], "commercial": []}
    for kind, g in P.roads.items():
        out["roads"].append({"kind": kind, "d": _path(g)})
    zone_u = {k: unary_union(v) for k, v in P.zones.items()}
    seen = []
    for ft, cat, lab, p in D.zones:
        if ft not in zone_u or cat == "commercial":
            continue
        g = p.intersection(zone_u[ft])
        for s in seen:
            g = g.difference(s)
        if g.is_empty:
            continue
        seen.append(g)
        pt = g.representative_point()
        out["zones"].append({"cat": cat, "label": lab, "d": _path(g), "area": round(g.area),
                             "at": [round(pt.x, 1), round(pt.y, 1)]})
    tags = opt.money.get("plot_tags") or [()] * len(P.plots)
    for p, t in zip(P.plots, tags):
        c = p["poly"].representative_point()
        out["plots"].append({"n": p.get("number", ""), "size": p["size"], "d": _path(p["poly"]),
                             "sqft": round(p["poly"].area), "tags": sorted(t), "at": [round(c.x, 1), round(c.y, 1)]})
    for i, c in enumerate(P.commercial_plots, 1):
        out["commercial"].append({"n": "C%d" % i, "d": _path(c["poly"]), "sqft": round(c["poly"].area)})
    return out


def option_json(oid, opt, with_geometry=True):
    m = opt.money
    d = {
        "id": oid, "name": opt.name, "layout": opt.layout, "layout_name": LAYOUT_NAMES.get(opt.layout, opt.layout),
        "layout_kind": opt.design.meta.get("layout", opt.layout), "entrance": opt.entrance_side, "mix": opt.mix,
        "summary": opt.summary(), "compliant": opt.compliant,
        "tier": opt.design.meta.get("tier"),
        "road_widths": {k: opt.design.meta.get(k) for k in ("major", "collector", "local", "parking")},
        "rows": [{"label": lab, "kanal": round(k, 2), "pct": round(p, 2)} for lab, k, p in opt.rows],
        "checks": [{"ok": bool(ok), "text": t} for ok, t in opt.checks],
        "money": {k: m.get(k) for k in ("scenario", "premiums_status", "revenue", "development_cost", "land_cost",
                                        "land_cost_known", "cost", "profit", "margin_pct", "roi_pct",
                                        "residential_base", "residential_premiums", "commercial_base",
                                        "commercial_premiums", "premium_plots", "saleable_sqft")},
        "plot_sizes": {},
    }
    for p in opt.plan.plots:
        d["plot_sizes"][str(p["size"])] = d["plot_sizes"].get(str(p["size"]), 0) + 1
    if with_geometry:
        d["geometry"] = geometry(opt)
    return d


# ---------------- API ----------------
@app.get("/api/meta")
def meta():
    return {"samples": [{"id": k, "label": v["label"], "entrance": v["entrance"],
                         "has_real_entrance": "real_entrance" in v} for k, v in SAMPLES.items()],
            "layouts": [{"id": k, "name": LAYOUT_NAMES[k], "note": LAYOUT_NOTES[k]} for k in EN.LAYOUTS],
            "mixes": OP.MIX_PRESETS, "scenarios": SCENARIOS, "sides": ["west", "east", "north", "south"]}


@app.get("/api/sites/{sid}")
def get_site(sid: str):
    return _site_json(sid, _get_site(sid), {"sample": SAMPLES.get(sid)})


@app.post("/api/sites")
async def upload_site(file: UploadFile = File(...)):
    raw = await file.read()
    try:
        site = load_site(raw, file.filename)
    except Exception as e:
        raise HTTPException(400, "Could not read the site file: %s" % e)
    sid = "u_" + uuid.uuid4().hex[:8]
    _sites[sid] = site
    return _site_json(sid, site)


class GenReq(BaseModel):
    site: str
    entrance: str = "west"
    use_real_entrance: bool = False
    layouts: list[str] = ["spine"]
    mixes: list[str] = ["balanced"]
    custom_mix: str | None = None
    scenario: str = "peri_urban_test"
    land_lakh_per_kanal: float | None = None


@app.post("/api/generate")
def generate(req: GenReq):
    site = _get_site(req.site)
    if site.kanal < 100:
        raise HTTPException(400, "Site is %.1f kanal. LDA PHS rules start at 100 kanal." % site.kanal)
    entrance = req.entrance
    if req.use_real_entrance and SAMPLES.get(req.site, {}).get("real_entrance"):
        entrance = tuple(SAMPLES[req.site]["real_entrance"])
    mixes = {"custom": req.custom_mix} if req.custom_mix else {k: OP.MIX_PRESETS[k] for k in req.mixes if k in OP.MIX_PRESETS}
    layouts = [l for l in req.layouts if l in EN.LAYOUTS] or ["spine"]
    land = req.land_lakh_per_kanal * 1e5 if req.land_lakh_per_kanal else None
    opts, errs = OP.run(site, [entrance], mixes or {"balanced": EN.DEFAULT_MIX}, req.scenario, land, layouts=layouts)
    if not opts:
        raise HTTPException(422, "No layout fitted this site. " + "; ".join(errs))
    return {"options": [option_json(_keep(o), o) for o in opts], "skipped": errs}


@app.get("/api/options/{oid}/{fmt}")
def download(oid: str, fmt: str):
    opt = _opts.get(oid)
    if opt is None:
        raise HTTPException(404, "Option expired. Generate again.")
    stem = opt.name.replace(" ", "_").replace(",", "")
    if fmt == "dxf":
        body, mime, ext = EX.to_dxf(opt), "application/dxf", "dxf"
    elif fmt == "pdf":
        body, mime, ext = EX.to_pdf(opt), "application/pdf", "pdf"
    elif fmt == "csv":
        body, mime, ext = EX.to_csv(opt), "text/csv", "csv"
    elif fmt == "txt":
        body, mime, ext = EX.report_text(opt).encode(), "text/plain", "txt"
    else:
        raise HTTPException(404, "Unknown format")
    if isinstance(body, str):
        body = body.encode()
    return Response(body, media_type=mime,
                    headers={"Content-Disposition": 'attachment; filename="%s.%s"' % (stem, ext)})


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC, "index.html"))


app.mount("/static", StaticFiles(directory=STATIC), name="static")
