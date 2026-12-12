"""Hierarchy designer: turns a site boundary into a designed housing scheme skeleton.

Road hierarchy (LDA PHS Rules 2014, Rule 10(1)(a) items 6 and 9):
  main boulevard   = Rule 10 major road minimum for the scheme size (80 ft up to
                     300 kanal, 100 ft to 500, 120 ft to 1000, 150 ft above),
                     from the entrance to a central roundabout and on to the far edge
  roundabout       = 60 ft ring around a landscaped island
  ring boulevard   = 50 ft ring around the civic core
  cross avenue     = 60 ft collector through the roundabout, at right angles
  local streets    = 40 ft (rule minimum is 30 ft), spaced to fit two rows of
                     one plot size per sector, with cross streets every ~550 ft
  parking lanes    = 30 ft deep in front of commercial plots (Rule 10(1)(b)(ix))

Land use (beyond the Rule 10 minimums on purpose):
  civic core around the roundabout: central park, institutional (school / college),
  health (hospital), religious and community (jamia mosque, community centre)
  one neighbourhood park and one mosque in every sector
  commercial strips on both sides of the boulevard at the entrance
  society office and grid station near the entrance
  graveyard, solid waste site and disposal station at the far end

Plots are filled by the FPro v0.3.1 engine (claude duet/FPro/fpro/planner.py):
its road builder is replaced by the road polygons made here.
"""
import math
from shapely.geometry import Polygon, LineString, Point, box, MultiPolygon
from shapely.ops import unary_union, polylabel
from shapely import affinity

BIG = 20000.0


def polys(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon" and p.area > 1]


class Design:
    """Everything the designer decides, in site coordinates (feet)."""
    def __init__(self):
        self.roads = {}            # {"major"|"collector"|"local": geometry}
        self.road_parts = []       # (kind, label, geometry) for drawing
        self.zones = []            # (fpro_type, category, label, polygon)
        self.meta = {}


def design(site, entrance, rules, sector_sizes=None, opts=None):
    """site: shapely Polygon (feet). entrance: (x, y) on or near the boundary,
    where the main boulevard enters. sector_sizes: plot size (marla) per sector,
    keys 'front_left', 'front_right', 'back_left', 'back_right' (front = entrance side)."""
    o = dict(core_frac=0.11, school_kanal=4.0, school_sectors=("back_left", "front_right"), nb_park_frac=0.012, mosque_kanal=2.0, comm_frac=None,
             collector=60.0, avenue=80.0, ring=50.0, local=40.0, parking=30.0, block_len=700.0,
             grave_frac=0.023)
    A = site.area
    kanal = rules.to_kanal(A)
    # civic sizes scale with the scheme so small schemes stay inside the 10 % public cap
    o.update(core_frac=0.11 if kanal > 400 else 0.08,
             mosque_kanal=min(2.0, max(1.0, 0.003 * kanal)),
             school_kanal=min(4.0, max(2.0, 0.007 * kanal)),
             office_kanal=min(5.0, max(1.0, 0.008 * kanal)),
             school_sectors=("back_left", "front_right") if kanal > 400 else ("back_left",))
    o.update(opts or {})
    tier = rules.tier_for(kanal)
    Wmaj = float(tier["major_road_min_ft"])
    Wcol, Wring, Wloc, Wpk = o["collector"], o["ring"], o["local"], o["parking"]
    dims = rules.plot_dims
    if o["comm_frac"] is None:
        o["comm_frac"] = min(tier["commercial_max"] - 0.5, 4.5) / 100.0
    S = sector_sizes or {"front_left": 20, "front_right": 10, "back_left": 8, "back_right": 5}

    # ---- local frame: centre at the most central point, x axis from entrance to centre
    c = polylabel(site, tolerance=5.0)
    ex, ey = entrance
    ang = math.degrees(math.atan2(c.y - ey, c.x - ex))
    to_loc = lambda g: affinity.rotate(affinity.translate(g, -c.x, -c.y), -ang, origin=(0, 0))
    to_site = lambda g: affinity.translate(affinity.rotate(g, ang, origin=(0, 0)), c.x, c.y)
    L = to_loc(site)
    E = to_loc(Point(entrance))
    xE = E.x - 60.0                         # run the boulevard slightly past the boundary

    # ---- civic core size: fits inside the site, about core_frac of the area
    inner = L.exterior.distance(Point(0, 0))
    R = min(math.sqrt(o["core_frac"] * A / math.pi), 0.62 * inner)
    r1 = max(70.0, 0.30 * R)               # roundabout centreline radius
    circ = lambda r: Point(0, 0).buffer(r, quad_segs=32)

    roads = {"major": [], "collector": [], "local": []}
    parts = []

    def add(kind, label, geom):
        geom = geom.intersection(L)
        if not geom.is_empty:
            roads[kind].append(geom)
            parts.append((kind, label, geom))

    # main boulevard: entrance -> roundabout, roundabout -> far edge
    spine_in = LineString([(xE, 0), (-r1, 0)])
    spine_out = LineString([(r1, 0), (BIG, 0)])
    add("major", "Main Boulevard %d ft" % Wmaj, spine_in.buffer(Wmaj / 2, cap_style=2))
    Wav = min(o["avenue"], Wmaj)
    add("collector", "Avenue %d ft" % Wav, spine_out.buffer(Wav / 2, cap_style=2))
    # roundabout and ring boulevard
    add("collector", "Roundabout %d ft" % Wcol, circ(r1 + Wcol / 2).difference(circ(r1 - Wcol / 2)))
    add("collector", "Ring Boulevard %d ft" % Wring, circ(R + Wring / 2).difference(circ(R - Wring / 2)))
    # cross avenue
    add("collector", "Cross Avenue %d ft" % Wcol, unary_union([
        LineString([(0, r1), (0, BIG)]).buffer(Wcol / 2, cap_style=2),
        LineString([(0, -r1), (0, -BIG)]).buffer(Wcol / 2, cap_style=2)]))

    # commercial strips + 30 ft parking at the entrance
    avail = max(0.0, -R - Wring - 40 - xE)
    Lc = min(avail, o["comm_frac"] * A / (2 * 60.0))
    comm = []
    if Lc > 80:
        for sy in (1, -1):
            y0 = Wmaj / 2
            pk = box(xE, min(sy * y0, sy * (y0 + Wpk)), xE + Lc, max(sy * y0, sy * (y0 + Wpk)))
            add("local", "Parking 30 ft", pk)
            cz = box(xE, min(sy * (y0 + Wpk), sy * (y0 + Wpk + 60)), xE + Lc,
                     max(sy * (y0 + Wpk), sy * (y0 + Wpk + 60)))
            comm.append(cz)
    # second stretch on the avenue beyond the ring, if the target is not met yet
    Wav0 = min(o["avenue"], Wmaj)
    x0 = R + Wring / 2 + 40
    far = L.bounds[2]
    Lc2 = min(max(0.0, far - x0 - 150), max(0.0, o["comm_frac"] * A - 2 * 60 * Lc) / (2 * 60.0))
    if Lc2 > 80:
        for sy in (1, -1):
            y0 = Wav0 / 2
            add("local", "Parking 30 ft", box(x0, min(sy * y0, sy * (y0 + Wpk)), x0 + Lc2, max(sy * y0, sy * (y0 + Wpk))))
            comm.append(box(x0, min(sy * (y0 + Wpk), sy * (y0 + Wpk + 60)), x0 + Lc2,
                            max(sy * (y0 + Wpk), sy * (y0 + Wpk + 60))))
    # service street behind the commercial strips so shops and the plots behind have access
    # it runs the whole length of the sector, so the strip between it and the
    # boulevard holds shops (with parking) first and then a row of plots
    serv = []
    for sy in (1, -1):
        if Lc > 80:
            yb = sy * (Wmaj / 2 + Wpk + 60 + Wloc / 2)
            serv.append(LineString([(xE, yb), (0, yb)]))
        if Lc2 > 80:
            yb = sy * (Wav0 / 2 + Wpk + 60 + Wloc / 2)
            serv.append(LineString([(0, yb), (BIG / 4, yb)]))

    # local streets per sector
    sectors = {(-1, 1): "front_left", (-1, -1): "front_right", (1, 1): "back_left", (1, -1): "back_right"}
    streets = list(serv)
    street_w = o.get("street_w", {3: 30.0, 5: 30.0, 7: 35.0, 8: 35.0, 10: 40.0, 12: 40.0, 20: 40.0, 40: 50.0})
    streets = [(s, Wloc) for s in streets]
    for (sx, sy), name in sectors.items():
        d = dims[S[name]][1]
        ws = street_w.get(S[name], Wloc)
        pitch = 2 * d + ws
        half = Wmaj / 2 if sx == -1 else min(o["avenue"], Wmaj) / 2
        y = half + 2 * d + ws / 2
        if sx == -1 and Lc > 80:
            y = Wmaj / 2 + Wpk + 60 + Wloc + 2 * d + ws / 2   # start after the service street
        if sx == 1 and Lc2 > 80:
            y = half + Wpk + 60 + Wloc + 2 * d + ws / 2
        while y < BIG / 4:
            streets.append((LineString([(0, sy * y), (sx * BIG / 4, sy * y)]), ws))
            y += pitch
        x = Wcol / 2 + o["block_len"]
        while x < BIG / 4:
            streets.append((LineString([(sx * x, sy * half), (sx * x, sy * BIG / 4)]), ws))
            x += o["block_len"] + ws
    st = unary_union([s.buffer(w / 2, cap_style=2) for s, w in streets]).difference(circ(R + Wring / 2))
    st = st.intersection(L)
    # drop tiny street stubs that only make slivers
    st = unary_union([p for p in polys(st) if p.area > Wloc * 120])
    add("local", "Streets 30 to 40 ft", st)

    road_all = unary_union([g for v in roads.values() for g in v])
    zones = []

    def zone(ftype, cat, label, geom):
        geom = geom.intersection(L).difference(road_all)
        for p in polys(geom):
            if p.area > 900:
                zones.append([ftype, cat, label, p])

    # roundabout island
    zone("park", "park", "Roundabout green", circ(r1 - Wcol / 2))
    # civic core quarters
    core = circ(R - Wring / 2).difference(circ(r1 + Wcol / 2))
    q = {(1, 1): ("park", "park", "Central Park"),
         (1, -1): ("public", "institutional", "School & College"),
         (-1, 1): ("public", "religious", "Jamia Mosque & Community Centre"),
         (-1, -1): ("public", "health", "Hospital")}
    for (sx, sy), (ft, cat, lab) in q.items():
        quad = box(min(0, sx * BIG), min(0, sy * BIG), max(0, sx * BIG), max(0, sy * BIG))
        zone(ft, cat, lab, core.intersection(quad))
    for cz in comm:
        zone("commercial", "commercial", "Commercial", cz)

    # blocks left for neighbourhood uses
    taken = unary_union([z[3] for z in zones] + [road_all])
    blocks = polys(L.difference(taken))

    def sector_of(p):
        return (1 if p.centroid.x > 0 else -1, 1 if p.centroid.y > 0 else -1)

    def cut(block, need):
        """take about `need` sq ft from the middle of a block, full depth"""
        if block.area <= need * 1.15:
            return block
        b = block.minimum_rotated_rectangle
        xs = list(b.exterior.coords)
        e1 = (xs[1][0] - xs[0][0], xs[1][1] - xs[0][1]); e2 = (xs[2][0] - xs[1][0], xs[2][1] - xs[1][1])
        l1, l2 = math.hypot(*e1), math.hypot(*e2)
        ax = e1 if l1 >= l2 else e2
        a = math.degrees(math.atan2(ax[1], ax[0]))
        cc = block.centroid
        loc = affinity.rotate(block, -a, origin=cc)
        mnx, mny, mxx, mxy = loc.bounds
        depth = mxy - mny
        ln = need / max(depth, 1)
        r = box(cc.x - ln / 2, mny - 1, cc.x + ln / 2, mxy + 1)
        return affinity.rotate(r, a, origin=cc).intersection(block)

    # neighbourhood park + mosque per sector
    for key, name in sectors.items():
        bs = [b for b in blocks if sector_of(b) == key and b.area > 15000]
        if not bs:
            continue
        reg = unary_union(bs)
        cen = reg.centroid
        b = min(bs, key=lambda p: p.centroid.distance(cen) - 0.02 * math.sqrt(p.area))
        need_p = o["nb_park_frac"] * A
        pk = cut(b, need_p)
        zone("park", "park", "Park", pk)
        rest = polys(b.difference(pk))
        mneed = o["mosque_kanal"] * 4500
        if rest:
            r0 = max(rest, key=lambda p: p.area)
            zone("public", "religious", "Mosque", cut(r0, mneed))
        else:
            others = sorted([x for x in bs if x is not b], key=lambda p: p.centroid.distance(cen))
            if others:
                zone("public", "religious", "Mosque", cut(others[0], mneed))
        if name in o["school_sectors"]:
            others = sorted([x for x in bs if x is not b and x.area > o["school_kanal"] * 4500],
                            key=lambda p: p.centroid.distance(cen))
            if others:
                zone("public", "institutional", "Primary School", cut(others[0], o["school_kanal"] * 4500))

    # graveyard + utilities at the far end
    taken = unary_union([z[3] for z in zones] + [road_all])
    blocks = sorted(polys(L.difference(taken)), key=lambda p: -(p.bounds[2]))
    need_g = o["grave_frac"] * A
    got = 0.0
    big_enough = [b for b in blocks[:6] if b.area >= need_g]
    if big_enough:
        blocks = [big_enough[0]] + [b for b in blocks if b is not big_enough[0]]
    for b in blocks:
        if got >= need_g or b.area < 8000:
            continue
        piece = cut(b, need_g - got)
        zone("graveyard", "graveyard", "Graveyard", piece)
        got += piece.area
    taken = unary_union([z[3] for z in zones] + [road_all])
    blocks = sorted(polys(L.difference(taken)), key=lambda p: -(p.bounds[2]))
    for b in blocks[:3]:
        if b.area > 9000:
            zone("public", "utility", "Solid Waste & Disposal", cut(b, 2 * 4500))
            break
    # society office + grid station near the entrance, next to the commercial strips
    taken = unary_union([z[3] for z in zones] + [road_all])
    blocks = sorted([p for p in polys(L.difference(taken)) if p.area > 12000],
                    key=lambda p: p.centroid.distance(Point(xE + Lc + 100, 0)))
    if blocks:
        zone("public", "utility", "Society Office & Grid Station", cut(blocks[0], o["office_kanal"] * 4500))

    D = Design()
    D.roads = {k: to_site(unary_union(v)) for k, v in roads.items() if v}
    D.road_parts = [(k, lab, to_site(g)) for k, lab, g in parts]
    D.zones = [(ft, cat, lab, to_site(p)) for ft, cat, lab, p in zones]
    D.meta = dict(kanal=kanal, tier=tier["name"], major=Wmaj, collector=Wcol, ring=Wring,
                  local=Wloc, parking=Wpk, core_radius=R, roundabout_radius=r1,
                  centre=(c.x, c.y), angle=ang, entrance=entrance, sectors=S,
                  commercial_length=Lc + Lc2)
    return D
