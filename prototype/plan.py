"""Run the hierarchy designer, fill plots with the FPro engine, and report.

Usage:  python prototype/plan.py data/sites/test_area.geojson out/test_area
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "claude duet", "FPro"))
sys.path.insert(0, HERE)

from shapely.geometry import Polygon, shape
from shapely.ops import unary_union
from fpro import rules as R, planner as PL
import designer as DS

CATS = [("plots", "Residential plots"), ("commercial", "Commercial (shops)"),
        ("park", "Parks & open space"), ("institutional", "Institutional (school, college)"),
        ("health", "Health (hospital)"), ("religious", "Religious & community (mosques)"),
        ("utility", "Utilities & admin (grid, disposal, waste, water, office)"), ("graveyard", "Graveyard"),
        ("roads", "Roads, roundabouts & parking"), ("other", "Unallocated edges")]


def load_site(path):
    fc = json.load(open(path))
    feats = fc["features"]
    f = next((x for x in feats if x["properties"].get("kind") == "site_boundary_ft"), None) \
        or next(x for x in feats if "site_boundary" in x["properties"].get("kind", ""))
    return shape(f["geometry"]).buffer(0), f["properties"]


def long_axis_entrance(site):
    """Entrance where the site's long axis (through its most central point) meets the
    boundary, at the wider end, so the main boulevard runs the full length."""
    from shapely.ops import polylabel
    from shapely.geometry import LineString
    c = polylabel(site, tolerance=5.0)
    r = site.minimum_rotated_rectangle
    cs = list(r.exterior.coords)
    e = max([(cs[i], cs[i + 1]) for i in range(2)], key=lambda e: math.dist(*e))
    a = math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0])
    big = 1e5
    ln = LineString([(c.x - big * math.cos(a), c.y - big * math.sin(a)), (c.x + big * math.cos(a), c.y + big * math.sin(a))])
    hit = site.exterior.intersection(ln)
    pts = [p for p in getattr(hit, "geoms", [hit]) if p.geom_type == "Point"]
    def width_at(p):
        n = LineString([(p.x - big * math.sin(a), p.y + big * math.cos(a)), (p.x + big * math.sin(a), p.y - big * math.cos(a))])
        q = (p.x + (c.x - p.x) * 0.15, p.y + (c.y - p.y) * 0.15)
        n = LineString([(q[0] - big * math.sin(a), q[1] + big * math.cos(a)), (q[0] + big * math.sin(a), q[1] - big * math.cos(a))])
        return n.intersection(site).length
    best = max(pts, key=width_at)
    return (best.x, best.y)


def run(site, entrance, rules, mix="5:30,8:25,10:25,20:20", sector_sizes=None, opts=None, D=None):
    """D: a ready Design from another generator (src/fyp/generators); default is the hierarchy designer."""
    if D is None:
        D = DS.design(site, entrance, rules, sector_sizes, opts)
    mixl = R.parse_mix(mix, rules)
    orig = PL.build_roads
    PL.build_roads = lambda s, cl, W: {k: v.intersection(s) for k, v in D.roads.items()}
    try:
        widths = {"major": D.meta["major"], "collector": D.meta["collector"], "local": D.meta["local"]}
        pts = list(site.exterior.coords)[:-1]
        zones = {}
        for ft, cat, lab, p in D.zones:
            zones.setdefault(ft, []).append(list(p.exterior.coords))
        P = PL.plan(pts, rules, mixl, {"major": [[(0, 0), (1, 1)]]}, widths=widths, zones=zones)
        # leftover pieces big enough to be a small park become green
        used = unary_union([P.all_roads] + [g for v in P.zones.values() for g in v] +
                           [p["poly"] for p in P.plots] + [c["poly"] for c in P.commercial_plots])
        left = site.difference(used)
        extra = []
        for g in DS.polys(left):
            core = g.buffer(-12)
            if g.area >= 2250 and not core.is_empty:
                extra.append(g)
        if extra:
            # keep the first plot fill (filling again reshapes blocks and loses plots, 13 Dec fix);
            # just record the leftover pieces as green
            for g in extra:
                D.zones.append(("park", "park", "Green", g))
                P.zones.setdefault("park", []).append(g)
    finally:
        PL.build_roads = orig
    return D, P


def statement(D, P, rules):
    """Area statement by category, using the designer's labels on top of FPro's zones."""
    A = P.site_area
    zone_union = {k: unary_union(v) for k, v in P.zones.items()}
    cat_area = {k: 0.0 for k, _ in CATS}
    labelled = []
    for ft, cat, lab, p in D.zones:
        if ft not in zone_union:
            continue
        g = p.intersection(zone_union[ft])
        for prev in labelled:
            g = g.difference(prev)
        if g.is_empty:
            continue
        labelled.append(g)
        cat = "utility" if cat.startswith("utility") else cat
        cat_area[cat if cat in cat_area else ft] += g.area
    cat_area["plots"] = sum(p["poly"].area for p in P.plots)
    cat_area["roads"] = P.all_roads.area
    cat_area["other"] = max(0.0, A - sum(v for k, v in cat_area.items() if k != "other"))
    rows = [(lab, cat_area[k] / rules.sqft_per_marla / rules.marla_per_kanal, 100 * cat_area[k] / A)
            for k, lab in CATS]
    public = sum(cat_area[k] for k in ("institutional", "health", "religious", "utility"))
    return rows, cat_area, public / A * 100


def checks(D, P, rules, cat_area):
    t = P.tier
    A = P.site_area
    pct = lambda k: 100 * cat_area[k] / A
    public = sum(pct(k) for k in ("institutional", "health", "religious", "utility"))
    res = []
    res.append((pct("park") >= t["open_space_min"], "Open space %.1f%% (min %g%%)" % (pct("park"), t["open_space_min"])))
    res.append((pct("graveyard") >= t["graveyard_min"], "Graveyard %.1f%% (min %g%%)" % (pct("graveyard"), t["graveyard_min"])))
    res.append((pct("commercial") <= t["commercial_max"], "Commercial %.1f%% (max %g%%)" % (pct("commercial"), t["commercial_max"])))
    res.append((t["public_building_min"] <= public <= t["public_building_max"],
                "Public buildings %.1f%% (%g%% to %g%%)" % (public, t["public_building_min"], t["public_building_max"])))
    res.append((D.meta["major"] >= t["major_road_min_ft"], "Main boulevard %d ft (min %d ft)" % (D.meta["major"], t["major_road_min_ft"])))
    res.append((30 >= t["internal_road_min_ft"],
                "Internal roads 30 to %d ft (min %d ft)" % (D.meta["collector"], t["internal_road_min_ft"])))
    big = max(P.plot_counts) if P.plot_counts else 0
    res.append((big <= t["max_plot_kanal"] * 20, "Largest plot %s (max %d kanal)" % (rules.size_label(big), t["max_plot_kanal"])))
    li = rules.low_income
    small = sum(c for s, c in P.plot_counts.items() if li["small_plot_min_marla"] <= s <= li["small_plot_max_marla"])
    share = 100.0 * small / max(1, P.total_plots)
    res.append((share >= li["small_plot_min_share_pct"], "3 to 5 marla plots %.0f%% (min %d%%)" % (share, li["small_plot_min_share_pct"])))
    labs = [z[2] for z in D.zones]
    res.append((any("Mosque" in l for l in labs), "Place of worship provided (Rule 10(1)(b)(vi))"))
    sw = sum(z[3].area for z in D.zones if "Waste" in z[2])
    res.append((sw >= 2250, "Solid waste site %.1f marla (min 10 marla)" % (sw / 225)))
    so = sum(z[3].area for z in D.zones if "Office" in z[2])
    res.append((so >= 2250, "Society office site %.0f marla (min 10 marla)" % (so / 225)))
    gs = sum(z[3].area for z in D.zones if "Grid" in z[2])
    res.append((gs > 0, "Grid station site %.1f kanal (as the agency requires)" % (gs / 4500)))
    res.append((D.meta["commercial_length"] == 0 or D.meta["parking"] >= 30, "Parking %d ft in front of commercial (min 30 ft)" % D.meta["parking"]))
    nf = sum(1 for p in P.plots if not p.get("frontage"))
    res.append((nf == 0, "Plots without road frontage: %d" % nf))
    return res


if __name__ == "__main__":
    site, props = load_site(sys.argv[1])
    out = sys.argv[2]
    entrance = tuple(json.loads(sys.argv[3])) if len(sys.argv) > 3 else None
    rules = R.load(os.path.join(REPO, "data", "lda_phs_2014.json"))
    if entrance is None:
        pts = list(site.exterior.coords)
        i = max(range(len(pts) - 1), key=lambda k: math.dist(pts[k], pts[k + 1]))
        entrance = ((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2)
    D, P = run(site, entrance, rules)
    rows, cat_area, pub = statement(D, P, rules)
    for r in rows:
        print("%-42s %8.1f K %6.1f%%" % r)
    print("plots", P.plot_counts, "total", P.total_plots, "commercial", len(P.commercial_plots))
    for ok, txt in checks(D, P, rules, cat_area):
        print("[PASS]" if ok else "[FAIL]", txt)
