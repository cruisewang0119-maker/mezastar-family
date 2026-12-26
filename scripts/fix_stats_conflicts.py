#!/usr/bin/env python3
"""修掉被 tesseract 批次覆盖的 22 张卡：用 Vision OCR 重算，并同步 stats.json / stats.js。"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vision_stats import run_batch, parse          # 复用 Vision 解析逻辑

ROOT = os.path.expanduser('~/mezastar-family')
JSON = os.path.join(ROOT, 'data/stats.json')
JS = os.path.join(ROOT, 'data/stats.js')
BACKS = os.path.join(ROOT, 'assets/backs')
K = ('hp', 'atk', 'def', 'spa', 'spd', 'spe')

d = json.load(open(JSON))
j = json.loads(open(JS).read().split('=', 1)[1].strip().rstrip(';'))

diff_keys = [k for k in j if j[k] != d.get(k)]
print('diff', len(diff_keys), diff_keys[:8])

paths = [os.path.join(BACKS, k + '.png') for k in diff_keys
         if os.path.exists(os.path.join(BACKS, k + '.png'))]
blocks = run_batch(paths)

fixed, failed = 0, []
for path, toks in blocks.items():
    key = os.path.basename(path)[:-4]
    v = parse(toks)
    if v and len(v) >= 4:                        # 至少 4 项才采用
        d[key] = v
        fixed += 1
    else:
        failed.append(key)

for key in diff_keys:                            # 没重新识别到的，以 stats.json（可能旧）为准
    if key not in d and key in j:
        d[key] = j[key]

json.dump(d, open(JSON, 'w'), ensure_ascii=False)
cards = json.load(open(os.path.join(ROOT, 'data/cards.json')))['cards']
clean = {}
for c in cards:
    v = d.get(c['id']) or {}
    row = {k: v.get(k) for k in K if v.get(k)}
    if row:
        clean[c['id']] = row
open(JS, 'w').write('window.MEZSTATS = ' + json.dumps(clean, ensure_ascii=False) + ';\n')

full6 = sum(1 for v in clean.values() if len(v) == 6)
print(f'fixed {fixed}, failed {len(failed)} {failed[:5]}')
print(f'stats: {len(clean)} 张有数值, 六维齐全 {full6}')
