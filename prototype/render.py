"""Draw a plan as an LDA-style layout sheet (plan + legend + land use table + checks)."""
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly, Patch
from shapely.ops import unary_union

PLOT_COL = {3: "#fff3a0", 5: "#f6e96b", 7: "#f2d58a", 8: "#e8c08a", 10: "#f4a261", 12: "#ee8f6a",
            20: "#f2b6c6", 40: "#d6a2e8"}
CAT_COL = {"commercial": "#2f80ed", "park": "#6abf69", "institutional": "#f2c94c",
           "health": "#b23a48", "religious": "#e63946", "utility": "#9b9b9b", "utility_power": "#6c5b7b",
           "graveyard": "#8d8a55"}
CAT_NAME = {"commercial": "Commercial", "park": "Parks & open space", "institutional": "Institutional",
            "health": "Health", "religious": "Mosque / community", "utility": "Utilities & admin", "utility_power": "Grid station",
            "graveyard": "Graveyard"}
SHORT = {"Tubewell & Overhead Reservoir": "Tubewell &\nO.H. Reservoir", "Eidgah & Community Centre": "Eidgah &\nCommunity Centre", "Higher Secondary School": "Higher Sec.\nSchool", "Roundabout & Monument": "", "Jamia Mosque & Community Centre": "Jamia Mosque &\nCommunity Centre", "Solid Waste & Disposal": "Solid Waste\n& Disposal", "Society Office & Grid Station": "Society Office\n& Grid Station", "School & College": "School &\nCollege"}
ROAD_FILL = {"major": "#cfd3d6", "collector": "#dfe2e4", "local": "#eceeef"}


def _patch(ax, g, **kw):
    for p in ([g] if g.geom_type == "Polygon" else getattr(g, "geoms", [])):
        if p.geom_type != "Polygon" or p.is_empty:
            continue
        ax.add_patch(MPoly(list(p.exterior.coords), closed=True, **kw))
        for h in p.interiors:
            ax.add_patch(MPoly(list(h.coords), closed=True, facecolor="white", edgecolor=kw.get("edgecolor", "none"),
                               linewidth=kw.get("linewidth", 0)))


def draw(D, P, rows, checks, rules, title, path, subtitle=""):
    fig = plt.figure(figsize=(16.5, 11.7), dpi=110)       # A3 landscape
    ax = fig.add_axes([0.02, 0.04, 0.66, 0.86])
    side = fig.add_axes([0.70, 0.04, 0.28, 0.86]); side.axis("off")
    site = P.site
    # roads
    for kind in ("local", "collector", "major"):
        if kind in P.roads:
            _patch(ax, P.roads[kind], facecolor=ROAD_FILL[kind], edgecolor="#9aa0a6", linewidth=0.4, zorder=1)
    # median on the main boulevard
    if "major" in D.roads:
        c = D.meta["centre"]; ang = math.radians(D.meta["angle"])
    # zones
    zone_u = {k: unary_union(v) for k, v in P.zones.items()}
    seen = []
    labels = []
    for ft, cat, lab, p in D.zones:
        if ft not in zone_u:
            continue
        g = p.intersection(zone_u[ft])
        for s in seen:
            g = g.difference(s)
        if g.is_empty:
            continue
        seen.append(g)
        hatch = "xx" if cat == "graveyard" else None
        _patch(ax, g, facecolor=CAT_COL.get(cat, "#cccccc"), edgecolor="#4a4a4a", linewidth=0.5,
               hatch=hatch, zorder=2, alpha=0.95 if cat != "commercial" else 0.25)
        if lab not in ("Green", "Commercial") and g.area > 1500 and SHORT.get(lab, lab):
            pt = g.representative_point()
            k = g.area / 4500.0
            labels.append((pt.x, pt.y, "%s\n%.1f K" % (SHORT.get(lab, lab), k), 7 if g.area > 9000 else 5.2))
    # details: park walkways, pond, monument
    for kind, g in getattr(D, "features", []):
        if kind == "path":
            for ln in ([g] if g.geom_type in ("LineString", "LinearRing") else getattr(g, "geoms", [])):
                if ln.geom_type in ("LineString", "LinearRing"):
                    xs, ys = ln.xy
                    ax.plot(xs, ys, color="#f4f1de", lw=2.2, zorder=2.5)
        elif kind == "pond":
            _patch(ax, g, facecolor="#8ecae6", edgecolor="#219ebc", linewidth=0.6, zorder=2.6)
        elif kind == "monument":
            _patch(ax, g, facecolor="#e9c46a", edgecolor="#6d597a", linewidth=0.8, zorder=2.6)
    # trees along the main boulevard median
    if "major" in D.roads:
        import numpy as np
    # plots
    for b in P.blocks:
        for p in b["plots"]:
            _patch(ax, p["poly"], facecolor=PLOT_COL.get(p["size"], "#dddddd"), edgecolor="#6b6b6b",
                   linewidth=0.25, zorder=3)
    for cp in P.commercial_plots:
        _patch(ax, cp["poly"], facecolor=CAT_COL["commercial"], edgecolor="#1b4f9c", linewidth=0.3, zorder=3)
    # boundary
    x, y = site.exterior.xy
    ax.plot(x, y, color="black", linewidth=2.2, dashes=(6, 2), zorder=6)
    for (tx, ty, t, fs) in labels:
        ax.text(tx, ty, t, ha="center", va="center", fontsize=fs, fontweight="bold", color="#1d1d1d", zorder=7)
    # road labels (one per labelled part, along its long axis)
    done = set()
    for kind, lab, g in D.road_parts:
        if lab in done or "Parking" in lab or g.is_empty:
            continue
        done.add(lab)
        gg = max(([g] if g.geom_type == "Polygon" else list(g.geoms)), key=lambda q: q.area)
        r = gg.minimum_rotated_rectangle; cs = list(r.exterior.coords)
        e = max([(cs[i], cs[i + 1]) for i in range(2)], key=lambda e: math.dist(*e))
        a = math.degrees(math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0]))
        if a > 90: a -= 180
        if a < -90: a += 180
        pt = gg.representative_point()
        if "Roundabout" in lab or "Ring" in lab:
            continue
        ax.text(pt.x, pt.y, lab, rotation=a, ha="center", va="center", fontsize=6.5,
                color="#3c4043", style="italic", zorder=8)
    # entrance arrow
    ex, ey = D.meta["entrance"]; cx, cy = D.meta["centre"]
    dx, dy = cx - ex, cy - ey; n = math.hypot(dx, dy)
    ax.annotate("ENTRANCE", xy=(ex, ey), xytext=(ex - dx / n * 180, ey - dy / n * 180), fontsize=9,
                fontweight="bold", ha="center", arrowprops=dict(arrowstyle="-|>", lw=2, color="#c0392b"),
                color="#c0392b", zorder=9)
    ax.set_aspect("equal"); ax.axis("off")
    mnx, mny, mxx, mxy = site.bounds
    pad = 0.08 * max(mxx - mnx, mxy - mny)
    ax.set_xlim(mnx - pad, mxx + pad); ax.set_ylim(mny - pad, mxy + pad)
    # north arrow + scale bar
    ax.annotate("N", xy=(mxx + pad * 0.6, mxy + pad * 0.6), xytext=(mxx + pad * 0.6, mxy + pad * 0.1),
                ha="center", fontsize=12, fontweight="bold", arrowprops=dict(arrowstyle="-|>", lw=2))
    sb = 500 if (mxx - mnx) > 1500 else 200
    ax.plot([mnx, mnx + sb], [mny - pad * 0.5] * 2, color="black", lw=3)
    ax.text(mnx + sb / 2, mny - pad * 0.38, "%d ft" % sb, ha="center", fontsize=8)

    fig.text(0.02, 0.955, title, fontsize=17, fontweight="bold")
    fig.text(0.02, 0.928, subtitle, fontsize=10, color="#444")

    # side panel: land use table
    yy = 0.99
    side.text(0, yy, "LAND USE STATEMENT", fontsize=11, fontweight="bold", va="top"); yy -= 0.035
    side.text(0, yy, "Use", fontsize=8, fontweight="bold", va="top")
    side.text(0.66, yy, "Kanal", fontsize=8, fontweight="bold", va="top", ha="right")
    side.text(0.86, yy, "%", fontsize=8, fontweight="bold", va="top", ha="right"); yy -= 0.025
    tot = 0
    for lab, k, pc in rows:
        side.text(0, yy, lab, fontsize=8, va="top")
        side.text(0.66, yy, "%.1f" % k, fontsize=8, va="top", ha="right")
        side.text(0.86, yy, "%.1f" % pc, fontsize=8, va="top", ha="right")
        tot += k; yy -= 0.022
    side.text(0, yy, "Total", fontsize=8, fontweight="bold", va="top")
    side.text(0.66, yy, "%.1f" % tot, fontsize=8, fontweight="bold", va="top", ha="right")
    side.text(0.86, yy, "100.0", fontsize=8, fontweight="bold", va="top", ha="right"); yy -= 0.04
    # plot schedule
    side.text(0, yy, "PLOT SCHEDULE", fontsize=11, fontweight="bold", va="top"); yy -= 0.03
    dims = rules.plot_dims
    for s in sorted(P.plot_counts):
        w, d = dims[s]
        side.add_patch(plt.Rectangle((0, yy - 0.014), 0.04, 0.014, facecolor=PLOT_COL.get(s, "#ddd"), edgecolor="#555", transform=side.transAxes))
        side.text(0.06, yy, "%s  (%d' x %d')" % (rules.size_label(s), w, d), fontsize=8, va="top")
        side.text(0.66, yy, "%d" % P.plot_counts[s], fontsize=8, va="top", ha="right"); yy -= 0.022
    side.text(0.06, yy, "Total residential plots", fontsize=8, fontweight="bold", va="top")
    side.text(0.66, yy, "%d" % P.total_plots, fontsize=8, fontweight="bold", va="top", ha="right"); yy -= 0.022
    side.text(0.06, yy, "Commercial plots", fontsize=8, va="top")
    side.text(0.66, yy, "%d" % len(P.commercial_plots), fontsize=8, va="top", ha="right"); yy -= 0.035
    # legend
    side.text(0, yy, "LEGEND", fontsize=11, fontweight="bold", va="top"); yy -= 0.03
    for cat in ("commercial", "park", "institutional", "health", "religious", "utility", "utility_power", "graveyard"):
        side.add_patch(plt.Rectangle((0, yy - 0.014), 0.04, 0.014, facecolor=CAT_COL[cat], edgecolor="#555",
                                     hatch="xx" if cat == "graveyard" else None, transform=side.transAxes))
        side.text(0.06, yy, CAT_NAME[cat], fontsize=8, va="top"); yy -= 0.021
    for kind, nm in (("major", "Main boulevard %d ft" % D.meta["major"]),
                     ("collector", "Avenue %d ft, roundabout %d ft, ring %d ft" % (min(80, D.meta["major"]), D.meta["collector"], D.meta["ring"])),
                     ("local", "Streets 30 to 40 ft, parking %d ft" % D.meta["parking"])):
        side.add_patch(plt.Rectangle((0, yy - 0.014), 0.04, 0.014, facecolor=ROAD_FILL[kind], edgecolor="#555", transform=side.transAxes))
        side.text(0.06, yy, nm, fontsize=8, va="top"); yy -= 0.021
    yy -= 0.02
    side.text(0, yy, "LDA PHS RULES 2014 (2017) CHECK", fontsize=11, fontweight="bold", va="top"); yy -= 0.03
    for ok, txt in checks:
        side.text(0, yy, ("PASS  " if ok else "FAIL  ") + txt, fontsize=7.6, va="top",
                  color="#1e7b34" if ok else "#c0392b"); yy -= 0.02
    if path is None:            # caller keeps the figure (PDF report, Streamlit)
        return fig
    fig.savefig(path, dpi=110)
    plt.close(fig)
