"""Load planning rules (LDA Private Housing Schemes Rules 2014) from JSON."""

import json


class Rules(object):
    def __init__(self, data):
        self.data = data
        self.sqft_per_marla = float(data["units"]["sqft_per_marla"])
        self.marla_per_kanal = float(data["units"]["marla_per_kanal"])
        self.local_road = float(data["design_inputs"]["local_road_ft"])
        self.plot_dims = {int(k): (float(v["width"]), float(v["depth"]))
                          for k, v in data["design_inputs"]["plot_dims_ft"].items()}
        self.low_income = data["low_income"]
        self.commercial_dims = {int(k): (float(v["width"]), float(v["depth"]))
                                for k, v in data["design_inputs"].get("commercial_plot_dims_ft", {}).items()}

    def tier_for(self, site_kanal):
        for t in self.data["tiers"]:
            if t["min_kanal"] <= site_kanal < t["max_kanal"]:
                return t
        raise ValueError("No LDA category for %.1f kanal" % site_kanal)

    def to_kanal(self, sqft):
        return sqft / self.sqft_per_marla / self.marla_per_kanal

    def to_marla(self, sqft):
        return sqft / self.sqft_per_marla

    def size_label(self, marla):
        mpk = int(self.marla_per_kanal)
        if marla >= mpk and marla % mpk == 0:
            return "%d kanal" % (marla // mpk)
        return "%d marla" % marla


def load(path):
    with open(path) as f:
        return Rules(json.load(f))


def parse_mix(text, rules):
    """'5:40,10:40,20:20' -> [(5, 40.0), (10, 40.0), (20, 20.0)]"""
    mix = []
    for part in str(text).split(","):
        part = part.strip()
        if part:
            size, share = part.split(":")
            mix.append((int(float(size)), float(share)))
    for size, _ in mix:
        if size not in rules.plot_dims:
            raise ValueError("No plot dimensions for %s marla in the rules file "
                             "(design_inputs.plot_dims_ft)" % size)
    total = sum(s for _, s in mix)
    if abs(total - 100) > 0.01:
        raise ValueError("Plot mix shares must add to 100 (yours: %g)" % total)
    return mix
