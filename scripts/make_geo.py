#!/usr/bin/env python3
"""Build the inline-SVG geometry for the Himalaya landscape map.

Inputs (geo/, downloaded once, see README):
  LGD_Districts_full.geojson  Bharatlas LGD 2024 district layer (785 districts)
  NPL/BTN/PAK/CHN/BGD/MMR.geojson  geoBoundaries gbOpen ADM1 (simplified)

Output: data/geo.json = {viewBox, districts:{key:{name,state,d,cx,cy,area}}, context:[{d,cls,label}], states:[{d}]}
India is drawn per the LGD (Survey of India) layer; neighbours are context only and sit underneath it.
"""
import json, math, os
from shapely.geometry import shape, box, mapping
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, 'geo')

FULL = {'JAMMU & KASHMIR', 'LADAKH', 'HIMACHAL PRADESH', 'UTTARAKHAND', 'SIKKIM', 'ARUNACHAL PRADESH',
        'MEGHALAYA', 'NAGALAND', 'MANIPUR', 'MIZORAM', 'TRIPURA'}
PART = {'WEST BENGAL': {'darjeeling', 'kalimpong'}, 'ASSAM': {'dima hasao', 'karbi anglong', 'west karbi anglong'}}
STATE_NAME = {'JAMMU & KASHMIR': 'Jammu & Kashmir', 'LADAKH': 'Ladakh', 'HIMACHAL PRADESH': 'Himachal Pradesh',
              'UTTARAKHAND': 'Uttarakhand', 'SIKKIM': 'Sikkim', 'ARUNACHAL PRADESH': 'Arunachal Pradesh',
              'MEGHALAYA': 'Meghalaya', 'NAGALAND': 'Nagaland', 'MANIPUR': 'Manipur', 'MIZORAM': 'Mizoram',
              'TRIPURA': 'Tripura', 'WEST BENGAL': 'West Bengal (hills)', 'ASSAM': 'Assam (hills)'}
# Pakistan-administered districts shown on the official map: kept on the map, no data
NODATA = {'Mirpur', 'Muzaffarabad'}

BBOX = (71.0, 21.6, 97.6, 37.3)          # lon/lat window
LAT0 = 29.5
K = math.cos(math.radians(LAT0))
W = 1000.0
SX = W / ((BBOX[2] - BBOX[0]) * K)
H = round((BBOX[3] - BBOX[1]) * SX, 1)


def proj(lon, lat):
    return ((lon - BBOX[0]) * K * SX, (BBOX[3] - lat) * SX)


def path(geom):
    out = []
    polys = [geom] if geom.geom_type == 'Polygon' else list(getattr(geom, 'geoms', []))
    for p in polys:
        if p.geom_type != 'Polygon' or p.is_empty:
            continue
        for ring in [p.exterior] + list(p.interiors):
            pts = [proj(x, y) for x, y in ring.coords]
            if len(pts) < 4:
                continue
            s, last = [], None
            for x, y in pts:
                q = (round(x, 1), round(y, 1))
                if q != last:
                    s.append('%g %g' % q)
                    last = q
            if len(s) >= 3:
                out.append('M' + 'L'.join(s) + 'Z')
    return ''.join(out)


def main():
    lgd = json.load(open(os.path.join(G, 'LGD_Districts_full.geojson')))
    win = box(*BBOX)
    districts, ctx_india, states = {}, [], {}
    for f in lgd['features']:
        p = f['properties']
        st, nm = p['stname'], p['dtname'].strip()
        g = shape(f['geometry']).buffer(0)
        inside = st in FULL or (st in PART and nm.lower() in PART[st])
        if inside:
            gs = g.simplify(0.012, preserve_topology=True)
            c = g.representative_point()
            cx, cy = proj(c.x, c.y)
            key = nm
            districts[key] = {'name': nm, 'state': STATE_NAME[st], 'd': path(gs), 'cx': round(cx, 1),
                              'cy': round(cy, 1), 'area': round(g.area, 4), 'nodata': nm in NODATA,
                              'lgd': p.get('dist_lgd')}
            states.setdefault(STATE_NAME[st], []).append(g)
        elif g.intersects(win):
            ctx_india.append(g)
    india_rest = unary_union(ctx_india).intersection(win).simplify(0.03, preserve_topology=True)
    context = [{'d': path(india_rest), 'cls': 'ctx-in', 'label': ''}]

    nb = [('NPL', None, 'Nepal'), ('BTN', None, 'Bhutan'),
          ('PAK', {'Gilgit-Baltistan', 'Azad Kashmir', 'Khyber Pakhtunkhwa', 'Punjab', 'Islamabad Capital Territory'}, 'Pakistan'),
          ('CHN', {'Tibet Autonomous Region', 'Xinjiang Uyghur Autonomous Region', 'Qinghai Province', 'Sichuan Province', 'Yunnan Province'}, 'China'),
          ('BGD', None, 'Bangladesh'), ('MMR', {'Kachin', 'Saigang', 'Chin', 'Magway', 'Mandalay', 'Rakhine', 'Shan'}, 'Myanmar')]
    for code, keep, label in nb:
        d = json.load(open(os.path.join(G, code + '.geojson')))
        gs = [shape(f['geometry']).buffer(0) for f in d['features']
              if keep is None or f['properties'].get('shapeName') in keep]
        u = unary_union(gs).intersection(win).simplify(0.03, preserve_topology=True)
        if not u.is_empty:
            c = u.representative_point()
            lx, ly = proj(c.x, c.y)
            context.append({'d': path(u), 'cls': 'ctx-nb', 'label': label, 'lx': round(lx), 'ly': round(ly),
                            'code': code})
    st_out = []
    for s, gl in states.items():
        u = unary_union(gl).simplify(0.012, preserve_topology=True)
        c = u.representative_point()
        lx, ly = proj(c.x, c.y)
        st_out.append({'name': s, 'd': path(u), 'lx': round(lx), 'ly': round(ly)})
    out = {'viewBox': '0 0 %g %g' % (W, H), 'w': W, 'h': H, 'districts': districts, 'context': context,
           'states': st_out, 'proj': {'bbox': BBOX, 'lat0': LAT0, 'sx': SX}}
    json.dump(out, open(os.path.join(ROOT, 'data', 'geo.json'), 'w'), separators=(',', ':'))
    print('districts', len(districts), 'bytes', os.path.getsize(os.path.join(ROOT, 'data', 'geo.json')))


if __name__ == '__main__':
    main()
