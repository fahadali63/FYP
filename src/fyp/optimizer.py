"""Generate many options and rank them (task: Day 5, optimizer).

Varies the layout type (hierarchy, spine, loop, radial), the entrance side and the plot mix.
Cul-de-sac clusters ("culdesac") follow data/culdesac_spec.json.
Ranking: options that pass every LDA check first, then by profit (or by design score, or a
blend: rank_by="profit" | "score" | "balanced", balanced = profit rank + score rank).

Run:  python -m fyp.optimizer data/sites/test_area.geojson west
"""
import itertools
import sys

from . import engine as EN

MIX_PRESETS = {
    "balanced": "5:30,8:25,10:25,20:20",
    "small plots (more units)": "5:50,8:25,10:15,20:10",
    "mid-market": "5:20,8:30,10:30,20:20",
    "upmarket": "5:15,10:35,20:50",
}


def run(site, sides=("west",), mixes=None, scenario=None, land_cost_per_kanal=None, progress=None, layouts=None,
        rank_by="profit"):
    """sides: entrance sides ('west', ...) or (x, y) points. layouts: default all of EN.LAYOUTS."""
    mixes = mixes or MIX_PRESETS
    layouts = layouts or EN.LAYOUTS
    combos = list(itertools.product(layouts, sides, mixes.items()))
    out, errors = [], []
    for i, (lay, side, (mname, mix)) in enumerate(combos):
        sname = side if isinstance(side, str) else "real"
        label = "%s, %s entrance, %s" % (lay, sname, mname)
        if progress:
            progress(i, len(combos), label)
        try:
            out.append(EN.generate(site, side, mix, scenario, land_cost_per_kanal, name=label, layout=lay))
        except Exception as e:           # a combination that cannot be laid out is skipped, not fatal
            errors.append("%s: %s" % (label, e))
    if rank_by == "score":
        out.sort(key=lambda o: (not o.compliant, -o.score["total"], -o.money["profit"]))
    elif rank_by == "balanced":
        pr = {id(o): i for i, o in enumerate(sorted(out, key=lambda o: -o.money["profit"]))}
        sr = {id(o): i for i, o in enumerate(sorted(out, key=lambda o: -o.score["total"]))}
        out.sort(key=lambda o: (not o.compliant, pr[id(o)] + sr[id(o)], -o.money["profit"]))
    else:
        out.sort(key=lambda o: (not o.compliant, -o.money["profit"], -o.plots))
    return out, errors


if __name__ == "__main__":
    from .site import load_site
    s = load_site(sys.argv[1])
    sides = sys.argv[2].split(",") if len(sys.argv) > 2 else ["west"]
    opts, errs = run(s, sides)
    for o in opts:
        print(o.summary())
    for e in errs:
        print("skipped:", e)
