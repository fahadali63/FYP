"""Load a site boundary and work out its area in kanal.

Accepts:
  - GeoJSON from this repo (uses the 'site_boundary_ft' feature if present)
  - any GeoJSON with one Polygon in lon/lat (WGS84)
  - KML or KMZ traced in Google Earth (first Polygon found)

Everything the engine uses is in local feet. Lon/lat input is projected with a
simple equirectangular projection around the south-west corner of the site,
which is accurate to well under 0.1 % for a site a few km across.
"""
import io
import json
import math
import os
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field

from shapely.geometry import Polygon, shape

SQFT_PER_MARLA = 225.0      # LDA PHS Rules 2014, Rule 2
MARLA_PER_KANAL = 20.0
SQFT_PER_KANAL = SQFT_PER_MARLA * MARLA_PER_KANAL
FT_PER_DEG = math.radians(1) * 6371008.8 * 3.280839895   # about 364,809 ft per degree of latitude


@dataclass
class Site:
    name: str
    poly_ft: Polygon                    # local feet, origin at the SW corner of the bounding box
    origin_lonlat: tuple = None         # (lon, lat) of the local origin, None if input was already in feet
    lonlat: list = field(default_factory=list)   # boundary ring in lon/lat if known

    @property
    def area_sqft(self):
        return self.poly_ft.area

    @property
    def kanal(self):
        return self.poly_ft.area / SQFT_PER_KANAL

    def to_lonlat(self, x, y):
        """Local feet back to lon/lat (for drawing on a web map)."""
        if not self.origin_lonlat:
            return None
        lon0, lat0 = self.origin_lonlat
        lat = lat0 + y / FT_PER_DEG
        lon = lon0 + x / (FT_PER_DEG * math.cos(math.radians(lat0)))
        return lon, lat


def project_lonlat(ring):
    """Lon/lat ring -> (feet ring, origin). Origin = SW corner of the bounding box."""
    lon0 = min(p[0] for p in ring)
    lat0 = min(p[1] for p in ring)
    k = math.cos(math.radians(lat0))
    pts = [((lon - lon0) * FT_PER_DEG * k, (lat - lat0) * FT_PER_DEG) for lon, lat, *_ in ring]
    return pts, (lon0, lat0)


def _from_lonlat(name, ring):
    pts, origin = project_lonlat(ring)
    poly = Polygon(pts).buffer(0)
    return Site(name, poly, origin, [tuple(p[:2]) for p in ring])


def _load_geojson(data, name):
    feats = data["features"] if data.get("type") == "FeatureCollection" else [data]
    ft = next((f for f in feats if f.get("properties", {}).get("kind") == "site_boundary_ft"), None)
    ll = next((f for f in feats if f.get("properties", {}).get("kind") == "site_boundary_lonlat"), None)
    if ft is not None:
        props = ft["properties"]
        name = props.get("name", name)
        origin = tuple(props["origin_lonlat"]) if props.get("origin_lonlat") else None
        ring = ll["geometry"]["coordinates"][0] if ll else []
        return Site(name, shape(ft["geometry"]).buffer(0), origin, [tuple(p[:2]) for p in ring])
    for f in feats:
        g = f.get("geometry") or {}
        if g.get("type") in ("Polygon", "MultiPolygon"):
            ring = g["coordinates"][0] if g["type"] == "Polygon" else max(g["coordinates"], key=lambda c: len(c[0]))[0]
            name = f.get("properties", {}).get("name", name)
            if abs(ring[0][0]) <= 180 and abs(ring[0][1]) <= 90 and Polygon(ring).area < 1:   # degrees
                return _from_lonlat(name, ring)
            return Site(name, Polygon(ring).buffer(0))
    raise ValueError("No polygon found in the GeoJSON file.")


def _load_kml(text, name):
    root = ET.fromstring(text)
    ns = {"k": root.tag.split("}")[0].strip("{")} if root.tag.startswith("{") else {}
    q = (lambda t: "k:" + t) if ns else (lambda t: t)
    for pm in root.iter(("{%s}" % ns["k"] if ns else "") + "Placemark"):
        coords = pm.find(".//" + q("Polygon") + "/" + q("outerBoundaryIs") + "/" + q("LinearRing") + "/" + q("coordinates"), ns)
        if coords is None or not coords.text:
            continue
        ring = [tuple(float(v) for v in c.split(",")[:2]) for c in coords.text.split()]
        nm = pm.find(q("name"), ns)
        return _from_lonlat(nm.text if nm is not None and nm.text else name, ring)
    raise ValueError("No Polygon found in the KML. Trace the site with Google Earth's 'Add Polygon' tool.")


def load_site(path_or_bytes, filename=None):
    """Load from a path, or from raw bytes plus the original filename (Streamlit upload)."""
    if isinstance(path_or_bytes, (bytes, bytearray)):
        raw, fname = bytes(path_or_bytes), filename or "site.geojson"
    else:
        fname = path_or_bytes
        with open(path_or_bytes, "rb") as fh:
            raw = fh.read()
    name = os.path.splitext(os.path.basename(fname))[0]
    ext = os.path.splitext(fname)[1].lower()
    if ext == ".kmz":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            kml = next(n for n in z.namelist() if n.lower().endswith(".kml"))
            return _load_kml(z.read(kml), name)
    if ext == ".kml":
        return _load_kml(raw, name)
    return _load_geojson(json.loads(raw.decode("utf-8")), name)


if __name__ == "__main__":
    import sys
    s = load_site(sys.argv[1])
    print("%s: %.1f kanal (%.0f sq ft), origin %s" % (s.name, s.kanal, s.area_sqft, s.origin_lonlat))
