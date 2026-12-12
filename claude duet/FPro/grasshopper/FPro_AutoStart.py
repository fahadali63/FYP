r"""
FPro AUTO START  (Grasshopper component, Rhino 8, Python 3)
===========================================================
Proposes a first road network and land-use zones for your site, sized to the
LDA Rule 10 minimums. Bake the outputs into Rhino (right-click output > Bake),
edit them by hand, then reference them into FPro Urban Planner.

# r: shapely==2.0.6

INPUTS:
  fpro_folder   str     ...\Claude FYP\FPro
  site          Curve   closed site boundary
  plot_mix      str     e.g. 5:45,8:20,10:20,20:15
  spine_pos     float   where the major road crosses the site, 0..1 (default 0.5)
  block_length  float   ft between cross streets (default 600)
  turn          float   extra rotation of the street grid in degrees (default 0)

OUTPUTS:
  major_roads, collector_roads, local_roads     centreline curves
  commercial, parks, graveyard, public          zone outlines (closed curves)
  summary                                       what was proposed
"""

import sys
import os
import importlib

import Rhino
import Rhino.Geometry as rg

folder = str(fpro_folder).strip().strip('"')
if folder not in sys.path:
    sys.path.insert(0, folder)
import fpro
import fpro.planner as PL
importlib.reload(fpro.rules)
importlib.reload(fpro.geometry)
importlib.reload(PL)
from fpro import rules as R, geometry as G

doc = Rhino.RhinoDoc.ActiveDoc
tol = doc.ModelAbsoluteTolerance
to_ft = Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Feet)
from_ft = 1.0 / to_ft

if site is None or not site.IsClosed:
    raise ValueError("Connect ONE closed site curve to 'site'.")
ok, pl = site.TryGetPolyline()
if not ok:
    pl = site.ToPolyline(tol, 0.05, 0, 0).ToPolyline()
pts = [(p.X * to_ft, p.Y * to_ft) for p in pl]
if pts[0] == pts[-1]:
    pts = pts[:-1]

rules = R.load(os.path.join(folder, "rules", "lda_phs_2014.json"))
mix = R.parse_mix(plot_mix if plot_mix else "5:45,8:20,10:20,20:15", rules)
angle = G.longest_edge_angle(pts) + float(turn or 0)
cl = PL.auto_centrelines(pts, rules, mix, angle=angle,
                         block_length=float(block_length or 600),
                         spine_frac=float(spine_pos if spine_pos is not None else 0.5))
z = PL.auto_zones(PL.plan(pts, rules, mix, cl), rules)


def curve(points, closed=False):
    p = [rg.Point3d(x * from_ft, y * from_ft, 0) for x, y in points]
    if closed and p[0].DistanceTo(p[-1]) > tol:
        p.append(p[0])
    return rg.PolylineCurve(p)


major_roads = [curve(c) for c in cl["major"]]
collector_roads = [curve(c) for c in cl["collector"]]
local_roads = [curve(c) for c in cl["local"]]
commercial = [curve(c, True) for c in z["commercial"]]
parks = [curve(c, True) for c in z["park"]]
graveyard = [curve(c, True) for c in z["graveyard"]]
public = [curve(c, True) for c in z["public"]]
summary = ("Proposed %d major, %d collector, %d local road lines; zones: %d commercial, "
           "%d park, %d graveyard, %d public. Bake, edit, then reference into Urban Planner."
           % (len(major_roads), len(collector_roads), len(local_roads), len(commercial),
              len(parks), len(graveyard), len(public)))
