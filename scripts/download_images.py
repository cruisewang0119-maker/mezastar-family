#!/usr/bin/env python3
"""下载全部 MEZASTAR 官方卡图 → assets/cards/<no>.png + 生成缩略图。"""
import json, os, urllib.request, concurrent.futures, time
from PIL import Image

ROOT = os.path.expanduser('~/mezastar-family')
RAW = os.path.join(ROOT, 'data/cards_raw.json')
OUT = os.path.join(ROOT, 'assets/cards')
THUMB = os.path.join(ROOT, 'assets/thumbs')
os.makedirs(OUT, exist_ok=True)
os.makedirs(THUMB, exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126 Safari/537.36"}

data = json.load(open(RAW))
tasks = []
for cid, block in data.items():
    for c in block['cards']:
        no = c['no'].replace('/', '_')
        tasks.append((no, c['img'], c['back']))

def fetch(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 5000:
        return 'skip'
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:
        b = r.read()
    with open(dest, 'wb') as f:
        f.write(b)
    return 'ok'

def work(t):
    no, img, back = t
    p = os.path.join(OUT, no + '.png')
    try:
        st = fetch(img, p)
        return (no, st)
    except Exception as e:
        return (no, f'ERR {e}')

t0 = time.time()
res = {'ok': 0, 'skip': 0, 'err': 0}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
    for i, (no, st) in enumerate(ex.map(work, tasks)):
        if st.startswith('ERR'):
            res['err'] += 1
            print('ERR', no, st)
        else:
            res[st] += 1
        if i % 50 == 0:
            print(f'{i}/{len(tasks)} {res} {time.time()-t0:.0f}s', flush=True)
print('download done', res, f'{time.time()-t0:.0f}s')

# 缩略图（宽 420px, webp q78）
made = 0
for no, _, _ in tasks:
    src = os.path.join(OUT, no + '.png')
    dst = os.path.join(THUMB, no + '.webp')
    if not os.path.exists(src) or os.path.exists(dst):
        continue
    try:
        im = Image.open(src).convert('RGB')
        ratio = 420 / im.width
        im = im.resize((420, max(1, int(im.height * ratio))), Image.LANCZOS)
        im.save(dst, 'WEBP', quality=78, method=4)
        made += 1
    except Exception as e:
        print('thumb ERR', no, e)
print('thumbs made', made)
