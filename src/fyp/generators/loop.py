"""Loop generator: concentric loop roads that follow the site boundary.

  - loop 1 runs one plot depth inside the boundary, so the edge plots back onto the boundary
    wall and angled edges are used instead of left as green; each next loop is one
    back-to-back block further in
  - loops keep the boundary's straight sides (mitred offsets) with lightly rounded corners,
    because the plot filler cuts straight rows; connector streets run along each corner's
    bisector (where the loops' corners line up) and across long sides about every 650 ft
  - the boulevard runs from the entrance to a roundabout in the core; the core holds the
    central park, jamia mosque and school; commercial with parking along the boulevard
"""
import math

from shapely.geometry import LineString, Point
from shapely.ops import polylabel, unary_union

from .base import BandPicker, Builder, place_amenities, reserve_graveyard, street_w
from designer import polys

ROUND = 45.0


def _outline(L):
    """Simplified outline with long straight sides: loops follow this, not every survey kink."""
    tol = max(30.0, 0.035 * math.sqrt(L.area))
    g = L.simplify(tol).buffer(0)
    g = g.buffer(tol * 0.6, join_style=2).buffer(-tol * 0.6, join_style=2).intersection(L)
    return max(polys(g), key=lambda p: p.area) if polys(g) else L


def _offset(L, d):
    g = L.buffer(-d, join_style=2, mitre_limit=4.0)
    return [p for p in polys(g) if p.area > 20000]


def _smooth(p):
    return p.buffer(-ROUND, join_style=2).buffer(ROUND, join_style=1, quad_segs=8)


def _corners(poly, min_turn=30.0, tol=25.0):
    """Corners of a polygon's outer ring with the inward bisector direction at each."""
    ring = poly.exterior
    pts = list(ring.simplify(tol).coords)[:-1]
    ccw = ring.is_ccw
    out = []
    n = len(pts)
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        u1 = (b[0] - a[0], b[1] - a[1]); l1 = math.hypot(*u1) or 1
        u2 = (c[0] - b[0], c[1] - b[1]); l2 = math.hypot(*u2) or 1
        u1 = (u1[0] / l1, u1[1] / l1); u2 = (u2[0] / l2, u2[1] / l2)
        turn = abs((math.degrees(math.atan2(u2[1], u2[0]) - math.atan2(u1[1], u1[0])) + 180) % 360 - 180)
        if turn < min_turn:
            continue
        s = 1 if ccw else -1
        n1 = (-u1[1] * s, u1[0] * s); n2 = (-u2[1] * s, u2[0] * s)      # inward normals
        bx, by = n1[0] + n2[0], n1[1] + n2[1]
        lb = math.hypot(bx, by) or 1
        k = 1.0 / max(math.cos(math.radians(turn / 2)), 0.35)     # corner moves k x offset along the bisector
        out.append((b, (bx / lb, by / lb), k))
    return out, pts, ccw


def generate(site, entrance, rules, mix, opts=None):
    B = Builder(site, entrance, rules, opts)
    o, L, dims = B.o, B.L, rules.plot_dims
    Wmaj = B.Wmaj
    pick = BandPicker(mix, dims, order="asc")
    S = _outline(L)

    # ---- loop offsets, outside in
    size = pick.pick(L.length)
    d = dims[size][1]
    ws = max(street_w(size), o["loop"])
    offs = []                                  # (offset of centreline, width)
    off = d + ws / 2
    core_need = (o["central_park_frac"] * B.A + (o["jamia_kanal"] + o["school_kanal"]) * 4500) * 1.3
    while _offset(S, off):
        offs.append((off, ws))
        nxt = pick.pick(sum(g.length for g in _offset(S, off)))
        d2, ws2 = dims[nxt][1], street_w(nxt)
        step = ws / 2 + 2 * d2 + ws2 / 2
        rest = _offset(S, off + step)
        if not rest or unary_union(rest).area < core_need:
            break
        off += step
        ws = ws2
    loops = [([_smooth(g) for g in _offset(S, f)], w) for f, w in offs]
    inner = unary_union(loops[-1][0]) if loops else L
    hub = polylabel(max(polys(inner), key=lambda p: p.area), tolerance=5.0)
    ri, rr = 38.0, 83.0

    # ---- boulevard, roundabout, commercial
    B.road("major", "Main Boulevard %d ft" % Wmaj,
           LineString([(-20, 0), (hub.x, hub.y)]).buffer(Wmaj / 2, cap_style=2).difference(hub.buffer(ri)))
    B.road("collector", "Roundabout", hub.buffer(rr, quad_segs=32).difference(hub.buffer(ri, quad_segs=32)))
    B.zone("park", "park", "Roundabout & Monument", hub.buffer(ri, quad_segs=32))
    B.feats.append(("monument", hub.buffer(ri * 0.3, quad_segs=16)))
    need = B.commercial_left()
    Lb = math.dist((0, 0), (hub.x, hub.y)) - rr - 40
    if Lb > 80:
        ln = min(Lb, need / (2 * o["comm_depth"]))
        for s in (1, -1):
            B.frontage((5.0, 0.0), (hub.x, hub.y), Wmaj, side=s, length=ln, service=True)

    reserve_graveyard(B)

    # ---- loops
    if loops:
        g0, w0 = loops[0]
        B.streets([(g.exterior, w0) for g in g0], label="Main Loop %d ft" % w0, kind="collector")
    B.streets([(g.exterior, w) for gs, w in loops[1:] for g in gs], label="Loop Streets")

    # ---- core inside the last loop: a street grid along its long axis (big sites)
    core = unary_union(loops[-1][0]).buffer(-loops[-1][1] / 2) if loops else S
    if not core.is_empty and core.area > 3 * core_need:
        cpoly = max(polys(core), key=lambda p: p.area)
        r = cpoly.minimum_rotated_rectangle
        cs = list(r.exterior.coords)
        e = max([(cs[0], cs[1]), (cs[1], cs[2])], key=lambda e: math.dist(*e))
        ang = math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0])
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy, ux
        cc = cpoly.centroid
        span = math.dist(*e) + 400
        proj = [(x - cc.x) * nx + (y - cc.y) * ny for x, y in cpoly.exterior.coords]
        lo, hi = min(proj), max(proj)
        grid = []
        t = lo
        while True:
            size = pick.pick(span * 0.7)
            d2, ws2 = dims[size][1], street_w(size)
            t += 2 * d2 + ws2 / 2
            if t + ws2 / 2 + 40 > hi:
                break
            grid.append((LineString([(cc.x + nx * t - ux * span, cc.y + ny * t - uy * span),
                                     (cc.x + nx * t + ux * span, cc.y + ny * t + uy * span)]), ws2))
            t += ws2 / 2
        along = [(x - cc.x) * ux + (y - cc.y) * uy for x, y in cpoly.exterior.coords]
        a0, a1 = min(along), max(along)
        k = int((a1 - a0) // (o["block_len"] + 40))
        for j in range(1, k + 1):
            m = a0 + (a1 - a0) * j / (k + 1)
            grid.append((LineString([(cc.x + ux * m - nx * span, cc.y + uy * m - ny * span),
                                     (cc.x + ux * m + nx * span, cc.y + uy * m + ny * span)]), 40.0))
        clip = cpoly.buffer(2)
        B.streets([(ln.intersection(clip), w) for ln, w in grid if not ln.intersection(clip).is_empty])

    # ---- connectors: corner bisectors, and across long sides every block_len
    lines = []
    if loops:
        span = offs[-1][0] - offs[0][0] + offs[-1][1]
        for g in loops[0][0]:
            base = _offset(S, offs[0][0])
            raw = max(base, key=lambda p: p.area)
            corners, pts, ccw = _corners(raw)
            for (p, (bx, by), kf) in corners:
                a = (p[0] - bx * (offs[0][0] + 60) * kf, p[1] - by * (offs[0][0] + 60) * kf)
                b = (p[0] + bx * span * kf, p[1] + by * span * kf)
                lines.append((LineString([a, b]), 40.0))
            # long sides
            n = len(pts)
            s = 1 if ccw else -1
            for i in range(n):
                a, b = pts[i], pts[(i + 1) % n]
                Ls = math.dist(a, b)
                k = int(Ls // (o["block_len"] + 40))
                if k < 1:
                    continue
                ux, uy = (b[0] - a[0]) / Ls, (b[1] - a[1]) / Ls
                nx, ny = -uy * s, ux * s
                for j in range(1, k + 1):
                    m = (a[0] + ux * Ls * j / (k + 1), a[1] + uy * Ls * j / (k + 1))
                    if math.dist(m, (0, 0)) < 250:
                        continue
                    lines.append((LineString([(m[0] - nx * (offs[0][0] + 60), m[1] - ny * (offs[0][0] + 60)),
                                              (m[0] + nx * span, m[1] + ny * span)]), 40.0))
    B.streets(lines, label="Connector 40 ft")

    place_amenities(B, centre=(hub.x, hub.y))
    return B.finish((hub.x, hub.y), layout="loop", ring=offs[0][1] if offs else o["loop"])
