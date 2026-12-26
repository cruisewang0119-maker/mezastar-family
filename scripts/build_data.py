#!/usr/bin/env python3
"""下载卡背（招式面）+ 生成 data/cards.js 供页面使用。"""
import json, os, urllib.request, concurrent.futures, time

ROOT = os.path.expanduser('~/mezastar-family')
RAW = os.path.join(ROOT, 'data/cards_raw.json')
BACK = os.path.join(ROOT, 'assets/backs')
os.makedirs(BACK, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126 Safari/537.36"}

data = json.load(open(RAW))
SET_ORDER = ['13', '12', '11', '10', '9', '8', '7', '2', '6']
SET_META = {}

def fetch(t):
    key, url, dest = t
    if os.path.exists(dest) and os.path.getsize(dest) > 3000:
        return 'skip'
    try:
        req = urllib.request.Request(url, headers=UA)
        b = urllib.request.urlopen(req, timeout=40).read()
        open(dest, 'wb').write(b)
        return 'ok'
    except Exception as e:
        return f'ERR {e}'

tasks = []
cards = []
for sid in SET_ORDER:
    block = data.get(sid)
    if not block:
        continue
    title = block['title']
    SET_META[sid] = title
    for c in block['cards']:
        key = f"{sid}__{c['no'].replace('/', '_')}"
        tasks.append((key, c['back'], os.path.join(BACK, key + '.png')))
        cards.append({
            'id': key,
            'no': c['no'],
            'name': c['name'],
            'set': sid,
            'setTitle': title,
            'thumb': f"assets/thumbs/{c['no'].replace('/', '_')}.webp",
            'full': f"assets/cards/{c['no'].replace('/', '_')}.png",
            'back': f"assets/backs/{key}.png",
        })

t0 = time.time()
res = {'ok': 0, 'skip': 0, 'err': 0}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
    for i, st in enumerate(ex.map(fetch, tasks)):
        if st.startswith('ERR'):
            res['err'] += 1
        else:
            res[st] += 1
print('backs', res, f'{time.time()-t0:.0f}s')

out = {'sets': SET_META, 'cards': cards}
open(os.path.join(ROOT, 'data/cards.json'), 'w').write(json.dumps(out, ensure_ascii=False, indent=1))
with open(os.path.join(ROOT, 'data/cards.js'), 'w') as f:
    f.write('window.MEZASTAR = ' + json.dumps(out, ensure_ascii=False) + ';\n')
print('cards total', len(cards))
