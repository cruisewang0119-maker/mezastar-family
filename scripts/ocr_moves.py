#!/usr/bin/env python3
"""从卡背 OCR 出每张卡的招式名（卡背左侧中段），输出 data/moves.json。

卡背版面（Vision 归一化坐标 0~1，y 从下往上）：
  y≈0.71  宝可梦名（含「超級明星？」前缀）  → 排除
  y≈0.55  招式名（x≈0.38）                 → 目标
  y≈0.66~0.27 右侧六维数值/标签             → 排除（x>0.6）
"""
import os, json, subprocess, sys, re

ROOT = os.path.expanduser('~/mezastar-family')
BIN = os.path.join(ROOT, 'scripts/vision_ocr')
BACKS = os.path.join(ROOT, 'assets/backs')
OUT = os.path.join(ROOT, 'data/moves.json')

LABELS = {'HP', '攻掔', '攻擊', '防禦', '特攻', '特防', '速度'}
CJK = re.compile(r'[\u4e00-\u9fff]{2,10}')

def main():
    cards = [c for c in json.load(open(os.path.join(ROOT, 'data/cards.json')))['cards']
             if not c.get('hidden')]
    paths = [os.path.join(BACKS, c['id'] + '.png') for c in cards]
    paths = [p for p in paths if os.path.exists(p)]
    out = {}
    B = 10
    for i in range(0, len(paths), B):
        batch = paths[i:i + B]
        r = subprocess.run([BIN, *batch], capture_output=True, text=True, timeout=1800)
        cur = None
        for line in r.stdout.splitlines():
            if line.startswith('FILE '):
                cur = os.path.basename(line[5:].strip())[:-4]
                out.setdefault(cur, [])
                continue
            if cur is None or line.startswith('ERR '):
                continue
            parts = line.split('\t')
            if len(parts) < 5:
                continue
            try:
                x, y = float(parts[0]), float(parts[1])
            except ValueError:
                continue
            text = parts[-1].strip()
            if not CJK.fullmatch(text) or text in LABELS:
                continue
            if x > 0.62 or not (0.28 <= y <= 0.68):    # 右侧数值面板 / 上下其他行
                continue
            if text not in out[cur]:
                out[cur].append(text)
        print(f'{min(i+B,len(paths))}/{len(paths)}', flush=True)
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=0)
    got = sum(1 for v in out.values() if v)
    print(f'读到招式名的卡: {got}/{len(cards)}')
    from collections import Counter
    c = Counter(m for v in out.values() for m in v)
    print('不同招式数:', len(c), '| 最常见:', c.most_common(8))

if __name__ == '__main__':
    main()
