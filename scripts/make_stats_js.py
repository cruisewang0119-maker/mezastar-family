#!/usr/bin/env python3
"""data/stats.json → data/stats.js（window.MEZSTATS = {卡id: {hp,atk,def,spa,spd,spe}}）"""
import json, os

ROOT = os.path.expanduser('~/mezastar-family')
st = json.load(open(os.path.join(ROOT, 'data/stats.json')))
cards = json.load(open(os.path.join(ROOT, 'data/cards.json')))['cards']
ids = {c['id'] for c in cards}

clean, miss = {}, []
for cid in ids:
    v = st.get(cid) or {}
    row = {k: v.get(k) for k in ('hp', 'atk', 'def', 'spa', 'spd', 'spe') if v.get(k)}
    if row:
        clean[cid] = row
    else:
        miss.append(cid)

with open(os.path.join(ROOT, 'data/stats.js'), 'w') as f:
    f.write('window.MEZSTATS = ' + json.dumps(clean, ensure_ascii=False) + ';\n')

full6 = sum(1 for v in clean.values() if len(v) == 6)
print(f'stats.js: {len(clean)}/{len(ids)} 张有数值（其中六维齐全 {full6} 张），无数据 {len(miss)} 张')
