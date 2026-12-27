#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""建「进化链」映射：给逆袭觉醒做「A 卡进化成 B 卡」的动画。

输入：data/poke_types.json 的英文名（= 卡卡的英译名字典）、data/cards.json、data/aliases.js
输出：data/evolutions.js  window.MEZEVO = { "<cardId>": {"to":"<cardId>", "name":"<中文名>", "en":"<English>", "step":1} }
逻辑：PokéAPI /pokemon-species/{name} → evolution_chain → 家族成员顺序
      → 在卡池里找「本卡的下一段进化」；没有下一段就再往后找一段（有就跳级）
"""
import json, os, re, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
CACHE_PATH = os.path.join(DATA, 'evo_cache.json')
UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) mezastar-family/1.0'}

FORM_PREFIX = ('Primal ', 'Mega ', 'Alolan ', 'Galarian ', 'Hisuian ', 'Paldean ', 'Radiant ',
               'Origin ', 'Therian ', 'Black ', 'White ', 'Ash-', 'Partner ', 'Dusk ', 'Midnight ')


def load_json_js(path, var):
    """aliases.js 里可能有多个赋值（Extra data），用 raw_decode 取第一段对象。"""
    s = open(path, encoding='utf-8').read()
    i = s.index('=')
    body = s[i + 1:].strip()
    obj, _ = json.JSONDecoder().raw_decode(body)
    return obj


def base_name(en):
    """去掉形态前缀，拿到能查 species 的基础名"""
    n = en
    for p in FORM_PREFIX:
        if n.startswith(p):
            n = n[len(p):]
    n = n.replace('’', "'").strip()
    return n


def api(url, tries=3):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            if k == tries - 1:
                return {'__error__': f'{type(e).__name__}: {e}'}
            time.sleep(1.2 * (k + 1))


def chain_order(chain):
    """把 evolution_chain 摊平成 [(species, depth)]"""
    out = []

    def walk(node, depth):
        sp = node['species']['name']
        out.append((sp, depth))
        for nxt in node.get('evolves_to', []) or []:
            walk(nxt, depth + 1)

    walk(chain['chain'], 0)
    return out


def build_edges(chain):
    """把 [(species, depth)] 还原成父子边：同深度的兄弟不算前后代。
    深度优先摊平里，某节点的父节点 = 它前面最近一个 depth-1 的节点。"""
    edges, last_at = {}, {}
    for sp, d in chain:
        if d == 0:
            edges.setdefault(sp, [])
        else:
            parent = last_at.get(d - 1)
            if parent is not None:
                edges.setdefault(parent, []).append(sp)
                edges.setdefault(sp, [])
        last_at[d] = sp
    return edges


def descendants(edges, root):
    """BFS：root 自己的后代（不含兄弟分支），按代数由近到远"""
    out, frontier = [], [root]
    seen = {root}
    while frontier:
        nxt = []
        for node in frontier:
            for ch in edges.get(node, []):
                if ch in seen:
                    continue
                seen.add(ch)
                out.append(ch)
                nxt.append(ch)
        frontier = nxt
    return out


def main():
    cards = json.load(open(os.path.join(DATA, 'cards.json'), encoding='utf-8'))
    cards = cards['cards'] if isinstance(cards, dict) else cards
    aliases = load_json_js(os.path.join(DATA, 'aliases.js'), 'MEZALIAS')
    visible = [c for c in cards if not c.get('hidden')]
    print(f'卡池 {len(visible)} 张（隐藏 {len(cards) - len(visible)}）')

    cache = json.load(open(CACHE_PATH, encoding='utf-8')) if os.path.exists(CACHE_PATH) else {}

    # 需要查的 species 基础名
    need = set()
    card_en = {}
    for c in visible:
        en = aliases.get(c['id'])
        if not en:
            continue
        card_en[c['id']] = en
        need.add(base_name(en))
    todo = sorted(n for n in need if n not in cache)
    print(f'species 需查 {len(need)}，待抓 {len(todo)}（缓存已有 {len(need) - len(todo)}）')

    def fetch(sp):
        d = api(f'https://pokeapi.co/api/v2/pokemon-species/{sp}')
        if '__error__' in d:
            return sp, {'error': d['__error__']}
        url = (d.get('evolution_chain') or {}).get('url')
        if not url:
            return sp, {'chain': [[d.get('name', sp), 0]]}
        ch = api(url)
        if '__error__' in ch:
            return sp, {'error': ch['__error__']}
        return sp, {'chain': chain_order(ch)}

    if todo:
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=8) as ex:
            for i, (sp, val) in enumerate(ex.map(fetch, todo), 1):
                cache[sp] = val
                if i % 40 == 0 or i == len(todo):
                    print(f'  {i}/{len(todo)} 完成（{time.time()-t0:.0f}s）')
                    json.dump(cache, open(CACHE_PATH, 'w', encoding='utf-8'), ensure_ascii=False)
        json.dump(cache, open(CACHE_PATH, 'w', encoding='utf-8'), ensure_ascii=False)

    # species → 卡池里的小写英文名
    pool = {}
    for c in visible:
        en = card_en.get(c['id'])
        if en:
            pool.setdefault(en.lower(), []).append(c)

    evo, no_chain, no_next = 0, 0, 0
    out = {}
    for c in visible:
        en = card_en.get(c['id'])
        if not en:
            continue
        b = base_name(en)
        rec = cache.get(b) or {}
        chain = rec.get('chain') or []
        if not chain:
            no_chain += 1
            continue
        names = [sp for sp, _ in chain]
        # 本卡在链里的位置：先用完整英文名（含形态）匹配，再用基础名
        low = en.lower()
        cur = None
        for idx, sp in enumerate(names):
            if sp == low:
                cur = idx
                break
        if cur is None:
            for idx, sp in enumerate(names):
                if sp == b.lower():
                    cur = idx
                    break
        if cur is None:
            no_chain += 1
            continue
        # 只在「自己的后代」里找卡池中真有的进化形（可跳级；不含兄弟分支）
        edges = build_edges(chain)
        for step, sp in enumerate(descendants(edges, names[cur]), 1):
            cand = pool.get(sp)
            if cand:
                nxt = cand[0]
                out[c['id']] = {
                    'to': nxt['id'], 'name': nxt['name'], 'en': card_en.get(nxt['id'], ''),
                    'step': step, 'from': en, 'family': names,
                }
                evo += 1
                break
        else:
            no_next += 1

    js = 'window.MEZEVO = ' + json.dumps(out, ensure_ascii=False) + ';\n'
    open(os.path.join(DATA, 'evolutions.js'), 'w', encoding='utf-8').write(js)
    print(f'有进化去向: {evo} 张 | 无链/查不到: {no_chain} | 已是最终形态: {no_next}')
    print(f'写出 data/evolutions.js（{len(js)} 字节）')
    for k in list(out)[:6]:
        print('  例:', k, '→', out[k]['name'], f"({out[k]['en']})")


if __name__ == '__main__':
    main()
