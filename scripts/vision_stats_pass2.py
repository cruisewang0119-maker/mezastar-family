#!/usr/bin/env python3
"""第二遍 OCR：对六维不全的卡，把右侧数值面板裁出来放大 2 倍再读一遍。

为什么：整卡直读时描边小字偶尔漏项/读串（例如把 攻擊 95 当成 防禦）。
裁出面板再 2x 放大后，macOS Vision 能把六个数字全读对。
"""
import os, sys, json, subprocess
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vision_stats import run_batch, parse, LABELS, clean_num

ROOT = os.path.expanduser('~/mezastar-family')
BACKS = os.path.join(ROOT, 'assets/backs')
TMP = os.path.join(ROOT, 'data/_panel2x')
JSON_PATH = os.path.join(ROOT, 'data/stats.json')
JS_PATH = os.path.join(ROOT, 'data/stats.js')
KEYS = tuple(LABELS.values())
os.makedirs(TMP, exist_ok=True)

def main():
    stats = json.load(open(JSON_PATH))
    todo = [k for k, v in stats.items() if not all(v.get(x) for x in KEYS)]
    print('缺项卡:', len(todo))

    crops = {}
    for key in todo:
        src = os.path.join(BACKS, key + '.png')
        if not os.path.exists(src):
            continue
        im = Image.open(src)
        w, h = im.size
        c = im.crop((int(w * 0.60), int(h * 0.25), int(w * 0.95), int(h * 0.80)))
        c = c.resize((c.width * 2, c.height * 2), Image.LANCZOS)
        out = os.path.join(TMP, key + '.png')
        c.save(out)
        crops[out] = key

    blocks = run_batch(list(crops))
    fixed = improved = 0
    for path, toks in blocks.items():
        key = crops[path]
        got = parse(toks, min_x=0.0)   # 面板裁图：数字的 x 在 0.2~0.5，不能用整卡图的 0.6 阈值
        if not got:
            continue
        merged = dict(stats.get(key) or {})
        for k, v in got.items():
            if v is not None:
                merged[k] = v
        if merged != (stats.get(key) or {}):
            if all(merged.get(x) for x in KEYS):
                fixed += 1
            else:
                improved += 1
            stats[key] = merged

    json.dump(stats, open(JSON_PATH, 'w'), ensure_ascii=False)
    cards = json.load(open(os.path.join(ROOT, 'data/cards.json')))['cards']
    clean = {}
    for c in cards:
        v = stats.get(c['id']) or {}
        row = {k: v.get(k) for k in ('hp', 'atk', 'def', 'spa', 'spd', 'spe') if v.get(k)}
        if row:
            clean[c['id']] = row
    open(JS_PATH, 'w').write('window.MEZSTATS = ' + json.dumps(clean, ensure_ascii=False) + ';\n')
    full6 = sum(1 for v in stats.values() if all(v.get(x) for x in KEYS))
    print(f'补全 {fixed} 张，其他改进 {improved} 张 → 六维齐全 {full6}/{len(stats)}')

if __name__ == '__main__':
    main()
