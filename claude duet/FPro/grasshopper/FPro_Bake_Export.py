r"""
FPro BAKE & EXPORT  (Grasshopper component, Rhino 8, Python 3)
===============================================================
Works on whatever FPro Generate or FPro Urban Planner is currently showing.
Paste this whole file into a second Grasshopper "Script" component (Python 3).

INPUTS (names must match):
  bake        bool   Connect a Button. Press to draw the option into Rhino on
                     FPro layers (one layer per plot size, roads, reserved land).
  export      bool   Connect a Button. Press to save DXF + CSV area statement.
  out_folder  str    Where to save exports. Empty = <fpro_folder>\exports
  name        str    File name, e.g. Scheme_A   (optional)

OUTPUTS:
  status      What happened (connect a Panel)
"""

import os
import datetime

import Rhino
import Rhino.Geometry as rg
import System.Drawing as sd
import scriptcontext as sc

cur = sc.sticky.get("fpro_current")
status = "Waiting. Run FPro Generate first, then press bake or export."

if cur and cur.get("kind") == "plan":
    import fpro.dxf as DXF
    import fpro.report as REP
    from fpro.planner import polygons
    P, rules, from_ft, folder = cur["plan"], cur["rules"], cur["from_ft"], cur["folder"]
    msgs = []
    if bake:
        doc = Rhino.RhinoDoc.ActiveDoc

        def layer(name, rgb):
            full = "FPro::" + name
            idx = doc.Layers.FindByFullPath(full, -1)
            if idx >= 0:
                return idx
            parent = doc.Layers.FindByFullPath("FPro", -1)
            if parent < 0:
                parent = doc.Layers.Add("FPro", sd.Color.Black)
            lay = Rhino.DocObjects.Layer()
            lay.Name = name
            lay.Color = sd.Color.FromArgb(*rgb)
            lay.ParentLayerId = doc.Layers[parent].Id
            return doc.Layers.Add(lay)

        def attr(idx):
            a = Rhino.DocObjects.ObjectAttributes()
            a.LayerIndex = idx
            return a

        def add_poly(poly, a):
            for ring in [poly.exterior] + list(poly.interiors):
                pts = [rg.Point3d(x * from_ft, y * from_ft, 0) for x, y in ring.coords]
                doc.Objects.AddCurve(rg.PolylineCurve(pts), a)

        add_poly(P.site, attr(layer("Boundary", (0, 0, 0))))
        for t, g in P.roads.items():
            a = attr(layer("Roads " + t, (120, 120, 120)))
            for poly in polygons(g):
                add_poly(poly, a)
        zc = {"commercial": (0, 176, 240), "park": (170, 230, 40),
              "graveyard": (230, 230, 0), "public": (230, 30, 30)}
        for t, ps in P.zones.items():
            a = attr(layer("Zone " + t, zc[t]))
            for poly in ps:
                add_poly(poly, a)
        a_num = attr(layer("Plot numbers", (0, 0, 0)))
        n = 0
        for b in P.blocks:
            for p in b["plots"]:
                add_poly(p["poly"], attr(layer("Plots " + rules.size_label(p["size"]), (200, 120, 60))))
                c = p["poly"].centroid
                doc.Objects.AddTextDot(str(p["number"]), rg.Point3d(c.x * from_ft, c.y * from_ft, 0), a_num)
                n += 1
        a_shop = attr(layer("Commercial plots", (0, 112, 192)))
        for p in P.commercial_plots:
            add_poly(p["poly"], a_shop)
        doc.Views.Redraw()
        msgs.append("Baked plan: %d plots, %d commercial plots onto FPro layers." % (n, len(P.commercial_plots)))
    if export:
        out = str(out_folder).strip().strip('"') if out_folder else os.path.join(folder, "exports")
        if not os.path.isdir(out):
            os.makedirs(out)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        base = (str(name).strip() if name else "FPro_plan") + "_" + stamp
        p1 = DXF.write_plan(P, rules, os.path.join(out, base + ".dxf"))
        p2 = REP.plan_csv(P, rules, os.path.join(out, base + ".csv"))
        with open(os.path.join(out, base + "_report.txt"), "w") as f:
            f.write(REP.plan_summary(P, rules) + "\n\n" + REP.plan_blocks_table(P, rules))
        msgs.append("Saved:\n%s\n%s\n%s" % (p1, p2, os.path.join(out, base + "_report.txt")))
        msgs.append("Note: DXF is always in FEET.")
    status = "\n".join(msgs) if msgs else "Ready: plan with %d plots. Press bake or export." % P.total_plots

elif cur:
    import fpro.dxf as DXF
    import fpro.report as REP
    L, rules, from_ft, folder = cur["layout"], cur["rules"], cur["from_ft"], cur["folder"]
    msgs = []

    if bake:
        doc = Rhino.RhinoDoc.ActiveDoc
        tol = doc.ModelAbsoluteTolerance

        def layer(name, rgb):
            full = "FPro::" + name
            idx = doc.Layers.FindByFullPath(full, -1)
            if idx >= 0:
                return idx
            parent = doc.Layers.FindByFullPath("FPro", -1)
            if parent < 0:
                parent = doc.Layers.Add("FPro", sd.Color.Black)
            lay = Rhino.DocObjects.Layer()
            lay.Name = name
            lay.Color = sd.Color.FromArgb(*rgb)
            lay.ParentLayerId = doc.Layers[parent].Id
            return doc.Layers.Add(lay)

        def attr(idx):
            a = Rhino.DocObjects.ObjectAttributes()
            a.LayerIndex = idx
            return a

        def crv(poly):
            pts = [rg.Point3d(x * from_ft, y * from_ft, 0) for x, y in poly]
            pts.append(pts[0])
            return rg.PolylineCurve(pts)

        colors = {3: (255, 224, 138), 5: (242, 193, 78), 7: (244, 162, 89),
                  10: (247, 129, 84), 20: (181, 131, 141), 40: (109, 89, 122)}
        n = 0
        doc.Objects.AddCurve(crv(L.site), attr(layer("Boundary", (0, 0, 0))))
        if L.spine:
            doc.Objects.AddCurve(crv(L.spine), attr(layer("Major road", (120, 120, 120))))
        a_blk = attr(layer("Blocks", (90, 90, 90)))
        a_res = attr(layer("Reserved land", (110, 170, 100)))
        a_num = attr(layer("Plot numbers", (0, 0, 0)))
        for b in L.blocks:
            doc.Objects.AddCurve(crv(b["poly"]), a_res if b["reserved"] else a_blk)
            for p in b["plots"]:
                a = attr(layer("Plots " + rules.size_label(p["size"]),
                               colors.get(p["size"], (200, 200, 200))))
                doc.Objects.AddCurve(crv(p["poly"]), a)
                xs = [q[0] for q in p["poly"]]
                ys = [q[1] for q in p["poly"]]
                doc.Objects.AddTextDot(str(p["number"]),
                                       rg.Point3d(sum(xs) / 4 * from_ft, sum(ys) / 4 * from_ft, 0), a_num)
                n += 1
        doc.Views.Redraw()
        msgs.append("Baked option %d: %d plots onto FPro layers." % (L.params["option"], n))

    if export:
        out = str(out_folder).strip().strip('"') if out_folder else os.path.join(folder, "exports")
        if not os.path.isdir(out):
            os.makedirs(out)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        base = (str(name).strip() if name else "FPro_option%d" % L.params["option"]) + "_" + stamp
        p1 = DXF.write(L, rules, os.path.join(out, base + ".dxf"))
        p2 = REP.write_csv(L, rules, os.path.join(out, base + ".csv"))
        with open(os.path.join(out, base + "_report.txt"), "w") as f:
            f.write(REP.summary(L, rules))
        msgs.append("Saved:\n" + p1 + "\n" + p2 + "\n" + os.path.join(out, base + "_report.txt"))
        msgs.append("Note: DXF is always in FEET.")

    status = "\n".join(msgs) if msgs else (
        "Ready: option %d (%d plots). Press bake or export." % (L.params["option"], L.total_plots))
