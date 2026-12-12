"""Optional preview image for tests (needs matplotlib). Not used inside Rhino."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
COL = {3: "#ffe08a", 5: "#f2c14e", 7: "#f4a259", 10: "#f78154", 20: "#b5838d", 40: "#6d597a"}
def draw(L, rules, path, title):
    fig, ax = plt.subplots(figsize=(9, 7))
    ax.fill(*zip(*L.site), color="#cfcfcf")
    for b in L.blocks:
        ax.fill(*zip(*b["poly"]), color="#8fc28a" if b["reserved"] else "#e8e4dc", ec="#666", lw=.4)
        for p in b["plots"]:
            ax.fill(*zip(*p["poly"]), facecolor=COL.get(p["size"], "#ccc"), edgecolor="white", lw=.3)
    if L.spine: ax.fill(*zip(*L.spine), color="#9a9a9a")
    xs, ys = zip(*(L.site + L.site[:1])); ax.plot(xs, ys, "k", lw=1.5)
    ax.set_aspect("equal"); ax.axis("off")
    ax.set_title("%s | option %d | %d plots | sellable %.1f%% | %s\nyellow 5M, orange 10M, mauve 1K, green reserved, dark grey major road"
                 % (title, L.params["option"], L.total_plots, L.pct("plots"), "ALL RULES PASS" if L.passed else "FAILS RULES"), fontsize=9)
    plt.savefig(path, dpi=110, bbox_inches="tight"); plt.close(fig)
