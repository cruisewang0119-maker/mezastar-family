#!/usr/bin/env python3
"""抓 PokéAPI：招式→属性（含中文名）、宝可梦→属性、18 属性相剋表。

输出：
  data/move_table.json   {"根源波動": {"type":"water","en":"origin-pulse"}, ...}
  data/poke_types.json   {"Primal Kyogre": ["water"], ...}   （键＝我们 aliases.js 里的英文名）
  data/type_chart.json   {"water": {"fire": 2, "grass": 0.5, ...}, ...}
"""
import json, os, re, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.expanduser('~/mezastar-family')
API = 'https://pokeapi.co/api/v2'
TYPES = ['normal', 'fire', 'water', 'electric', 'grass', 'ice', 'fighting', 'poison', 'ground',
         'flying', 'psychic', 'bug', 'rock', 'ghost', 'dragon', 'dark', 'steel', 'fairy']

def get(url, tries=3):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) mezastar-family/1.0',
        'Accept': 'application/json',
    })
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.load(r)
        except Exception as e:
            if i == tries - 1:
                print('FAIL', url, e, flush=True)
                return None

def slug(s):
    s = s.lower().replace('.', '').replace('♀', '-f').replace('♂', '-m')
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')

def main():
    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)

    # 1) 属性相剋表
    chart = {t: {} for t in TYPES}
    for t in TYPES:
        d = get(f'{API}/type/{t}')
        if not d:
            continue
        rel = d['damage_relations']
        for x in rel['double_damage_to']:
            chart[t][x['name']] = 2
        for x in rel['half_damage_to']:
            chart[t][x['name']] = 0.5
        for x in rel['no_damage_to']:
            chart[t][x['name']] = 0
    json.dump(chart, open(os.path.join(ROOT, 'data/type_chart.json'), 'w'))
    print('type chart ok', len(chart), flush=True)

    # 2) 招式表（中文名 → 属性）
    lst = get(f'{API}/move?limit=1000')
    moves = lst['results'] if lst else []
    print('moves:', len(moves), flush=True)

    def fetch_move(m):
        d = get(m['url'])
        if not isinstance(d, dict) or 'names' not in d:
            return None
        zh = [n['name'] for n in (d.get('names') or []) if n.get('language', {}).get('name') == 'zh-hant']
        t = (d.get('type') or {}).get('name')
        return (zh[0] if zh else None), t, m['name']

    cache_path = os.path.join(ROOT, 'data/moves_cache.json')
    cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
    todo = [m for m in moves if m['name'] not in cache]
    print('待抓招式:', len(todo), '（已缓存', len(cache), '）', flush=True)

    def work(m):
        r = fetch_move(m)
        cache[m['name']] = list(r) if r else None

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(work, todo))
        json.dump(cache, open(cache_path, 'w'), ensure_ascii=False)

    table = {v[0]: {'type': v[1], 'en': k} for k, v in cache.items() if v and v[0]}
    json.dump(table, open(os.path.join(ROOT, 'data/move_table.json'), 'w'), ensure_ascii=False)
    print('move table:', len(table), flush=True)

    # 3) 宝可梦列表 + 我们英文名的属性
    pl = get(f'{API}/pokemon?limit=2000')
    names = {p['name'] for p in (pl['results'] if pl else [])}
    json.dump(sorted(names), open(os.path.join(ROOT, 'data/pokemon_names.json'), 'w'), ensure_ascii=False)

    alias_js = open(os.path.join(ROOT, 'data/aliases.js')).read()
    # aliases.js 里有两条赋值（MEZALIAS 与 MEZSIMPNAME），只解析第一个对象
    m = re.search(r'(window\.MEZALIAS|MEZALIAS)\s*=\s*', alias_js)
    aliases, _ = json.JSONDecoder().raw_decode(alias_js[m.end():])
    print('aliases:', len(aliases), flush=True)

    PREFIX = {'galarian': 'galar', 'alolan': 'alola', 'hisuian': 'hisui', 'paldean': 'paldea',
              'primal': 'primal', 'mega': 'mega', 'origin': 'origin', 'therian': 'therian',
              'altered': 'altered', 'black': 'black', 'white': 'white', 'dawn': 'dawn',
              'dusk': 'dusk', 'ultra': 'ultra', 'ash': 'ash', 'totem': 'totem'}

    def candidates(en):
        base = slug(en)
        parts = base.split('-')
        cands = []
        if len(parts) > 1 and parts[0] in PREFIX:
            rest = '-'.join(parts[1:])
            # "Galarian Mr. Mime" → mr-mime-galar；"Galarian Rapidash" → rapidash-galar
            cands += [f'{rest}-{PREFIX[parts[0]]}', f'{PREFIX[parts[0]]}-{rest}']
            # Mega Charizard X → charizard-mega-x
            if parts[0] == 'mega' and len(parts) > 2:
                rest2 = '-'.join(parts[1:])
                cands.append(f'{rest2}-mega')
        if len(parts) > 2 and parts[-1] in ('x', 'y') and 'mega' in parts:
            mid = [p for p in parts if p not in ('mega', parts[-1])]
            cands.append(f"{'-'.join(mid)}-mega-{parts[-1]}")
        cands.append(base)
        # 去掉性别/形态后缀的兜底
        cands.append(base.replace('-male', '').replace('-female', ''))
        return cands

    def match(alias):
        for c in candidates(alias):
            if c in names:
                return c
        # 12 里的数字后缀等：去掉数字再试
        b = re.sub(r'-\d+$', '', slug(alias))
        return b if b in names else None

    matched, unmatched = {}, []
    for alias in aliases.values():
        s = match(alias)
        if s:
            matched[alias] = s
        else:
            unmatched.append(alias)
    print(f'英文名匹配上 PokéAPI: {len(matched)} 个，没匹配上 {len(unmatched)}', flush=True)
    print('未匹配示例:', unmatched[:15], flush=True)

    uniq = sorted(set(matched.values()))
    types = {}
    def work2(s):
        d = get(f'{API}/pokemon/{s}')
        if isinstance(d, dict) and d.get('types'):
            types[s] = [t['type']['name'] for t in d['types']]
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(work2, uniq))
    json.dump(types, open(os.path.join(ROOT, 'data/pokemon_types.json'), 'w'))

    by_alias = {a: types.get(s) for a, s in matched.items()}
    json.dump(by_alias, open(os.path.join(ROOT, 'data/poke_types.json'), 'w'), ensure_ascii=False)
    print('宝可梦属性:', sum(1 for v in by_alias.values() if v), '/', len(by_alias), flush=True)

if __name__ == '__main__':
    main()
