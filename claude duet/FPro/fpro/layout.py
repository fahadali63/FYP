"""Generate one housing scheme layout for a site.

Pattern (in the layout's own direction):
  street, block row, street, block row, ... street
  with a major road (spine) running across all rows.
Each block holds two rows of plots back to back. A plot is kept only if
it sits fully inside the site. If the land left over is less than the
LDA minimum for open space + graveyard + public buildings, whole blocks
are converted to reserved land until the minimum is met.
"""

from . import geometry as g


class Layout(object):
    """Everything one option produces. All polygons in site coordinates (ft)."""

    def __init__(self):
        self.params = {}
        self.tier = None
        self.site = []            # parcel polygon
        self.site_area = 0.0
        self.blocks = []          # dicts: poly, size, plots, reserved
        self.spine = []           # spine road polygon (clipped)
        self.areas = {}           # sq ft by land use
        self.plot_counts = {}     # marla size -> count
        self.checks = []          # (passed, text)
        self.score = 0.0

    @property
    def plots(self):
        return [p for b in self.blocks for p in b["plots"]]

    @property
    def passed(self):
        return all(ok for ok, _ in self.checks)

    @property
    def total_plots(self):
        return sum(self.plot_counts.values())

    def pct(self, key):
        return 100.0 * self.areas.get(key, 0.0) / self.site_area if self.site_area else 0.0


def _row_sequence(mix, n_rows):
    used = {s: 0 for s, _ in mix}
    seq = []
    for i in range(n_rows):
        best = max(mix, key=lambda m: m[1] / 100.0 * (i + 1) - used[m[0]])
        seq.append(best[0])
        used[best[0]] += 1
    return seq


def _spans(x_start, x_end, block_length, local, min_w):
    out, x = [], x_start
    while x + min_w <= x_end:
        x1 = min(x + block_length, x_end)
        out.append((x, x1))
        x = x1 + local
    return out


def generate(parcel, rules, mix, angle=0.0, block_length=600.0, spine_frac=0.5):
    """parcel: list of (x, y) in feet. mix: from rules.parse_mix.
    angle: layout direction in degrees. spine_frac: spine position 0..1 across the site."""
    L = Layout()
    L.params = {"angle": round(angle, 1), "block_length": block_length,
                "spine_frac": spine_frac}
    L.site = list(parcel)
    L.site_area = g.area(parcel)
    tier = rules.tier_for(rules.to_kanal(L.site_area))
    L.tier = tier
    dims = rules.plot_dims
    local = max(rules.local_road, float(tier["internal_road_min_ft"]))
    major = float(tier["major_road_min_ft"])
    L.params["local_road"] = local
    L.params["major_road"] = major

    # work in a rotated frame so rows run along the chosen direction
    origin = g.centroid(parcel)
    site = g.rotate(parcel, -angle, origin)
    xmin, ymin, xmax, ymax = g.bbox(site)

    min_w = min(dims[s][0] for s, _ in mix)
    sx = xmin + spine_frac * (xmax - xmin)
    spans = (_spans(xmin + local, sx - major / 2.0, block_length, local, min_w) +
             _spans(sx + major / 2.0, xmax - local, block_length, local, min_w))

    by_depth = sorted({s for s, _ in mix}, key=lambda s: -dims[s][1])
    blocks = []
    y = ymin + local
    for wanted in _row_sequence(mix, 500):
        size = None
        for s in [wanted] + by_depth:
            if y + 2 * dims[s][1] + local <= ymax:
                size = s
                break
        if size is None:
            break
        w, d = dims[size]
        for (x0, x1) in spans:
            clip = g.clip_to_rect(site, x0, y, x1, y + 2 * d)
            a = g.area(clip)
            if a < 1.0:
                continue
            plots = []
            n = int((x1 - x0) // w)
            for ry in (y, y + d):
                for i in range(n):
                    px0, px1 = x0 + i * w, x0 + (i + 1) * w
                    if g.rect_inside(px0, ry, px1, ry + d, site):
                        plots.append({"rect": (px0, ry, px1, ry + d), "size": size})
            blocks.append({"rect": (x0, y, x1, y + 2 * d), "clip": clip, "area": a,
                           "size": size, "plots": plots, "reserved": False})
        y += 2 * d + local
    grid_top = y

    # ---- land accounting ----
    def plots_area(b):
        return sum(dims[p["size"]][0] * dims[p["size"]][1] for p in b["plots"])

    grid_area = g.area(g.clip_to_rect(site, xmin, ymin, xmax, min(grid_top, ymax)))
    blocks_area = sum(b["area"] for b in blocks)
    edge_open = L.site_area - grid_area

    need_pct = (tier["open_space_min"] + tier["graveyard_min"] + tier["public_building_min"])
    need = L.site_area * need_pct / 100.0

    def open_land():
        return edge_open + sum(b["area"] - plots_area(b) for b in blocks if not b["reserved"])

    def reserved_land():
        return sum(b["area"] for b in blocks if b["reserved"])

    # convert blocks to reserved land until the LDA minimum is met.
    # Prefer blocks with few plots, then those near the middle of the site.
    cx, cy = g.centroid(site)
    candidates = sorted([b for b in blocks if b["plots"]],
                        key=lambda b: (len(b["plots"]),
                                       abs((b["rect"][0] + b["rect"][2]) / 2 - cx) +
                                       abs((b["rect"][1] + b["rect"][3]) / 2 - cy)))
    for b in candidates:
        if open_land() + reserved_land() >= need:
            break
        b["reserved"] = True
        b["plots"] = []

    plots_total = sum(plots_area(b) for b in blocks)
    L.areas = {
        "plots": plots_total,
        "roads": grid_area - blocks_area,
        "reserved": reserved_land(),
        "open_land": open_land(),
    }

    # ---- plot numbering and transform back to site coordinates ----
    def back(poly):
        return g.rotate(poly, angle, origin)

    def rect_poly(r):
        x0, y0, x1, y1 = r
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    num = 0
    for bi, b in enumerate(blocks):
        b["poly"] = back(b["clip"])
        b["name"] = "B%d" % (bi + 1)
        for p in b["plots"]:
            num += 1
            p["poly"] = back(rect_poly(p["rect"]))
            p["number"] = num
            L.plot_counts[p["size"]] = L.plot_counts.get(p["size"], 0) + 1
    L.blocks = blocks
    spine_rect = g.clip_to_rect(site, sx - major / 2.0, ymin, sx + major / 2.0, ymax)
    L.spine = back(spine_rect) if spine_rect else []

    # ---- compliance (LDA PHS Rules 2014, Rule 10) ----
    mpk = rules.marla_per_kanal
    have = L.areas["reserved"] + L.areas["open_land"]
    L.checks.append((have >= need - 1.0,
                     "Open space + graveyard + public buildings land: %.1f%% (min %g%%)"
                     % (100.0 * have / L.site_area, need_pct)))
    L.checks.append((local >= tier["internal_road_min_ft"],
                     "Internal roads %g ft (min %d ft)" % (local, tier["internal_road_min_ft"])))
    L.checks.append((major >= tier["major_road_min_ft"],
                     "Major road %g ft (min %d ft)" % (major, tier["major_road_min_ft"])))
    biggest = max(L.plot_counts) if L.plot_counts else 0
    L.checks.append((biggest <= tier["max_plot_kanal"] * mpk,
                     "Largest plot %s (max %g kanal)" % (rules.size_label(biggest) if biggest else "-",
                                                         tier["max_plot_kanal"])))
    if tier["low_income_rule"]:
        li = rules.low_income
        small = sum(c for s, c in L.plot_counts.items()
                    if li["small_plot_min_marla"] <= s <= li["small_plot_max_marla"])
        share = 100.0 * small / L.total_plots if L.total_plots else 0.0
        L.checks.append((share >= li["small_plot_min_share_pct"],
                         "3-5 marla plots: %.1f%% of plots (min %d%%)"
                         % (share, li["small_plot_min_share_pct"])))
    if rules.to_kanal(L.site_area) < 100:
        L.checks.append((True, "Note: under 100 kanal = land sub-division (Rule 3)"))

    # ---- score: sellable share, heavy penalty per failed check ----
    fails = sum(1 for ok, _ in L.checks if not ok)
    L.score = L.pct("plots") - 100.0 * fails
    return L
