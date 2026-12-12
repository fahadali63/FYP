"""FPro Urban Planner engine (TestFit Urban Planner style, LDA rules).

You give: site boundary, road centrelines by type, optional land-use zones.
It does:  roads = centrelines buffered to their widths
          blocks = site minus roads
          zones (commercial, park, graveyard, public buildings) cut out of blocks
          each residential block subdivided into plots (two rows back to back,
          or one row where only one long side of the block has a road)
          live area statement + LDA Rule 10 compliance.

Needs shapely (Rhino 8 installs it from the '# r: shapely==2.0.6' line in the
Grasshopper script). Written for Python 3.9 (Rhino 8).

v0.3.1 (sellable land fix):
  - plot sizes per block are chosen to FILL the block depth (two rows of one
    size, or two sizes back to back); the plot mix only decides between fills
    that are about as good
  - plots follow slanted streets one by one instead of as one rigid row
  - a block with a road on one long side only gets one row facing that road
  - auto_centrelines: no ring road by default (outer plots back onto the
    boundary wall); row depths are planned so they add up to the site depth;
    dead-end streets are linked to the network
  - auto_zones: parks first use leftover land plots cannot use; every zone is
    cut to the exact area needed (Rule 10 minimum + a small margin)
"""

import math

from shapely.geometry import Polygon, LineString, MultiPolygon, GeometryCollection, box
from shapely.ops import unary_union
from shapely import affinity
from shapely.prepared import prep

ROAD_TYPES = ("major", "collector", "local")
ZONE_TYPES = ("commercial", "park", "graveyard", "public")
ZONE_LABELS = {"commercial": "Commercial", "park": "Open space (parks)",
               "graveyard": "Graveyard", "public": "Public buildings"}

ZONE_MARGIN_PCT = 0.15      # auto_zones aims this far above each Rule 10 minimum
MIN_PARK_SQFT = 4500.0      # 1 kanal: smallest leftover piece offered as a park
MIN_PARK_WIDTH = 30.0       # ft, narrowest leftover piece offered as a park
MIN_ZONE_WIDTH = 40.0       # ft, narrowest block that zones are cut from


def polygons(geom):
    """Flatten any shapely geometry into a list of Polygons."""
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        out = []
        for g in geom.geoms:
            out.extend(polygons(g))
        return out
    return []


def _long_axis_angle(poly):
    """Angle (deg) of the longer side of the minimum rotated rectangle."""
    rect = poly.minimum_rotated_rectangle
    pts = list(rect.exterior.coords)
    best, ang = -1.0, 0.0
    for i in range(4):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        L = math.hypot(x2 - x1, y2 - y1)
        if L > best:
            best, ang = L, math.degrees(math.atan2(y2 - y1, x2 - x1))
    return ang


class Plan(object):
    def __init__(self):
        self.tier = None
        self.site = None
        self.site_area = 0.0
        self.roads = {}          # type -> polygon(s) of that road type
        self.road_widths = {}
        self.blocks = []         # dicts: poly, name, size, sizes, rows, plots, depth, note, angle
        self.zones = {}          # type -> list of polygons
        self.areas = {}
        self.plot_counts = {}
        self.checks = []
        self.warnings = []
        self.commercial_plots = []
        self.all_roads = None

    @property
    def plots(self):
        return [p for b in self.blocks for p in b["plots"]]

    @property
    def total_plots(self):
        return sum(self.plot_counts.values())

    @property
    def passed(self):
        return all(ok for ok, _ in self.checks)

    def pct(self, key):
        return 100.0 * self.areas.get(key, 0.0) / self.site_area if self.site_area else 0.0


# --------------------------------------------------------------------------- roads
def default_widths(rules, tier, widths=None):
    lib = rules.data.get("design_inputs", {}).get("road_widths_ft", {})
    W = {"major": float(tier["major_road_min_ft"]),
         "collector": float(lib.get("collector", 50)),
         "local": float(lib.get("local", max(rules.local_road, tier["internal_road_min_ft"])))}
    if widths:
        W.update({k: float(v) for k, v in widths.items() if v})
    return W


def _extend_at_boundary(line, edge, width):
    """A street that stops at the site boundary is extended past it, so its
    square end does not leave a thin neck of land joining the blocks on either
    side when the boundary is slanted. Ends away from the boundary are kept."""
    if line.is_closed or len(line.coords) < 2:
        return line
    pts = list(line.coords)
    ext = 2.0 * width + 10.0

    def push(p, q):                    # move p away from q by ext
        dx, dy = p[0] - q[0], p[1] - q[1]
        L = math.hypot(dx, dy) or 1.0
        return (p[0] + dx / L * ext, p[1] + dy / L * ext)

    from shapely.geometry import Point
    if edge.distance(Point(pts[0])) < 1.0:
        pts[0] = push(pts[0], pts[1])
    if edge.distance(Point(pts[-1])) < 1.0:
        pts[-1] = push(pts[-1], pts[-2])
    return LineString(pts)


def build_roads(site, centrelines, widths):
    """centrelines: {type: [list of (x,y) point lists]}; widths: {type: ft}.
    Returns {type: geometry} clipped to the site; wider types win overlaps."""
    roads, taken = {}, None
    edge = site.exterior
    for t in sorted(ROAD_TYPES, key=lambda k: -widths.get(k, 0)):
        lines = [_extend_at_boundary(LineString(pts), edge, widths[t])
                 for pts in centrelines.get(t, []) if len(pts) >= 2]
        if not lines:
            continue
        g = unary_union([ln.buffer(widths[t] / 2.0, cap_style=2, join_style=2, mitre_limit=3)
                         for ln in lines]).intersection(site)
        if taken is not None:
            g = g.difference(taken)
        roads[t] = g
        taken = g if taken is None else unary_union([taken, g])
    return roads


# --------------------------------------------------------------------------- plots
def _road_sides(local_poly, roads_local):
    """Length of the block's two long sides (bottom, top in the block's own
    frame) that run along a road, judged by each boundary edge's outward normal."""
    coords = list(local_poly.exterior.coords)
    if not local_poly.exterior.is_ccw:
        coords = coords[::-1]
    bot = top = 0.0
    for (x1, y1), (x2, y2) in zip(coords[:-1], coords[1:]):
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 1e-6:
            continue
        ny = -(x2 - x1) / L            # outward normal (y part) for a CCW ring
        if abs(ny) < 0.5:
            continue                    # an end of the block, not a long side
        touch = LineString([(x1, y1), (x2, y2)]).intersection(roads_local).length
        if ny > 0:
            top += touch
        else:
            bot += touch
    return bot, top


def _fill_options(depth, dims, sizes, sides):
    """Ways to fill a block of this depth. sides = (bottom_has_road, top_has_road).
    Returns [(bottom_size or None, top_size or None, depth_used)]."""
    bot_ok, top_ok = sides
    out = []
    if bot_ok and top_ok:
        for a in sizes:
            for b in sizes:
                if dims[a][1] + dims[b][1] <= depth + 0.5:
                    out.append((a, b, dims[a][1] + dims[b][1]))
    for s in sizes:
        d = dims[s][1]
        if d <= depth + 0.5:
            if bot_ok:
                out.append((s, None, d))
            if top_ok:
                out.append((None, s, d))
    return out


def _slide_fit(ok, x0, x1, y_start, y_stop, d):
    """Find the plot box [x0,x1] x [y, y+d] nearest to y_start (the street edge)
    that passes ok(box), sliding toward y_stop. 5 ft steps, then refined."""
    up = y_stop >= y_start
    span = abs(y_stop - y_start)
    ys = [y_start + (5.0 * k if up else -5.0 * k) for k in range(int(span // 5.0) + 1)]
    if not ys or abs(ys[-1] - y_stop) > 1e-6:
        ys.append(y_stop)
    prev = None
    for y in ys:
        r = box(x0, y, x1, y + d)
        if ok(r):
            if prev is None:
                return r
            lo, hi = prev, y
            for _ in range(4):
                mid = (lo + hi) / 2.0
                rm = box(x0, mid, x1, mid + d)
                if ok(rm):
                    hi = mid
                else:
                    lo = mid
            return box(x0, hi, x1, hi + d)
        prev = y
    return None


def subdivide_rows(block, bottom, top, dims, roads_prepared=None, angle=None):
    """Cut one block into plots. bottom / top: plot size of the row along the
    block's lower / upper long side (None = no row there). Each plot starts at
    its street edge and slides inward only as far as the block shape needs, so
    rows follow slanted streets plot by plot. Returns [(polygon, size)]."""
    ang = _long_axis_angle(block) if angle is None else angle
    c = block.centroid
    local = affinity.rotate(block, -ang, origin=c)
    minx, miny, maxx, maxy = local.bounds
    inside = prep(local.buffer(0.5))

    def fronts(r):
        if roads_prepared is None:
            return True
        return roads_prepared.intersects(affinity.rotate(r, ang, origin=c))

    def row(size, from_bottom, blockers):
        w, d = dims[size]
        n = int((maxx - minx) // w)
        if n <= 0 or d > (maxy - miny) + 0.5:
            return []
        starts = [minx + ((maxx - minx) - n * w) * f for f in (0.5, 0.0, 1.0, 0.25, 0.75)]
        bl = prep(unary_union(blockers).buffer(-0.05)) if blockers else None

        def ok(r):
            return (inside.contains(r) and (bl is None or not bl.intersects(r))
                    and fronts(r))

        best, best_n = [], -1
        for st in starts:
            cand = []
            for i in range(n):
                x0 = st + i * w
                if from_bottom:
                    r = _slide_fit(ok, x0, x0 + w, miny, maxy - d, d)
                else:
                    r = _slide_fit(ok, x0, x0 + w, maxy - d, miny, d)
                if r is not None:
                    cand.append(r)
            if len(cand) > best_n:
                best, best_n = cand, len(cand)
        return best

    plots = []
    if bottom is not None:
        plots.extend((r, bottom) for r in row(bottom, True, []))
    if top is not None:
        plots.extend((r, top) for r in row(top, False, [r for r, _ in plots]))
    return [(affinity.rotate(p, ang, origin=c), s) for p, s in plots]


def subdivide(block, size, rows, dims, roads_prepared=None, angle=None):
    """One plot size in 1 or 2 rows (used for commercial zones). With one row,
    the row goes on whichever long side fits more plots with road frontage."""
    if rows >= 2:
        res = subdivide_rows(block, size, size, dims, roads_prepared, angle)
    else:
        res = subdivide_rows(block, size, None, dims, roads_prepared, angle)
        alt = subdivide_rows(block, None, size, dims, roads_prepared, angle)
        if len(alt) > len(res):
            res = alt
    return [p for p, _ in res]


# --------------------------------------------------------------------------- main
def plan(site_pts, rules, mix, centrelines, widths=None, zones=None):
    """site_pts: [(x,y)] in feet. centrelines: {type: [[(x,y),...], ...]}.
    widths: {type: ft} (defaults from rules). zones: {type: [[(x,y),...], ...]}."""
    P = Plan()
    site = Polygon(site_pts).buffer(0)
    P.site = site
    P.site_area = site.area
    tier = rules.tier_for(rules.to_kanal(site.area))
    P.tier = tier
    dims = rules.plot_dims

    W = default_widths(rules, tier, widths)
    P.road_widths = W

    P.roads = build_roads(site, centrelines, W)
    all_roads = unary_union(list(P.roads.values())) if P.roads else Polygon()
    P.all_roads = all_roads
    roads_prep = prep(all_roads.buffer(1.0)) if not all_roads.is_empty else None
    roads_side = all_roads.buffer(2.0) if not all_roads.is_empty else None

    developable = site.difference(all_roads) if not all_roads.is_empty else site
    # cut thin necks (< 2 ft) where road ends meet the boundary at an angle
    developable = developable.buffer(-1.0, join_style=2).buffer(1.0, join_style=2).intersection(developable)

    # land-use zones take land first
    zone_geoms = {}
    taken = None
    for zt in ZONE_TYPES:
        polys = [Polygon(z).buffer(0) for z in (zones or {}).get(zt, []) if len(z) >= 3]
        if not polys:
            continue
        g = unary_union(polys).intersection(developable)
        if taken is not None:
            g = g.difference(taken)
        zone_geoms[zt] = g
        taken = g if taken is None else unary_union([taken, g])
    P.zones = {k: polygons(v) for k, v in zone_geoms.items()}

    # ---- blocks and plot sizes ----
    # 1. fill the block depth as fully as possible
    # 2. among fills that are about as good, follow the requested mix
    target = dict(mix)                     # size -> share % of residential plot AREA
    sizes = list(target)
    min_front = min(dims[s][0] for s in sizes)
    min_depth = min(dims[s][1] for s in sizes)
    assigned_area = {s: 0.0 for s in target}
    zones_union = taken
    parts = []
    for parent in polygons(developable):
        ang = _long_axis_angle(parent)
        pieces = polygons(parent.difference(zones_union)) if zones_union is not None else [parent]
        for piece in pieces:
            if piece.area > 100.0:
                parts.append((piece, ang))
    parts.sort(key=lambda pa: -pa[0].area)
    for i, (b, ang) in enumerate(parts):
        c = b.centroid
        loc = affinity.rotate(b, -ang, origin=c)
        mnx, mny, mxx, mxy = loc.bounds
        depth = mxy - mny
        entry = {"poly": b, "name": "B%d" % (i + 1), "depth": depth, "size": None,
                 "sizes": (None, None), "rows": 0, "plots": [], "note": "", "angle": ang}
        if roads_side is not None:
            near = affinity.rotate(roads_side.intersection(b.buffer(3.0)), -ang, origin=c)
            sb, st = _road_sides(loc, near)
            sides = (sb >= min_front, st >= min_front)
        else:
            sides = (True, True)
        if not (sides[0] or sides[1]):
            entry["note"] = "no road along its long sides"
            P.blocks.append(entry)
            continue
        opts = _fill_options(depth, dims, sizes, sides)
        if not opts:
            entry["note"] = "too shallow (%.0f ft) for any plot size" % depth
            P.blocks.append(entry)
            continue
        total_assigned = sum(assigned_area.values()) or 1.0

        def deficit(s):
            return target[s] / 100.0 - assigned_area[s] / total_assigned

        best_used = max(o[2] for o in opts)
        tol = max(5.0, 0.04 * depth)

        def key(o):
            a, b2, used = o
            good = used >= best_used - tol
            ss = [s for s in (a, b2) if s is not None]
            dfc = sum(deficit(s) for s in ss) / len(ss)
            same = 1 if (a == b2 or a is None or b2 is None) else 0
            return (good, round(dfc, 2) if good else used, same, used)

        # cut the best candidates; stop as soon as one fills its rows well
        # (slanted or tapering blocks may suit a shallower size than the depth says)
        blen = mxx - mnx
        tried = []
        for o in sorted(opts, key=key, reverse=True)[:4]:
            res = subdivide_rows(b, o[0], o[1], dims, roads_prep, angle=ang)
            area = sum(dims[s][0] * dims[s][1] for _, s in res)
            ideal = sum(int(blen // dims[s][0]) * dims[s][0] * dims[s][1]
                        for s in (o[0], o[1]) if s is not None)
            tried.append((area, -len(tried), o, res, area >= 0.85 * ideal if ideal else False))
            if len(tried) >= 2 and max(tried)[4]:
                break
        area, _, o, res, _ = max(tried)
        bsz, tsz = o[0], o[1]
        rows = (1 if bsz is not None else 0) + (1 if tsz is not None else 0)
        if res:
            main = max(set(s for _, s in res), key=lambda s: sum(1 for _, q in res if q == s))
        else:
            main = bsz if bsz is not None else tsz
        entry.update({"size": main, "sizes": (bsz, tsz), "rows": rows,
                      "plots": [{"poly": p, "size": s} for p, s in res]})
        waste = 1.0 - (area / b.area) if b.area else 0.0
        if sides[0] != sides[1] and depth >= 2 * min_depth + 25:
            entry["note"] = ("road on one side only and %.0f ft deep: a street on the other "
                             "side would add a second row" % depth)
        elif waste > 0.35 and b.area > 20000:
            entry["note"] = "depth %.0f ft, %d%% of block not in plots" % (depth, waste * 100)
        for _, s in res:
            assigned_area[s] += dims[s][0] * dims[s][1]
        P.blocks.append(entry)

    # commercial zones are cut into commercial plots (shops / mixed use)
    P.commercial_plots = []
    cdims = rules.commercial_dims
    for zp in P.zones.get("commercial", []):
        if not cdims:
            break
        ang = _long_axis_angle(zp)
        loc = affinity.rotate(zp, -ang, origin=zp.centroid)
        depth = loc.bounds[3] - loc.bounds[1]
        best, best_a = [], 0.0
        for cs in sorted(cdims, reverse=True):
            cd = cdims[cs][1]
            if cd > depth + 0.5:
                continue
            crows = 2 if 2 * cd <= depth + 0.5 else 1
            got = subdivide(zp, cs, crows, cdims, roads_prep, angle=ang)
            a = len(got) * cdims[cs][0] * cdims[cs][1]
            if a > best_a:
                best, best_a = [{"poly": cp, "size": cs} for cp in got], a
        P.commercial_plots.extend(best)

    # number plots and count; check road frontage
    n, no_front = 0, 0
    for b in P.blocks:
        for p in b["plots"]:
            n += 1
            p["number"] = n
            p["frontage"] = bool(roads_prep and roads_prep.intersects(p["poly"]))
            if not p["frontage"]:
                no_front += 1
            P.plot_counts[p["size"]] = P.plot_counts.get(p["size"], 0) + 1

    # ---- areas ----
    plot_area = sum(p["poly"].area for p in P.plots)
    zone_area = {k: sum(g.area for g in v) for k, v in P.zones.items()}
    P.areas = {
        "plots": plot_area,
        "roads": all_roads.area,
        "commercial": zone_area.get("commercial", 0.0),
        "park": zone_area.get("park", 0.0),
        "graveyard": zone_area.get("graveyard", 0.0),
        "public": zone_area.get("public", 0.0),
    }
    P.areas["other"] = max(0.0, site.area - sum(P.areas.values()))

    # ---- compliance, LDA PHS Rules 2014 Rule 10 ----
    def pc(k):
        return P.pct(k)

    t = tier
    C = P.checks
    C.append((pc("park") >= t["open_space_min"] - 0.05,
              "Open space (parks) %.1f%% (min %g%%)" % (pc("park"), t["open_space_min"])))
    C.append((pc("graveyard") >= t["graveyard_min"] - 0.05,
              "Graveyard %.1f%% (min %g%%)" % (pc("graveyard"), t["graveyard_min"])))
    C.append((pc("commercial") <= t["commercial_max"] + 0.05,
              "Commercial %.1f%% (max %g%%)" % (pc("commercial"), t["commercial_max"])))
    C.append((t["public_building_min"] - 0.05 <= pc("public") <= t["public_building_max"] + 0.05,
              "Public buildings %.1f%% (%g%% to %g%%)" % (pc("public"), t["public_building_min"],
                                                         t["public_building_max"])))
    has_major = "major" in P.roads and not P.roads["major"].is_empty
    C.append((has_major and W["major"] >= t["major_road_min_ft"],
              ("Major road %g ft (min %d ft)" % (W["major"], t["major_road_min_ft"]))
              if has_major else "Major road: none drawn (min %d ft required)" % t["major_road_min_ft"]))
    for rt in ("collector", "local"):
        if rt in P.roads:
            C.append((W[rt] >= t["internal_road_min_ft"],
                      "%s roads %g ft (min %d ft)" % (rt.capitalize(), W[rt], t["internal_road_min_ft"])))
    biggest = max(P.plot_counts) if P.plot_counts else 0
    C.append((biggest <= t["max_plot_kanal"] * rules.marla_per_kanal,
              "Largest plot %s (max %g kanal)" % (rules.size_label(biggest) if biggest else "-",
                                                  t["max_plot_kanal"])))
    if t["low_income_rule"]:
        li = rules.low_income
        small = sum(c for s, c in P.plot_counts.items()
                    if li["small_plot_min_marla"] <= s <= li["small_plot_max_marla"])
        share = 100.0 * small / P.total_plots if P.total_plots else 0.0
        C.append((share >= li["small_plot_min_share_pct"],
                  "3-5 marla plots %.1f%% of plots (min %d%%)" % (share, li["small_plot_min_share_pct"])))
    if no_front:
        P.warnings.append("%d plots have no road frontage (see 'no_frontage' output); "
                          "add a street or move a road" % no_front)

    for b in P.blocks:
        if b["note"]:
            P.warnings.append("%s: %s" % (b["name"], b["note"]))
    return P


# --------------------------------------------------------------------------- starter network
def _row_plan(H, mix, dims, street):
    """Split the site depth H into rows whose depths add up with little left over.
    From the straight edge to the far edge:
        single row (backs onto boundary) | street | double row | street | ... | double row | street | [single row]
    Returns (first_single, [double sizes], last_single or None, leftover_ft).
    Without a last single row the last street runs along the far boundary.
    Row sizes follow the mix by plot AREA (row depth)."""
    sizes = [s for s, _ in mix]
    share = {s: v / 100.0 for s, v in mix}
    d = {s: dims[s][1] for s in sizes}

    def mixdev(singles, doubles):
        used = {s: 0.0 for s in sizes}
        for s in singles:
            used[s] += d[s]
        for s in doubles:
            used[s] += 2 * d[s]
        tot = sum(used.values()) or 1.0
        return sum(abs(used[s] / tot - share[s]) for s in sizes)

    seq, used, tot = [], {s: 0.0 for s in sizes}, 0.0
    for _ in range(200):
        s = max(sizes, key=lambda q: share[q] * (tot + 2 * d[q]) - used[q])
        seq.append(s)
        used[s] += 2 * d[s]
        tot += 2 * d[s]

    best = None
    for e0 in sizes:
        for e1 in sizes + [None]:
            base = d[e0] + street + (d[e1] if e1 is not None else 0.0)
            n_max, acc = 0, base
            while n_max < len(seq) and acc + street + 2 * d[seq[n_max]] <= H:
                acc += street + 2 * d[seq[n_max]]
                n_max += 1
            for n in range(max(0, n_max - 1), n_max + 2):
                head = seq[:max(0, n - 2)]
                tails = [[]]
                for _ in range(n - len(head)):
                    tails = [tl + [s] for tl in tails for s in sizes]
                for tl in tails:
                    dbl = head + tl
                    total = base + sum(street + 2 * d[s] for s in dbl)
                    if total > H + 0.01:
                        continue
                    left = H - total
                    score = left + 60.0 * mixdev([e0] + ([e1] if e1 is not None else []), dbl)
                    if best is None or score < best[0]:
                        best = (score, e0, dbl, e1, left)
    if best is None:
        return None
    return best[1], best[2], best[3], best[4]


def auto_centrelines(site_pts, rules, mix, angle=None, block_length=600.0, spine_frac=0.5,
                     widths=None, ring_road=False):
    """Propose a starting road network (centrelines) the user can bake and edit:
    a major spine, local streets between rows of blocks and cross streets every
    block_length. Outer plots back onto the boundary wall (no ring road) unless
    ring_road=True (the v0.3 behaviour)."""
    from . import geometry as gm
    site = Polygon(site_pts).buffer(0)
    tier = rules.tier_for(rules.to_kanal(site.area))
    dims = rules.plot_dims
    W = default_widths(rules, tier, widths)
    local, major = W["local"], W["major"]
    if angle is None:
        angle = gm.longest_edge_angle(site_pts)
    c = site.centroid
    loc = affinity.rotate(site, -angle, origin=c)
    minx, miny, maxx, maxy = loc.bounds

    lines = []                               # (kind, LineString) in the local frame

    def add(kind, line):
        g = line.intersection(loc)
        for part in getattr(g, "geoms", [g]):
            if isinstance(part, LineString) and part.length > 20:
                lines.append((kind, part))

    # major spine across the rows
    sx = minx + spine_frac * (maxx - minx)
    add("major", LineString([(sx, miny - 10), (sx, maxy + 10)]))

    if ring_road:
        # v0.3 behaviour: ring road inside the boundary, double rows between streets
        ring = loc.buffer(-local / 2.0, join_style=2)
        for p in polygons(ring):
            lines.append(("ring", LineString(p.exterior.coords)))
        seq, used = [], {s: 0 for s, _ in mix}
        for i in range(500):
            best = max(mix, key=lambda m: m[1] / 100.0 * (i + 1) - used[m[0]])
            seq.append(best[0])
            used[best[0]] += 1
        y = miny + local
        for s in seq:
            depth = 2 * dims[s][1]
            if y + depth + local > maxy:
                break
            y += depth
            if y + local + 2 * min(dims[q][1] for q, _ in mix) <= maxy - local:
                add("local", LineString([(minx - 10, y + local / 2.0), (maxx + 10, y + local / 2.0)]))
            y += local
    else:
        # rows start at the straight edge (the longest boundary edge lies on it)
        pts = list(loc.exterior.coords)
        best_len, edge_y = -1.0, miny
        for (xa, ya), (xb, yb) in zip(pts[:-1], pts[1:]):
            L = math.hypot(xb - xa, yb - ya)
            if L > best_len and abs(yb - ya) < 0.05 * L:
                best_len, edge_y = L, (ya + yb) / 2.0
        from_bottom = abs(edge_y - miny) <= abs(edge_y - maxy)
        rp = _row_plan(maxy - miny, mix, dims, local)
        if rp is not None:
            e0, dbl, e1, _ = rp
            offs = []
            y = dims[e0][1]
            offs.append(y + local / 2.0)
            y += local
            for s in dbl:
                y += 2 * dims[s][1]
                offs.append(y + local / 2.0)
                y += local
            for o in offs:
                yy = (miny + o) if from_bottom else (maxy - o)
                yy = min(max(yy, miny + local / 2.0), maxy - local / 2.0)
                add("local", LineString([(minx - 10, yy), (maxx + 10, yy)]))

    # cross streets every block_length on each side of the spine
    for side in (-1, 1):
        x = sx + side * (major / 2.0 + block_length + local / 2.0)
        while minx + local < x < maxx - local:
            add("local", LineString([(x, miny - 10), (x, maxy + 10)]))
            x += side * (block_length + local)

    # link streets that do not reach the network (e.g. the arm of an L-shaped site)
    connected = [ln for k, ln in lines if k in ("major", "ring")]
    pending = [ln for k, ln in lines if k not in ("major", "ring")]
    while pending and connected:
        net = unary_union(connected).buffer(1.0)
        hit = [ln for ln in pending if ln.intersects(net)]
        if hit:
            connected.extend(hit)
            pending = [ln for ln in pending if not ln.intersects(net)]
            continue
        ln = pending.pop(0)
        (xa, ya), (xb, yb) = ln.coords[0], ln.coords[-1]
        yl = (ya + yb) / 2.0
        link = None
        for xend in sorted([xa, xb], key=lambda x: abs(x - sx)):
            inward = 1.0 if xend == min(xa, xb) else -1.0
            xe = xend + inward * (local / 2.0 + 1.0)
            probe = LineString([(xe, miny - 10), (xe, maxy + 10)]).intersection(loc)
            for part in getattr(probe, "geoms", [probe]):
                if not isinstance(part, LineString) or part.distance(ln) > 1.0:
                    continue
                for cl in connected:
                    h = part.intersection(cl)
                    for q in getattr(h, "geoms", [h]):
                        if q.geom_type == "Point":
                            dist = abs(q.y - yl)
                            if link is None or dist < link[0]:
                                link = (dist, xe, q.y)
            if link is not None:
                break
        if link is not None:
            seg = LineString([(link[1], yl), (link[1], link[2])])
            lines.append(("local", seg))
            connected.append(seg)
        connected.append(ln)

    out = {"major": [], "collector": [], "local": []}
    for kind, ln in lines:
        g = affinity.rotate(ln, angle, origin=c)
        out["local" if kind == "ring" else kind].append(list(g.coords))
    return out


# --------------------------------------------------------------------------- zones
def _cut_end(poly, need, ang, from_min, round_w=None, max_over=0.10):
    """Cut a piece of area `need` off one end of a block (along its long axis).
    round_w: plot width; the cut is moved so the rest of the block is a whole
    number of plot widths long (no sliver left between the zone and the plots).
    Returns (piece, rest or None)."""
    if need >= poly.area * 0.97:
        return poly, None
    c = poly.centroid
    loc = affinity.rotate(poly, -ang, origin=c)
    mnx, mny, mxx, mxy = loc.bounds

    def piece(Lc):
        if from_min:
            return loc.intersection(box(mnx - 1, mny - 1, mnx + Lc, mxy + 1))
        return loc.intersection(box(mxx - Lc, mny - 1, mxx + 1, mxy + 1))

    lo, hi = 0.0, mxx - mnx
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if piece(mid).area < need:
            lo = mid
        else:
            hi = mid
    Lc = hi
    if round_w:
        rest_len = (mxx - mnx) - Lc
        k = math.floor((rest_len - 0.5) / round_w)
        if k >= 1:
            Lr = max(Lc, (mxx - mnx) - (k * round_w + 0.5))
            if piece(Lr).area <= need * (1.0 + max_over):
                Lc = Lr
    cut = piece(Lc)
    rest = loc.difference(cut)

    def back(g):
        return affinity.rotate(g, ang, origin=c)

    rest_polys = polygons(rest)
    rest = max(rest_polys, key=lambda q: q.area) if rest_polys else None
    return back(cut), (back(rest) if rest is not None else None)


def auto_zones(P, rules, commercial_pct=None):
    """Suggest land-use zones on an existing plan (no zones yet) so every Rule 10
    minimum is met with as little plot land as possible:
      - parks first take leftover pieces that plots cannot use (block ends at
        slanted boundaries etc.), then the end of a block near the centre
      - public buildings at a block end near the centre
      - graveyard at a block end near the boundary
      - commercial at block ends facing the major road
    Every piece is cut to the area needed (Rule 10 minimum + ZONE_MARGIN_PCT).
    Returns {type: [[(x,y),...], ...]} outlines the user can bake and edit."""
    t = P.tier
    site_area = P.site_area
    c = P.site.centroid
    m = ZONE_MARGIN_PCT
    targets = {
        "park": t["open_space_min"] + m if t["open_space_min"] > 0 else 0,
        "public": t["public_building_min"] + m if t["public_building_min"] > 0 else 0,
        "graveyard": t["graveyard_min"] + m if t["graveyard_min"] > 0 else 0,
        "commercial": (commercial_pct if commercial_pct is not None
                       else min(3.0, t["commercial_max"] - 0.3)),
    }
    dims = rules.plot_dims
    roads = P.all_roads if P.all_roads is not None else unary_union(list(P.roads.values()))
    roads_buf = roads.buffer(2.0) if not roads.is_empty else None
    major = P.roads.get("major")
    major_near = prep(major.buffer(5)) if major is not None and not major.is_empty else None
    out = {k: [] for k in ZONE_TYPES}

    live = []        # land of each block that zones may still cut
    for b in P.blocks:
        ss = [s for s in b.get("sizes", (b["size"],)) if s is not None]
        live.append({"poly": b["poly"], "ang": b.get("angle", _long_axis_angle(b["poly"])),
                     "w": max(dims[s][0] for s in ss) if ss else None})

    # leftover pieces: block land outside plots, wide enough and on a road
    leftovers = []
    for b in P.blocks:
        if b["plots"]:
            rem = b["poly"].difference(unary_union([p["poly"] for p in b["plots"]]).buffer(0.3))
        else:
            rem = b["poly"]
        for piece in polygons(rem):
            if piece.area < MIN_PARK_SQFT:
                continue
            core = piece.buffer(-MIN_PARK_WIDTH / 2.0, join_style=2)
            if core.is_empty:
                continue
            opened = polygons(core.buffer(MIN_PARK_WIDTH / 2.0, join_style=2).intersection(piece))
            if not opened:
                continue
            piece = max(opened, key=lambda q: q.area).simplify(0.2)
            if piece.area < MIN_PARK_SQFT:
                continue
            if roads_buf is not None and piece.intersection(roads_buf).area < 20.0:
                continue        # no road access
            leftovers.append(piece)

    def emit(kind, g):
        got = 0.0
        for p in polygons(g):
            if p.area > 1.0:
                out[kind].append(list(p.exterior.coords))
                got += p.area
        return got

    def dist(g):
        return g.centroid.distance(c)

    def cut_from_blocks(kind, need, order_key, take_min_end, max_over=0.10):
        got, guard = 0.0, 0
        while got < need - 1.0 and guard < 50:
            guard += 1
            # blocks wide enough for a usable site; one block that holds the whole
            # remaining need is preferred, so each zone is one compact piece
            cands = [L for L in live if L["poly"] is not None and L["poly"].area > 2000
                     and not L["poly"].buffer(-MIN_ZONE_WIDTH / 2.0, join_style=2).is_empty]
            if not cands:
                break
            rest_need = need - got
            L = min(cands, key=lambda q: (q["poly"].area < rest_need, order_key(q)))
            poly, ang = L["poly"], L["ang"]
            cc = poly.centroid
            loc = affinity.rotate(poly, -ang, origin=cc)
            mnx, mny, mxx, mxy = loc.bounds
            ym = (mny + mxy) / 2.0
            end_min = affinity.rotate(LineString([(mnx, ym), (mnx + 1, ym)]), ang, origin=cc)
            end_max = affinity.rotate(LineString([(mxx - 1, ym), (mxx, ym)]), ang, origin=cc)
            piece, rest = _cut_end(poly, need - got, ang, take_min_end(end_min, end_max), L["w"],
                                  max_over)
            got += emit(kind, piece)
            L["poly"] = rest
        return got

    # parks: leftovers (largest first), then block ends near the centre
    need = targets["park"] / 100.0 * site_area
    got, used = 0.0, []
    for piece in sorted(leftovers, key=lambda q: -q.area):
        if got >= need - 1.0:
            break
        if got + piece.area > need:
            piece, _ = _cut_end(piece, need - got, _long_axis_angle(piece), True)
        got += emit("park", piece)
        used.append(piece)
    if used:
        ug = unary_union(used).buffer(0.01)
        for L in live:
            if L["poly"] is not None and L["poly"].intersects(ug):
                r = polygons(L["poly"].difference(ug))
                L["poly"] = max(r, key=lambda q: q.area) if r else None
    centre_first = lambda L: dist(L["poly"])
    edge_first = lambda L: -dist(L["poly"])
    if got < need - 1.0:
        cut_from_blocks("park", need - got, centre_first,
                        lambda a, b: a.distance(c) < b.distance(c))
    if targets["public"]:
        cut_from_blocks("public", targets["public"] / 100.0 * site_area, centre_first,
                        lambda a, b: a.distance(c) < b.distance(c))
    if targets["graveyard"]:
        cut_from_blocks("graveyard", targets["graveyard"] / 100.0 * site_area, edge_first,
                        lambda a, b: a.distance(c) > b.distance(c))
    if major_near is not None and targets["commercial"] > 0:
        cut_from_blocks("commercial", targets["commercial"] / 100.0 * site_area,
                        lambda L: (not major_near.intersects(L["poly"]), -L["poly"].area),
                        lambda a, b: major.distance(a) < major.distance(b), max_over=0.05)
    return out
