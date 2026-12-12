"""Generate many options and rank them (task: Day 5, optimizer).

Today it varies the inputs the hierarchy designer takes: entrance side and plot mix.
When the cul-de-sac, loop and radial generators land, add them as another loop here.
Ranking: options that pass every LDA check first, then by profit, then plots.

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


def run(site, sides=("west",), mixes=None, scenario=None, land_cost_per_kanal=None, progress=None):
    mixes = mixes or MIX_PRESETS
    combos = list(itertools.product(sides, mixes.items()))
    out, errors = [], []
    for i, (side, (mname, mix)) in enumerate(combos):
        if progress:
            progress(i, len(combos), "%s entrance, %s" % (side, mname))
        try:
            opt = EN.generate(site, side, mix, scenario, land_cost_per_kanal, name="%s entrance, %s" % (side, mname))
            out.append(opt)
        except Exception as e:           # a side or mix that cannot be laid out is skipped, not fatal
            errors.append("%s / %s: %s" % (side, mname, e))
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
