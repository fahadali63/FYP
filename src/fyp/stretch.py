"""Plot stretching (data/plot_size_flex.json): leftover slivers join the plot next to them.

Real Lahore layouts keep the block depth and stretch end and corner plots instead of leaving
slivers. After the plots are cut, every leftover piece that is not a road, zone or plot is
offered to the neighbouring plot. It joins when the merged plot is still a sensible shape
(at least 78 % of its bounding rectangle) and the piece is not bigger than the plot.
A plot's class is then the largest standard size whose area, less 5 %, fits in it
(Fahad's rule: 25x50 still counts as 5 marla; reaching the next size relabels it).
Plots are sold per square foot, so a stretched plot simply earns more.
"""
from shapely.ops import unary_union

from designer import polys


def apply(P, rules, min_fill=0.78):
    dims = rules.plot_dims
    occupied = unary_union([P.all_roads] + [g for v in P.zones.values() for g in v] +
                           [p["poly"] for p in P.plots] + [c["poly"] for c in P.commercial_plots])
    left = [g for g in polys(P.site.difference(occupied).buffer(-0.2).buffer(0.2)) if g.area > 30]
    plots = list(P.plots)
    merged = 0
    gained = 0.0
    for piece in sorted(left, key=lambda g: g.area):
        near = [p for p in plots if p["poly"].distance(piece) < 0.6]
        best, best_fill, best_u = None, 0.0, None
        for p in near:
            if piece.area > p["poly"].area:
                continue
            u = unary_union([p["poly"], piece.buffer(0.3)]).buffer(0.3).buffer(-0.3)
            if u.geom_type != "Polygon":
                continue
            u = u.intersection(P.site).difference(P.all_roads)
            if u.geom_type != "Polygon":
                continue
            fill = u.area / u.minimum_rotated_rectangle.area
            if fill >= min_fill and fill > best_fill:
                best, best_fill, best_u = p, fill, u
        if best is not None:
            gained += best_u.area - best["poly"].area
            best["poly"] = best_u
            best["stretched"] = True
            merged += 1
    # relabel by area
    order = sorted(dims, key=lambda s: dims[s][0] * dims[s][1])
    relabelled = 0
    for p in plots:
        if not p.get("stretched"):
            continue
        a = p["poly"].area
        cls = p["size"]
        for s in order:
            if dims[s][0] * dims[s][1] * 0.95 <= a and s > cls:
                cls = s
        if cls != p["size"]:
            p["size"] = cls
            relabelled += 1
    counts = {}
    for p in plots:
        counts[p["size"]] = counts.get(p["size"], 0) + 1
    P.plot_counts = counts
    return {"merged": merged, "relabelled": relabelled, "gained_sqft": gained}
