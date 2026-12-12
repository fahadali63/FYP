"""Small 2D geometry helpers. Plain Python, no Rhino needed.

Polygons are lists of (x, y) tuples, not closed (last point != first).
"""

import math


def area(poly):
    """Absolute area by the shoelace formula."""
    n = len(poly)
    if n < 3:
        return 0.0
    s = 0.0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def centroid(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def bbox(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def rotate(poly, angle_deg, origin):
    a = math.radians(angle_deg)
    c, s = math.cos(a), math.sin(a)
    ox, oy = origin
    return [(ox + (x - ox) * c - (y - oy) * s,
             oy + (x - ox) * s + (y - oy) * c) for x, y in poly]


def point_in_polygon(x, y, poly):
    """Ray casting. Points exactly on the edge may go either way."""
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y):
            xcross = xi + (y - yi) * (xj - xi) / (yj - yi)
            if x < xcross:
                inside = not inside
        j = i
    return inside


def rect_inside(x0, y0, x1, y1, poly, shrink=0.01):
    """True if a rectangle sits inside the polygon (corners + centre test)."""
    pts = ((x0 + shrink, y0 + shrink), (x1 - shrink, y0 + shrink),
           (x1 - shrink, y1 - shrink), (x0 + shrink, y1 - shrink),
           ((x0 + x1) / 2.0, (y0 + y1) / 2.0))
    return all(point_in_polygon(px, py, poly) for px, py in pts)


def clip_to_rect(poly, x0, y0, x1, y1):
    """Sutherland-Hodgman: the part of poly inside an axis-aligned rectangle.
    Works for any polygon against a rectangle. If the result is several
    pieces they come back joined by zero-width edges; the area is still right."""
    def clip(pts, inside, cross):
        out = []
        if not pts:
            return out
        prev = pts[-1]
        for cur in pts:
            if inside(cur):
                if not inside(prev):
                    out.append(cross(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(cross(prev, cur))
            prev = cur
        return out

    def x_cross(xv):
        def f(p, q):
            t = (xv - p[0]) / (q[0] - p[0])
            return (xv, p[1] + t * (q[1] - p[1]))
        return f

    def y_cross(yv):
        def f(p, q):
            t = (yv - p[1]) / (q[1] - p[1])
            return (p[0] + t * (q[0] - p[0]), yv)
        return f

    pts = list(poly)
    pts = clip(pts, lambda p: p[0] >= x0, x_cross(x0))
    pts = clip(pts, lambda p: p[0] <= x1, x_cross(x1))
    pts = clip(pts, lambda p: p[1] >= y0, y_cross(y0))
    pts = clip(pts, lambda p: p[1] <= y1, y_cross(y1))
    return pts


def longest_edge_angle(poly):
    """Angle (deg) of the polygon's longest edge, used to align the layout."""
    best, ang = -1.0, 0.0
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        L = math.hypot(x2 - x1, y2 - y1)
        if L > best:
            best, ang = L, math.degrees(math.atan2(y2 - y1, x2 - x1))
    return ang % 180.0
