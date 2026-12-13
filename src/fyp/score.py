"""Design score: one number (0-100) that says how good a plan is as a plan, next to profit.

Fahad's checklist (CONTEXT.md, design score). Each item scores 0..1 and is multiplied by its
weight; weights add to 100. Targets come from the LDA PHS Rules 2014 and the approved-scheme
benchmarks in data/lda_approved_schemes_100_300_kanal.csv (2015+ median 1.57 plots per kanal).

  item                      weight  full marks when
  LDA checks passed            30   every check in plan.checks() passes
  saleable residential         15   residential plots >= 50% of gross area
  plot yield                   15   plots per kanal >= 1.57 (2015+ LDA median)
  road economy                 10   roads <= 28% of gross (0 at 40%)
  open space in band           10   parks 7-12% (falls to 0 at 4% or 20%)
  park within walking reach     5   every plot within 1,300 ft (about 400 m) of a park
  premium plots                 5   >= 25% of plots carry a corner/park/boulevard premium
  commercial use of quota       5   commercial >= 70% of the Rule 10 maximum for the tier
  plot mix matches request      5   plot area by size equals the requested mix
"""
from shapely.ops import unary_union

WEIGHTS = {
    "lda_checks": 30, "saleable": 15, "yield": 15, "roads": 10, "open_space": 10,
    "park_reach": 5, "premium": 5, "commercial": 5, "mix": 5,
}
BENCH_PLOTS_PER_KANAL = 1.57
WALK_FT = 1300.0


def _ramp(x, lo, hi):
    """0 at lo, 1 at hi (works for falling ramps when lo > hi)."""
    if hi == lo:
        return 1.0
    return max(0.0, min(1.0, (x - lo) / (hi - lo)))


def _pct(opt, label):
    return {lab: p for lab, _, p in opt.rows}.get(label, 0.0)


def _mix_match(opt):
    want = {}
    for part in opt.mix.split(","):
        k, v = part.split(":")
        want[float(k)] = float(v)
    tot_w = sum(want.values()) or 1.0
    got = {}
    for p in opt.plan.plots:
        got[float(p["size"])] = got.get(float(p["size"]), 0.0) + p["poly"].area
    tot_g = sum(got.values()) or 1.0
    keys = set(want) | set(got)
    diff = sum(abs(want.get(k, 0) / tot_w - got.get(k, 0) / tot_g) for k in keys)
    return max(0.0, 1.0 - diff / 2.0)


def _park_reach(opt):
    parks = [g for ft, cat, lab, g in opt.design.zones if cat == "park" and not g.is_empty]
    plots = opt.plan.plots
    if not parks or not plots:
        return 0.0
    pu = unary_union(parks)
    near = sum(1 for p in plots if p["poly"].distance(pu) <= WALK_FT)
    return near / len(plots)


def evaluate(opt):
    """Returns {'total': 0-100, 'items': {name: (score 0-1, points)}}."""
    kanal = opt.design.meta["kanal"]
    checks = opt.checks or [(True, "")]
    res = _pct(opt, "Residential plots")
    roads = _pct(opt, "Roads, roundabouts & parking")
    parks = _pct(opt, "Parks & open space")
    comm = _pct(opt, "Commercial (shops)")
    tier_max = opt.design.meta.get("commercial_max") or 5.0
    n = max(opt.plan.total_plots, 1)
    prem = opt.money.get("premium_plots", {}) if opt.money else {}
    tags = opt.money.get("plot_tags", []) if opt.money else []
    prem_share = sum(1 for t in tags if t) / n if tags else 0.0

    s = {
        "lda_checks": sum(ok for ok, _ in checks) / len(checks),
        "saleable": _ramp(res, 35.0, 50.0),
        "yield": _ramp(opt.plan.total_plots / kanal, 0.6, BENCH_PLOTS_PER_KANAL),
        "roads": _ramp(roads, 40.0, 28.0),
        "open_space": (_ramp(parks, 4.0, 7.0) if parks < 7 else _ramp(parks, 20.0, 12.0)),
        "park_reach": _park_reach(opt),
        "premium": _ramp(prem_share, 0.0, 0.25),
        "commercial": _ramp(comm / tier_max if tier_max else 0, 0.0, 0.7),
        "mix": _mix_match(opt),
    }
    items = {k: (round(v, 3), round(v * WEIGHTS[k], 1)) for k, v in s.items()}
    return {"total": round(sum(p for _, p in items.values()), 1), "items": items, "premium_counts": prem}


def report_lines(sc):
    out = ["DESIGN SCORE  %.1f / 100" % sc["total"]]
    for k, (v, pts) in sc["items"].items():
        out.append("  %-12s %5.1f / %-3d (%.0f%%)" % (k, pts, WEIGHTS[k], 100 * v))
    return out
