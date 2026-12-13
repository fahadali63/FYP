"""Profit per layout option (task: Day 3, 'Profit calculation per layout from the money sheet').

revenue  = sum over plots of (rate per marla / 225) x actual plot area x (1 + premium)
         + commercial plots the same way with the commercial rate
cost     = development cost (tools/dev_cost.py with this layout's real road area,
           road length, open space and perimeter) + land cost
profit   = revenue - cost

Inputs come from Fahad's money sheet:
  data/pricing_reference.json  sale rates per marla by plot size, scenarios
  data/premiums.json           corner / park-facing / boulevard premiums (placeholders for now)
  land cost per kanal          still open, so it can be passed in; 0 if unknown and flagged.

Premium tests are geometric approximations, written so Fahad can check them:
  corner        two neighbouring sides of the plot touch a road
  park_facing   looking out across the street from a road-facing side, a park is within 15 to 70 ft
  boulevard     the plot touches the main boulevard
"""
import json
import os
import sys

from shapely.prepared import prep
from shapely.ops import unary_union
from shapely.geometry import Point

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools"))
import dev_cost  # noqa: E402

SQFT_PER_MARLA = 225.0
TOUCH_FT = 3.0
PARK_LOOK_FT = (15.0, 30.0, 45.0, 60.0, 70.0)   # sample points across the street


def _json(name):
    with open(os.path.join(REPO, "data", name)) as fh:
        return json.load(fh)


def scenario_rates(scenario=None):
    pr = _json("pricing_reference.json")
    sc = pr["scenarios"]
    name = scenario or sc["default"]
    return name, sc[name]


def rate_per_marla(rates, size_marla):
    table = {int(k): v for k, v in rates["residential"].items()}
    lower = [k for k in table if k <= size_marla]
    return table[max(lower)] if lower else table[min(table)]


def _edges(poly):
    r = poly.minimum_rotated_rectangle
    c = list(r.exterior.coords)
    return [((c[i][0] + c[i + 1][0]) / 2, (c[i][1] + c[i + 1][1]) / 2) for i in range(4)]


def _faces(g, touch, target):
    """True if, from the middle of any road-facing side, a point 15 to 70 ft straight out lands in target."""
    c = g.centroid
    for m, ok in zip(_edges(g), touch):
        if not ok:
            continue
        dx, dy = m[0] - c.x, m[1] - c.y
        L = (dx * dx + dy * dy) ** 0.5 or 1.0
        if any(target.contains(Point(m[0] + dx / L * d, m[1] + dy / L * d)) for d in PARK_LOOK_FT):
            return True
    return False


def classify(opt):
    """Tag every residential and commercial plot with its premium types."""
    P, D = opt.plan, opt.design
    roads = prep(P.all_roads.buffer(TOUCH_FT))
    parks = [g for g in P.zones.get("park", [])]
    park_zone = prep(unary_union(parks)) if parks else None
    major = D.roads.get("major")
    boulevard = prep(major.intersection(P.site).buffer(TOUCH_FT)) if major is not None else None
    tags = []
    for p in P.plots:
        g = p["poly"]
        touch = [roads.contains(Point(m)) for m in _edges(g)]
        corner = any(touch[i] and touch[(i + 1) % 4] for i in range(4))
        t = set()
        if corner:
            t.add("corner")
        if park_zone is not None and _faces(g, touch, park_zone):
            t.add("park_facing")
        if boulevard is not None and boulevard.intersects(g):
            t.add("main_boulevard_facing")
        tags.append(t)
    ctags = []
    for c in P.commercial_plots:
        g = c["poly"]
        t = set()
        # shops sit behind a 30 ft parking strip, so look one parking width further
        if major is not None and major.intersection(P.site).distance(g) <= D.meta.get("parking", 30) + TOUCH_FT:
            t.add("main_road_frontage")
        touch = [roads.contains(Point(m)) for m in _edges(g)]
        if any(touch[i] and touch[(i + 1) % 4] for i in range(4)):
            t.add("corner")
        ctags.append(t)
    return tags, ctags


def premium(tagset, table, cap=None):
    if {"corner", "park_facing"} <= tagset and "corner_and_park_facing" in table:
        p = table["corner_and_park_facing"] + sum(table.get(k, 0) for k in tagset - {"corner", "park_facing"})
    else:
        p = sum(table.get(k, 0) for k in tagset)
    return min(p, cap) if cap is not None else p


def evaluate(opt, scenario=None, land_cost_per_kanal=None):
    P, D = opt.plan, opt.design
    sc_name, rates = scenario_rates(scenario)
    prem = _json("premiums.json")
    res_tab, com_tab = prem["residential"], prem["commercial"]
    cap = res_tab.get("max_combined")
    tags, ctags = classify(opt)

    res_rev = res_prem = 0.0
    counts = {"corner": 0, "park_facing": 0, "main_boulevard_facing": 0}
    for p, t in zip(P.plots, tags):
        base = rate_per_marla(rates, p["size"]) / SQFT_PER_MARLA * p["poly"].area
        pr = premium(t, res_tab, cap)
        res_rev += base
        res_prem += base * pr
        for k in t:
            counts[k] = counts.get(k, 0) + 1
    com_rev = com_prem = 0.0
    for c, t in zip(P.commercial_plots, ctags):
        base = rates["commercial"] / SQFT_PER_MARLA * c["poly"].area
        com_rev += base
        com_prem += base * premium(t, com_tab)

    kanal = D.meta["kanal"]
    saleable = sum(p["poly"].area for p in P.plots) + sum(c["poly"].area for c in P.commercial_plots)
    widths = getattr(P, "road_widths", {}) or {}
    road_len = sum(g.area / max(widths.get(k, 40), 1) for k, g in P.roads.items())
    layout = {
        "road_area_sqft": P.all_roads.area,
        "road_length_ft": road_len,
        "open_space_sqft": opt.cat_area.get("park", 0.0),
        "perimeter_ft": P.site.length,
        "saleable_share": saleable / P.site_area,
    }
    dev = dev_cost.estimate(kanal, layout=layout)
    land_known = land_cost_per_kanal is not None
    if not land_known:                     # proxy from data/pricing_reference.json
        land_cost_per_kanal = (_json("pricing_reference.json").get("land_cost_per_kanal") or {}).get("value") or 0
    land = land_cost_per_kanal * kanal
    revenue = res_rev + res_prem + com_rev + com_prem
    cost = dev["total_pkr"] + land
    profit = revenue - cost
    return {
        "scenario": sc_name,
        "premiums_status": prem.get("status", "?"),
        "residential_base": res_rev, "residential_premiums": res_prem,
        "commercial_base": com_rev, "commercial_premiums": com_prem,
        "revenue": revenue,
        "development_cost": dev["total_pkr"],
        "development_per_gross_kanal": dev["per_gross_kanal"],
        "land_cost": land, "land_cost_known": land_known, "land_cost_per_kanal": land_cost_per_kanal,
        "cost": cost, "profit": profit,
        "margin_pct": 100 * profit / revenue if revenue else 0.0,
        "roi_pct": 100 * profit / cost if cost else 0.0,
        "premium_plots": counts,
        "saleable_sqft": saleable,
        "plot_tags": tags, "commercial_tags": ctags,
    }


def report_lines(m):
    cr = lambda v: "Rs %.1f crore" % (v / 1e7)
    out = [
        "PROFIT (scenario: %s, premiums: %s)" % (m["scenario"], m["premiums_status"]),
        "Residential sales        %s" % cr(m["residential_base"]),
        "  + premiums             %s" % cr(m["residential_premiums"]),
        "Commercial sales         %s" % cr(m["commercial_base"]),
        "  + premiums             %s" % cr(m["commercial_premiums"]),
        "Revenue                  %s" % cr(m["revenue"]),
        "Development cost         %s  (Rs %.1f lakh per gross kanal)" % (cr(m["development_cost"]), m["development_per_gross_kanal"] / 1e5),
        "Land cost                %s%s" % (cr(m["land_cost"]), "" if m["land_cost_known"] else "  (proxy %.0f lakh/kanal, set the real rate)" % (m["land_cost_per_kanal"] / 1e5)),
        "Profit                   %s  (margin %.1f %%, ROI %.1f %%)" % (cr(m["profit"]), m["margin_pct"], m["roi_pct"]),
        "Premium plots: %d corner, %d park-facing, %d on the main boulevard" % (
            m["premium_plots"].get("corner", 0), m["premium_plots"].get("park_facing", 0),
            m["premium_plots"].get("main_boulevard_facing", 0)),
    ]
    return out
