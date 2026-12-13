"""One call from site to finished option: layout, area statement, LDA checks, profit.

The layout itself still comes from prototype/ (hierarchy designer) and the FPro plot
engine in 'claude duet/FPro'. This module is the stable entry point the app,
optimizer, exports and tests use, so the generators behind it can change.
"""
import math
import os
import sys
from dataclasses import dataclass, field

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for p in (os.path.join(REPO, "prototype"), os.path.join(REPO, "claude duet", "FPro")):
    if p not in sys.path:
        sys.path.insert(0, p)

import plan as PLN                 # noqa: E402  prototype/plan.py
from fpro import rules as R        # noqa: E402  claude duet/FPro/fpro/rules.py

from . import profit as PF
from . import score as SC
from . import stretch as ST
from .generators import GENERATORS

RULES_PATH = os.path.join(REPO, "data", "lda_phs_2014.json")
SIDES = {"north": (0, 1), "south": (0, -1), "east": (1, 0), "west": (-1, 0)}
DEFAULT_MIX = "5:30,8:25,10:25,20:20"
LAYOUTS = ["hierarchy"] + list(GENERATORS)     # hierarchy = prototype/designer.py

_rules = None


def rules():
    global _rules
    if _rules is None:
        _rules = R.load(RULES_PATH)
    return _rules


def entrance_on_side(poly, side):
    """Midpoint of the boundary edge that best faces the given side.
    Score = edge length x how squarely its outward normal points that way."""
    dx, dy = SIDES[side]
    pts = list(poly.exterior.coords)
    ccw = poly.exterior.is_ccw
    best, best_score = None, -1.0
    for a, b in zip(pts[:-1], pts[1:]):
        L = math.dist(a, b)
        if L < 1:
            continue
        ex, ey = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, ny = (ey, -ex) if ccw else (-ey, ex)        # outward normal
        facing = nx * dx + ny * dy
        if facing <= 0.3:
            continue
        score = L * facing
        if score > best_score:
            best, best_score = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), score
    if best is None:
        raise ValueError("No boundary edge faces %s." % side)
    return best


@dataclass
class Option:
    name: str
    entrance_side: str
    mix: str
    design: object = None          # designer.Design
    plan: object = None            # fpro Plan
    rows: list = field(default_factory=list)       # (label, kanal, %)
    cat_area: dict = field(default_factory=dict)   # sq ft per land use
    checks: list = field(default_factory=list)     # (ok, text)
    money: dict = field(default_factory=dict)      # profit.evaluate() result
    layout: str = "hierarchy"
    stretch: dict = field(default_factory=dict)
    score: dict = field(default_factory=dict)       # score.evaluate() result

    @property
    def compliant(self):
        return all(ok for ok, _ in self.checks)

    @property
    def plots(self):
        return self.plan.total_plots

    def summary(self):
        pct = {lab: p for lab, _, p in self.rows}
        return {
            "option": self.name,
            "layout": self.layout,
            "entrance": self.entrance_side,
            "plot mix": self.mix,
            "residential plots": self.plan.total_plots,
            "commercial plots": len(self.plan.commercial_plots),
            "plots per kanal": round(self.plan.total_plots / self.design.meta["kanal"], 2),
            "residential %": round(pct.get("Residential plots", 0), 1),
            "roads %": round(pct.get("Roads, roundabouts & parking", 0), 1),
            "parks %": round(pct.get("Parks & open space", 0), 1),
            "checks passed": "%d / %d" % (sum(ok for ok, _ in self.checks), len(self.checks)),
            "revenue (Rs cr)": round(self.money.get("revenue", 0) / 1e7, 1),
            "profit (Rs cr)": round(self.money.get("profit", 0) / 1e7, 1),
            "margin %": round(self.money.get("margin_pct", 0), 1),
            "design score": self.score.get("total", 0),
        }


def generate(site, entrance="west", mix=DEFAULT_MIX, scenario=None, land_cost_per_kanal=None, name=None,
             layout="hierarchy", opts=None, stretch=True):
    """site: fyp.site.Site. entrance: 'north'/'south'/'east'/'west' or an (x, y) point in feet.
    layout: 'hierarchy' or a key of generators.GENERATORS."""
    rl = rules()
    side = entrance if isinstance(entrance, str) else "custom"
    point = entrance_on_side(site.poly_ft, entrance) if isinstance(entrance, str) else tuple(entrance)
    D = None
    if layout != "hierarchy":
        D = GENERATORS[layout](site.poly_ft, point, rl, R.parse_mix(mix, rl), opts)
    D, P = PLN.run(site.poly_ft, point, rl, mix=mix, D=D)
    st = ST.apply(P, rl) if stretch else {}
    rows, cat_area, _ = PLN.statement(D, P, rl)
    chk = PLN.checks(D, P, rl, cat_area)
    opt = Option(name or "%s, %s, %s" % (layout, side, mix), side, mix, D, P, rows, cat_area, chk,
                 layout=layout, stretch=st)
    opt.money = PF.evaluate(opt, scenario=scenario, land_cost_per_kanal=land_cost_per_kanal)
    opt.design.meta.setdefault("commercial_max", rl.tier_for(D.meta["kanal"])["commercial_max"])
    opt.score = SC.evaluate(opt)
    return opt
