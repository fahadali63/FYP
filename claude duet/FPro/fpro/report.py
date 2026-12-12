"""Text and CSV reports: options table, Rule 9(l) area statement, plot schedule."""


def options_table(options, rules, limit=20):
    head = "%-4s %-6s %-6s %-5s %-6s %-7s %-6s %-6s %s" % (
        "#", "angle", "block", "spine", "plots", "sell%", "road%", "open%", "rules")
    lines = [head, "-" * len(head)]
    for L in options[:limit]:
        p = L.params
        lines.append("%-4d %-6g %-6g %-5g %-6d %-7.1f %-6.1f %-6.1f %d/%d %s" % (
            p["option"], p["angle"], p["block_length"], p["spine_frac"], L.total_plots,
            L.pct("plots"), L.pct("roads"), L.pct("reserved") + L.pct("open_land"),
            sum(ok for ok, _ in L.checks), len(L.checks), "PASS" if L.passed else "FAIL"))
    return "\n".join(lines)


def area_statement_rows(L, rules):
    """Rows for the area statement required by Rule 9(l)."""
    t = L.tier
    rows = [
        ("Residential (plots)", L.areas["plots"]),
        ("Commercial", 0.0),
        ("Roads", L.areas["roads"]),
        ("Reserved blocks: open space / graveyard / public buildings", L.areas["reserved"]),
        ("Other open land (edges, block corners)", L.areas["open_land"]),
    ]
    out = []
    for name, a in rows:
        out.append((name, rules.to_kanal(a), rules.to_marla(a), 100.0 * a / L.site_area))
    req = [("Open space", t["open_space_min"]), ("Graveyard", t["graveyard_min"]),
           ("Public buildings", t["public_building_min"])]
    return out, req


def summary(L, rules):
    p = L.params
    out = ["FPro LAYOUT OPTION %d" % p.get("option", 0),
           "Site: %.1f kanal (%.0f marla)" % (rules.to_kanal(L.site_area), rules.to_marla(L.site_area)),
           "Category: %s" % L.tier["name"],
           "Settings: direction %g deg, block length %g ft, spine at %d%%, streets %g ft, major road %g ft"
           % (p["angle"], p["block_length"], p["spine_frac"] * 100, p["local_road"], p["major_road"]),
           "", "AREA STATEMENT (Rule 9(l))"]
    rows, req = area_statement_rows(L, rules)
    for name, k, m, pc in rows:
        out.append("%-58s %7.1f kanal %5.1f%%" % (name, k, pc))
    out.append("Required minimum split of reserved land: " +
               ", ".join("%s %g%%" % (n, v) for n, v in req))
    out += ["", "PLOTS"]
    for s in sorted(L.plot_counts):
        out.append("%-10s %d" % (rules.size_label(s), L.plot_counts[s]))
    out.append("Total      %d" % L.total_plots)
    out += ["", "COMPLIANCE (LDA PHS Rules 2014, Rule 10)"]
    out += ["[%s] %s" % ("PASS" if ok else "FAIL", txt) for ok, txt in L.checks]
    out.append("Not checked yet: commercial %, solid waste site, service area, "
               "low-cost flats, corner chamfers.")
    return "\n".join(out)


def write_csv(L, rules, path):
    rows, req = area_statement_rows(L, rules)
    lines = ["section,item,kanal,marla,percent"]
    for name, k, m, pc in rows:
        lines.append('area_statement,"%s",%.2f,%.1f,%.2f' % (name, k, m, pc))
    for name, v in req:
        lines.append('required_min,"%s",,,%g' % (name, v))
    for s in sorted(L.plot_counts):
        lines.append('plots,"%s",,%d,' % (rules.size_label(s), L.plot_counts[s]))
    for ok, txt in L.checks:
        lines.append('compliance,"%s",,,%s' % (txt.replace('"', "'"), "PASS" if ok else "FAIL"))
    lines.append("")
    lines.append("plot_number,block,size_marla,x_centre,y_centre")
    for b in L.blocks:
        for p in b["plots"]:
            xs = [q[0] for q in p["poly"]]
            ys = [q[1] for q in p["poly"]]
            lines.append("%d,%s,%d,%.1f,%.1f" % (p["number"], b["name"], p["size"],
                                                 sum(xs) / 4, sum(ys) / 4))
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    return path


# ----------------------------------------------------------------- Urban Planner
PLAN_ROWS = [("Residential (plots)", "plots"), ("Commercial", "commercial"),
             ("Open spaces (parks)", "park"), ("Roads", "roads"), ("Graveyard", "graveyard"),
             ("Public buildings", "public"), ("Other (block remainders, edges)", "other")]


def plan_summary(P, rules):
    out = ["FPro URBAN PLANNER",
           "Site: %.1f kanal (%.0f marla) | %s" % (rules.to_kanal(P.site_area),
                                                   rules.to_marla(P.site_area), P.tier["name"]),
           "Road widths: " + ", ".join("%s %g ft" % (k, P.road_widths[k]) for k in P.roads),
           "", "AREA STATEMENT (Rule 9(l))"]
    for label, k in PLAN_ROWS:
        out.append("%-34s %8.1f kanal %6.1f%%" % (label, rules.to_kanal(P.areas.get(k, 0)), P.pct(k)))
    out += ["", "PLOTS"]
    for s in sorted(P.plot_counts):
        out.append("%-10s %d" % (rules.size_label(s), P.plot_counts[s]))
    out.append("Total      %d" % P.total_plots)
    if P.commercial_plots:
        cc = {}
        for p in P.commercial_plots:
            cc[p["size"]] = cc.get(p["size"], 0) + 1
        w = rules.commercial_dims
        out.append("Commercial plots: " + ", ".join("%gx%g ft: %d" % (w[s][0], w[s][1], n)
                                                      for s, n in sorted(cc.items())))
    out += ["", "COMPLIANCE (LDA PHS Rules 2014, Rule 10)"]
    out += ["[%s] %s" % ("PASS" if ok else "FAIL", txt) for ok, txt in P.checks]
    out.append("Score: %d/%d" % (sum(ok for ok, _ in P.checks), len(P.checks)))
    if P.warnings:
        out += ["", "WARNINGS"] + P.warnings
    return "\n".join(out)


def plan_blocks_table(P, rules):
    lines = ["%-5s %-9s %-6s %-5s %-6s %s" % ("block", "kanal", "depth", "rows", "plots", "size / note")]
    for b in P.blocks:
        ss = [s for s in b.get("sizes", (b["size"],)) if s is not None]
        if len(set(ss)) > 1:
            label = " + ".join(rules.size_label(s) for s in ss)     # two sizes back to back
        else:
            label = rules.size_label(b["size"]) if b["size"] else "-"
        lines.append("%-5s %-9.1f %-6.0f %-5d %-6d %s %s" % (
            b["name"], rules.to_kanal(b["poly"].area), b["depth"], b["rows"], len(b["plots"]),
            label, b["note"]))
    return "\n".join(lines)


def plan_csv(P, rules, path):
    L = ["section,item,kanal,marla,percent"]
    for label, k in PLAN_ROWS:
        a = P.areas.get(k, 0.0)
        L.append('area_statement,"%s",%.2f,%.1f,%.2f' % (label, rules.to_kanal(a), rules.to_marla(a), P.pct(k)))
    for s in sorted(P.plot_counts):
        L.append('plots,"%s",,%d,' % (rules.size_label(s), P.plot_counts[s]))
    for ok, txt in P.checks:
        L.append('compliance,"%s",,,%s' % (txt.replace('"', "'"), "PASS" if ok else "FAIL"))
    L += ["", "plot_number,block,size_marla,area_sqft,road_frontage,x_centre,y_centre"]
    for b in P.blocks:
        for p in b["plots"]:
            c = p["poly"].centroid
            L.append("%d,%s,%d,%.0f,%s,%.1f,%.1f" % (p["number"], b["name"], p["size"], p["poly"].area,
                                                     "yes" if p["frontage"] else "NO", c.x, c.y))
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")
    return path
