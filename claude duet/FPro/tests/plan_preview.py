"""Preview image of an Urban Planner result (needs matplotlib). Test only."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
SIZE = {3: "#ffe08a", 5: "#dfe942", 7: "#f4a259", 8: "#c0b08c", 10: "#ffb266", 20: "#f2ccdc", 40: "#b5838d"}
ZONE = {"commercial": "#4d9de0", "park": "#7fbf6e", "graveyard": "#8a8a5c", "public": "#c77dff"}
ROAD = {"major": "#6f6f6f", "collector": "#9a9a9a", "local": "#c4c4c4"}
def _fill(ax, poly, **kw):
    for p in ([poly] if poly.geom_type == "Polygon" else list(poly.geoms)):
        if p.geom_type != "Polygon" or p.is_empty: continue
        ax.add_patch(MP(list(p.exterior.coords), closed=True, **kw))
        for h in p.interiors: ax.add_patch(MP(list(h.coords), closed=True, fc="white", ec="none"))
def draw(P, path, title, centrelines=None):
    fig, ax = plt.subplots(figsize=(10, 8))
    _fill(ax, P.site, fc="#efece6", ec="none")
    for t, g in P.roads.items(): _fill(ax, g, fc=ROAD[t], ec="none")
    for b in P.blocks: _fill(ax, b["poly"], fc="#efece6", ec="#777", lw=.4)
    for z, ps in P.zones.items():
        for p in ps: _fill(ax, p, fc=ZONE[z], ec="#333", lw=.5)
    for p in P.plots: _fill(ax, p["poly"], fc=SIZE.get(p["size"], "#ccc"), ec="white", lw=.3)
    if centrelines:
        for t, ls in centrelines.items():
            for l in ls: ax.plot(*zip(*l), color="red", lw=.6, ls="--")
    x, y = P.site.exterior.xy; ax.plot(x, y, "k", lw=1.5)
    ax.set_aspect("equal"); ax.autoscale(); ax.axis("off")
    ax.set_title("%s | %d plots | plots %.1f%% roads %.1f%% | %s\n5M lime, 8M tan, 10M orange, 1K pink (Biasain colours) | park green, public purple, graveyard olive, commercial blue"
                 % (title, P.total_plots, P.pct("plots"), P.pct("roads"), "ALL RULES PASS" if P.passed else "FAILS RULES"), fontsize=9)
    plt.savefig(path, dpi=110, bbox_inches="tight"); plt.close(fig)
