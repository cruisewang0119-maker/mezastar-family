#!/usr/bin/env python3
"""用 macOS Vision OCR 从卡背读六维数值（HP/攻擊/防禦/特攻/特防/速度）。

流程：swift 二进制批量 OCR → 按 y 从上到下排序 → 找到标签（HP/攻擊/…）→ 取它正下方最近的数字。
Vision 的优势：描边字体+彩色底也能读；tesseract 在同一张图上是完全读不出来的。
"""
import os, re, json, glob, subprocess, sys

ROOT = os.path.expanduser('~/mezastar-family')
BIN = os.path.join(ROOT, 'scripts/vision_ocr')
BACKS = os.path.join(ROOT, 'assets/backs')
OUT = os.path.join(ROOT, 'data/stats.json')
LABELS = {'HP': 'hp', '攻擊': 'atk', '防禦': 'def', '特攻': 'spa', '特防': 'spd', '速度': 'spe'}

def run_batch(paths):
    r = subprocess.run([BIN, *paths], capture_output=True, text=True, timeout=600)
    blocks, cur = {}, None
    for line in r.stdout.splitlines():
        if line.startswith('FILE '):
            cur = line[5:].strip(); blocks[cur] = []
        elif line.startswith('ERR ') or cur is None:
            continue
        else:
            parts = line.split('\t')
            if len(parts) >= 5:
                try:
                    x, y, w, h = map(float, parts[:4])
                except ValueError:
                    continue
                blocks[cur].append({'x': x, 'y': y, 'w': w, 'h': h, 't': '\t'.join(parts[4:])})
    return blocks

def clean_num(t):
    t = t.replace(' ', '')
    if not re.fullmatch(r'\d{1,4}', t):     # 允许个位数：低星卡的速度可能是 9
        return None
    if len(t) == 4:            # 偶发：把邻近的杂边也认成数字，取后三位
        t = t[-3:]
    n = int(t)
    return n if 1 <= n <= 400 else None

def parse(tokens, min_x=0.60):
    """几何为主、标签为辅：面板里数字的排列永远是
       第1行 HP / 第2行 攻擊+防禦 / 第3行 特攻+特防 / 第4行 速度。
    标签经常识别不全（比如 HP 丢失），所以以位置为准。
    min_x: 只统计 x 大于它的数字（整卡图用 0.6 排除左半边的说明文字；裁出的面板图用 0）。"""
    labels = {LABELS[tk['t'].strip()]: tk for tk in tokens if tk['t'].strip() in LABELS}
    nums = [tk for tk in tokens
            if re.fullmatch(r'\d{1,4}', tk['t'].replace(' ', '')) and tk['x'] > min_x]
    out = {}
    if len(nums) >= 4:
        nums.sort(key=lambda t: -t['y'])
        rows = []
        for n in nums:
            if rows and abs(rows[-1][0]['y'] - n['y']) < 0.035:
                rows[-1].append(n)
            else:
                rows.append([n])
        rows = [sorted(r, key=lambda t: t['x']) for r in rows]
        if len(rows) >= 4:
            out['hp'] = clean_num(rows[0][0]['t'])
            if len(rows[1]) >= 2:
                out['atk'] = clean_num(rows[1][0]['t']); out['def'] = clean_num(rows[1][1]['t'])
            if len(rows[2]) >= 2:
                out['spa'] = clean_num(rows[2][0]['t']); out['spd'] = clean_num(rows[2][1]['t'])
            out['spe'] = clean_num(rows[3][0]['t'])
    # 标签法兜底：哪个键还缺，就用标签正下方的数字补
    for key, lb in labels.items():
        if out.get(key):
            continue
        best = None
        for nm in nums:
            dy = lb['y'] - nm['y']
            if dy <= 0 or dy > 0.12:
                continue
            d = dy + abs((lb['x'] + lb['w'] / 2) - (nm['x'] + nm['w'] / 2))
            if best is None or d < best[0]:
                best = (d, nm)
        if best:
            v = clean_num(best[1]['t'])
            if v is not None:
                out[key] = v
    return out

if __name__ == '__main__':
    files = sorted(glob.glob(os.path.join(BACKS, '*.png')))
    if len(sys.argv) > 1:
        files = files[:int(sys.argv[1])]
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}
    todo = [f for f in files if not all((res.get(os.path.basename(f)[:-4]) or {}).get(k) for k in LABELS.values())]
    print('todo', len(todo), 'of', len(files), flush=True)
    B = 25
    for i in range(0, len(todo), B):
        batch = todo[i:i+B]
        blocks = run_batch(batch)
        for path, toks in blocks.items():
            key = os.path.basename(path)[:-4]
            res[key] = parse(toks)
        if i % 100 == 0:
            json.dump(res, open(OUT, 'w'), ensure_ascii=False)
            print(i, len(res), flush=True)
    json.dump(res, open(OUT, 'w'), ensure_ascii=False)
    full = sum(1 for v in res.values() if all(v.get(k) for k in LABELS.values()))
    print(f'done: full6 {full}/{len(res)}')
