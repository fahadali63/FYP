"""Development cost estimate per kanal for a private housing scheme in Lahore.

Run:  python tools/dev_cost.py            (default 200 kanal scheme)
      python tools/dev_cost.py 150        (any site size in kanal)

Every unit rate below is an ASSUMPTION for a 2026 test model unless the
"source" says otherwise. Replace them with Punjab MRS (Market Rate System)
rates or a contractor quote before using the numbers in the thesis.
The generator should import estimate() and use the real road length,
road area, open space and perimeter of each layout instead of the ratios.
"""
import json
import math
import sys

SQFT_PER_KANAL = 4500  # 20 marla x 225 sq ft (LDA PHS Rules 2014, Rule 2)

# Layout ratios used only when no real layout is passed in.
DEFAULT_LAYOUT = {
    "road_share": 0.37,        # Nafeeshan Ph-1 approved: 36.9 % roads/parking
    "saleable_share": 0.45,    # residential + commercial (Nafeeshan: 36.5 + 6.7)
    "open_space_share": 0.07,  # Rule 10 minimum for 100+ kanal schemes
    "avg_row_ft": 40,          # average road right of way across the hierarchy
}

RATES = {
    # Roads (per sq ft). Right of way split: 60 % carriageway, 20 % footpath, 20 % green verge.
    "carriageway_per_sqft": 450,    # subgrade, subbase, base, 2 in asphalt carpet (assumption)
    "footpath_per_sqft": 250,       # tuff tile / PCC with kerb (assumption)
    "verge_per_sqft": 50,           # grassing and planting (assumption)
    # Site works (per sq ft of gross area)
    "earthwork_per_sqft": 30,       # levelling, filling, compaction (assumption)
    # Networks (per running ft, laid along roads)
    "sewer_per_rft": 9000,          # pipes, manholes, house connections (assumption)
    "water_per_rft": 3500,          # distribution plus share of tubewell and overhead tank (assumption)
    "drain_per_rft": 2500,          # storm water drains (assumption)
    "streetlight_per_rft": 600,     # poles and cabling (assumption)
    # Lump items
    "electrification_per_kanal": 150000,  # LESCO network, transformers, per kanal gross (assumption)
    "park_per_sqft": 150,           # parks and landscaping on open space (assumption)
    "boundary_wall_per_rft": 8000,  # 7 to 8 ft brick wall (assumption)
    # Mark-ups
    "contingency": 0.10,
    "overheads_and_design": 0.08,
}

FEES = {
    "lda_application_per_kanal": 1000,   # LDA PHS Regulations 2021 (via rntechassociates.com guide)
    "lda_sanction_per_kanal": 15000,     # same source
    "pha_noc_per_kanal": 100000,         # PHA NOC fee doubled to Rs 100,000 per kanal (Dawn, Aug 2025)
    "wasa_trunk_per_saleable_kanal": 100000,  # Sewerage trunk charge approved Dec 2023 (The News, 18 Dec 2023)
}

BENCHMARKS = {
    "lda_city_dev_charge_per_1_kanal_plot_2020_full": 2300000,  # Zameen News, 25 Feb 2020 (before 50 % cut)
    "lda_city_dev_charge_per_1_kanal_plot_2020_cut": 1150000,
}


def estimate(site_kanal, layout=None, rates=RATES, fees=FEES):
    L = dict(DEFAULT_LAYOUT, **(layout or {}))
    gross_sqft = site_kanal * SQFT_PER_KANAL
    road_area = L.get("road_area_sqft", gross_sqft * L["road_share"])
    road_len = L.get("road_length_ft", road_area / L["avg_row_ft"])
    open_area = L.get("open_space_sqft", gross_sqft * L["open_space_share"])
    perimeter = L.get("perimeter_ft", 4 * math.sqrt(gross_sqft))  # square site if unknown
    saleable_kanal = site_kanal * L["saleable_share"]

    items = {
        "roads": road_area * (0.6 * rates["carriageway_per_sqft"]
                              + 0.2 * rates["footpath_per_sqft"]
                              + 0.2 * rates["verge_per_sqft"]),
        "earthwork": gross_sqft * rates["earthwork_per_sqft"],
        "sewerage": road_len * rates["sewer_per_rft"],
        "water_supply": road_len * rates["water_per_rft"],
        "storm_drainage": road_len * rates["drain_per_rft"],
        "street_lights": road_len * rates["streetlight_per_rft"],
        "electrification": site_kanal * rates["electrification_per_kanal"],
        "parks": open_area * rates["park_per_sqft"],
        "boundary_wall": perimeter * rates["boundary_wall_per_rft"],
    }
    works = sum(items.values())
    items["contingency"] = works * rates["contingency"]
    items["overheads_and_design"] = works * rates["overheads_and_design"]
    items["fees"] = (site_kanal * (fees["lda_application_per_kanal"]
                                   + fees["lda_sanction_per_kanal"]
                                   + fees["pha_noc_per_kanal"])
                     + saleable_kanal * fees["wasa_trunk_per_saleable_kanal"])
    total = sum(items.values())
    return {
        "site_kanal": site_kanal,
        "total_pkr": round(total),
        "per_gross_kanal": round(total / site_kanal),
        "per_saleable_kanal": round(total / saleable_kanal),
        "range_per_gross_kanal": [round(0.75 * total / site_kanal), round(1.3 * total / site_kanal)],
        "items_per_gross_kanal": {k: round(v / site_kanal) for k, v in items.items()},
    }


if __name__ == "__main__":
    kanal = float(sys.argv[1]) if len(sys.argv) > 1 else 200
    print(json.dumps(estimate(kanal), indent=2))
