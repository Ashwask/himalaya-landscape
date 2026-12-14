"""Minimal, dependency-free ESRI shapefile (Polygon) + dBASE reader returning shapely geometries.

Used by make_landscape.py so the build needs only shapely. Reads only records whose bbox
intersects `window` (lon/lat), which keeps continent-scale files cheap.
"""
import struct
from shapely.geometry import Polygon, MultiPolygon


def _dbf(path):
    f = open(path, 'rb').read()
    n, hl, rl = struct.unpack('<IHH', f[4:12])
    fields, i = [], 32
    while f[i] != 0x0D:
        name = f[i:i + 11].split(b'\0')[0].decode()
        fields.append((name, chr(f[i + 11]), f[i + 16], f[i + 17]))
        i += 32
    rows = []
    for r in range(n):
        off = hl + r * rl + 1
        row = {}
        for name, typ, ln, dec in fields:
            raw = f[off:off + ln].decode('latin-1').strip()
            off += ln
            if typ in 'NF':
                try:
                    row[name] = (float(raw) if (dec or '.' in raw) else int(raw)) if raw else None
                except ValueError:
                    row[name] = None
            else:
                row[name] = raw
        rows.append(row)
    return rows


def _rings_to_geom(rings):
    outers, holes = [], []
    for ring in rings:
        if len(ring) < 4:
            continue
        # shoelace: shapefile outer rings are clockwise (negative signed area)
        a = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:]))
        (outers if a < 0 else holes).append(ring)
    if not outers:
        outers, holes = holes, []
    polys = [[Polygon(o), []] for o in outers]
    for h in holes:
        hp = Polygon(h)
        for pp in polys:
            if pp[0].contains(hp.representative_point()):
                pp[1].append(h)
                break
    geoms = [Polygon(p[0].exterior.coords, p[1]).buffer(0) for p in polys]
    return geoms[0] if len(geoms) == 1 else MultiPolygon([g for g in geoms if g.geom_type == 'Polygon']).buffer(0)


def read(shp_path, window=None):
    """Yield (properties, geometry) for polygon records; window = (minx, miny, maxx, maxy)."""
    rows = _dbf(shp_path[:-4] + '.dbf')
    f = open(shp_path, 'rb').read()
    pos, idx = 100, 0
    while pos < len(f):
        _, clen = struct.unpack('>ii', f[pos:pos + 8])
        rec = f[pos + 8:pos + 8 + clen * 2]
        pos += 8 + clen * 2
        props = rows[idx]
        idx += 1
        st = struct.unpack('<i', rec[:4])[0]
        if st not in (5, 15, 25):
            continue
        x0, y0, x1, y1 = struct.unpack('<4d', rec[4:36])
        if window and (x1 < window[0] or x0 > window[2] or y1 < window[1] or y0 > window[3]):
            continue
        npart, npts = struct.unpack('<ii', rec[36:44])
        parts = list(struct.unpack('<%di' % npart, rec[44:44 + 4 * npart])) + [npts]
        pts = struct.unpack('<%dd' % (2 * npts), rec[44 + 4 * npart:44 + 4 * npart + 16 * npts])
        xy = list(zip(pts[0::2], pts[1::2]))
        rings = [xy[parts[k]:parts[k + 1]] for k in range(npart)]
        yield props, _rings_to_geom(rings)
