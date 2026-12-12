"""Generate many layout options for one site and rank them (TestFit-style)."""

from . import geometry as g
from . import layout as lay

DEFAULT_BLOCK_LENGTHS = (400.0, 500.0, 600.0, 800.0)
DEFAULT_SPINE_FRACS = (0.35, 0.5, 0.65)


def candidate_angles(parcel):
    """Layout directions worth trying: along the longest edge, across it, and 0/90."""
    a = g.longest_edge_angle(parcel)
    angles = []
    for v in (a, (a + 90.0) % 180.0, 0.0, 90.0):
        if all(abs(v - u) > 2.0 for u in angles):
            angles.append(round(v, 1))
    return angles


def generate_options(parcel, rules, mix, angles=None, block_lengths=None, spine_fracs=None):
    """Return layouts sorted best first. Options that pass every rule come first,
    then by sellable land share."""
    angles = angles or candidate_angles(parcel)
    block_lengths = block_lengths or DEFAULT_BLOCK_LENGTHS
    spine_fracs = spine_fracs or DEFAULT_SPINE_FRACS
    options = []
    for a in angles:
        for bl in block_lengths:
            for sf in spine_fracs:
                options.append(lay.generate(parcel, rules, mix, a, bl, sf))
    options.sort(key=lambda L: (-L.score, -L.total_plots))
    # drop options that came out identical (e.g. block length longer than the site)
    unique, seen = [], set()
    for L in options:
        sig = (L.params["angle"], L.params["spine_frac"], L.total_plots,
               round(L.areas["plots"]), round(L.areas["roads"]))
        if sig not in seen:
            seen.add(sig)
            unique.append(L)
    options = unique
    for i, L in enumerate(options):
        L.params["option"] = i
    return options


def filter_options(options, min_plots=0, min_sellable_pct=0.0, only_passing=False):
    out = [L for L in options
           if L.total_plots >= min_plots and L.pct("plots") >= min_sellable_pct
           and (L.passed or not only_passing)]
    return out
