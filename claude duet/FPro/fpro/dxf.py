"""Write a layout to a DXF file (AutoCAD R12 format) with one layer per land use.
Opens in AutoCAD, Rhino, QGIS, LibreCAD. Units are feet."""

LAYER_COLORS = {          # AutoCAD colour index
    "FPRO_BOUNDARY": 7,
    "FPRO_SPINE_ROAD": 8,
    "FPRO_BLOCKS": 9,
    "FPRO_RESERVED": 3,
    "FPRO_PLOT_NUMBERS": 7,
}
SIZE_COLORS = [2, 30, 6, 4, 1, 5]


def _poly(layer, pts):
    out = ["0", "POLYLINE", "8", layer, "66", "1", "70", "1"]
    for x, y in pts:
        out += ["0", "VERTEX", "8", layer, "10", "%.3f" % x, "20", "%.3f" % y, "30", "0.0"]
    out += ["0", "SEQEND", "8", layer]
    return out


def _text(layer, x, y, h, s):
    return ["0", "TEXT", "8", layer, "10", "%.3f" % x, "20", "%.3f" % y, "30", "0.0",
            "40", "%.2f" % h, "1", s, "72", "1", "73", "2",
            "11", "%.3f" % x, "21", "%.3f" % y, "31", "0.0"]


def plot_layer(size, rules):
    return "FPRO_PLOT_" + rules.size_label(size).replace(" ", "_").upper()


def write(L, rules, path):
    sizes = sorted({p["size"] for p in L.plots})
    layers = dict(LAYER_COLORS)
    for i, s in enumerate(sizes):
        layers[plot_layer(s, rules)] = SIZE_COLORS[i % len(SIZE_COLORS)]

    out = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "0", "ENDSEC",
           "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", str(len(layers))]
    for name, color in layers.items():
        out += ["0", "LAYER", "2", name, "70", "0", "62", str(color), "6", "CONTINUOUS"]
    out += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]

    out += _poly("FPRO_BOUNDARY", L.site)
    if L.spine:
        out += _poly("FPRO_SPINE_ROAD", L.spine)
    for b in L.blocks:
        out += _poly("FPRO_RESERVED" if b["reserved"] else "FPRO_BLOCKS", b["poly"])
        for p in b["plots"]:
            out += _poly(plot_layer(p["size"], rules), p["poly"])
            xs = [q[0] for q in p["poly"]]
            ys = [q[1] for q in p["poly"]]
            out += _text("FPRO_PLOT_NUMBERS", sum(xs) / 4, sum(ys) / 4, 4.0, str(p["number"]))
    out += ["0", "ENDSEC", "0", "EOF"]
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    return path


def write_plan(P, rules, path):
    """Urban Planner result to DXF (feet). One layer per land use and plot size."""
    from .planner import polygons
    ents = []
    layers = dict(LAYER_COLORS)

    def add(layer, color, poly):
        layers.setdefault(layer, color)
        for ring in [poly.exterior] + list(poly.interiors):
            ents.extend(_poly(layer, list(ring.coords)[:-1]))

    add("FPRO_BOUNDARY", 7, P.site)
    road_col = {"major": 8, "collector": 9, "local": 254}
    for t, g in P.roads.items():
        for poly in polygons(g):
            add("FPRO_ROAD_" + t.upper(), road_col.get(t, 8), poly)
    zone_col = {"commercial": 4, "park": 3, "graveyard": 2, "public": 1}
    for t, ps in P.zones.items():
        for poly in ps:
            add("FPRO_ZONE_" + t.upper(), zone_col[t], poly)
    sizes = sorted({p["size"] for p in P.plots})
    for b in P.blocks:
        add("FPRO_BLOCKS", 9, b["poly"])
        for p in b["plots"]:
            add(plot_layer(p["size"], rules), SIZE_COLORS[sizes.index(p["size"]) % len(SIZE_COLORS)], p["poly"])
            c = p["poly"].centroid
            ents.extend(_text("FPRO_PLOT_NUMBERS", c.x, c.y, 4.0, str(p["number"])))
    for p in P.commercial_plots:
        add("FPRO_COMMERCIAL_PLOTS", 5, p["poly"])

    out = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "0", "ENDSEC",
           "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", str(len(layers))]
    for name, color in layers.items():
        out += ["0", "LAYER", "2", name, "70", "0", "62", str(color), "6", "CONTINUOUS"]
    out += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"] + ents
    out += ["0", "ENDSEC", "0", "EOF"]
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    return path
