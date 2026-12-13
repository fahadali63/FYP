"""Spine generator: for narrow or elongated sites (the Test Area problem in CONTEXT.md 5.1).

  - a 60 ft spine runs along the site's long axis, so plot rows run the long way
  - entrance on a long side ("T"): the main boulevard runs in from the entrance and meets the
    spine at a compact roundabout; entrance on a short side ("axial"): the boulevard is the
    first part of the spine itself, with a cross avenue at the roundabout
  - a small civic block faces the roundabout across the spine: jamia mosque | central park |
    school, with the park on the boulevard's line of sight
  - commercial with 30 ft parking on the boulevard, then on the spine next to the roundabout
  - plot bands parallel to the spine, sizes picked to follow the plot mix; cross streets about
    every 650 ft; graveyard, utilities, office, parks and mosques placed by base.place_amenities
"""
import math

from shapely import affinity
from shapely.geometry import LineString, Point, box
from shapely.ops import polylabel, unary_union

from .base import BandPicker, Builder, place_amenities, street_w, SQFT_KANAL

BIG = 20000.0

# Cul-de-sac design values (data/culdesac_spec.json): the LDA PHS Rules 2014 set no cul-de-sac
# standard, so these follow the reference codes recorded in that file.
import json as _json
import os as _os
CUL = _json.load(open(_os.path.join(_os.path.dirname(__file__), "..", "..", "..", "data", "culdesac_spec.json")))["design_values"]


def generate(site, entrance, rules, mix, opts=None):
    """opts['culdesac']=True turns the outer cross streets into cul-de-sac pairs."""
    B = Builder(site, entrance, rules, opts)
    o, L, dims = B.o, B.L, rules.plot_dims
    Wsp, Wmaj = B.Wcol, B.Wmaj
    ri, rw = 38.0, 45.0
    rr = ri + rw

    # ---- long axis and junction J (in the entrance frame)
    r = L.minimum_rotated_rectangle
    cs = list(r.exterior.coords)
    e = max([(cs[0], cs[1]), (cs[1], cs[2])], key=lambda e: math.dist(*e))
    alpha = math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0])
    if math.cos(alpha) < 0:
        alpha += math.pi
    alpha = math.atan2(math.sin(alpha), math.cos(alpha))
    c = polylabel(L, tolerance=5.0)
    axial = abs(math.cos(alpha)) > 0.75
    if axial:
        inside = LineString([(0, 0), (BIG * math.cos(alpha), BIG * math.sin(alpha))]).intersection(L).length
        t = min(max(0.38 * inside, 350.0), 800.0)
        J = (t * math.cos(alpha), t * math.sin(alpha))
    else:
        t = -c.y / math.sin(alpha)
        J = (c.x + t * math.cos(alpha), c.y + t * math.sin(alpha))
        if not L.contains(Point(J)) or J[0] < rr + 120:
            J = (max(c.x, rr + 200), 0.0)
    deg = math.degrees(alpha)
    sp2loc = lambda g: affinity.translate(affinity.rotate(g, deg, origin=(0, 0)), J[0], J[1])
    loc2sp = lambda g: affinity.rotate(affinity.translate(g, -J[0], -J[1]), -deg, origin=(0, 0))
    Ls = loc2sp(L)
    Es = loc2sp(Point(0, 0))
    mnx, mny, mxx, mxy = Ls.bounds

    # ---- trunk roads
    if axial:
        B.road("major", "Main Boulevard %d ft" % Wmaj, sp2loc(box(Es.x - 50, -Wmaj / 2, -ri, Wmaj / 2)))
        B.road("collector", "Spine %d ft" % Wsp, sp2loc(box(ri, -Wsp / 2, BIG, Wsp / 2)))
        room = {1: mxy, -1: -mny}
        f = 1 if room[1] >= room[-1] else -1            # civic on the roomier side
        B.road("collector", "Cross Avenue %d ft" % Wsp, sp2loc(box(-Wsp / 2, -f * BIG, Wsp / 2, -f * ri)))
        bside = None
    else:
        bside = 1 if Es.y > 0 else -1
        f = -bside
        bl = LineString([(Es.x, Es.y), (0, 0)])
        ext = affinity.scale(bl, 1.3, 1.3, origin=(0, 0))
        B.road("major", "Main Boulevard %d ft" % Wmaj,
               sp2loc(ext.buffer(Wmaj / 2, cap_style=2).difference(Point(0, 0).buffer(ri))))
        B.road("collector", "Spine %d ft" % Wsp, sp2loc(box(-BIG, -Wsp / 2, BIG, Wsp / 2).difference(Point(0, 0).buffer(ri))))
    B.road("collector", "Roundabout", sp2loc(Point(0, 0).buffer(rr, quad_segs=32).difference(Point(0, 0).buffer(ri, quad_segs=32))))
    B.zone("park", "park", "Roundabout & Monument", sp2loc(Point(0, 0).buffer(ri, quad_segs=32)))
    B.feats.append(("monument", sp2loc(Point(0, 0).buffer(ri * 0.3, quad_segs=16))))
    hw = (max(Wmaj, Wsp) if axial else Wsp) / 2

    # ---- civic block across the spine from the boulevard: mosque | central park | school
    need_park = o["central_park_frac"] * B.A
    need_m, need_s = o["jamia_kanal"] * SQFT_KANAL, o["school_kanal"] * SQFT_KANAL
    ray = LineString([(0, f * hw), (0, f * BIG)]).intersection(Ls)
    depth_avail = ray.length if not ray.is_empty else 300.0
    Dc = min(depth_avail + 5, 420.0)
    Wc = min(max((need_park + need_m + need_s) / max(Dc, 1), 2 * rr + 60), 650.0)
    y0, y1 = sorted([f * hw, f * (hw + Dc)])
    parts = [(-Wc / 2, -Wc / 2 + Wc * need_m / (need_m + need_park + need_s)),
             (None, None), (Wc / 2 - Wc * need_s / (need_m + need_park + need_s), Wc / 2)]
    parts[1] = (parts[0][1], parts[2][0])
    civic = []
    for (xa, xb), (ft, cat, lab) in zip(parts, [("public", "religious", "Jamia Mosque"), ("park", "park", "Central Park"),
                                                 ("public", "institutional", "Higher Secondary School")]):
        g = B.zone(ft, cat, lab, sp2loc(box(xa, y0, xb, y1)), reserve=True)
        civic.append(g)
        if cat == "park":
            B.park_features(g)
    B.have |= {"central_park", "jamia", "school"}
    if Dc < depth_avail - 40:                               # back street behind the civic block
        yb = f * (hw + Dc + 20)
        B.streets([(sp2loc(LineString([(-Wc / 2 - 20, yb), (Wc / 2 + 20, yb)])), 40.0)])

    # ---- commercial: boulevard first, then the spine next to the roundabout
    need = B.commercial_left()
    spine_comm_sides = set()
    if axial:
        p0, p1 = (Es.x + 15, 0.0), (-max(Wc / 2, rr) - 45, 0.0)
        if p0[0] < p1[0] - 80:
            ln = min(p1[0] - p0[0], need / (2 * o["comm_depth"]))
            for s in (1, -1):
                q0 = sp2loc(Point(p0)).coords[0]
                q1 = sp2loc(Point(p1)).coords[0]
                # segment runs +x in the spine frame, left normal = +y
                B.frontage(q0, q1, Wmaj, side=s, length=ln, service=False)
                spine_comm_sides.add(s)
    else:
        Lb = math.dist((Es.x, Es.y), (0, 0)) - rr - 40
        if Lb > 80:
            ln = min(Lb, need / (2 * o["comm_depth"]))
            q0 = sp2loc(Point(Es.x, Es.y)).coords[0]
            q1 = sp2loc(Point(0, 0)).coords[0]
            for s in (1, -1):
                B.frontage(q0, q1, Wmaj, side=s, length=ln, service=True)
        need = B.commercial_left()
        if need > 60 * 150:
            ln = min(need / (2 * o["comm_depth"]), 700.0)
            for dx in (1, -1):
                a, b = (dx * (rr + 25), 0.0), (dx * (rr + 25 + ln), 0.0)
                side = bside * dx                            # left normal of a +x segment is +y
                B.frontage(sp2loc(Point(a)).coords[0], sp2loc(Point(b)).coords[0], Wsp, side=side,
                           length=ln, service=False)
            spine_comm_sides.add(bside)

    # ---- plot bands parallel to the spine
    cul = (opts or {}).get("culdesac")
    pick = BandPicker(mix, dims)
    bands = []                                   # (y in spine frame, street width, first band?)
    for s in (1, -1):
        y = hw
        first = True
        limit = mxy if s > 0 else -mny
        while y < limit - 20:
            if first and s in spine_comm_sides and 5 in dims:
                size = 5
                pick.got[5] = pick.got.get(5, 0) + 1                   # count it lightly
            else:
                probe = LineString([(mnx, s * (y + 60)), (mxx, s * (y + 60))]).intersection(Ls)
                size = pick.pick(probe.length)
            d, ws = dims[size][1], street_w(size)
            if first and s in spine_comm_sides:
                ws = 30.0
            yc = y + 2 * d + ws / 2
            if yc + ws / 2 + dims[min(dims)][1] - 5 > limit:          # no room for a row behind it
                break
            bands.append((s * yc, ws, first))
            y = yc + ws / 2
            first = False
    # cross streets: either side of the civic block, then every block_len
    xs = []
    x = Wc / 2 + 20
    while x < max(abs(mnx), mxx):
        xs += [x, -x]
        x += o["block_len"] + 40
    lines = [(sp2loc(LineString([(xx, -BIG), (xx, BIG)])), 40.0) for xx in xs]
    bulbs = []
    R, Lmax, Lmin = CUL["bulb_radius_ft"], CUL["max_length_ft"], CUL["min_length_ft"]
    cuts = sorted(xs)
    for yb, ws, first in bands:
        if not cul or first:                      # band streets run through (first band always does)
            lines.append((sp2loc(LineString([(-BIG, yb), (BIG, yb)])), ws))
            continue
        # cul-de-sac mode: between two cross streets the band street becomes two closes that
        # meet back to back; past the last cross street it is one close if it fits, else through
        row = LineString([(mnx - 10, yb), (mxx + 10, yb)]).intersection(Ls)
        if row.is_empty:
            continue
        x0, x1 = row.bounds[0], row.bounds[2]
        edges = [x0] + [c for c in cuts if x0 < c < x1] + [x1]
        for xa, xb in zip(edges[:-1], edges[1:]):
            open_a, open_b = xa in cuts, xb in cuts
            span = xb - xa
            if open_a and open_b:
                Lc = min(Lmax, span / 2 - R - 30)
                if Lc < Lmin:
                    lines.append((sp2loc(LineString([(xa, yb), (xb, yb)])), ws))
                    continue
                for x_from, dx in ((xa, 1), (xb, -1)):
                    lines.append((sp2loc(LineString([(x_from, yb), (x_from + dx * Lc, yb)])), CUL["street_ft"]))
                    bulbs.append(sp2loc(Point(x_from + dx * Lc, yb).buffer(R, quad_segs=16)))
                lines.append((sp2loc(LineString([(xa + Lc, yb), (xb - Lc, yb)])), CUL["footpath_ft"]))
            elif open_a or open_b:
                x_from, dx = (xa, 1) if open_a else (xb, -1)
                if span - R - 60 <= Lmax and span - R - 60 >= Lmin:
                    Lc = span - R - 60
                    lines.append((sp2loc(LineString([(x_from, yb), (x_from + dx * Lc, yb)])), CUL["street_ft"]))
                    bulbs.append(sp2loc(Point(x_from + dx * Lc, yb).buffer(R, quad_segs=16)))
                    x_end = xb + 10 if open_a else xa - 10
                    lines.append((sp2loc(LineString([(x_from + dx * Lc, yb), (x_end, yb)])), CUL["footpath_ft"]))
                else:
                    lines.append((sp2loc(LineString([(xa - 10, yb), (xb + 10, yb)])), ws))
            else:
                lines.append((sp2loc(LineString([(xa - 10, yb), (xb + 10, yb)])), ws))
    B.streets(lines)
    if bulbs:
        g = unary_union(bulbs).intersection(B.L)
        if B.reserved:
            g = g.difference(unary_union(B.reserved))
        B.road("local", "Cul-de-sac turning circles", g)

    # ---- everything else
    place_amenities(B, centre=sp2loc(Point(0, f * (hw + Dc / 2))).coords[0])
    return B.finish(J, layout="%s (%s)" % ("cul-de-sac" if cul else "spine", "axial" if axial else "T-junction"), avenue_y=Wsp)
