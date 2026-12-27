#!/usr/bin/env python3
"""对战数值平衡回归：用真实六维跑 N 局模拟，核对闪避/暴击触发率、单轮交锋数、强卡胜率。

复刻 battle.html 的规则：
  combatStats: atk=max(atk,spa), def=max(def,spd), dodge=min(.18,.04+spe/1500), crit=min(.20,.05+atk/1600)
  calcDamage : 0.44*atk*(300/(300+def))*(0.92+rand*0.16)，最低 6
  暴击 ×1.6；出手顺序按速度降序轮转；目标在其余存活者中随机；每轮最多 24 次出手
  结算：活着的按剩余血量排，都倒下则后倒的排前；本轮得分 3/2/1 分
"""
import json, os, random, statistics, argparse

ROOT = os.path.expanduser('~/mezastar-family')
MED = {'atk': 90, 'def': 79, 'spe': 70, 'hp': 120}

def combat(st):
    atk = max(st.get('atk', 0) or 0, st.get('spa', 0) or 0) or MED['atk']
    dfn = max(st.get('def', 0) or 0, st.get('spd', 0) or 0) or MED['def']
    spe = st.get('spe') or MED['spe']
    hp = st.get('hp') or MED['hp']
    return {'atk': atk, 'def': dfn, 'spe': spe, 'hp': hp,
            'dodge': min(.18, .04 + spe / 1500), 'crit': min(.20, .05 + atk / 1600)}

TYPE_BOOST = {'super': 2.0, 'weak': 0.75}

def type_mult(mtype, ptypes, chart):
    m = 1.0
    for p in (ptypes or []):
        v = (chart.get(mtype) or {}).get(p)
        if v is not None:
            m *= v
    if m == 0:
        m = 0.5
    return min(4, m)

def power(f):
    return f['atk'] * (300 / (300 + 100.0)) * 0.44 * f['hp'] / 100

def one_round(d_list, K=0.44, GUARD=24, chart=None, use_types=True):
    fs = [{**d, 'hp': d['hp'], 'hpMax': d['hp'], 'i': i} for i, d in enumerate(d_list)]
    order = sorted(fs, key=lambda f: -f['spe'])
    ptr = 0; attacks = 0; dodges = 0; crits = 0; supers = 0; weaks = 0
    while sum(1 for f in fs if f['hp'] > 0) > 1 and attacks < GUARD:
        att = None
        for k in range(len(order)):
            cand = order[(ptr + k) % len(order)]
            if cand['hp'] > 0:
                att = cand; ptr = (ptr + k + 1) % len(order); break
        if att is None: break
        alive = [f for f in fs if f is not att and f['hp'] > 0]
        if not alive: break
        tgt = random.choice(alive)
        attacks += 1
        if random.random() < tgt['dodge']:
            dodges += 1
            continue
        crit = random.random() < att['crit']
        dmg = max(6, round(K * att['atk'] * (300 / (300 + tgt['def'])) * (0.92 + random.random() * 0.16)))
        if use_types and chart is not None:
            # 双招式：自动挑对当前目标更有利的那一招
            ms = att.get('moves') or [{'m': att.get('mtype')}]
            mult, bestm = -1, None
            for mv in ms:
                v = type_mult(mv.get('m'), tgt.get('ptypes'), chart)
                if v > mult: mult, bestm = v, mv.get('m')
            dmg = max(6, round(dmg * (TYPE_BOOST['super'] if mult >= 2 else (TYPE_BOOST['weak'] if mult <= 0.5 else 1))))
            if mult >= 2: supers += 1
            elif mult <= 0.5: weaks += 1
        if crit:
            crits += 1
            dmg = round(dmg * 1.6)
        tgt['hp'] = max(0, tgt['hp'] - dmg)
    alive = [f for f in fs if f['hp'] > 0]
    if len(alive) == 1:
        ranked = alive + [f for f in fs if f['hp'] <= 0]
    else:
        ranked = sorted(fs, key=lambda f: -f['hp'])
    return ranked, attacks, dodges, crits, supers, weaks

def make_deck(pool, n=3):
    return random.sample(pool, n)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--games', type=int, default=2000)
    ap.add_argument('--k', type=float, default=0.44)
    a = ap.parse_args()

    stats = json.load(open(os.path.join(ROOT, 'data/stats.json')))
    cards = json.load(open(os.path.join(ROOT, 'data/cards.json')))['cards']

    # 属性数据（招式属性 mtype + 宝可梦属性 ptypes）
    def load_js(path, name):
        txt = open(path).read()
        i = txt.index('=')
        return json.loads(txt[i + 1:].strip().rstrip(';'))
    types = load_js(os.path.join(ROOT, 'data/types.js'), 'MEZTYPE')
    chart = load_js(os.path.join(ROOT, 'data/typechart.js'), 'MEZCHART')

    pool = []
    for c in cards:
        st = stats.get(c['id'])
        if not st:
            continue
        row = combat(st)
        td = types.get(c['id']) or {}
        row['mtype'] = td.get('m') or 'normal'
        row['ptypes'] = td.get('p') or []
        row['moves'] = td.get('ms') or [{'mv': td.get('mv'), 'm': row['mtype']}]
        pool.append(row)
    print(f'卡池 {len(pool)} 张，k={a.k}，模拟 {a.games} 局（每局 3 轮 × 3 张卡，含属性相剋）')

    attacks_all, dod_all, crit_all = [], [], []
    super_all, weak_all = [], []
    rounds_by_timeout = 0; total_rounds = 0
    strong_wins = 0; strong_games = 0
    first_place_by_rank = [0, 0, 0]     # 卡组平均战力排第 1/2/3 的玩家拿第 1 名的次数

    for _ in range(a.games):
        decks = [make_deck(pool) for _ in range(3)]
        powers = [statistics.mean(power(c) for c in d) for d in decks]
        order_by_power = sorted(range(3), key=lambda i: -powers[i])

        scores = [0, 0, 0]
        used = [[] for _ in range(3)]
        for r in range(3):
            picks = []
            for i in range(3):
                left = [c for c in decks[i] if id(c) not in used[i]]
                pick = random.choice(left) if left else random.choice(decks[i])
                used[i].append(id(pick)); picks.append(pick)
            ranked, atk_n, dod, crit, sup, wk = one_round(picks, K=a.k, chart=chart)
            total_rounds += 1
            if atk_n >= 24: rounds_by_timeout += 1
            attacks_all.append(atk_n); dod_all.append(dod); crit_all.append(crit)
            super_all.append(sup); weak_all.append(wk)
            for idx, f in enumerate(ranked):
                scores[f['i']] += 3 - idx
        champ = max(range(3), key=lambda i: (scores[i], random.random()))
        first_place_by_rank[order_by_power.index(champ)] += 1
        if order_by_power[0] == champ:
            strong_wins += 1
        strong_games += 1

    n = len(attacks_all)
    print(f'\n单轮交锋次数  均值 {statistics.mean(attacks_all):.1f}  中位 {statistics.median(attacks_all):.0f}  '
          f'p90 {sorted(attacks_all)[int(n*0.9)]}  最大 {max(attacks_all)}')
    print(f'打满 24 手（判血量）的轮次占比 {rounds_by_timeout/total_rounds*100:.1f}%')
    print(f'闪避触发率 {sum(dod_all)/sum(attacks_all)*100:.1f}%  ·  暴击触发率 {sum(crit_all)/sum(attacks_all)*100:.1f}%'
          f'  ·  效果絕佳 {sum(super_all)/sum(attacks_all)*100:.1f}%  ·  效果不理想 {sum(weak_all)/sum(attacks_all)*100:.1f}%')
    print(f'→ 平均每轮：闪避 {sum(dod_all)/n:.1f} 次、暴击 {sum(crit_all)/n:.1f} 次、'
          f'絕佳 {sum(super_all)/n:.1f} 次、不理想 {sum(weak_all)/n:.1f} 次')
    print(f'「卡组平均战力最高者」最终夺冠率 {first_place_by_rank[0]/a.games*100:.1f}%  '
          f'(战力第2 {first_place_by_rank[1]/a.games*100:.1f}% / 第3 {first_place_by_rank[2]/a.games*100:.1f}%)')
    print('  参考：若纯随机应为 33.3% / 33.3% / 33.3%')

if __name__ == '__main__':
    main()
