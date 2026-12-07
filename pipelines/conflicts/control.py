"""Control-area geometry for data/conflicts/control.json: delta-encoded rings and equal-area shares (spec §7.2)."""
import numpy as np
from shapely import transform
from shapely.ops import unary_union


def _polys(geom):
    return list(geom.geoms) if hasattr(geom, 'geoms') else [geom]


def encode(geom, q=100, tol=0.01):
    """Rings as [x0, y0, dx, dy, ...] in 1/q degree; each polygon's shell is followed by its holes (even-odd fill)."""
    g = geom.simplify(tol, preserve_topology=True) if tol else geom
    out = []
    for p in _polys(g):
        if p.is_empty:
            continue
        for ring in [p.exterior, *p.interiors]:
            pts = [(round(x * q), round(y * q)) for x, y in ring.coords[:-1]]
            r, px, py = [], None, None
            for x, y in pts:
                if px is None:
                    r += [x, y]
                elif (x, y) != (px, py):
                    r += [x - px, y - py]
                px, py = x, y
            if len(r) >= 6:
                out.append(r)
    return out


def decode(rings, q=100):
    out = []
    for r in rings:
        x, y = r[0], r[1]
        pts = [(x / q, y / q)]
        for i in range(2, len(r), 2):
            x += r[i]; y += r[i + 1]
            pts.append((x / q, y / q))
        out.append(pts)
    return out


def _cea(xy):
    """Lambert cylindrical equal-area (unit sphere) for an (N, 2) array: areas are proportional to true areas."""
    return np.column_stack([np.radians(xy[:, 0]), np.sin(np.radians(xy[:, 1]))])


def share(held_geoms, country_geom):
    """% of the country's area covered by the held geometries, rounded to 0.1."""
    c = transform(country_geom, _cea)
    h = transform(unary_union(held_geoms), _cea).intersection(c)
    return round(100 * h.area / c.area, 1) if c.area else 0.0
