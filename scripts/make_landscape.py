#!/usr/bin/env python3
"""Build data/landscape.json: landscape units (river basins, protected areas, transboundary landscapes)
drawn in the same SVG space as data/geo.json, with the share of each IHR district inside each unit.

Raw inputs (all under geo/landscape/, gitignored; each download in its own directory):
  hybas08/hybas_as_lev08_v1c.shp   HydroSHEDS HydroBASINS v1c Asia, level 8 (HYBAS_LEVEL)
      https://data.hydrosheds.org/file/hydrobasins/standard/hybas_as_lev08_v1c.zip
  icimod_basin/basin_level3.geojson  ICIMOD HKH basin layer (L1/L2/L3 names), used only to cross-check names
      https://geoapps.icimod.org/icimodarcgis/rest/services/HKH/Basin/MapServer/2/query?where=1%3D1&outFields=*&f=geojson&outSR=4326&maxAllowableOffset=0.003
  icimod_tbl/kailash.geojson         ICIMOD Kailash Sacred Landscape boundary
      .../Landscape/Kailash/MapServer/0/query?...(same params)
  icimod_tbl/kangchenjunga.geojson   ICIMOD Kangchenjunga Landscape boundary
      .../Landscape/Kangchenjunga/MapServer/1/query?...(same params)
  osm_<zone>/<zone>-latest-free.gpkg  Geofabrik OSM extracts (ODbL), zones northern, north-eastern, eastern
      https://download.geofabrik.de/asia/india/<zone>/<zone>-latest-free.gpkg.zip  (unzip in place)
  geo/LGD_Districts_full.geojson     same district layer as make_geo.py

Run:  python3 -I scripts/make_landscape.py
Needs only shapely 2 (shapefile and GeoPackage are read with the stdlib, see shpread.py).
"""
import glob, json, math, os, re, sqlite3, struct, sys
from shapely import wkb
from shapely.geometry import shape, box, Point
from shapely.ops import unary_union, transform
from shapely.strtree import STRtree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shpread                                   # noqa: E402
from make_geo import proj, path, BBOX, FULL, PART  # noqa: E402  (same projection + IHR filter)

ROOT = os.path.dirname(HERE)
G = os.path.join(ROOT, 'geo')
L = os.path.join(G, 'landscape')
WIN = box(*BBOX)

# ---------------------------------------------------------------------------------------------
# River basins. Each named basin = all HydroBASINS level-8 units upstream of (and including) the unit
# containing the outlet point. Nested basins are made exclusive: a unit belongs to the smallest named
# catchment that contains it, so e.g. "Sutlej" excludes nothing but "Brahmaputra (other)" excludes Teesta.
# Outlet points are cut points at named dams / barrages / gauge towns on that river; the river name is
# cross-checked against the ICIMOD HKH basin layer (L3/L2 name with the largest overlap) where it covers.
# 'residual': True means the unit only keeps what no other named basin took.
OUTLETS = [
    # id, name, lon, lat, cut point, residual
    ('indus-upper', 'Upper Indus (incl. Shyok, Zanskar)', 72.69, 34.09, 'Tarbela dam', False),
    ('jhelum', 'Jhelum', 73.64, 33.14, 'Mangla dam', False),
    ('chenab', 'Chenab', 74.46, 32.67, 'Marala headworks', False),
    ('ravi', 'Ravi', 75.60, 32.37, 'Madhopur headworks', False),
    ('beas', 'Beas', 75.95, 31.97, 'Pong dam', False),
    ('sutlej', 'Sutlej', 76.51, 30.98, 'Ropar headworks', False),
    ('yamuna', 'Yamuna (incl. Tons)', 77.58, 30.33, 'Hathnikund barrage', False),
    ('ganga-upper', 'Upper Ganga (Bhagirathi, Alaknanda)', 78.17, 29.95, 'Haridwar', False),
    ('ramganga', 'Ramganga', 78.77, 29.52, 'Kalagarh dam', False),
    ('sharda', 'Sharda (Kali, Mahakali)', 80.10, 29.00, 'Banbasa barrage', False),
    ('karnali', 'Karnali (Ghaghara)', 81.27, 28.64, 'Chisapani', False),
    ('gandaki', 'Gandaki', 83.95, 27.43, 'Valmikinagar barrage', False),
    ('kosi', 'Kosi', 87.16, 26.87, 'Chatara', False),
    ('mahananda', 'Mahananda (incl. Balason, Mechi)', 87.88, 26.10, 'Kishanganj district, Bihar', False),
    ('teesta', 'Teesta', 88.476, 26.904, 'Sevoke (Coronation bridge)', False),
    ('manas', 'Manas', 90.95, 26.78, 'Mathanguri', False),
    ('kameng', 'Kameng (Jia Bharali)', 92.65, 27.01, 'Bhalukpong', False),
    ('subansiri', 'Subansiri', 94.25, 27.52, 'Gerukamukh', False),
    ('siang', 'Siang (Yarlung Tsangpo)', 95.33, 28.06, 'Pasighat', False),
    ('dibang', 'Dibang', 95.72, 28.23, 'above the Dibang-Lohit-Siang confluence', False),
    ('lohit', 'Lohit', 95.86, 27.84, 'below Tezu (Namsai district)', False),
    ('barak', 'Barak', 92.40, 24.88, 'Badarpur', False),
    ('brahmaputra-other', 'Brahmaputra, other tributaries', 89.98, 26.02, 'Dhubri', True),
    ('ganga-other', 'Ganga, other tributaries', 87.93, 24.80, 'Farakka', True),
]
RESIDUAL_MAINBAS_NAMES = {}   # filled at runtime from anchor points below (MAIN_BAS id -> name)
MAINBAS_ANCHORS = [
    # residual units with no named outlet are grouped by HydroBASINS MAIN_BAS (whole river system);
    # an anchor point inside the system gives the group its name
    ('indus-other', 'Indus system, other tributaries (Tawi, Ujh)', 68.9, 27.7),  # Indus at Sukkur
    ('meghna-other', 'Meghna, other tributaries (Surma, Gumti)', 91.3, 24.0),  # GBM system, outside the above
    ('tripura-coastal', 'Gumti, Muhuri and Feni (south Tripura)', 91.28, 23.17),
    ('tripura-coastal', 'Gumti, Muhuri and Feni (south Tripura)', 91.63, 23.11),
    ('ghaggar', 'Ghaggar', 76.94, 30.34),
    ('chindwin', 'Chindwin (Irrawaddy)', 94.6, 24.6),
    ('kaladan', 'Kaladan', 92.95, 22.4),
    ('karnaphuli', 'Karnaphuli', 92.35, 22.75),
]
HYBAS_LEVEL = 8
BASIN_SIMPLIFY = 0.02     # degrees (about 0.75 SVG px at this scale)
PA_SIMPLIFY = 0.006
PA_MIN_KM2 = 20.0
MIN_SHARE = 0.01

R = 6371.0088


def km2(g):
    """Area in km2 via sinusoidal (equal-area) projection."""
    return transform(lambda x, y: (R * math.radians(x) * math.cos(math.radians(y)), R * math.radians(y)), g).area


def label_pt(g):
    c = g.representative_point()
    if g.geom_type == 'MultiPolygon':   # label the largest part
        c = max(g.geoms, key=lambda p: p.area).representative_point()
    x, y = proj(c.x, c.y)
    return round(x, 1), round(y, 1)


def load_districts():
    lgd = json.load(open(os.path.join(G, 'LGD_Districts_full.geojson')))
    out = []
    for f in lgd['features']:
        p = f['properties']
        st, nm = p['stname'], p['dtname'].strip()
        if st in FULL or (st in PART and nm.lower() in PART[st]):
            g = shape(f['geometry']).buffer(0)
            out.append((nm, g, km2(g)))
    return out


def shares(g, districts, dtree):
    res = []
    for k in dtree.query(g, predicate='intersects'):
        nm, dg, da = districts[k]
        s = km2(dg.intersection(g)) / da
        if s >= MIN_SHARE:
            res.append({'name': nm, 'share': round(s, 2)})
    return sorted(res, key=lambda r: -r['share'])


def unit(id_, name, kind, g, districts, dtree, source, simplify, **extra):
    gs = g.simplify(simplify, preserve_topology=True)
    lx, ly = label_pt(g)
    u = {'id': id_, 'name': name, 'kind': kind, 'd': path(gs), 'lx': lx, 'ly': ly,
         'area_km2': round(km2(g)), 'districts': shares(g, districts, dtree), 'source': source}
    u.update(extra)
    return u


# ---------------------------------------------------------------- basins
def build_basins(districts, dtree, ihr):
    U = {}
    for p, g in shpread.read(os.path.join(L, 'hybas%02d' % HYBAS_LEVEL, 'hybas_as_lev%02d_v1c.shp' % HYBAS_LEVEL), (60, 15, 105, 42)):
        U[p['HYBAS_ID']] = (p, g)
    ids = list(U)
    tree = STRtree([U[i][1] for i in ids])
    upstream = {}
    for i, (p, _) in U.items():
        upstream.setdefault(p['NEXT_DOWN'], []).append(i)

    def at(x, y):
        hits = tree.query(Point(x, y), predicate='intersects')
        if not len(hits):
            raise SystemExit('outlet point outside HydroBASINS: %s %s' % (x, y))
        return ids[hits[0]]

    def catchment(i):
        out, st = set(), [i]
        while st:
            j = st.pop()
            out.add(j)
            st += upstream.get(j, [])
        return out

    cats = []
    for oid, name, x, y, cut, resid in OUTLETS:
        o = at(x, y)
        cats.append((oid, name, cut, resid, catchment(o), U[o][0]['UP_AREA']))
    owner = {}
    for oid, name, cut, resid, c, up in sorted(cats, key=lambda t: -t[5]):   # small catchments overwrite
        for j in c:
            owner[j] = oid
    # units touching the IHR that no outlet claimed: group by MAIN_BAS anchor, else drop with a note
    anchors = {U[at(x, y)][0]['MAIN_BAS']: (aid, nm) for aid, nm, x, y in MAINBAS_ANCHORS}
    ihr_units = {ids[k] for k in tree.query(ihr, predicate='intersects')}
    extra_names, unassigned = {}, []
    for j in ihr_units:
        if j in owner:
            continue
        p = U[j][0]
        if p['ENDO'] and U[j][1].centroid.x < 80.5:
            owner[j] = 'ladakh-endorheic'
            extra_names['ladakh-endorheic'] = 'Changthang and Aksai Chin closed basins (endorheic)'
        elif p['MAIN_BAS'] in anchors:
            aid, nm = anchors[p['MAIN_BAS']]
            owner[j] = aid
            extra_names[aid] = nm
        else:
            unassigned.append(j)
            print('unassigned', j, p['MAIN_BAS'], p['ENDO'], round(U[j][1].centroid.x, 2), round(U[j][1].centroid.y, 2), p['SUB_AREA'], file=sys.stderr)
    # second pass: other units of a MAIN_BAS anchor group or the endorheic group touching the window stay
    # limited to units touching the IHR (keeps residual groups from sprawling over the plains)
    icimod = json.load(open(os.path.join(L, 'icimod_basin', 'basin_level3.geojson')))
    ic = [(f['properties'], shape(f['geometry']).buffer(0)) for f in icimod['features']]
    names = {oid: (name, cut, resid) for oid, name, x, y, cut, resid in OUTLETS}
    for aid, nm in extra_names.items():
        names[aid] = (nm, 'HydroBASINS MAIN_BAS system', True)
    out, notes = [], []
    for oid, (name, cut, resid) in names.items():
        mem = [j for j, o in owner.items() if o == oid]
        if resid:   # residual groups: keep only units that touch the IHR
            mem = [j for j in mem if j in ihr_units]
        if not mem:
            continue
        g = unary_union([U[j][1] for j in mem]).buffer(0)
        g = g.intersection(WIN)
        if g.is_empty or not g.intersects(ihr):
            continue
        # ICIMOD cross-check: name of the L3 (and L2) polygon with the largest overlap
        best, ba = None, 0
        for p, ig in ic:
            if ig.intersects(g):
                a = ig.intersection(g).area
                if a > ba:
                    best, ba = p, a
        cover = round(ba / g.area, 2) if best else 0
        icn = 'NF' if best is None or cover < 0.1 else ('%s / %s / %s' % (best['L1_Name'], best['L2_Name'].strip(),
                                                          best['L3_Name'].strip()))
        src = ('HydroSHEDS HydroBASINS v1c level %d, units upstream of %s; dissolved' % (HYBAS_LEVEL, cut)) if not resid else \
              ('HydroSHEDS HydroBASINS v1c level %d, residual units touching the IHR (%s)' % (HYBAS_LEVEL, cut))
        u = unit('basin-' + oid, name, 'basin', g, districts, dtree, src, BASIN_SIMPLIFY,
                 icimod_name=icn, icimod_overlap=cover, residual=bool(resid))
        if not u['districts']:   # touches the IHR edge only (e.g. Nepal basins): context, not a unit
            notes.append('Dropped basin with no IHR district share >= %g: %s.' % (MIN_SHARE, name))
            continue
        out.append(u)
    if unassigned:
        notes.append('%d HydroBASINS level-8 units touching the IHR were not assigned to a named basin.'
                     % len(unassigned))
    return out, notes


# ---------------------------------------------------------------- protected areas (OSM via Geofabrik)
def gpkg_geom(blob):
    # GeoPackage binary header: 'GP', version, flags, srs_id, envelope (size from flags), then WKB
    flags = blob[3]
    env = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 7]
    return wkb.loads(bytes(blob[8 + env:]))


PA_DESIG = [  # derived from the OSM name, in priority order
    ('Tiger Reserve', r'tiger reserve'), ('National Park', r'national park'),
    ('Wildlife Sanctuary', r'(wild ?life|wild life|bird|elephant) sanctuary|sanctuary'),
    ('Biosphere Reserve', r'biosphere'), ('Community Reserve', r'community reserve'),
    ('Conservation Reserve', r'conservation reserve'), ('Elephant Reserve', r'elephant reserve'),
]


def build_pas(districts, dtree, ihr):
    seen, feats = set(), []
    files = sorted(glob.glob(os.path.join(L, 'osm_*', '*.gpkg')))
    for fp in files:
        con = sqlite3.connect('file:%s?mode=ro' % fp, uri=True)
        tables = [r[0] for r in con.execute("select table_name from gpkg_contents")]
        for t in tables:
            if 'landuse' not in t and 'protected' not in t and 'natural' not in t:
                continue
            cols = [r[1] for r in con.execute('pragma table_info("%s")' % t)]
            gcol = con.execute("select column_name from gpkg_geometry_columns where table_name=?", (t,)).fetchone()[0]
            if 'fclass' not in cols:
                continue
            q = 'select osm_id, fclass, name, "%s" from "%s" where fclass in (%s) and name is not null and name<>""' % (
                gcol, t, ','.join("'%s'" % c for c in ('nature_reserve', 'national_park', 'protected_area')))
            for osm_id, fcl, nm, blob in con.execute(q):
                if osm_id in seen:
                    continue
                g = gpkg_geom(blob)
                if g.is_empty or g.geom_type not in ('Polygon', 'MultiPolygon') or not g.intersects(ihr):
                    continue
                seen.add(osm_id)
                feats.append((osm_id, fcl, nm, g.buffer(0)))
        con.close()
    # merge features that share a name (OSM sometimes splits one PA into several ways)
    byname = {}
    for osm_id, fcl, nm, g in feats:
        byname.setdefault(nm.strip(), []).append((osm_id, fcl, g))
    out, dropped = [], 0
    for nm, parts in byname.items():
        g = unary_union([p[2] for p in parts]).buffer(0)
        a = km2(g)
        if a < PA_MIN_KM2:
            dropped += 1
            continue
        desig = 'NF'
        for dname, rx in PA_DESIG:
            if re.search(rx, nm, re.I):
                desig = dname
                break
        fcls = sorted({p[1] for p in parts})
        ids = sorted(p[0] for p in parts)
        slug = re.sub(r'[^a-z0-9]+', '-', nm.lower()).strip('-')
        out.append(unit('pa-' + slug, nm, 'protected_area', g, districts, dtree,
                        'OpenStreetMap (Geofabrik extract), osm_id ' + ','.join(str(i) for i in ids),
                        PA_SIMPLIFY, designation=desig, osm_class='/'.join(fcls)))
    out.sort(key=lambda u: -u['area_km2'])
    return out, dropped, len(feats)


# ---------------------------------------------------------------- transboundary (ICIMOD)
TBL = [
    ('tbl-kailash', 'Kailash Sacred Landscape', 'icimod_tbl/kailash.geojson',
     'ICIMOD geoapps ArcGIS, Landscape/Kailash MapServer layer 0 (Kailash landscape)'),
    ('tbl-kangchenjunga', 'Kangchenjunga Landscape', 'icimod_tbl/kangchenjunga.geojson',
     'ICIMOD geoapps ArcGIS, Landscape/Kangchenjunga MapServer layer 1 (Boundary)'),
]
TBL_NF = ['Far Eastern Himalayan Landscape', 'Hindu Kush Karakoram Pamir Landscape',
          'Everest (Sagarmatha / Qomolangma)']


def build_tbl(districts, dtree):
    out = []
    for id_, nm, fp, src in TBL:
        p = os.path.join(L, fp)
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        g = unary_union([shape(f['geometry']).buffer(0) for f in d['features']]).buffer(0)
        out.append(unit(id_, nm, 'transboundary', g, districts, dtree, src, BASIN_SIMPLIFY))
    return out


def main():
    districts = load_districts()
    dtree = STRtree([d[1] for d in districts])
    ihr = unary_union([d[1] for d in districts]).buffer(0)
    basins, bnotes = build_basins(districts, dtree, ihr)
    pas, dropped, nraw = build_pas(districts, dtree, ihr)
    tbl = build_tbl(districts, dtree)
    meta = {
        'built_by': 'scripts/make_landscape.py',
        'projection': 'same as data/geo.json (make_geo.py proj/path: equirectangular, bbox %s, lat0 29.5, w 1000)' % (BBOX,),
        'sources': [
            {'name': 'HydroSHEDS HydroBASINS v1c, Asia, level 8', 'url': 'https://www.hydrosheds.org/products/hydrobasins',
             'download': 'https://data.hydrosheds.org/file/hydrobasins/standard/hybas_as_lev08_v1c.zip',
             'citation': 'Lehner, B., Grill G. (2013). Global river hydrography and network routing: baseline data and new approaches to study the world\'s large river systems. Hydrological Processes, 27(15): 2171-2186.',
             'licence': 'HydroSHEDS licence (free for non-commercial and commercial use with attribution): https://www.hydrosheds.org/terms-of-use'},
            {'name': 'ICIMOD HKH river basin layer (L1/L2/L3 names), used to cross-check basin names',
             'url': 'https://geoapps.icimod.org/icimodarcgis/rest/services/HKH/Basin/MapServer',
             'licence': 'ICIMOD data, attribution required (rds.icimod.org terms)'},
            {'name': 'ICIMOD transboundary landscape boundaries (Kailash, Kangchenjunga)',
             'url': 'https://geoapps.icimod.org/icimodarcgis/rest/services/Landscape',
             'licence': 'ICIMOD data, attribution required (rds.icimod.org terms)'},
            {'name': 'OpenStreetMap protected areas via Geofabrik India zone extracts (northern, north-eastern, eastern)',
             'url': 'https://download.geofabrik.de/asia/india.html',
             'licence': 'ODbL 1.0, (c) OpenStreetMap contributors: https://www.openstreetmap.org/copyright'},
            {'name': 'District areas: LGD district layer (geo/LGD_Districts_full.geojson), same IHR filter as make_geo.py'},
        ],
        'notes': [
            'Basins: each named basin is the set of HydroBASINS level-8 units upstream of a cut point (dam, barrage or gauge town) on that river, made mutually exclusive (a unit belongs to the smallest named catchment containing it). Cut points are listed in scripts/make_landscape.py OUTLETS. Level-8 units are typically a few hundred to a few thousand km2, so basin edges near a cut point are approximate.',
            'Basin names: river names follow the cut point; icimod_name gives the ICIMOD HKH basin (L1 / L2 / L3) with the largest overlap as an independent cross-check (NF where the unit lies outside the ICIMOD HKH boundary, e.g. Barak, Meghna). icimod_overlap = share of the unit inside that ICIMOD polygon.',
            'Residual basins ("other tributaries") keep only level-8 units that touch the IHR, so they do not sprawl over the plains.',
            'Basin polygons are clipped to the map window %s.' % (BBOX,),
            'Protected areas: OSM features tagged leisure=nature_reserve, boundary=national_park or boundary=protected_area (Geofabrik fclass nature_reserve / national_park / protected_area) with a name, intersecting IHR districts; parts with the same name merged; PAs under %g km2 dropped. Geofabrik free extracts do not carry protect_class / protection_title, so designation is read from the OSM name (NF when the name does not say). OSM coverage of Indian PAs is incomplete and boundaries are community-mapped, not gazette boundaries.' % PA_MIN_KM2,
            'Overpass API was not reachable (overpass-api.de refused this client; kumi.systems and private.coffee mirrors returned database errors; maps.mail.ru timed out), so Geofabrik extracts were used instead.',
            'District shares: area of the district inside the unit divided by district area (sinusoidal equal-area), 2 dp, shares under %g omitted.' % MIN_SHARE,
            'Transboundary landscapes: Kailash and Kangchenjunga from ICIMOD geoapps. NF: %s (no downloadable boundary found on rds.icimod.org or geoapps.icimod.org, 2026-12-14).' % ', '.join(TBL_NF),
        ] + bnotes,
        'counts': {'basins': len(basins), 'protected_areas': len(pas), 'transboundary': len(tbl),
                   'pa_features_read': nraw, 'pa_dropped_under_min_area': dropped},
        'transboundary_nf': TBL_NF,
    }
    out = {'meta': meta, 'basins': basins, 'protected_areas': pas, 'transboundary': tbl}
    fp = os.path.join(ROOT, 'data', 'landscape.json')
    json.dump(out, open(fp, 'w'), separators=(',', ':'), ensure_ascii=False)
    print('basins', len(basins), 'pas', len(pas), '(dropped %d small; read %d)' % (dropped, nraw),
          'tbl', len(tbl), 'bytes', os.path.getsize(fp))


if __name__ == '__main__':
    main()
