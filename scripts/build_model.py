#!/usr/bin/env python3
"""Merge all research files into data/model.json (the single spine the page is built from).

Inputs (data/research/):
  actors_*.json      researched actor records (SPEC.md format)
  rf_grove.json      Rainmatter partners' own Grove posts, per state (verbatim quotes)
  money.json         funders, schemes, state CSR
  csr_district.json  MCA district CSR (optional)
  indicators.json    per-district indicators + transnational context (optional)
"""
import json, os, re, glob, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, 'data', 'research')

THEMES = ['Education', 'Health & Nutrition', 'Women & Gender', 'Livelihoods & Rural Dev', 'Agriculture & Horticulture',
          'Forests & Commons', 'Water & Springs', 'Biodiversity & Wildlife', 'Disaster Risk & Glaciers', 'Climate Action',
          'Clean Energy', 'Governance & Rights', 'Skills & Enterprise', 'Tourism & Culture', 'Waste & Circularity']

STATE_FIX = {'Jammu and Kashmir': 'Jammu & Kashmir', 'J&K': 'Jammu & Kashmir', 'West Bengal': 'West Bengal (hills)',
             'Assam': 'Assam (hills)'}

# Grove place names -> LGD district (town/landscape lookup; our mapping, not the partner's)
PLACE = {'Baramulla District': 'Baramulla', 'Srinagar Metropolitan Region': 'Srinagar', 'Jammu Metropolitan Region': 'Jammu',
         'Changthang': 'Leh Ladakh', 'Bir': 'Kangra', 'Dharamshala': 'Kangra', 'Kasauli': 'Solan', 'Kibber village': 'Lahul And Spiti',
         'Lug Valley': 'Kullu', 'Manali': 'Kullu', 'Spiti': 'Lahul And Spiti', 'Theog': 'Shimla', 'Harrawala': 'Dehradun',
         'Maletha, Devprayag': 'Tehri Garhwal', 'Rudraprayag': 'Rudra Prayag', 'Sahastradhara': 'Dehradun',
         'Uttarkashi': 'Uttar Kashi', 'Kalimpong District': 'Kalimpong', 'Neora Valley National Park': 'Kalimpong',
         'Sittong': 'Darjeeling', 'Pakke Tiger Reserve': 'Pakke Kessang', 'Seijosa': 'Pakke Kessang', 'Shillong': 'East Khasi Hills',
         'Leh': 'Leh Ladakh', 'Darjeeling Hills': 'Darjeeling'}


# researched-name -> registry-name where spellings differ
RF_ALIAS = {'Waste Warriors Society': 'Waste Warriors', 'ComMutiny: The Youth Collective': 'ComMutiny',
            'Nature Conservation Foundation: High Altitudes Programme': 'Nature Conservation Foundation',
            'Himalaya Unnati Mission (HUM)': 'Himalaya Unnati Mission', 'WCS India': 'WCS, India',
            'Wildlife Conservation Society India': 'WCS, India', 'TRIF': 'Transform Rural India Foundation (TRIF)',
            'Praja Foundation': 'Praja', 'CSTEP (Center for Study of Science, Technology and Policy)': 'CSTEP',
            'Center for Study of Science, Technology and Policy': 'CSTEP', 'Nature Conservation Foundation (NCF)': 'Nature Conservation Foundation',
            'Ashoka Trust for Research in Ecology and the Environment': 'Ashoka Trust for Research in Ecology and the Environment (ATREE)',
            'ATREE': 'Ashoka Trust for Research in Ecology and the Environment (ATREE)', 'Wetlands International South Asia (WISA)': 'Wetlands International South Asia',
            'Shakti Sustainable Energy Foundation': 'Shakti Foundation', 'Transform Rural India Foundation': 'Transform Rural India Foundation (TRIF)',
            'Sauramandala Foundation (SMF)': 'Sauramandala Foundation', 'PRADAN (Professional Assistance for Development Action)': 'PRADAN'}


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\(.*?\)', '', s)
    s = re.sub(r'\b(the|india|foundation|society|trust)\b', '', s)
    return re.sub(r'[^a-z0-9]', '', s)


def load(name, default=None):
    p = os.path.join(R, name)
    return json.load(open(p)) if os.path.exists(p) else default


def load_root(name):
    p = os.path.join(ROOT, 'data', name)
    return json.load(open(p)) if os.path.exists(p) else None


def main():
    ihr = json.load(open(os.path.join(ROOT, 'data', 'ihr_districts.json')))
    geo = json.load(open(os.path.join(ROOT, 'data', 'geo.json')))
    dist_state = {k: v['state'] for k, v in geo['districts'].items()}
    canon = set(dist_state)
    lower = {d.lower(): d for d in canon}

    # ---------- actors ----------
    actors, bad = {}, []
    st26 = load('status_2026.json', {}) or {}
    srecs = list(st26.get('records', []))
    for f in sorted(glob.glob(os.path.join(R, 'status_dates_*.json'))):  # per-region date checks
        srecs += json.load(open(f)).get('records', [])
    smap = {(r['name'].strip(), r['file']): r for r in srecs}
    streams = [(os.path.basename(f)[7:-5], os.path.basename(f), json.load(open(f)).get('actors', []))
               for f in sorted(glob.glob(os.path.join(R, 'actors_*.json')))]
    streams.append(('status_2026', 'status_2026.json', st26.get('new_projects', [])))
    subtag = {}  # (name, file) -> {subtags, evidence[]}
    for f in sorted(glob.glob(os.path.join(R, 'subtags_*.json'))):  # pass-4 sub-area tags
        x = json.load(open(f))
        for r in x.get('records', []):
            e = subtag.setdefault(norm(RF_ALIAS.get(r['name'].strip(), r['name'].strip())), {'subtags': set(), 'ev': []})
            e['subtags'] |= set(r.get('subtags') or [])
            e['ev'].append({k: r.get(k) for k in ('subtags', 'evidence', 'source', 'as_of', 'districts')})
        streams.append(('subtags', os.path.basename(f), x.get('new_actors', [])))
    for region, fname, recs in streams:
        for a in recs:
            r = smap.get((a['name'].strip(), fname))
            if r and r.get('status'):
                for fld in ('status', 'as_of', 'last_evidence_year', 'closing_date'):
                    if r.get(fld):
                        a[fld] = r[fld]
                a.setdefault('sources', []).append(r['source']) if r.get('source') and r['source'] not in a.get('sources', []) else None
            # programme districts count as the actor's districts
            for pg in a.get('programmes') or []:
                a['districts'] = list(a.get('districts', [])) + [d for d in pg.get('districts', []) if isinstance(d, str)]
            ds = []
            for d in a.get('districts', []):
                c = lower.get(d.strip().lower())
                (ds if c else bad).append(c or (a['name'], d))
            a['districts'] = sorted(set(x for x in ds if isinstance(x, str)))
            a['states'] = sorted({STATE_FIX.get(s, s) for s in a.get('states', [])} | {dist_state[d] for d in a['districts']})
            a['themes'] = [t for t in a.get('themes', []) if t in THEMES]
            for fld, pat in (('cin', r'[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}'), ('darpan_id', r'[A-Z]{2}/\d{4}/\d{7}')):
                mm = re.search(pat, a.get(fld) or '')
                a[fld] = mm.group(0) if mm else 'NF'
            a['name'] = RF_ALIAS.get(a['name'].strip(), a['name'].strip())
            k = norm(a['name'])
            if k in actors:
                b = actors[k]
                for fld in ('districts', 'states', 'themes', 'sources'):
                    b[fld] = sorted(set(b.get(fld, [])) | set(a.get(fld, [])))
                b['subtags'] = sorted(set(b.get('subtags') or []) | set(a.get('subtags') or []))
                for fld in ('programmes', 'grantees'):
                    b[fld] = (b.get(fld) or []) + [x for x in (a.get(fld) or []) if x not in (b.get(fld) or [])]
                if str(a.get('as_of') or '') > str(b.get('as_of') or ''):
                    for fld in ('as_of', 'status', 'last_evidence_year', 'closing_date'):
                        if a.get(fld):
                            b[fld] = a[fld]
                for fld in ('darpan_id', 'cin', 'csr1', 'fcra', 'darpan_src', 'cin_src', 'website', 'founded', 'hq', 'sector', 'kind'):
                    if (not b.get(fld) or b.get(fld) == 'NF') and a.get(fld) and a.get(fld) != 'NF':
                        b[fld] = a[fld]
                if a.get('group') == 'rf':
                    b['group'] = 'rf'
                rank = {'high': 3, 'med': 2, 'low': 1}
                if rank.get(a.get('confidence'), 0) > rank.get(b.get('confidence'), 0):
                    b['confidence'] = a['confidence']
                b['regions'] = sorted(set(b['regions']) | {region})
            else:
                a['regions'] = [region]
                actors[k] = a

    for a in actors.values():
        t = subtag.get(norm(a['name']))
        if t:
            a['subtags'] = sorted(set(a.get('subtags') or []) | t['subtags'])
            a['subtag_ev'] = t['ev']
            if 'Biodiversity & Wildlife' not in a['themes']:
                a['themes'].append('Biodiversity & Wildlife')
        dirs = ('thecsruniverse.com', 'oneindia.com')
        only_dir = a.get('sources') and all(any(d in u for d in dirs) for u in a['sources'])
        if re.match(r'Listed in (NGO directory|the official .* NGO directory)', a.get('what') or '') or (only_dir and a.get('status') != 'active'):
            a['status'] = 'listed'  # registry listing only: presence, not evidence of current work
        elif a.get('status') not in ('active', 'closed', 'unclear'):
            a['status'] = 'undated'  # first-pass record, not date-checked
        for pg in a.get('programmes') or []:
            pg['districts'] = [lower[d.strip().lower()] for d in pg.get('districts', []) if isinstance(d, str) and d.strip().lower() in lower]

    # ---------- Rainmatter partners' own posts (Grove) ----------
    grove = load('rf_grove.json', {'states': {}})
    rfwork = []
    for st, v in grove['states'].items():
        for it in v['items']:
            ds = set()
            for p in it.get('places', []):
                c = lower.get(p.strip().lower()) or PLACE.get(p.strip())
                if c:
                    ds.add(c)
            stn = STATE_FIX.get(st, st)
            if st in ('Assam', 'West Bengal') and not ds:
                continue  # plains work, outside the IHR hill districts
            rfwork.append({'partner': it['partner'], 'state': stn, 'districts': sorted(ds), 'strand': it.get('strand', ''),
                           'what': it.get('what', ''), 'quote': it.get('quote', ''), 'url': it.get('url', ''),
                           'date': it.get('date', ''), 'theme': it.get('theme', ''), 'with': it.get('with', [])})
    # Rainmatter tag comes ONLY from the rainmatter.org/partners registry (Grove registry.json)
    regn = list(grove.get('registry', {}).get('partners', {}))
    reg = {re.sub(r'[^a-z0-9]', '', r.lower()): r for r in regn}
    for r in rfwork:
        r['registry'] = re.sub(r'[^a-z0-9]', '', r['partner'].lower()) in reg
    for a in actors.values():
        hit = reg.get(re.sub(r'[^a-z0-9]', '', a['name'].lower()))
        a['group'] = 'rf' if hit else 'broader'
        if hit:
            a['rfName'] = hit

    # partners named inside Grove posts that have no actor record yet (surfaced, never silently dropped)
    akeys = {norm(a['name']) for a in actors.values()} | {norm(a.get('rfName', '')) for a in actors.values()}
    akeys |= {norm(x) for a in actors.values() for x in re.findall(r'\(([A-Z][A-Za-z&-]{2,})\)', a['name'])}
    named = {}
    for r in rfwork:
        for w in r['with']:
            if (norm(w) and norm(w) not in akeys and not any(len(norm(w)) >= 4 and k.startswith(norm(w)) for k in akeys) and norm(w) != norm(r['partner']) and w[:1].isupper() and '@' not in w
                    and not re.search(r'(?i)communit|pastoralist|entrepreneurs|partner organi|rainmatter|^nitin das|team$|\(state\)|^chief secretary', w)):
                e = named.setdefault(norm(w), {'name': w, 'districts': set(), 'states': set(), 'via': set(), 'urls': set()})
                e['districts'] |= set(r['districts']); e['states'].add(r['state']); e['via'].add(r['partner']); e['urls'].add(r['url'])
    named = [{k: sorted(v) if isinstance(v, set) else v for k, v in e.items()} for e in sorted(named.values(), key=lambda e: e['name'].lower())]

    # ---------- districts ----------
    districts = {d: {'state': dist_state[d], 'actors': [], 'rf': [], 'themes': {}} for d in canon}
    alist = sorted(actors.values(), key=lambda a: a['name'].lower())
    for i, a in enumerate(alist):
        a['id'] = i
        for d in a['districts']:
            districts[d]['actors'].append(i)
            for t in a['themes']:
                districts[d]['themes'][t] = districts[d]['themes'].get(t, 0) + 1
    for j, r in enumerate(rfwork):
        for d in r['districts']:
            districts[d]['rf'].append(j)

    # ---------- indicators / csr / money ----------
    ind = load('indicators.json', {}) or {}
    ind.setdefault('indicators', {})
    extra = {'events': [], 'points': [], 'institutions': [], 'series': [], 'conflict_species': []}
    for f in sorted(glob.glob(os.path.join(R, 'indicators_*.json'))):  # pass-3 topic files
        x = json.load(open(f)); topic = os.path.basename(f)[11:-5]
        for k, v in (x.get('indicators') or {}).items():
            v['topic'] = topic
            ind['indicators'][k] = v
        for part in extra:
            for it in x.get(part) or []:
                it['topic'] = topic
                extra[part].append(it)
    csr = load('csr_district.json', {}) or {}
    money = load('money.json', {}) or {}
    for k, spec in (ind.get('indicators') or {}).items():
        for d, v in (spec.get('values') or {}).items():
            c = lower.get(d.strip().lower())
            if c and isinstance(v, (int, float)):
                districts[c].setdefault('ind', {})[k] = v
            elif not c:
                bad.append(('indicator:' + k, d))
    for d, v in (csr.get('districts') or {}).items():
        c = lower.get(d.strip().lower())
        if c:
            districts[c]['csr'] = v
        else:
            bad.append(('csr', d))
    for f in money.get('funders', []):
        f['districts'] = [lower[d.lower()] for d in f.get('districts', []) if d.lower() in lower]
        f['states'] = [STATE_FIX.get(s, s) for s in f.get('states', [])]
    for s in money.get('schemes', []):
        s['states'] = [STATE_FIX.get(x, x) for x in s.get('states', [])]
    for part in ('funders', 'schemes'):
        for x in money.get(part, []):
            r = smap.get((x.get('name', '').strip(), 'money.json#' + part))
            if r:
                x.update({k: r[k] for k in ('status', 'as_of', 'closing_date', 'source') if r.get(k)})
                x['status_note'] = r.get('note', '')

    SHORT = {'landslide_rank': 'Landslide rank', 'forest_cover_pct': 'Forest cover %', 'st_pct': 'ST population %',
             'stunting_pct': 'Child stunting %', 'mpi_headcount_pct': 'MPI poor %', 'population': 'Population 2011',
             'glof_highrisk_lakes': 'High-risk glacial lakes', 'glof_catA_lakes_sikkim': 'Cat A glacial lakes (Sikkim)',
             'landslide_inventory_state': 'Landslides mapped (NRSC)', 'glacial_lake_inventory_state': 'Glacial lakes in inventory'}
    LENS = ['hwc_human_deaths', 'hwc_human_injuries', 'landslide_rank', 'mpi_headcount_pct', 'stunting_pct', 'forest_cover_pct', 'st_pct',
            # pass-3 topic lenses (shown only if the indicator exists with values)
            'forest_change_km2_2021_23', 'hydro_mw_operational', 'hydro_mw_pipeline', 'disaster_deaths_2013_26',
            'disaster_events_2013_26', 'uk_ghost_villages', 'uk_migrants_permanent', 'tourist_arrivals_latest',
            'mgnrega_exp_cr', 'mgnrega_persondays_lakh', 'jjm_tap_pct', 'pmgsy_km', 'dmf_collection_cr', 'vvp_villages', 'abp_blocks',
            'van_panchayats', 'van_panchayat_area_km2', 'fra_cfr_titles', 'fra_community_titles', 'bmc_count',
            'village_councils', 'cca_count', 'sixth_schedule_adc']
    DIVERGING = {'forest_change_km2_2021_23'}
    ind_meta = {}
    for k, v in (ind.get('indicators') or {}).items():
        if not v.get('values') and not v.get('state_values'):
            continue
        mm = {kk: vv for kk, vv in v.items() if kk not in ('values', 'nf_districts', 'unmatched_source_units', 'st_population')}
        mm['short'] = SHORT.get(k, v.get('short') or v.get('label'))
        mm['lens'] = k in LENS and bool(v.get('values'))
        mm['div'] = k in DIVERGING
        mm['order'] = LENS.index(k) if k in LENS else 99
        mm['n'] = len(v.get('values') or {})
        ind_meta[k] = mm
    model = {'themes': THEMES, 'states': list(dict.fromkeys(dist_state[d] for d in geo['districts'])),
             'actors': alist, 'rfwork': rfwork, 'districts': districts, 'indMeta': ind_meta,
             'transnational': ind.get('transnational', {}), 'extra': extra,
             'landscape': load_root('landscape.json'), 'funders': money.get('funders', []),
             'schemes': money.get('schemes', []), 'namedOnly': named, 'csrState': money.get('csr_state', {}),
             'csrMeta': {k: v for k, v in csr.items() if k != 'districts'},
             'notes': {k: (load(os.path.basename(k)) or {}).get('notes', '') for k in sorted(glob.glob(os.path.join(R, '*.json')))
                       if not k.endswith('rf_grove.json')}}
    model['notes'] = {os.path.basename(k)[:-5]: v for k, v in model['notes'].items()}
    for a in model['actors']:  # fields the page never reads
        for f in ('founded', 'regions', 'last_evidence_year', 'darpan_src_note', 'cin_note'):
            a.pop(f, None)
        for pg in a.get('programmes') or []:
            for f in ('themes', 'source', 'amount', 'districts'):
                pg.pop(f, None)
    for part in ('events', 'points'):
        for x in model['extra'][part]:
            for f in ('district_as_reported', 'seen_via', 'deaths_by_district', 'district_basis', 'lat', 'lon', 'agency', 'river', 'note'):
                x.pop(f, None)
    json.dump(model, open(os.path.join(ROOT, 'data', 'model.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print('actors', len(alist), 'rf posts', len(rfwork), 'districts w/ actors',
          sum(1 for d in districts.values() if d['actors']), '/', len(districts))
    if bad:
        print('UNMATCHED', bad[:40], len(bad))


if __name__ == '__main__':
    main()
