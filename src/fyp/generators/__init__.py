"""Layout generators. Each takes (site_poly_ft, entrance_xy, rules, mix_list, opts) and returns a
prototype/designer.Design. 'hierarchy' is the prototype designer (prototype/designer.py)."""
from . import loop, radial, spine

GENERATORS = {
    "spine": spine.generate,
    "loop": loop.generate,
    "radial": radial.generate,
}
