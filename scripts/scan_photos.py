#!/usr/bin/env python3
"""拍照认卡：把照片里的 MEZASTAR 卡认出来 → 写进 data/owned.js（全家福/对战页同步）。

用法:
  python3 scripts/scan_photos.py ~/Downloads/cards/*.jpg [--dry-run] [--all-candidates]

识别逻辑（卡片背面有卡号，正面有宝可梦名字，两种都能认）：
  1. macOS Vision OCR（scripts/vision_ocr）读整张照片的文字
  2. 卡号正则：\d-\d-\d{3}（如 2-4-001）、R-\d-\d、經典卡匣 → 与 cards.json 的 `no` 精确匹配
  3. 名字匹配：OCR 文本包含卡名，或卡名包含 OCR 文本（≥2 字）→ 作为候选
  4. 一个卡号对应多张卡（跨弹重复编号）时列为「多弹候选」，默认不写，除非 --all-candidates
"""
import os, re, sys, json, glob, argparse, subprocess

ROOT = os.path.expanduser('~/mezastar-family')
BIN = os.path.join(ROOT, 'scripts/vision_ocr')
OWNED_JS = os.path.join(ROOT, 'data/owned.js')
FULLWIDTH = str.maketrans('０１２３４５６７８９－—–', '0123456789---')

def ocr_photos(paths):
    out = {}
    B = 8
    for i in range(0, len(paths), B):
        r = subprocess.run([BIN, *paths[i:i+B]], capture_output=True, text=True, timeout=900)
        cur = None
        for line in r.stdout.splitlines():
            if line.startswith('FILE '):
                cur = line[5:].strip(); out[cur] = []
            elif line.startswith('ERR ') or cur is None:
                continue
            else:
                parts = line.split('\t')
                if len(parts) >= 5:
                    out[cur].append('\t'.join(parts[4:]))
    return out

def norm(s):
    return s.translate(FULLWIDTH).replace(' ', '')

def load_cards():
    cards = json.load(open(os.path.join(ROOT, 'data/cards.json')))['cards']
    by_no, by_name = {}, {}
    for c in cards:
        by_no.setdefault(norm(c['no']), []).append(c)
        by_name.setdefault(c['name'], []).append(c)
    return cards, by_no, by_name

def read_owned():
    if not os.path.exists(OWNED_JS):
        return []
    txt = open(OWNED_JS).read()
    m = re.search(r'\[(.*)\]', txt, re.S)
    if not m:
        return []
    try:
        return json.loads('[' + m.group(1) + ']')
    except json.JSONDecodeError:
        return []

def scan(paths, by_no, by_name, all_candidates=False):
    texts = ocr_photos(paths)
    hits, ambiguous, name_only, unknown = [], [], [], []
    for photo, lines in texts.items():
        joined = ' '.join(norm(t) for t in lines)
        found_here = []
        nos = set()
        # 卡号：① 标准写法 ② 数字串前 5 位还原（OCR 常把 2-4-001 读成「24:001T3」）
        for m in re.finditer(r'(?:[0-9]-[0-9]-[0-9]{3}|R-[0-9]-[0-9])', joined):
            nos.add(m.group(0))
        for run in re.findall(r'[0-9]{5,}', joined):
            nos.add(f'{run[0]}-{run[1]}-{run[2:5]}')
        for no in nos:
            cands = by_no.get(no, [])
            if len(cands) == 1:
                found_here.append(cands[0])
            elif len(cands) > 1:
                ambiguous.append((photo, no, [c['id'] for c in cands]))
                if all_candidates:
                    found_here.extend(cands)
        if '經典卡匣' in joined:
            cands = by_no.get('經典卡匣', [])
            ambiguous.append((photo, '經典卡匣', [c['id'] for c in cands]))
            if all_candidates:
                found_here.extend(cands)
        # 名字（卡号没认出来时的兜底）：优先最长卡名，避免「原始蓋歐卡」被「蓋歐卡」抢走
        if not found_here:
            matched = [n for n in by_name if len(n) >= 2 and n in joined]
            if matched:
                longest = max(len(n) for n in matched)
                for name in matched:
                    if len(name) < longest:
                        continue
                    cands = by_name[name]
                    if len(cands) == 1:
                        found_here.append(cands[0])
                    else:
                        name_only.append((photo, name, [c['id'] for c in cands]))
        if found_here:
            for c in found_here:
                hits.append((photo, c['id'], c['no'], c['name']))
        elif not any(a[0] == photo for a in ambiguous) and not any(n[0] == photo for n in name_only):
            unknown.append((photo, lines[:6]))
    return hits, ambiguous, name_only, unknown

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('photos', nargs='+')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--all-candidates', action='store_true')
    a = ap.parse_args()
    paths = []
    for p in a.photos:
        paths.extend(sorted(glob.glob(os.path.expanduser(p))) or [os.path.expanduser(p)])
    paths = [p for p in paths if os.path.exists(p)]
    if not paths:
        print('没有找到照片'); return
    _, by_no, by_name = load_cards()
    hits, ambiguous, name_only, unknown = scan(paths, by_no, by_name, a.all_candidates)

    uniq = {}
    for photo, cid, no, name in hits:
        uniq[cid] = (no, name)
    print(f'照片 {len(paths)} 张 → 认出 {len(uniq)} 张卡')
    for cid, (no, name) in sorted(uniq.items(), key=lambda kv: kv[1][0]):
        print(f'  ✅ {no:10s} {name}   [{cid}]')
    if ambiguous:
        print(f'\n⚠️ 卡号能对上多个系列（没写进去，需要你确认是哪一弹）：')
        seen = set()
        for photo, no, ids in ambiguous:
            if no in seen: continue
            seen.add(no)
            print(f'  {no} → {ids}')
    if name_only:
        print('\n⚠️ 只认出名字、对不上唯一卡（没写进去）：')
        seen = set()
        for photo, name, ids in name_only:
            if name in seen: continue
            seen.add(name)
            print(f'  {name} → {ids[:6]}{"…" if len(ids) > 6 else ""}')
    if unknown:
        print(f'\n❓ {len(unknown)} 张照片没认出任何卡（前 6 行 OCR 文本）：')
        for photo, lines in unknown[:5]:
            print('  ', os.path.basename(photo), '|', ' / '.join(t.strip() for t in lines)[:160])

    if uniq and not a.dry_run:
        owned = read_owned()
        before = len(owned)
        for cid in uniq:
            if cid not in owned:
                owned.append(cid)
        open(OWNED_JS, 'w').write('window.MEZOWNED = ' + json.dumps(owned, ensure_ascii=False) + ';\n')
        print(f'\ndata/owned.js 已更新：{before} → {len(owned)} 张')
    elif uniq:
        print('\n（--dry-run：没有写文件）')

if __name__ == '__main__':
    main()
