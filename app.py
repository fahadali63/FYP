"""FYP master plan generator: web app (task: Day 6).

Run:  streamlit run app.py
Upload a site (KML / KMZ from Google Earth, or GeoJSON), choose the entrance and plot mix,
generate, compare options, download DXF / PDF / CSV.
"""
import os
import sys

import pandas as pd
import pydeck as pdk
import streamlit as st

REPO = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(REPO, "src"))

from fyp import engine as EN, export as EX, optimizer as OP, profit as PF   # noqa: E402
from fyp.site import load_site                                              # noqa: E402

SAMPLES = {
    "Test Area (272 kanal, demo site)": ("data/sites/test_area.geojson", "west"),
    "Serene / Nafeeshan benchmark site (639 kanal)": ("data/sites/serene_nafeeshan_site.geojson", (2110.0, 1360.0)),
}
SCENARIOS = {"peri_urban_test": "Peri-urban (new scheme, default)", "inner_city_test": "Inner city (Johar Town)",
             "gulberg_upper_bound": "Gulberg (upper bound)"}

st.set_page_config(page_title="Master Plan Generator", layout="wide")
st.title("Automated Master Plan Generator")
st.caption("Private housing schemes in Lahore, checked against LDA Private Housing Schemes Rules 2014 (amended 2017).")

# ---------------- inputs ----------------
with st.sidebar:
    st.header("1. Site")
    src = st.radio("Site source", ["Sample site", "Upload my own"], horizontal=True)
    fixed_entrance = None
    if src == "Sample site":
        pick = st.selectbox("Sample", list(SAMPLES))
        path, fixed_entrance = SAMPLES[pick]
        raw, fname = open(os.path.join(REPO, path), "rb").read(), path
    else:
        up = st.file_uploader("KML, KMZ or GeoJSON", type=["kml", "kmz", "geojson", "json"])
        if up is None:
            st.info("Trace the site in Google Earth with Add Polygon, save as KML or KMZ, and upload it here.")
            st.stop()
        raw, fname = up.getvalue(), up.name

    st.header("2. Entrance")
    sides = ["west", "east", "north", "south"]
    if isinstance(fixed_entrance, tuple):
        use_fixed = st.checkbox("Use the real entrance of this scheme", value=True)
    else:
        use_fixed = False
    default_side = fixed_entrance if isinstance(fixed_entrance, str) else "west"

    st.header("3. Plots and money")
    preset = st.selectbox("Plot mix", list(OP.MIX_PRESETS) + ["custom"])
    mix = st.text_input("marla:share, shares add to 100", OP.MIX_PRESETS.get(preset, "5:30,8:25,10:25,20:20"),
                        disabled=preset != "custom")
    scenario = st.selectbox("Sale prices", list(SCENARIOS), format_func=SCENARIOS.get)
    land_set = st.checkbox("I know the land price")
    land_lakh = st.number_input("Land price, lakh per kanal", 0.0, 10000.0, 50.0, 5.0, disabled=not land_set)
    land = land_lakh * 1e5 if land_set else None

    st.header("4. Generate")
    mode = st.radio("Mode", ["One option", "Compare options"], horizontal=True)
    LAY_NAMES = {"hierarchy": "Hierarchy (civic centre, roundabout)", "spine": "Spine (narrow / long sites)",
                 "loop": "Loops (follow the boundary)", "radial": "Radial (rings round a park)",
                 "culdesac": "Cul-de-sac clusters (spine + dead-end closes)"}
    if mode == "Compare options":
        cmp_layouts = st.multiselect("Layout types", EN.LAYOUTS, EN.LAYOUTS, format_func=LAY_NAMES.get)
        cmp_sides = st.multiselect("Entrance sides to try", sides, [default_side] if not use_fixed else [])
        cmp_mixes = st.multiselect("Plot mixes to try", list(OP.MIX_PRESETS), ["balanced"])
    else:
        layout = st.selectbox("Layout type", EN.LAYOUTS, 1, format_func=LAY_NAMES.get)
        side = st.selectbox("Entrance side", sides, sides.index(default_side), disabled=use_fixed)
    go = st.button("Generate", type="primary", width="stretch")

try:
    site = load_site(raw, fname)
except Exception as e:
    st.error("Could not read the site file: %s" % e)
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric("Site", site.name)
c2.metric("Area", "%.1f kanal" % site.kanal)
c3.metric("Scheme size", "Under 100 kanal: not a PHS" if site.kanal < 100 else "PHS rules apply")

if site.lonlat:
    lon0 = sum(p[0] for p in site.lonlat) / len(site.lonlat)
    lat0 = sum(p[1] for p in site.lonlat) / len(site.lonlat)
    st.pydeck_chart(pdk.Deck(
        map_style=None, initial_view_state=pdk.ViewState(longitude=lon0, latitude=lat0, zoom=15),
        layers=[pdk.Layer("PolygonLayer", [{"poly": [list(p) for p in site.lonlat]}], get_polygon="poly",
                          get_fill_color=[230, 126, 34, 60], get_line_color=[200, 80, 0], line_width_min_pixels=2)]),
        height=260)

# ---------------- run ----------------
if go:
    with st.spinner("Laying out the scheme..."):
        if mode == "One option":
            ent = fixed_entrance if use_fixed else side
            opts = [EN.generate(site, ent, mix, scenario, land, layout=layout,
                                name="%s, %s entrance" % (layout, side if not use_fixed else "real"))]
            errs = []
        else:
            bar = st.progress(0.0)
            mixes = {k: OP.MIX_PRESETS[k] for k in cmp_mixes} if cmp_mixes else {"custom": mix}
            run_sides = list(cmp_sides) + ([fixed_entrance] if use_fixed else [])
            opts, errs = OP.run(site, run_sides or [default_side], mixes, scenario, land,
                                progress=lambda i, n, t: bar.progress(i / n, text=t),
                                layouts=cmp_layouts or None)
            bar.empty()
    st.session_state["opts"] = opts
    st.session_state["errs"] = errs

opts = st.session_state.get("opts")
if not opts:
    st.info("Set the inputs on the left and press Generate.")
    st.stop()
for e in st.session_state.get("errs", []):
    st.warning("Skipped " + e)

st.subheader("Options, best first")
st.caption("Ranked: passes every LDA check first, then profit, then plot count.")
df = pd.DataFrame([o.summary() for o in opts])
st.dataframe(df, width="stretch", hide_index=True)

pick = st.selectbox("Open option", range(len(opts)), format_func=lambda i: "%d. %s" % (i + 1, opts[i].name))
o = opts[pick]

left, right = st.columns([3, 2])
with left:
    st.image(EX.to_png(o), width="stretch")
with right:
    st.markdown("**Land use statement (Rule 9(l))**")
    st.dataframe(pd.DataFrame(o.rows, columns=["Land use", "Kanal", "%"]).round(1), hide_index=True,
                 width="stretch")
    st.markdown("**LDA checks**")
    for ok, t in o.checks:
        (st.success if ok else st.error)(t, icon="✅" if ok else "❌")
    st.markdown("**Profit**")
    st.code("\n".join(PF.report_lines(o.money)), language=None)
    if not o.money["land_cost_known"]:
        st.warning("Land price not set, so profit uses the peri-urban proxy of %.0f lakh per kanal (data/pricing_reference.json). Enter the real rate." % (o.money["land_cost_per_kanal"] / 1e5))
    if o.money["premiums_status"] == "placeholder":
        st.caption("Premiums are placeholders until Fahad's reference price lists arrive.")

stem = "%s_%s" % (site.name.replace(" ", "_").replace("/", "-"), pick + 1)
d1, d2, d3, d4 = st.columns(4)
d1.download_button("DXF (AutoCAD)", EX.to_dxf(o), stem + ".dxf", "application/dxf", width="stretch")
d2.download_button("PDF report", EX.to_pdf(o), stem + ".pdf", "application/pdf", width="stretch")
d3.download_button("Plot schedule CSV", EX.to_csv(o), stem + "_plots.csv", "text/csv", width="stretch")
d4.download_button("Report TXT", EX.report_text(o).encode(), stem + "_report.txt", "text/plain", width="stretch")
