#!/usr/bin/env python3
"""从卡面 OCR 出「寶可能量」数值和星数（横版经典卡 / 竖版 Special 分别处理）。"""
import os, re, glob, json, subprocess, tempfile
from PIL import Image

ROOT = os.path.expanduser('~/mezastar-family')
OUT = os.path.join(ROOT, 'assets/cards')
RES = os.path.join(ROOT, 'data/energy.json')

def ocr_num(path, box):
    im = Image.open(path)
    w, h = im.size
    b = (int(w * box[0]), int(h * box[1]), int(w * box[2]), int(h * box[3]))
    c = im.crop(b).convert('L')
    c = c.resize((c.width * 3, c.height * 3), Image.LANCZOS)
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tf:
        p = tf.name
    c.save(p)
    out = ''
    for psm in ('13', '7'):
        r = subprocess.run(['tesseract', p, 'stdout', '--psm', psm,
                            '-c', 'tessedit_char_whitelist=0123456789'],
                           capture_output=True, text=True)
        out = r.stdout.strip()
        if re.fullmatch(r'\d{2,3}', out):
            break
    os.unlink(p)
    return out

# 候选裁切框（横版经典卡：能量数字在左下「寶可能量」右侧）
LAND_BOXES = [
    (0.28, 0.70, 0.46, 0.86),
    (0.26, 0.66, 0.50, 0.90),
    (0.24, 0.62, 0.52, 0.92),
]
# 竖版 Special：能量在右下角
PORT_BOXES = [
    (0.60, 0.66, 0.86, 0.82),
    (0.55, 0.62, 0.92, 0.86),
    (0.50, 0.58, 0.95, 0.90),
]

out = {}
if os.path.exists(RES):
    out = json.load(open(RES))

files = sorted(glob.glob(os.path.join(OUT, '*.png')))
for i, f in enumerate(files):
    no = os.path.basename(f)[:-4]
    if no in out and out[no].get('energy'):
        continue
    im = Image.open(f)
    landscape = im.width >= im.height
    boxes = LAND_BOXES if landscape else PORT_BOXES
    val = None
    for bx in boxes:
        s = ocr_num(f, bx)
        if re.fullmatch(r'\d{2,3}', s):
            n = int(s)
            if 30 <= n <= 400:
                val = n
                break
    out[no] = {'energy': val, 'layout': 'land' if landscape else 'port'}
    if i % 25 == 0:
        print(i, no, val, flush=True)

json.dump(out, open(RES, 'w'), ensure_ascii=False, indent=0)
ok = sum(1 for v in out.values() if v.get('energy'))
print('done; energy found:', ok, '/', len(out))
