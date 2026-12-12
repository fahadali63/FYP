"""Hierarchy designer v2: turns a site boundary into a designed housing scheme skeleton.

Road hierarchy (LDA PHS Rules 2014, Rule 10(1)(a) items 6 and 9):
  main boulevard   Rule 10 major road minimum (80 ft up to 300 kanal, 100 ft to 500,
                   120 ft to 1000, 150 ft above) from the entrance to a roundabout
  roundabout       compact (60 ft carriageway) round a landscaped island with a monument
  avenue           80 ft (or the boulevard width if smaller) beyond the roundabout
  cross avenue     60 ft through the roundabout at right angles
  civic loop       50 ft street framing the civic centre blocks
  streets          30 ft (5 marla), 35 ft (8 marla), 40 ft (10 marla, 1 kanal)
  parking          30 ft in front of commercial plots (Rule 10(1)(b)(ix))

Decisions (from the reference plans and Fahad's review, 13 Dec 2026):
  - the civic centre is four rectangular blocks round the roundabout, each split into
    specific parcels (jamia mosque + eidgah, hospital + dispensary, central park,
    school + college + playground), like Serene Residencia and Central Park HS
  - graveyard is one parcel, reserved before streets are drawn, at the far end, on
    the avenue
  - utilities cluster at the far end with road access for service vehicles and
    power lines: grid station, disposal station, solid waste site, tubewell and
    overhead reservoir (Rule 10(1)(a) items 7, 8; 10(1)(b)(ii))
  - society office is a separate parcel at the entrance (Rule 10(1)(a) item 10)
  - one park and one mosque in every sector; primary schools in large schemes
  - commercial on both sides of the boulevard at the entrance with 30 ft parking

Plots are filled by the FPro v0.3.1 engine (claude duet/FPro/fpro/planner.py).
"""
import math
from shapely.geometry import Polygon, LineString, Point, box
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
    def __init__(self):
        self.roads = {}            # {"major"|"collector"|"local": geometry}
        self.road_parts = []       # (kind, label, geometry) for drawing
        self.zones = []            # (fpro_type, category, label, polygon)
        self.features = []         # (kind, geometry) drawing details: paths, monument
        self.meta = {}


def _fit_depth(L, make, need, lo=20.0, hi=2000.0):
    """binary search a depth so that make(depth) ∩ L has about `need` area"""
    for _ in range(30):
        mid = (lo + hi) / 2
        a = make(mid).intersection(L).area
        if a < need:
            lo = mid
        else:
            hi = mid
    return make(hi).intersection(L)


def _split_along(rect, fractions, axis="x", from_end="min"):
    """split a polygon into parts along x (or y) of its bounds by fractions"""
    mnx, mny, mxx, mxy = rect.bounds
    out, start = [], 0.0
    span = (mxx - mnx) if axis == "x" else (mxy - mny)
    for f in fractions:
        a, b = start, start + f * span
        start = b
        if axis == "x":
            r = box(mnx + a, mny, mnx + b, mxy) if from_end == "min" else box(mxx - b, mny, mxx - a, mxy)
        else:
            r = box(mnx, mny + a, mxx, mny + b) if from_end == "min" else box(mnx, mxy - b, mxx, mxy - a)
        out.append(r.intersection(rect))
    return out


def design(site, entrance, rules, sector_sizes=None, opts=None):
    A = site.area
    kanal = rules.to_kanal(A)
    tier = rules.tier_for(kanal)
    large = kanal > 400
    o = dict(core_frac=0.085 if large else 0.075, nb_park_frac=0.013,
             mosque_kanal=min(2.0, max(1.0, 0.003 * kanal)),
             school_kanal=min(4.0, max(2.0, 0.007 * kanal)),
             office_kanal=1.0 if not large else 2.0,
             grid_kanal=4.0 if large else 2.0, disposal_kanal=2.0 if large else 1.0,
             waste_kanal=1.0, tubewell_kanal=1.0 if large else 0.5,
             school_sectors=("back_left", "front_right") if large else ("back_left",),
             comm_frac=None, collector=60.0, avenue=80.0, civic_loop=50.0, parking=30.0,
             block_len=700.0, grave_frac=0.022, roundabout_island=55.0)
    o.update(opts or {})
    Wmaj = float(tier["major_road_min_ft"])
    Wav = min(o["avenue"], Wmaj)
    Wcol, Wloop, Wpk = o["collector"], o["civic_loop"], o["parking"]
    dims = rules.plot_dims
    if o["comm_frac"] is None:
        o["comm_frac"] = min(tier["commercial_max"] - 0.5, 4.5) / 100.0
    S = sector_sizes or {"front_left": 20, "front_right": 10, "back_left": 8, "back_right": 5}
    street_w = {3: 30.0, 5: 30.0, 7: 35.0, 8: 35.0, 10: 40.0, 12: 40.0, 20: 40.0, 40: 50.0}

    # ---- local frame: origin at the most central point, +x from the entrance inward
    c = polylabel(site, tolerance=5.0)
    ex, ey = entrance
    ang = math.degrees(math.atan2(c.y - ey, c.x - ex))
    to_loc = lambda g: affinity.rotate(affinity.translate(g, -c.x, -c.y), -ang, origin=(0, 0))
    to_site = lambda g: affinity.translate(affinity.rotate(g, ang, origin=(0, 0)), c.x, c.y)
    L = to_loc(site)
    E = to_loc(Point(entrance))
    xE = E.x - 60.0
    xmax = L.bounds[2]

    roads = {"major": [], "collector": [], "local": []}
    parts, zones, feats = [], [], []

    def add(kind, label, geom):
        geom = geom.intersection(L)
        if not geom.is_empty:
            roads[kind].append(geom)
            parts.append((kind, label, geom))

    # ---- 1. civic centre size (rectangular blocks round the roundabout)
    ri = o["roundabout_island"]
    rr = ri + Wcol                                   # outer edge of the roundabout
    core_area = o["core_frac"] * A
    half = math.sqrt(core_area) / 2 + max(Wmaj, Wcol) / 2
    room = L.exterior.distance(Point(0, 0))
    half = max(rr + 120, min(half, 0.75 * room))
    X = Y = half                                     # civic blocks run to |x|<X, |y|<Y

    # ---- 2. trunk roads; the arm(s) with the most land beyond the centre get the 80 ft avenue
    reach = {"x": L.bounds[2], "+y": L.bounds[3], "-y": -L.bounds[1]}
    long_y = max(reach["+y"], reach["-y"]) > 1.3 * reach["x"]
    Wx = Wcol if long_y else Wav
    Wy = Wav if long_y else Wcol
    add("major", "Main Boulevard %d ft" % Wmaj, box(xE, -Wmaj / 2, -ri, Wmaj / 2))
    add("collector", "Avenue %d ft" % Wx, box(ri, -Wx / 2, BIG, Wx / 2))
    add("collector", "Cross Avenue %d ft" % Wy, unary_union([box(-Wy / 2, ri, Wy / 2, BIG),
                                                             box(-Wy / 2, -BIG, Wy / 2, -ri)]))
    Wav, Wcol_y = Wx, Wy
    ring = Point(0, 0).buffer(rr, quad_segs=32).difference(Point(0, 0).buffer(ri, quad_segs=32))
    add("collector", "Roundabout", ring)
    loop = box(-X - Wloop, -Y - Wloop, X + Wloop, Y + Wloop).difference(box(-X, -Y, X, Y))
    add("local", "Civic Loop %d ft" % Wloop, loop)

    trunk = unary_union([g for v in roads.values() for g in v])

    def zone(ftype, cat, label, geom):
        geom = geom.intersection(L).difference(trunk)
        for p in polys(geom):
            if p.area > 400:
                zones.append([ftype, cat, label, p])

    # ---- 3. civic centre parcels
    zone("park", "park", "Roundabout & Monument", Point(0, 0).buffer(ri, quad_segs=32))
    feats.append(("monument", Point(0, 0).buffer(ri * 0.28, quad_segs=16)))
    quads = {(-1, 1): "front_left", (-1, -1): "front_right", (1, 1): "back_left", (1, -1): "back_right"}

    def qbox(sx, sy):
        x0, x1 = sorted([sx * Wcol_y / 2, sx * X])
        y0, y1 = sorted([sy * (Wmaj / 2 if sx < 0 else Wav / 2), sy * Y])
        return box(x0, y0, x1, y1).difference(Point(0, 0).buffer(rr + 25, quad_segs=32))

    q = qbox(-1, 1)
    a, b = _split_along(q, [0.45, 0.55], axis="x", from_end="max")
    zone("public", "religious", "Jamia Mosque", a)
    zone("public", "religious", "Eidgah & Community Centre", b)
    q = qbox(-1, -1)
    a, b = _split_along(q, [0.65, 0.35], axis="x", from_end="max")
    zone("public", "health", "Hospital", a)
    zone("park", "park", "Hospital Garden", b)
    q = qbox(1, 1)
    zone("park", "park", "Central Park", q)
    cp = q.intersection(L)
    if not cp.is_empty:
        cc = cp.centroid
        rad = 0.28 * min(cp.bounds[2] - cp.bounds[0], cp.bounds[3] - cp.bounds[1])
        mnx, mny, mxx, mxy = cp.bounds
        feats.append(("path", Point(cc.x, cc.y).buffer(rad, quad_segs=24).exterior.intersection(cp)))
        feats.append(("path", LineString([(mnx + 8, mny + 8), (mxx - 8, mxy - 8)]).intersection(cp)))
        feats.append(("path", LineString([(mnx + 8, mxy - 8), (mxx - 8, mny + 8)]).intersection(cp)))
        feats.append(("pond", Point(cc.x, cc.y).buffer(rad * 0.35, quad_segs=24)))
    q = qbox(1, -1)
    a, b, cpl = _split_along(q, [0.35, 0.35, 0.30], axis="x", from_end="min")
    zone("public", "institutional", "Higher Secondary School", a)
    zone("public", "institutional", "College", b)
    zone("park", "park", "Playground", cpl)
    civic = box(-X - Wloop, -Y - Wloop, X + Wloop, Y + Wloop)

    # ---- 4. far end: graveyard (one compact parcel) and utilities cluster, on the trunk road
    #        that reaches furthest from the civic centre (avenue or one arm of the cross avenue)
    need_g = o["grave_frac"] * A
    util = [("utility_power", "Grid Station", o["grid_kanal"]), ("utility", "Disposal Station", o["disposal_kanal"]),
            ("utility", "Solid Waste Site", o["waste_kanal"]), ("utility", "Tubewell & Overhead Reservoir", o["tubewell_kanal"])]
    util_need = sum(k for *_, k in util) * 4500
    reserved = [civic]
    arms = {0.0: Wav, 90.0: Wcol_y, -90.0: Wcol_y}
    room = {d: affinity.rotate(L, -d, origin=(0, 0)).bounds[2] for d in arms}
    axis = max(room, key=room.get)
    rw = arms[axis]
    Lr = affinity.rotate(L, -axis, origin=(0, 0))

    def compact(side, need):
        w = max(140.0, math.sqrt(need) * 0.95)
        yc = side * (rw / 2 + w / 2)
        hit = LineString([(0, yc), (BIG, yc)]).intersection(Lr)
        xf = max((max(x for x, _ in ln.coords) for ln in getattr(hit, "geoms", [hit]) if not ln.is_empty), default=Lr.bounds[2])
        y0, y1 = sorted([side * rw / 2, side * (rw / 2 + w)])
        g = _fit_depth(Lr, lambda d: box(xf - d, y0, xf + 60, y1), need)
        g = max(polys(g), key=lambda p: p.area)
        return g, affinity.rotate(box(*g.bounds), axis, origin=(0, 0))

    gr, _ = compact(1, need_g)
    gr = affinity.rotate(gr, axis, origin=(0, 0))
    zone("graveyard", "graveyard", "Graveyard", gr)
    reserved.append(gr)
    ur, _ = compact(-1, util_need)
    ub = ur.bounds
    # grid station on the road edge (power line and service access), the rest behind it
    fg = util[0][2] * 4500 / util_need
    near_road, back = _split_along(box(*ub), [0.5, 0.5], axis="y", from_end="min" if ub[1] >= 0 else "max")
    g1, g2 = _split_along(near_road, [fg * 2 if fg < 0.5 else 1.0, max(0.0, 1 - fg * 2)], axis="x", from_end="max")
    b1, b2, b3 = _split_along(back, [0.4, 0.35, 0.25], axis="x", from_end="max")
    plan_u = [(util[0], g1), (util[1], b1), (util[2], b3), (util[3], g2 if g2.area > 500 else b2)]
    for (cat, lab, _), pc in plan_u:
        zone("public", cat, lab, affinity.rotate(pc.intersection(ur), axis, origin=(0, 0)))
    ur = affinity.rotate(ur, axis, origin=(0, 0))
    reserved.append(ur)

    # ---- 5. commercial strips + parking at the entrance
    avail = max(0.0, -X - Wloop - 60 - xE)
    Lc = min(avail, o["comm_frac"] * A / (2 * 60.0))
    if Lc > 80:
        for sy in (1, -1):
            y0 = Wmaj / 2
            add("local", "Parking 30 ft", box(xE, min(sy * y0, sy * (y0 + Wpk)), xE + Lc, max(sy * y0, sy * (y0 + Wpk))))
            zone("commercial", "commercial", "Commercial",
                 box(xE, min(sy * (y0 + Wpk), sy * (y0 + Wpk + 60)), xE + Lc, max(sy * (y0 + Wpk), sy * (y0 + Wpk + 60))))
    rest = o["comm_frac"] * A - (2 * 60.0 * Lc if Lc > 80 else 0.0)
    if long_y and rest > 60 * 200:
        sy = 1 if reach["+y"] >= reach["-y"] else -1
        y0 = Y + Wloop + 10
        Lc3 = min(rest / (2 * 60.0), reach["+y" if sy > 0 else "-y"] - y0 - 200)
        if Lc3 > 80:
            for sx in (1, -1):
                xa = Wcol_y / 2
                add("local", "Parking 30 ft", box(min(sx * xa, sx * (xa + Wpk)), min(sy * y0, sy * (y0 + Lc3)),
                                                  max(sx * xa, sx * (xa + Wpk)), max(sy * y0, sy * (y0 + Lc3))))
                zone("commercial", "commercial", "Commercial",
                     box(min(sx * (xa + Wpk), sx * (xa + Wpk + 60)), min(sy * y0, sy * (y0 + Lc3)),
                         max(sx * (xa + Wpk), sx * (xa + Wpk + 60)), max(sy * y0, sy * (y0 + Lc3))))
            Lc += Lc3
    trunk = unary_union([g for v in roads.values() for g in v])

    # ---- 6. sector streets (stop at reserved parcels)
    streets = []
    serv_y = Wmaj / 2 + Wpk + 60 + 40 / 2 if (Lc > 80 and avail > 80) else None
    if long_y and o.get("rows_along_long_avenue", False):
        # experimental: plot rows along the long avenue (off: FPro leaves angled edge strips empty)
        for (sx, sy), name in quads.items():
            d = dims[S[name]][1]
            ws = street_w.get(S[name], 40.0)
            pitch = 2 * d + ws
            x = Wcol_y / 2 + Wpk + 60 + 20            # service street behind the avenue frontage
            first = True
            while x < BIG / 4:
                y_start = sy * (Y + Wloop) if x < X + Wloop else sy * ((Wmaj if sx < 0 else Wav) / 2)
                streets.append((LineString([(sx * x, y_start), (sx * x, sy * BIG / 4)]), 40.0 if first else ws))
                x += (20 if first else ws / 2) + 2 * d + ws / 2
                first = False
            y = Y + Wloop + o["block_len"]
            while y < BIG / 4:
                streets.append((LineString([(sx * (Wcol_y / 2), sy * y), (sx * BIG / 4, sy * y)]), ws))
                y += o["block_len"] + ws
    for (sx, sy), name in ([] if (long_y and o.get("rows_along_long_avenue", False)) else quads.items()):
        d = dims[S[name]][1]
        ws = street_w.get(S[name], 40.0)
        pitch = 2 * d + ws
        hw = Wmaj / 2 if sx == -1 else Wav / 2
        if sx == -1 and serv_y:
            streets.append((LineString([(xE, sy * serv_y), (sx * (X + Wloop), sy * serv_y)]), 40.0))
            y = serv_y + 20 + 2 * d + ws / 2
        else:
            y = hw + 2 * d + ws / 2
        while y < BIG / 4:
            x_start = 0 if y > Y + Wloop else sx * (X + Wloop)
            streets.append((LineString([(x_start, sy * y), (sx * BIG / 4, sy * y)]), ws))
            y += pitch
        x = X + Wloop + o["block_len"]
        while x < BIG / 4:
            streets.append((LineString([(sx * x, sy * hw), (sx * x, sy * BIG / 4)]), ws))
            x += o["block_len"] + ws
    st = unary_union([s.buffer(w / 2, cap_style=2) for s, w in streets])
    st = st.difference(unary_union(reserved)).intersection(L)   # streets stop exactly at reserved parcels
    st = unary_union([p for p in polys(st) if p.area > 40 * 120])
    add("local", "Streets 30 to 40 ft", st)
    road_all = unary_union([g for v in roads.values() for g in v])

    # ---- 7. sector parks, mosques, schools; society office at the entrance
    taken = unary_union([z[3] for z in zones] + [road_all])
    blocks = polys(L.difference(taken))

    def sector_of(p):
        return (1 if p.centroid.x > 0 else -1, 1 if p.centroid.y > 0 else -1)

    def cut(block, need, at=None):
        if block.area <= need * 1.15:
            return block
        r = block.minimum_rotated_rectangle
        xs = list(r.exterior.coords)
        e = max([(xs[0], xs[1]), (xs[1], xs[2])], key=lambda e: math.dist(*e))
        a = math.degrees(math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0]))
        cc = block.centroid
        loc = affinity.rotate(block, -a, origin=cc)
        mnx, mny, mxx, mxy = loc.bounds
        ln = need / max(mxy - mny, 1)
        cx = cc.x if at is None else affinity.rotate(at, -a, origin=cc).x
        x0 = min(max(cx - ln / 2, mnx), mxx - ln)
        return affinity.rotate(box(x0, mny - 1, x0 + ln, mxy + 1), a, origin=cc).intersection(block)

    for key, name in quads.items():
        bs = [b for b in blocks if sector_of(b) == key and b.area > 15000]
        if not bs:
            continue
        cen = unary_union(bs).centroid
        b = min(bs, key=lambda p: p.centroid.distance(cen) - 0.02 * math.sqrt(p.area))
        pk = cut(b, o["nb_park_frac"] * A)
        zone("park", "park", "Park", pk)
        rest = sorted(polys(b.difference(pk)), key=lambda p: -p.area)
        mneed = o["mosque_kanal"] * 4500
        if rest:
            zone("public", "religious", "Mosque", cut(rest[0], mneed, at=pk.centroid))
        if name in o["school_sectors"]:
            others = sorted([x for x in bs if x is not b and x.area > o["school_kanal"] * 4500 * 1.3],
                            key=lambda p: p.centroid.distance(cen))
            if others:
                zone("public", "institutional", "Primary School", cut(others[0], o["school_kanal"] * 4500))
    taken = unary_union([z[3] for z in zones] + [road_all])
    at = Point(xE + Lc + 120, Wmaj)
    near = sorted([p for p in polys(L.difference(taken)) if p.area > max(8000, o["office_kanal"] * 4500 * 1.4)],
                  key=lambda p: p.centroid.distance(at))
    if near:
        zone("public", "utility", "Society Office", cut(near[0], o["office_kanal"] * 4500, at=at))

    D = Design()
    D.roads = {k: to_site(unary_union(v)) for k, v in roads.items() if v}
    D.road_parts = [(k, lab, to_site(g)) for k, lab, g in parts]
    D.zones = [(ft, cat, lab, to_site(p)) for ft, cat, lab, p in zones]
    D.features = [(k, to_site(g)) for k, g in feats if not g.is_empty]
    D.meta = dict(kanal=kanal, tier=tier["name"], major=Wmaj, avenue=Wav, collector=Wcol,
                  ring=Wloop, local=40.0, parking=Wpk, centre=(c.x, c.y), angle=ang,
                  entrance=entrance, sectors=S, commercial_length=Lc, civic_half=X, avenue_y=Wcol_y)
    return D
