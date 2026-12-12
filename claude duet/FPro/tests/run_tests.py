"""Run the FPro engine on sample sites without Rhino.
Usage: python tests/run_tests.py   (from the FPro folder)
Writes previews, DXF and CSV for the best option of each site into tests/output/."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import fpro
from fpro import rules as R, generate as G, report, dxf, geometry as g

def scale_to(poly, kanal, rules):
    target = kanal * rules.marla_per_kanal * rules.sqft_per_marla
    s = (target / g.area(poly)) ** 0.5
    return [(x * s, y * s) for x, y in poly]

SITES = {
    "irregular_150k": ([(0,0),(1000,0),(1060,420),(900,700),(80,720),(0,400)], 150),
    "tilted_250k":    ([(0,0),(900,300),(700,1000),(-150,700)], 250),
    "lshape_120k":    ([(0,0),(1000,0),(1000,400),(450,400),(450,800),(0,800)], 120),
    "subdivision_60k":([(0,0),(500,0),(520,300),(0,320)], 60),
}

def main():
    rules = R.load(os.path.join(ROOT, "rules", "lda_phs_2014.json"))
    mix = R.parse_mix("5:40,10:40,20:20", rules)
    out = os.path.join(HERE, "output"); os.makedirs(out, exist_ok=True)
    for name, (poly, kanal) in SITES.items():
        site = scale_to(poly, kanal, rules)
        t = time.time()
        opts = G.generate_options(site, rules, mix)
        dt = time.time() - t
        best = opts[0]
        print("=" * 70); print("%s: %d options in %.2fs" % (name, len(opts), dt))
        print(report.options_table(opts, rules, limit=5)); print()
        print(report.summary(best, rules)); print()
        dxf.write(best, rules, os.path.join(out, name + ".dxf"))
        report.write_csv(best, rules, os.path.join(out, name + ".csv"))
        try:
            import preview; preview.draw(best, rules, os.path.join(out, name + ".png"), name)
        except ImportError:
            pass

if __name__ == "__main__":
    main()
