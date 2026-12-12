r"""
FPro URBAN PLANNER  (Grasshopper component, Rhino 8, Python 3)
===============================================================
You draw the roads and zones in Rhino; FPro cuts blocks, fills them with plots
and updates the LDA area statement live. Edit any road and everything re-solves.

Paste this whole file into a Grasshopper "Script" component, Python 3.
The line below makes Rhino install the shapely geometry library the first time:
# r: shapely==2.0.6

INPUTS (names must match; set Type hint and Access as shown):
  fpro_folder      str              ...\Claude FYP\FPro
  site             Curve            closed site boundary
  major_roads      Curve (List)     centrelines of the main/major road(s)
  collector_roads  Curve (List)     centrelines of 50 ft type roads
  local_roads      Curve (List)     centrelines of streets
  commercial       Curve (List)     closed curves: commercial zones
  parks            Curve (List)     closed curves: parks / open space
  graveyard        Curve (List)     closed curves: graveyard
  public           Curve (List)     closed curves: mosque, school, hospital, etc.
  plot_mix         str              e.g. 5:45,8:20,10:20,20:15  (marla:share of plot area)
  widths           str              optional, e.g. major:120,collector:50,local:40

OUTPUTS:
  report        area statement + Rule 10 compliance (Panel)
  blocks_table  every block: area, depth, plot size, notes (Panel)
  plots         plot surfaces          plot_colors   colour per plot
  numbers       plot number points     labels        plot numbers as text
  roads         road surfaces          road_colors   colour per road surface
  zones         zone surfaces          zone_colors   colour per zone
  shops         commercial plot outlines
  no_frontage   plots with no road access (highlight these)
"""

import sys
import os
import importlib

import Rhino
import Rhino.Geometry as rg
import System.Drawing as sd
import scriptcontext as sc

folder = str(fpro_folder).strip().strip('"')
if folder not in sys.path:
    sys.path.insert(0, folder)
import fpro
for m in (fpro.geometry, fpro.rules, fpro.layout, fpro.generate, fpro.report, fpro.dxf):
    importlib.reload(m)
import fpro.planner as PL
importlib.reload(PL)
from fpro import rules as R, report as REP

doc = Rhino.RhinoDoc.ActiveDoc
tol = doc.ModelAbsoluteTolerance
to_ft = Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Feet)
from_ft = 1.0 / to_ft

SIZE_COLORS = {3: (255, 224, 138), 5: (223, 233, 66), 7: (244, 162, 89), 8: (192, 176, 140),
               10: (255, 178, 102), 20: (242, 204, 220), 40: (181, 131, 141)}
ZONE_COLORS = {"commercial": (0, 176, 240), "park": (170, 230, 40),
               "graveyard": (230, 230, 0), "public": (230, 30, 30)}
ROAD_COLORS = {"major": (110, 110, 110), "collector": (150, 150, 150), "local": (200, 200, 200)}


def pts_of(crv):
    if crv is None:
        return []
    ok, pl = crv.TryGetPolyline()
    if not ok:
        pl = crv.ToPolyline(tol, 0.05, 0, 0).ToPolyline()
    pts = [(p.X * to_ft, p.Y * to_ft) for p in pl]
    if crv.IsClosed and len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    return pts


def as_list(x):
    if x is None:
        return []
    return [c for c in (x if isinstance(x, (list, tuple)) else list(x)) if c is not None]


def loops(poly):
    out = []
    for ring in [poly.exterior] + list(poly.interiors):
        p = [rg.Point3d(x * from_ft, y * from_ft, 0) for x, y in ring.coords]
        out.append(rg.PolylineCurve(p))
    return out


def surface(poly):
    b = rg.Brep.CreatePlanarBreps(loops(poly), tol)
    return b[0] if b else None


if site is None or not site.IsClosed:
    raise ValueError("Connect ONE closed site curve to 'site'.")

rules = R.load(os.path.join(folder, "rules", "lda_phs_2014.json"))
mix = R.parse_mix(plot_mix if plot_mix else "5:45,8:20,10:20,20:15", rules)
W = {}
if widths:
    for part in str(widths).split(","):
        if ":" in part:
            k, v = part.split(":")
            W[k.strip()] = float(v)

centre = {"major": [pts_of(c) for c in as_list(major_roads)],
          "collector": [pts_of(c) for c in as_list(collector_roads)],
          "local": [pts_of(c) for c in as_list(local_roads)]}
zone_in = {"commercial": [pts_of(c) for c in as_list(commercial)],
           "park": [pts_of(c) for c in as_list(parks)],
           "graveyard": [pts_of(c) for c in as_list(graveyard)],
           "public": [pts_of(c) for c in as_list(public)]}

P = PL.plan(pts_of(site), rules, mix, centre, widths=W, zones=zone_in)
sc.sticky["fpro_current"] = {"kind": "plan", "plan": P, "rules": rules,
                             "from_ft": from_ft, "folder": folder}

report = REP.plan_summary(P, rules)
blocks_table = REP.plan_blocks_table(P, rules)

plots, plot_colors, numbers, labels, no_frontage = [], [], [], [], []
for b in P.blocks:
    for p in b["plots"]:
        s = surface(p["poly"])
        plots.append(s)
        plot_colors.append(sd.Color.FromArgb(*SIZE_COLORS.get(p["size"], (200, 200, 200))))
        c = p["poly"].centroid
        numbers.append(rg.Point3d(c.x * from_ft, c.y * from_ft, 0))
        labels.append(str(p["number"]))
        if not p["frontage"]:
            no_frontage.append(s)

roads, road_colors = [], []
for t, g in P.roads.items():
    for poly in PL.polygons(g):
        roads.append(surface(poly))
        road_colors.append(sd.Color.FromArgb(*ROAD_COLORS[t]))

zones, zone_colors = [], []
for t, ps in P.zones.items():
    for poly in ps:
        zones.append(surface(poly))
        zone_colors.append(sd.Color.FromArgb(*ZONE_COLORS[t]))

shops = [loops(p["poly"])[0] for p in P.commercial_plots]
