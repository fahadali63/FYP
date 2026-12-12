"""Urban Planner engine test without Rhino: auto roads -> auto zones -> plan.
Usage (from the FPro folder): python tests/run_planner_tests.py"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
from fpro import rules as R, planner as PL, geometry as g, report
try:
    import plan_preview as pp
except ImportError:
    pp = None
MIX = "5:45,8:20,10:20,20:15"
SITES = {
    "irregular_150k": ([(0,0),(1000,0),(1060,420),(900,700),(80,720),(0,400)], 150),
    "tilted_250k":    ([(0,0),(900,300),(700,1000),(-150,700)], 250),
    "lshape_120k":    ([(0,0),(1000,0),(1000,400),(450,400),(450,800),(0,800)], 120),
    "large_420k":     ([(0,0),(1700,0),(1800,900),(1000,1300),(0,1150)], 420),
    "subdivision_60k":([(0,0),(500,0),(520,300),(0,320)], 60),
}
def main():
    rules = R.load(os.path.join(ROOT, "rules", "lda_phs_2014.json"))
    mix = R.parse_mix(MIX, rules)
    out = os.path.join(HERE, "output"); os.makedirs(out, exist_ok=True)
    for name, (poly, kanal) in SITES.items():
        s = (kanal * 4500 / g.area(poly)) ** .5; site = [(x*s, y*s) for x, y in poly]
        t = time.time()
        cl = PL.auto_centrelines(site, rules, mix)
        z = PL.auto_zones(PL.plan(site, rules, mix, cl), rules)
        P = PL.plan(site, rules, mix, cl, zones=z)
        print("=" * 70); print("%s  (%.2fs)" % (name, time.time() - t))
        print(report.plan_summary(P, rules))
        if pp: pp.draw(P, os.path.join(out, "planner_" + name + ".png"), name, cl)
if __name__ == "__main__":
    main()
