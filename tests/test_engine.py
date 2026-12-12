"""Smoke tests: python -m pytest tests  (or python tests/test_engine.py)"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))

from fyp import engine as EN, export as EX, optimizer as OP   # noqa: E402
from fyp.site import load_site                                # noqa: E402

TEST_AREA = os.path.join(REPO, "data", "sites", "test_area.geojson")


def test_site_loader_geojson_and_kmz_agree():
    a = load_site(TEST_AREA)
    b = load_site(os.path.join(REPO, "data", "sites", "test_area.kmz"))
    assert abs(a.kanal - 272.3) < 0.2
    assert abs(a.kanal - b.kanal) / a.kanal < 0.001


def test_test_area_option_passes_lda_and_has_profit():
    o = EN.generate(load_site(TEST_AREA), "west")
    assert o.compliant, [t for ok, t in o.checks if not ok]
    assert o.plots > 100
    assert o.money["revenue"] > o.money["development_cost"] > 0


def test_exports_are_valid():
    o = EN.generate(load_site(TEST_AREA), "west")
    assert EX.to_dxf(o).startswith(b"  0\nSECTION")
    assert EX.to_pdf(o)[:4] == b"%PDF"
    assert EX.to_csv(o).count(b"\n") == o.plots + len(o.plan.commercial_plots) + 1


def test_optimizer_ranks_compliant_first():
    opts, _ = OP.run(load_site(TEST_AREA), ["west"], {"balanced": OP.MIX_PRESETS["balanced"],
                                                      "upmarket": OP.MIX_PRESETS["upmarket"]})
    flags = [o.compliant for o in opts]
    assert flags == sorted(flags, reverse=True)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
