#!/usr/bin/env python3
"""Build index.html: merge research -> data/model.json, then inline model + geometry into template.html.
Usage: python3 build.py   (run scripts/make_geo.py first if geo/ changed)"""
import json, os, subprocess, sys, datetime
ROOT = os.path.dirname(os.path.abspath(__file__))
subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'scripts', 'build_model.py')], check=True)
m = json.load(open(os.path.join(ROOT, 'data', 'model.json')))
m['built'] = datetime.date.today().isoformat()
g = json.load(open(os.path.join(ROOT, 'data', 'geo.json')))
js = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
t = open(os.path.join(ROOT, 'template.html')).read()
t = t.replace('/*MODEL*/null', js(m)).replace('/*GEO*/null', js(g))
open(os.path.join(ROOT, 'index.html'), 'w').write(t)
print('index.html', round(os.path.getsize(os.path.join(ROOT, 'index.html')) / 1024), 'KB')
