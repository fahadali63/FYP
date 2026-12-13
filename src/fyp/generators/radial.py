"""Radial generator: plot rings round a central park (Lake City M-3, FA Avenue radial sector).

  - octagonal central park at the scheme's centre, a 50 ft ring boulevard round it
  - ring roads further out are octagons too: straight sides keep plot rows straight, and the
    eight radial streets run through the corners, so every block is a straight trapezoid
  - bigger plots on the inner rings (park-facing premium), smaller ones outside
  - far rings get extra radials through the middle of each side once sides grow long
  - main boulevard from the entrance to the ring; commercial with parking along it;
    graveyard reserved at the far end before streets are drawn
"""
import math

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polylabel, unary_union

from .base import BandPicker, Builder, place_amenities, reserve_graveyard, street_w

N = 8


def _octagon(c, apothem, rot):
    R = apothem / math.cos(math.pi / N)
    return Polygon([(c.x + R * math.cos(rot + math.pi / N + 2 * math.pi * k / N),
                     c.y + R * math.sin(rot + math.pi / N + 2 * math.pi * k / N)) for k in range(N)])


def generate(site, entrance, rules, mix, opts=None):
    B = Builder(site, entrance, rules, opts)
    o, L, dims = B.o, B.L, rules.plot_dims
    Wmaj, Wring = B.Wmaj, o["loop"]
    hub = polylabel(L, tolerance=5.0)
    rot = math.atan2(-hub.y, -hub.x)                      # a flat side faces the entrance
    reach = max(math.dist((x, y), (hub.x, hub.y)) for x, y in L.exterior.coords)

    a0 = math.sqrt(o["central_park_frac"] * B.A / (N * math.tan(math.pi / N)))
    park = _octagon(hub, a0, rot)
    B.road("collector", "Ring Boulevard %d ft" % Wring, park.exterior.buffer(Wring / 2, join_style=2))
    ap = a0 + Wring / 2
    g = B.zone("park", "park", "Central Park", park, reserve=True)
    B.park_features(g)
    B.have.add("central_park")
    reserve_graveyard(B)

    # ---- boulevard and commercial
    side_mid = (hub.x + math.cos(rot) * (a0 + Wring), hub.y + math.sin(rot) * (a0 + Wring))
    B.road("major", "Main Boulevard %d ft" % Wmaj,
           LineString([(-20, 0), side_mid]).buffer(Wmaj / 2, cap_style=2))
    need = B.commercial_left()
    Lb = math.dist((0, 0), side_mid) - 60
    if Lb > 80:
        ln = min(Lb, need / (2 * o["comm_depth"]))
        for s in (1, -1):
            B.frontage((5.0, 0.0), side_mid, Wmaj, side=s, length=ln, service=True)

    # ---- rings outward, big plots first
    pick = BandPicker(mix, dims, order="desc")
    rings = []
    w = Wring
    a = ap
    mid_from = None
    while a < reach:
        perim = 2 * N * a * math.tan(math.pi / N)
        size = pick.pick(perim)
        d, ws = dims[size][1], street_w(size)
        a = a + w / 2 + 2 * d + ws / 2
        if a - ws / 2 > reach:
            break
        rings.append((_octagon(hub, a, rot).exterior, ws))
        if mid_from is None and 2 * a * math.tan(math.pi / N) > o["block_len"] * 1.3:
            mid_from = a
        w = ws
    B.streets(rings, label="Ring Streets")

    # ---- radials: through the corners, and through side midpoints on far rings
    lines = []
    Rv = lambda ap_: ap_ / math.cos(math.pi / N)
    for k in range(N):
        t = rot + math.pi / N + 2 * math.pi * k / N
        p0 = (hub.x + Rv(ap) * math.cos(t), hub.y + Rv(ap) * math.sin(t))
        p1 = (hub.x + (reach + 200) * math.cos(t), hub.y + (reach + 200) * math.sin(t))
        lines.append((LineString([p0, p1]), 40.0))
        if mid_from is not None:
            tm = rot + 2 * math.pi * k / N
            if abs(math.remainder(tm - rot, 2 * math.pi)) < 1e-6:
                continue                                    # the boulevard side
            q0 = (hub.x + mid_from * math.cos(tm), hub.y + mid_from * math.sin(tm))
            q1 = (hub.x + (reach + 200) * math.cos(tm), hub.y + (reach + 200) * math.sin(tm))
            lines.append((LineString([q0, q1]), 40.0))
    B.streets(lines, label="Radial 40 ft")

    place_amenities(B, centre=(hub.x, hub.y))
    return B.finish((hub.x, hub.y), layout="radial", ring=Wring)
