"""FPro: automated housing scheme layouts under LDA rules.
Core engine in plain Python; runs inside Rhino 8 Grasshopper (Python 3)."""

__version__ = "0.3.1"

from . import geometry, rules, layout, generate, report, dxf  # noqa: F401
