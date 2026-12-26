#!/usr/bin/env python3
"""把「招式属性 + 宝可梦属性」合成游戏用的 data/types.js。

输入：data/moves.json（OCR 的招式名）、data/move_table.json（招式→属性）、
     data/poke_types.json（英文名→属性）、data/type_chart.json
输出：data/types.js  window.MEZTYPE = { 卡id: {m:'water', mv:'根源波動', p:['water']} }
  m  = 招式属性（没有招式 → 退化为宝可梦主属性）
  mv = 招式中文名（用于界面显示）
  p  = 宝可梦属性（1~2 个），属性相剋的防守方
"""
import json, os, re, urllib.request

ROOT = os.path.expanduser('~/mezastar-family')
D = os.path.join(ROOT, 'data')
API = 'https://pokeapi.co/api/v2'

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 mezastar-family/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.load(r)
    except Exception:
        return None

def main():
    moves = json.load(open(os.path.join(D, 'moves.json')))
    mtable = json.load(open(os.path.join(D, 'move_table.json')))
    ptypes = json.load(open(os.path.join(D, 'poke_types.json')))
    cards = json.load(open(os.path.join(D, 'cards.json')))['cards']

    alias_js = open(os.path.join(D, 'aliases.js')).read()
    m = re.search(r'MEZALIAS\s*=\s*', alias_js)
    aliases, _ = json.JSONDecoder().raw_decode(alias_js[m.end():])

    # 1) 补上没匹配上的 17 个（补形态后缀再试）
    SUFFIX = ['ordinary', 'disguised', 'average', 'amped', 'low-key', '50', '10', 'complete',
              'ice', 'shadow', 'male', 'female', 'single-strike', 'rapid-strike']
    missing = [a for a in set(aliases.values()) if not ptypes.get(a)]
    fixed = 0
    for a in missing:
        base = re.sub(r'[^a-z0-9]', '', a.lower().replace('’', '').replace('(', '').replace(')', ''))
        base = a.lower().replace('’', '').replace('.', '')
        slug = re.sub(r'[^a-z0-9]+', '-', base).strip('-')
        cands = [slug] + [f'{slug}-{s}' for s in SUFFIX]
        # Calyrex (Ice Rider) → calyrex-ice
        if '(' in a:
            head = re.sub(r'[^a-z0-9]+', '-', a.split('(')[0].lower()).strip('-')
            tag = re.sub(r'[^a-z0-9]+', '-', a.split('(')[1].rstrip(')').lower()).strip('-').split('-')[0]
            cands.insert(0, f'{head}-{tag}')
        for c in cands:
            d = get(f'{API}/pokemon/{c}')
            if isinstance(d, dict) and d.get('types'):
                ptypes[a] = [t['type']['name'] for t in d['types']]
                fixed += 1
                print('补上:', a, '→', c, ptypes[a], flush=True)
                break
    json.dump(ptypes, open(os.path.join(D, 'poke_types.json'), 'w'), ensure_ascii=False)
    print(f'属性补齐 {fixed} 个，仍缺 {sum(1 for t in ptypes.values() if not t)}', flush=True)

    # 2) 合成 types.js
    import difflib
    # OCR 常把招式名里的字认错（擊→擎/搫/孳、氣→氟、時→畤、驚→騖）
    FIX_CHAR = {'擎': '擊', '搫': '擊', '孳': '擊', '撃': '擊', '氟': '氣', '畤': '時', '騖': '驚'}
    MAXMOVE = ('超極巨', '極巨', '究極', 'Z')

    def resolve(name):
        """招式中文名 → (正名, 属性)：先原样查，再修字形，再模糊匹配"""
        if not name:
            return None, None
        for cand in (name, ''.join(FIX_CHAR.get(c, c) for c in name)):
            if cand in mtable:
                return cand, mtable[cand]['type']
        fixed = ''.join(FIX_CHAR.get(c, c) for c in name)
        near = difflib.get_close_matches(fixed, mtable.keys(), n=1, cutoff=0.62)
        if near:
            return near[0], mtable[near[0]]['type']
        return name, None

    out = {}
    no_move, no_ptype, no_mtype, fuzzy = [], [], [], []
    for c in cards:
        if c.get('hidden'):
            continue
        cid = c['id']
        names = moves.get(cid) or []
        pt = ptypes.get(aliases.get(cid)) or []
        if not names:
            no_move.append(cid)
        if not pt:
            no_ptype.append(cid)

        ms = []
        for nm in names[:2]:                       # 最多两个招式（主招式 + 双招式/超極巨）
            real, tp = resolve(nm)
            if tp is None:
                # 超極巨/極巨/究極 这类特殊招式在 PokéAPI 里查不到 → 继承主招式的属性
                if (real or nm).startswith(MAXMOVE) and ms:
                    tp = ms[0]['m']
                elif pt and not names:
                    tp = pt[0]
                elif pt:
                    tp = pt[0]
            if tp is None:
                continue
            if real != nm:
                fuzzy.append((nm, real))
            if any(x['mv'] == real for x in ms):
                continue
            ms.append({'mv': real, 'm': tp})

        if not ms and pt:
            ms.append({'mv': None, 'm': pt[0]})     # 没认到招式 → 用宝可梦主属性兜底
        if not ms:
            no_mtype.append(cid)
            continue
        out[cid] = {
            'mv': ms[0]['mv'], 'm': ms[0]['m'],
            'ms': ms, 'p': pt,
        }

    open(os.path.join(D, 'types.js'), 'w').write(
        'window.MEZTYPE = ' + json.dumps(out, ensure_ascii=False) + ';\n')
    print(f'types.js: {len(out)} 张卡有属性数据')
    print(f'  没读到招式名 {len(no_move)} 张（用宝可梦主属性当招式属性）')
    print(f'  招式名不在表里 {len(no_mtype)} 张', no_mtype[:6])
    print(f'  宝可梦属性缺失 {len(no_ptype)} 张', no_ptype[:6])
    from collections import Counter
    print('  招式属性分布:', Counter(v['m'] for v in out.values()).most_common())

if __name__ == '__main__':
    main()
