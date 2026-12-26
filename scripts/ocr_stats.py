#!/usr/bin/env python3
"""OCR 卡背六维数值（HP/攻擊/防禦/特攻/特防/速度）。

要点（踩过的坑）：
- 卡面是白字带黑描边 + 彩色底 → 先用 p>200 二值化成白字黑底
- 必须给图片加白边（ImageOps.expand 30px），否则 tesseract 什么都不输出
- psm 8（单词）比 7/13 稳
- 两种宽高比：1.779（1005x565 等）和 1.616（960x594），坐标不同 → 按比例分别给框
"""
import os, re, json, glob, subprocess, tempfile, sys
from PIL import Image, ImageOps

ROOT = os.path.expanduser('~/mezastar-family')
BACKS = os.path.join(ROOT, 'assets/backs')
OUT = os.path.join(ROOT, 'data/stats.json')

# 相对坐标（x0,y0,x1,y1），已含少量外扩
BOXES_WIDE = {   # aspect ~1.78
    'hp':  (0.645, 0.315, 0.800, 0.425),
    'atk': (0.640, 0.412, 0.775, 0.522),
    'def': (0.758, 0.412, 0.892, 0.522),
    'spa': (0.635, 0.509, 0.778, 0.637),
    'spd': (0.746, 0.509, 0.897, 0.637),
    'spe': (0.645, 0.633, 0.786, 0.752),
}
BOXES_TALL = {   # aspect ~1.62
    'hp':  (0.686, 0.306, 0.769, 0.376),
    'atk': (0.686, 0.414, 0.769, 0.482),
    'def': (0.786, 0.414, 0.852, 0.482),
    'spa': (0.686, 0.518, 0.769, 0.586),
    'spd': (0.786, 0.518, 0.852, 0.586),
    'spe': (0.686, 0.623, 0.771, 0.689),
}

def _try(path, box, size, thr):
    w, h = size
    c = Image.open(path).convert('L').crop(
        (int(w*box[0]), int(h*box[1]), int(w*box[2]), int(h*box[3])))
    c = c.resize((c.width*3, c.height*3), Image.LANCZOS)
    c = c.point(lambda p: 255 if p > thr else 0)
    c = ImageOps.expand(c, border=30, fill=255)
    tf = tempfile.NamedTemporaryFile(suffix='.png', delete=False)
    f = tf.name; tf.close(); c.save(f)
    try:
        for psm in ('8', '7', '13'):
            r = subprocess.run(['tesseract', f, 'stdout', '--psm', psm,
                                '-c', 'tessedit_char_whitelist=0123456789'],
                               capture_output=True, text=True)
            v = r.stdout.strip()
            if re.fullmatch(r'\d{2,3}', v):
                n = int(v)
                if 20 <= n <= 400:
                    return n
        return None
    finally:
        try: os.unlink(f)
        except OSError: pass

def ocr(path, box, size):
    # 横向放松 1.2%，多试几个二值化阈值；首位被裁掉时（读数偏小）再放宽横向重试
    for dx in (0.0, 0.012, 0.022):
        b = (max(0, box[0]-dx), box[1], min(1, box[2]+dx), box[3])
        for thr in (200, 180, 225):
            n = _try(path, b, size, thr)
            if n is not None:
                return n
    return None

def one(path):
    im = Image.open(path); size = im.size
    aspect = size[0] / size[1]
    boxes = BOXES_WIDE if aspect > 1.7 else BOXES_TALL
    out = {}
    for k, b in boxes.items():
        out[k] = ocr(path, b, size)
    return out

def _work(f):
    key = os.path.basename(f)[:-4]
    try:
        return key, one(f)
    except Exception as e:
        return key, {}

if __name__ == '__main__':
    import multiprocessing as mp
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    files = sorted(glob.glob(os.path.join(BACKS, '*.png')))
    if limit: files = files[:limit]
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}
    todo = [f for f in files if not (res.get(os.path.basename(f)[:-4]) or {}).get('hp')]
    print('todo', len(todo), 'of', len(files), flush=True)
    with mp.Pool(8) as pool:
        for i, (key, r) in enumerate(pool.imap_unordered(_work, todo, chunksize=4)):
            res[key] = r
            if i % 40 == 0:
                json.dump(res, open(OUT, 'w'), ensure_ascii=False)
                print(i, key, r, flush=True)
    json.dump(res, open(OUT, 'w'), ensure_ascii=False)
    full = sum(1 for v in res.values() if v and all(v.values()))
    print(f'done: full6 {full}/{len(res)}')
