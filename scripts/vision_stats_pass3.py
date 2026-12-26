#!/usr/bin/env python3
"""第三遍补数值：对二遍后仍缺项的 28 张卡，用 3 倍放大（+ 灰度增强）再读一次。

二遍是 2 倍 + 整块面板；有些小字卡（低星/小体型宝可梦）数值更小，要再放一档。
只补「缺的项」，已有的值不覆盖（避免把已经读对的值改坏）。
"""
import os, sys, json
from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vision_stats import run_batch, parse, LABELS

ROOT = os.path.expanduser('~/mezastar-family')
BACKS = os.path.join(ROOT, 'assets/backs')
TMP = os.path.join(ROOT, 'data/_panel3x')
JSON_PATH = os.path.join(ROOT, 'data/stats.json')
KEYS = tuple(LABELS.values())
os.makedirs(TMP, exist_ok=True)


def crop_panel(key, scale=3, gray=False):
    src = os.path.join(BACKS, key + '.png')
    if not os.path.exists(src):
        return None
    im = Image.open(src)
    w, h = im.size
    c = im.crop((int(w * 0.60), int(h * 0.22), int(w * 0.96), int(h * 0.82)))
    if gray:
        c = ImageOps.autocontrast(c.convert('L')).convert('RGB')
    c = c.resize((int(c.width * scale), int(c.height * scale)), Image.LANCZOS)
    out = os.path.join(TMP, f'{key}_{scale}x{"g" if gray else ""}.png')
    c.save(out)
    return out


def main():
    stats = json.load(open(JSON_PATH))
    todo = [k for k, v in stats.items() if not all(v.get(x) for x in KEYS)]
    print('缺项卡:', len(todo), flush=True)

    for scale, gray in ((3, False), (4, True)):
        paths, keys = [], {}
        for key in todo:
            p = crop_panel(key, scale, gray)
            if p:
                paths.append(p); keys[p] = key
        blocks = run_batch(paths)
        for path, toks in blocks.items():
            key = keys[path]
            got = parse(toks, min_x=0.0)
            cur = stats.get(key) or {}
            added = 0
            for k, v in got.items():
                if v is not None and not cur.get(k):      # 只补缺的
                    cur[k] = v; added += 1
            if added:
                stats[key] = cur
                print(f'  {key} +{added} → {cur}', flush=True)
        todo = [k for k, v in stats.items() if not all(v.get(x) for x in KEYS)]
        print(f'{scale}x{"(灰度)" if gray else ""} 后仍缺项: {len(todo)}', flush=True)

    json.dump(stats, open(JSON_PATH, 'w'), ensure_ascii=False)
    cards = json.load(open(os.path.join(ROOT, 'data/cards.json')))['cards']
    clean = {}
    for c in cards:
        v = stats.get(c['id']) or {}
        row = {k: v.get(k) for k in ('hp', 'atk', 'def', 'spa', 'spd', 'spe') if v.get(k)}
        if row:
            clean[c['id']] = row
    open(os.path.join(ROOT, 'data/stats.js'), 'w').write(
        'window.MEZSTATS = ' + json.dumps(clean, ensure_ascii=False) + ';\n')
    full6 = sum(1 for v in stats.values() if all(v.get(x) for x in KEYS))
    print(f'六维齐全 {full6}/{len(stats)}  (≈{full6/len(stats)*100:.0f}%)')
    if todo:
        print('仍缺:', [f"{k}:{','.join(x for x in KEYS if not (stats.get(k) or {}).get(x))}" for k in todo])


if __name__ == '__main__':
    main()
