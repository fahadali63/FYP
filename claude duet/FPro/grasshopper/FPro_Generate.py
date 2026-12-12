r"""
FPro GENERATE  (Grasshopper component, Rhino 8, Python 3)
=========================================================
Paste this whole file into a Grasshopper "Script" component (Python 3).

INPUTS (right-click the component's left side to add/rename; names must match):
  fpro_folder  str      Folder that contains the "fpro" and "rules" folders,
                        e.g.  D:\Fahad Data\UNI\Sem 7\FYP\Claude FYP\FPro
  site         Curve    Closed site boundary drawn in Rhino (any units)
  plot_mix     str      Plot sizes and share of rows, e.g. 5:40,10:40,20:20
  option       int      Which option to show (0 = best). Connect a slider 0..50
  only_passing bool     True = list only options that pass every LDA rule

OUTPUTS (right-click the right side to add/rename; names must match):
  table        Ranked list of all options (connect a Panel)
  report       Area statement + compliance for the shown option (Panel)
  plots        Plot surfaces (connect to Custom Preview with "colors")
  colors       One colour per plot, by plot size
  numbers      Plot number locations (points)
  labels       Plot numbers as text (use with Text Tag or Dot)
  blocks       Block outlines
  reserved     Reserved land surfaces (open space / graveyard / public)
  spine        Major road surface
  count        Number of options found
"""

import sys
import os
import importlib

import Rhino
import Rhino.Geometry as rg
import System.Drawing as sd
import scriptcontext as sc

# ---------------------------------------------------------------- load engine
folder = str(fpro_folder).strip().strip('"')
if folder not in sys.path:
    sys.path.insert(0, folder)
import fpro
for m in (fpro.geometry, fpro.rules, fpro.layout, fpro.generate, fpro.report, fpro.dxf, fpro):
    importlib.reload(m)          # pick up any edits to the engine or rules
from fpro import rules as R, generate as G, report as REP

doc = Rhino.RhinoDoc.ActiveDoc
tol = doc.ModelAbsoluteTolerance
# convert model units <-> feet so the tool works in feet, metres, anything
to_ft = Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Feet)
from_ft = 1.0 / to_ft

SIZE_COLORS = {3: (255, 224, 138), 5: (242, 193, 78), 7: (244, 162, 89),
               10: (247, 129, 84), 20: (181, 131, 141), 40: (109, 89, 122)}


def curve_to_points(crv):
    if crv is None or not crv.IsClosed:
        raise ValueError("Site must be ONE closed curve. Use Join or Close in Rhino.")
    ok, pl = crv.TryGetPolyline()
    if not ok:
        pl = crv.ToPolyline(tol, 0.05, 0, 0).ToPolyline()
    pts = [(p.X * to_ft, p.Y * to_ft) for p in pl]
    if len(pts) > 1 and abs(pts[0][0] - pts[-1][0]) < 1e-6 and abs(pts[0][1] - pts[-1][1]) < 1e-6:
        pts = pts[:-1]
    return pts


def to_curve(poly):
    pts = [rg.Point3d(x * from_ft, y * from_ft, 0) for x, y in poly]
    pts.append(pts[0])
    return rg.PolylineCurve(pts)


def to_surface(poly):
    breps = rg.Brep.CreatePlanarBreps(to_curve(poly), tol)
    return breps[0] if breps else None


# ---------------------------------------------------------------- run
rules_path = os.path.join(folder, "rules", "lda_phs_2014.json")
rules = R.load(rules_path)
mix = R.parse_mix(plot_mix if plot_mix else "5:40,10:40,20:20", rules)
parcel = curve_to_points(site)

# cache: regenerate only when site, mix or rules change (moving the slider is instant)
key = (tuple(round(v, 2) for p in parcel for v in p), str(mix), os.path.getmtime(rules_path))
cache = sc.sticky.get("fpro_cache")
if not cache or cache["key"] != key:
    cache = {"key": key, "options": G.generate_options(parcel, rules, mix)}
    sc.sticky["fpro_cache"] = cache

options = cache["options"]
if only_passing:
    options = G.filter_options(options, only_passing=True)
count = len(options)
if not options:
    raise ValueError("No option passes every rule. Try another plot mix or turn only_passing off.")

idx = max(0, min(int(option or 0), count - 1))
L = options[idx]
sc.sticky["fpro_current"] = {"layout": L, "rules": rules, "from_ft": from_ft, "folder": folder}

table = REP.options_table(options, rules, limit=60)
report = REP.summary(L, rules)

plots, colors, numbers, labels = [], [], [], []
for b in L.blocks:
    for p in b["plots"]:
        plots.append(to_surface(p["poly"]))
        r, gg, bb = SIZE_COLORS.get(p["size"], (200, 200, 200))
        colors.append(sd.Color.FromArgb(r, gg, bb))
        xs = [q[0] for q in p["poly"]]
        ys = [q[1] for q in p["poly"]]
        numbers.append(rg.Point3d(sum(xs) / 4 * from_ft, sum(ys) / 4 * from_ft, 0))
        labels.append(str(p["number"]))
blocks = [to_curve(b["poly"]) for b in L.blocks]
reserved = [to_surface(b["poly"]) for b in L.blocks if b["reserved"]]
spine = to_surface(L.spine) if L.spine else None
