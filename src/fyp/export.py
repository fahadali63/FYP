"""Exports for one option (task: Day 6, 'DXF and PDF report downloads').

  to_dxf(opt)  AutoCAD DXF in feet, one layer per land use, plot numbers as text
  to_pdf(opt)  page 1 the LDA-style layout sheet, page 2 area statement, checks and profit
  to_csv(opt)  plot schedule: number, size, width x depth, area, premiums, price
Each returns bytes, so the Streamlit app can offer them as downloads directly.
"""
import csv
import io
import os
import sys
import tempfile

import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from shapely.ops import unary_union

from . import engine as EN
from . import profit as PF
import render as RD   # prototype/render.py (path set up by engine)

# AutoCAD colour index per layer
LAYERS = {
    "SITE": 7, "ROAD_MAJOR": 8, "ROAD_COLLECTOR": 8, "ROAD_LOCAL": 9,
    "PLOT_RESIDENTIAL": 2, "PLOT_COMMERCIAL": 5, "PARK": 3, "INSTITUTIONAL": 40,
    "HEALTH": 1, "RELIGIOUS": 10, "UTILITY": 252, "GRID_STATION": 6, "GRAVEYARD": 52,
    "TEXT_PLOT_NO": 7, "TEXT_LABEL": 7,
}
CAT_LAYER = {"park": "PARK", "institutional": "INSTITUTIONAL", "health": "HEALTH", "religious": "RELIGIOUS",
             "utility": "UTILITY", "utility_power": "GRID_STATION", "graveyard": "GRAVEYARD", "commercial": "PLOT_COMMERCIAL"}


def _polys(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]


def _title(opt):
    return "LAYOUT PLAN: %s (%.1f kanal)" % (opt.name, opt.design.meta["kanal"])


def to_dxf(opt):
    D, P = opt.design, opt.plan
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 2        # feet
    for name, col in LAYERS.items():
        doc.layers.add(name, color=col)
    msp = doc.modelspace()

    def poly(g, layer):
        for p in _polys(g):
            msp.add_lwpolyline(list(p.exterior.coords)[:-1], close=True, dxfattribs={"layer": layer})
            for h in p.interiors:
                msp.add_lwpolyline(list(h.coords)[:-1], close=True, dxfattribs={"layer": layer})

    poly(P.site, "SITE")
    for kind, g in P.roads.items():
        poly(g, "ROAD_" + kind.upper())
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
        poly(g, CAT_LAYER.get(cat, "UTILITY"))
        if lab not in ("Green",) and g.area > 1500:
            pt = g.representative_point()
            msp.add_text(lab, height=12, dxfattribs={"layer": "TEXT_LABEL"}).set_placement((pt.x, pt.y))
    for p in P.plots:
        poly(p["poly"], "PLOT_RESIDENTIAL")
        c = p["poly"].representative_point()
        msp.add_text(str(p.get("number", "")), height=5, dxfattribs={"layer": "TEXT_PLOT_NO"}).set_placement((c.x, c.y))
    for i, c in enumerate(P.commercial_plots, 1):
        poly(c["poly"], "PLOT_COMMERCIAL")
        pt = c["poly"].representative_point()
        msp.add_text("C%d" % i, height=4, dxfattribs={"layer": "TEXT_PLOT_NO"}).set_placement((pt.x, pt.y))
    buf = io.StringIO()
    doc.write(buf)
    return buf.getvalue().encode("utf-8")


def to_csv(opt):
    P = opt.plan
    rl = EN.rules()
    m = opt.money
    _, rates = PF.scenario_rates(m.get("scenario"))
    prem = PF._json("premiums.json")
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["type", "number", "class", "nominal_w_ft", "nominal_d_ft", "area_sqft", "area_marla",
                "premiums", "premium_pct", "price_pkr"])
    for p, t in zip(P.plots, m.get("plot_tags", [set()] * len(P.plots))):
        wd, dp = rl.plot_dims.get(p["size"], ("", ""))
        pr = PF.premium(t, prem["residential"], prem["residential"].get("max_combined"))
        price = PF.rate_per_marla(rates, p["size"]) / 225.0 * p["poly"].area * (1 + pr)
        w.writerow(["residential", p.get("number", ""), rl.size_label(p["size"]), wd, dp, round(p["poly"].area),
                    round(p["poly"].area / 225.0, 2), "+".join(sorted(t)), round(100 * pr), round(price)])
    for i, (c, t) in enumerate(zip(P.commercial_plots, m.get("commercial_tags", [set()] * len(P.commercial_plots))), 1):
        pr = PF.premium(t, prem["commercial"])
        price = rates["commercial"] / 225.0 * c["poly"].area * (1 + pr)
        w.writerow(["commercial", "C%d" % i, "commercial", "", "", round(c["poly"].area),
                    round(c["poly"].area / 225.0, 2), "+".join(sorted(t)), round(100 * pr), round(price)])
    return out.getvalue().encode("utf-8")


def report_text(opt):
    lines = [_title(opt), opt.design.meta["tier"], ""]
    lines += ["%-58s %8.1f K %6.1f%%" % r for r in opt.rows]
    lines += ["", "Plots: %s, total %d, commercial %d" % (dict(sorted(opt.plan.plot_counts.items())),
                                                          opt.plan.total_plots, len(opt.plan.commercial_plots)), ""]
    lines += [("[PASS] " if ok else "[FAIL] ") + t for ok, t in opt.checks]
    lines += [""] + PF.report_lines(opt.money)
    return "\n".join(lines) + "\n"


def sheet_figure(opt):
    sub = "%s | entrance: %s | plot mix %s | generated by the FYP generator" % (
        opt.design.meta["tier"], opt.entrance_side, opt.mix)
    return RD.draw(opt.design, opt.plan, opt.rows, opt.checks, EN.rules(), _title(opt), None, sub)


def to_png(opt, dpi=110):
    fig = sheet_figure(opt)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi)
    plt.close(fig)
    return buf.getvalue()


def to_pdf(opt):
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig = sheet_figure(opt)
        pdf.savefig(fig)
        plt.close(fig)
        fig = plt.figure(figsize=(11.7, 16.5))      # A3 portrait text page
        fig.text(0.06, 0.96, report_text(opt), family="monospace", fontsize=9.5, va="top")
        pdf.savefig(fig)
        plt.close(fig)
    return buf.getvalue()


def write_all(opt, folder, stem):
    os.makedirs(folder, exist_ok=True)
    files = {".dxf": to_dxf(opt), ".pdf": to_pdf(opt), "_plots.csv": to_csv(opt),
             "_report.txt": report_text(opt).encode("utf-8"), ".png": to_png(opt)}
    paths = []
    for suf, data in files.items():
        p = os.path.join(folder, stem + suf)
        with open(p, "wb") as fh:
            fh.write(data)
        paths.append(p)
    return paths
