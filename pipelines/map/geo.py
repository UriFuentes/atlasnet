"""Shared geometry helpers for the map pipelines (copied from pipelines/elections/build_regions_world.py, which runs on import)."""
from shapely import affinity
from shapely.geometry import MultiPolygon, Polygon, box
from shapely.geometry.polygon import orient


def fix_dateline(geom):
    """Split polygons that cross the antimeridian into an east and a west part; rings oriented clockwise (as the site expects)."""
    parts = list(geom.geoms) if geom.geom_type == 'MultiPolygon' else [geom]
    out = []
    for p in parts:
        xs = [x for x, _ in p.exterior.coords]
        if max(xs) - min(xs) <= 180:
            out.append(p)
            continue
        sh = Polygon([(x + 360 if x < 0 else x, y) for x, y in p.exterior.coords]).buffer(0)
        for b, dx in ((box(0, -90, 180, 90), 0), (box(180, -90, 360, 90), -360)):
            c = sh.intersection(b)
            if not c.is_empty:
                c = affinity.translate(c, dx, 0)
                out.extend(list(c.geoms) if hasattr(c, 'geoms') else [c])
    out = [orient(g, sign=-1.0) for g in out if g.geom_type == 'Polygon' and not g.is_empty]
    return MultiPolygon(out) if len(out) > 1 else out[0]
