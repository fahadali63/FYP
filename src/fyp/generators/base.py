"""Shared machinery for the layout generators.

A generator only draws the road skeleton (and, if it wants, a civic node). This module gives it:
  Builder           local frame at the entrance (+x points into the site), road / zone helpers
  frontage()        parking strip + commercial plots (+ service street) along any straight road
  BandPicker        picks the plot size for each band of plots so the scheme follows the plot mix
  place_amenities() graveyard and utilities at the far end, society office at the entrance,
                    jamia mosque, central park, schools, then neighbourhood parks and mosques
                    spread over the scheme. Parcels are cut out of blocks after the streets are
                    drawn, so no road ever crosses a graveyard or a park.
The result is a prototype/designer.Design, so plan.py fills plots and runs the LDA checks exactly
as it does for the hierarchy designer.
"""
import math

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import polylabel, unary_union

from designer import Design, polys      # prototype/designer.py (path set by fyp.engine)

STREET_W = {3: 30.0, 5: 30.0, 7: 35.0, 8: 35.0, 10: 40.0, 12: 40.0, 20: 40.0, 40: 50.0}
SQFT_KANAL = 4500.0


def street_w(size):
    return STREET_W.get(size, 40.0)


class Builder:
    def __init__(self, site, entrance, rules, opts=None):
        self.rules = rules
        self.site = site
        self.A = site.area
        self.kanal = rules.to_kanal(self.A)
        self.tier = rules.tier_for(self.kanal)
        self.large = self.kanal > 400
        o = dict(park_frac=0.095, central_park_frac=0.03, grave_frac=0.023, comm_frac=None,
                 collector=60.0, loop=50.0, parking=30.0, comm_depth=60.0, block_len=650.0,
                 nb_parks=None, mosque_kanal=min(2.0, max(1.0, 0.003 * self.kanal)),
                 jamia_kanal=max(2.0, min(4.0, 0.008 * self.kanal)),
                 school_kanal=min(4.0, max(2.0, 0.007 * self.kanal)),
                 office_kanal=2.0 if self.large else 1.0, grid_kanal=4.0 if self.large else 2.0,
                 disposal_kanal=2.0 if self.large else 1.0, waste_kanal=0.6 if not self.large else 1.0,
                 tubewell_kanal=1.0 if self.large else 0.5, hospital_kanal=4.0 if self.large else 0.0)
        o.update(opts or {})
        if o["comm_frac"] is None:
            o["comm_frac"] = min(self.tier["commercial_max"] - 0.5, 4.5) / 100.0
        self.o = o
        self.Wmaj = float(self.tier["major_road_min_ft"])
        self.Wcol = o["collector"]

        # frame: origin at the entrance, +x along the inward normal of the boundary edge there
        ring = site.exterior
        snap = ring.interpolate(ring.project(Point(entrance)))        # entrance onto the boundary
        ex, ey = snap.x, snap.y
        pts = list(ring.coords)
        segs = list(zip(pts[:-1], pts[1:]))
        a, b = min(segs, key=lambda s: LineString(s).distance(snap))
        L = math.dist(a, b) or 1.0
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        cc = polylabel(site, tolerance=5.0)
        if nx * (cc.x - ex) + ny * (cc.y - ey) < 0:                  # inward = towards the centre
            nx, ny = -nx, -ny
        self.ang = math.degrees(math.atan2(ny, nx))
        self.origin = (ex, ey)
        self.entrance = (ex, ey)
        self.L = self.to_loc(site).buffer(0)
        self.roads = {"major": [], "collector": [], "local": []}
        self.parts, self.zones, self.feats, self.reserved = [], [], [], []
        self.commercial_length = 0.0
        self.have = set()
        self.meta = {}

    # ---- frame
    def to_loc(self, g):
        return affinity.rotate(affinity.translate(g, -self.origin[0], -self.origin[1]), -self.ang, origin=(0, 0))

    def to_site(self, g):
        return affinity.translate(affinity.rotate(g, self.ang, origin=(0, 0)), self.origin[0], self.origin[1])

    # ---- roads and zones
    def road(self, kind, label, geom):
        g = geom.intersection(self.L)
        if not g.is_empty and g.area > 1:
            self.roads[kind].append(g)
            self.parts.append((kind, label, g))
        return g

    def road_union(self):
        return unary_union([g for v in self.roads.values() for g in v])

    def zone_union(self):
        return unary_union([z[3] for z in self.zones]) if self.zones else Polygon()

    def zone(self, ftype, cat, label, geom, reserve=False):
        g = geom.intersection(self.L).difference(self.road_union())
        if self.zones:
            g = g.difference(self.zone_union())
        out = []
        for p in polys(g):
            if p.area > 400:
                self.zones.append([ftype, cat, label, p])
                out.append(p)
        if reserve and out:
            self.reserved.append(unary_union(out))
        return unary_union(out) if out else Polygon()

    def streets(self, lines, label="Streets 30 to 40 ft", kind="local", min_area=40 * 120):
        """lines: [(LineString, width)]. Streets stop at reserved parcels (civic, commercial)."""
        if not lines:
            return Polygon()
        st = unary_union([ln.buffer(w / 2, cap_style=2, join_style=2) for ln, w in lines if not ln.is_empty])
        if self.reserved:
            st = st.difference(unary_union(self.reserved))
        st = st.intersection(self.L)
        st = unary_union([p for p in polys(st) if p.area > min_area])
        return self.road(kind, label, st)

    def blocks(self, min_area=2000):
        taken = unary_union([self.road_union(), self.zone_union()])
        return [p for p in polys(self.L.difference(taken)) if p.area > min_area]

    # ---- geometry helpers
    @staticmethod
    def strip(p0, p1, off0, off1, ext0=0.0, ext1=0.0):
        """Rectangle along segment p0->p1 between signed offsets off0..off1 (left = +)."""
        L = math.dist(p0, p1) or 1.0
        ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
        nx, ny = -uy, ux
        a = (p0[0] - ux * ext0, p0[1] - uy * ext0)
        b = (p1[0] + ux * ext1, p1[1] + uy * ext1)
        return Polygon([(a[0] + nx * off0, a[1] + ny * off0), (b[0] + nx * off0, b[1] + ny * off0),
                        (b[0] + nx * off1, b[1] + ny * off1), (a[0] + nx * off1, a[1] + ny * off1)])

    @staticmethod
    def cut(block, need, at=None):
        """Slice of a block across its long axis with about `need` area (whole block if close)."""
        if block.area <= need * 1.2:
            return block
        r = block.minimum_rotated_rectangle
        xs = list(r.exterior.coords)
        e = max([(xs[0], xs[1]), (xs[1], xs[2])], key=lambda e: math.dist(*e))
        a = math.degrees(math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0]))
        cc = block.centroid
        loc = affinity.rotate(block, -a, origin=cc)
        mnx, mny, mxx, mxy = loc.bounds
        lo, hi = 1.0, mxx - mnx
        cx = cc.x if at is None else affinity.rotate(at, -a, origin=cc).x
        for _ in range(25):                                   # width giving the needed area
            mid = (lo + hi) / 2
            x0 = min(max(cx - mid / 2, mnx), mxx - mid)
            if box(x0, mny - 1, x0 + mid, mxy + 1).intersection(loc).area < need:
                lo = mid
            else:
                hi = mid
        x0 = min(max(cx - hi / 2, mnx), mxx - hi)
        g = affinity.rotate(box(x0, mny - 1, x0 + hi, mxy + 1), a, origin=cc).intersection(block)
        return max(polys(g), key=lambda p: p.area) if polys(g) else g

    def park_features(self, poly):
        if poly.is_empty or poly.area < 8000:
            return
        c = polylabel(poly, tolerance=3.0)
        mnx, mny, mxx, mxy = poly.bounds
        rad = 0.3 * min(mxx - mnx, mxy - mny, 2 * poly.exterior.distance(c) + 1)
        self.feats.append(("path", Point(c.x, c.y).buffer(rad, quad_segs=24).exterior.intersection(poly)))
        self.feats.append(("path", LineString([(mnx, mny), (mxx, mxy)]).intersection(poly.buffer(-8))))
        self.feats.append(("path", LineString([(mnx, mxy), (mxx, mny)]).intersection(poly.buffer(-8))))
        self.feats.append(("pond", Point(c.x, c.y).buffer(rad * 0.35, quad_segs=24)))

    # ---- commercial frontage along a straight road
    def frontage(self, p0, p1, road_w, side=1, length=None, service=True):
        """Parking 30 ft + commercial along p0->p1 on one side (side=+1 left, -1 right).
        Returns the commercial polygon. Adds a service street behind it."""
        o = self.o
        L = math.dist(p0, p1)
        ln = min(L, length) if length else L
        if ln < 80:
            return Polygon()
        q1 = (p0[0] + (p1[0] - p0[0]) * ln / L, p0[1] + (p1[1] - p0[1]) * ln / L)
        h = road_w / 2
        s = side
        pk = self.strip(p0, q1, s * h, s * (h + o["parking"]))
        self.road("local", "Parking 30 ft", pk)
        cm = self.zone("commercial", "commercial", "Commercial",
                       self.strip(p0, q1, s * (h + o["parking"]), s * (h + o["parking"] + o["comm_depth"])), reserve=True)
        if service and not cm.is_empty:
            d0 = h + o["parking"] + o["comm_depth"]
            self.road("local", "Service Street 30 ft", self.strip(p0, q1, s * d0, s * (d0 + 30.0)).difference(self.zone_union()))
        self.commercial_length += cm.area / o["comm_depth"] if not cm.is_empty else 0.0
        return cm

    def commercial_left(self):
        done = sum(z[3].area for z in self.zones if z[1] == "commercial")
        return max(0.0, self.o["comm_frac"] * self.A - done)

    # ---- result
    def finish(self, centre, **meta):
        D = Design()
        D.roads = {k: self.to_site(unary_union(v)) for k, v in self.roads.items() if v}
        D.road_parts = [(k, lab, self.to_site(g)) for k, lab, g in self.parts]
        D.zones = [(ft, cat, lab, self.to_site(p)) for ft, cat, lab, p in self.zones]
        D.features = [(k, self.to_site(g)) for k, g in self.feats if g is not None and not g.is_empty]
        cs = self.to_site(Point(*centre))
        D.meta = dict(kanal=self.kanal, tier=self.tier["name"], major=self.Wmaj, avenue=self.Wcol,
                      collector=self.Wcol, ring=self.o["loop"], local=40.0, parking=self.o["parking"],
                      centre=(cs.x, cs.y), angle=self.ang, entrance=self.entrance,
                      sectors={}, commercial_length=self.commercial_length, civic_half=0.0,
                      avenue_y=self.Wcol)
        D.meta.update(meta)
        return D


class BandPicker:
    """Chooses a plot size for each band so plot AREA follows the mix (deficit first).
    order='desc' prefers big plots when deficits tie (inner rings round a park)."""

    def __init__(self, mix, dims, order="mix"):
        self.target = {int(s): float(p) for s, p in mix}
        tot = sum(self.target.values()) or 1.0
        self.target = {s: p / tot for s, p in self.target.items() if s in dims}
        self.dims = dims
        self.got = {s: 0.0 for s in self.target}
        self.order = order

    def pick(self, length, only=None):
        cand = [s for s in self.target if only is None or s in only] or list(self.target)
        tot = sum(self.got.values())

        def deficit(s):
            share = self.got[s] / tot if tot else 0.0
            return self.target[s] - share

        if self.order == "desc":
            s = max(cand, key=lambda s: (round(deficit(s), 2), s))
        elif self.order == "asc":
            s = max(cand, key=lambda s: (round(deficit(s), 2), -s))
        else:
            s = max(cand, key=deficit)
        self.got[s] += max(length, 1.0) * 2 * self.dims[s][1]
        return s


def _farthest(blocks, from_pt, need, taken_pts=(), min_ratio=0.7):
    ok = [b for b in blocks if b.area >= min_ratio * need] or [b for b in blocks if b.area >= 0.7 * need]
    if not ok:
        return None
    def score(b):
        d = b.centroid.distance(from_pt)
        if taken_pts:
            d = min(d, 3 * min(b.centroid.distance(p) for p in taken_pts))
        return d
    return max(ok, key=score)


def _nearest(blocks, pt, need, avoid=None):
    ok = [b for b in blocks if b.area >= 0.7 * need and (avoid is None or not b.intersects(avoid))]
    if not ok:
        ok = [b for b in blocks if b.area >= 0.7 * need]
    return min(ok, key=lambda b: b.distance(pt)) if ok else None


def place_amenities(B, centre=(0.0, 0.0)):
    """Cut the public land and parks out of the blocks. Skips anything already in B.have."""
    o, A = B.o, B.A
    E = Point(0, 0)
    C = Point(*centre)
    got = lambda cat: sum(z[3].area for z in B.zones if z[1] == cat)

    def take(block, need, ftype, cat, label, at=None, features=False, alternatives=None):
        """Cut `need` from block; if it comes out short, try the alternatives in order."""
        tries = [block] + list(alternatives or [])
        for blk in tries:
            if blk is None:
                continue
            piece = B.cut(blk, need * 1.03, at=at)
            if piece.is_empty or piece.area < 0.95 * need:
                if blk is not tries[-1]:
                    continue
            g = B.zone(ftype, cat, label, piece)
            if g.is_empty and blk is not tries[-1]:
                continue
            if features:
                B.park_features(g)
            return g
        return Polygon()

    def ranked(key, need, min_ratio=1.0):
        return sorted([b for b in B.blocks() if b.area >= min_ratio * need], key=key)

    # 1. far end: graveyard, then the utilities cluster (grid station on the road side)
    if B.tier["graveyard_min"] > 0 and "graveyard" not in B.have:
        need = o["grave_frac"] * A
        alts = ranked(lambda b: -b.centroid.distance(E), need, 1.15)   # must hold the full 2 % minimum
        g = take(alts[0] if alts else None, need, "graveyard", "graveyard", "Graveyard", alternatives=alts[1:4])
        B.reserved.append(g)
    util = [("utility_power", "Grid Station", o["grid_kanal"]), ("utility", "Disposal Station", o["disposal_kanal"]),
            ("utility", "Solid Waste Site", o["waste_kanal"]), ("utility", "Tubewell & Overhead Reservoir", o["tubewell_kanal"])]
    if "utilities" not in B.have:
        grave = [z[3] for z in B.zones if z[1] == "graveyard"]
        anchor = grave[0].centroid if grave else E
        need = sum(k for *_, k in util) * SQFT_KANAL
        bl = [b for b in B.blocks() if not grave or b.distance(grave[0]) > 1]
        far = sorted([b for b in bl if b.area >= 0.8 * need], key=lambda b: -b.centroid.distance(E))
        cand = far[:4]
        b = min(cand, key=lambda b: b.distance(anchor)) if cand else None
        if b is not None:
            hub = b.centroid
            for cat, lab, k in util:                       # each in the nearest block that holds it
                need = k * SQFT_KANAL
                cands = ranked(lambda x: x.distance(hub), need, 1.05)
                if cands:
                    take(cands[0], need, "public", cat, lab, at=hub, alternatives=cands[1:4])
    # 2. entrance: society office
    if "office" not in B.have:
        need = o["office_kanal"] * SQFT_KANAL
        c = ranked(lambda x: x.distance(Point(250, 0)), need, 1.3)
        take(c[0] if c else None, need, "public", "utility", "Society Office", at=Point(250, 0), alternatives=c[1:3])
    # 3. centre: jamia mosque, central park, school (+ hospital in large schemes)
    if "central_park" not in B.have:
        need = o["central_park_frac"] * A
        b = _nearest(B.blocks(), C, need)
        take(b, need, "park", "park", "Central Park", at=C, features=True)
    if "jamia" not in B.have:
        need = o["jamia_kanal"] * SQFT_KANAL
        b = _nearest(B.blocks(), C, need)
        take(b, need, "public", "religious", "Jamia Mosque", at=C)
    if "school" not in B.have:
        need = o["school_kanal"] * SQFT_KANAL
        b = _nearest(B.blocks(), C, need)
        take(b, need, "public", "institutional", "Higher Secondary School", at=C)
    if o["hospital_kanal"] > 0 and "hospital" not in B.have:
        need = o["hospital_kanal"] * SQFT_KANAL
        b = _nearest(B.blocks(), Point(C.x * 0.6, C.y * 0.6), need)
        take(b, need, "public", "health", "Hospital")
    # 4. neighbourhood parks spread out (farthest from existing parks), a mosque by every other one
    left = o["park_frac"] * A - got("park")
    k = o["nb_parks"] or max(2, int(round(B.kanal / 70.0)))
    each = max(left / k, 2.5 * SQFT_KANAL) if left > 0 else 0.0
    mosques = 0
    while left > 0.5 * SQFT_KANAL and k > 0:
        parks = [z[3].centroid for z in B.zones if z[1] in ("park", "religious", "institutional")]
        bl = [b for b in B.blocks() if b.area > 1.3 * min(each, left)]
        if not bl:
            break
        b = max(bl, key=lambda b: min([b.centroid.distance(p) for p in parks] + [b.centroid.distance(E) * 1.2]))
        g = take(b, min(each, left), "park", "park", "Park", features=each > 12000)
        if g.is_empty:
            break
        left -= g.area
        k -= 1
        if mosques < max(1, int(B.kanal / 140)):
            rest = [x for x in B.blocks() if x.distance(g) < 2]
            if rest:
                take(max(rest, key=lambda x: x.area), o["mosque_kanal"] * SQFT_KANAL, "public", "religious", "Mosque", at=g.centroid)
                mosques += 1
    # 5. primary schools in big schemes
    if B.kanal > 350:
        n = int(B.kanal / 300)
        for _ in range(n):
            inst = [z[3].centroid for z in B.zones if z[1] == "institutional"]
            bl = [b for b in B.blocks() if b.area > 1.3 * 2 * SQFT_KANAL]
            if not bl:
                break
            b = max(bl, key=lambda b: min([b.centroid.distance(p) for p in inst] or [1e9]))
            take(b, 2 * SQFT_KANAL, "public", "institutional", "Primary School")


def reserve_graveyard(B):
    """Compact graveyard at the boundary point farthest from the entrance, reserved before
    streets are drawn so no street crosses it (Fahad's review, 13 Dec)."""
    if B.tier["graveyard_min"] <= 0:
        return Polygon()
    need = B.o["grave_frac"] * B.A
    c = polylabel(B.L, tolerance=5.0)
    pts = list(B.L.exterior.coords)
    far = max(pts, key=lambda p: math.dist(p, (0, 0)) + 0.3 * math.dist(p, (c.x, c.y)) * 0)
    dx, dy = c.x - far[0], c.y - far[1]
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    lo, hi = math.sqrt(need) * 0.8, math.sqrt(need) * 3
    sq = None
    for _ in range(25):
        a = (lo + hi) / 2
        p0 = (far[0] - ux * a * 0.15, far[1] - uy * a * 0.15)
        p1 = (p0[0] + ux * a, p0[1] + uy * a)
        sq = Builder.strip(p0, p1, -a / 2, a / 2).intersection(B.L)
        if sq.area < need * 1.02:
            lo = a
        else:
            hi = a
    g = B.zone("graveyard", "graveyard", "Graveyard", sq, reserve=True)
    B.have.add("graveyard")
    return g


def centre_of(B):
    c = polylabel(B.L, tolerance=5.0)
    return (c.x, c.y)
