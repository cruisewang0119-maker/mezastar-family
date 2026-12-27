#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""三人的「固定保留卡 + 场次记录」后台。

规则（用户定的）：谁赢了谁能固定保留一张卡；下次继续从自己的保留卡出。
数据落在 data/roster.json，同时生成 data/roster.js 给游戏前端读。

用法：
  python3 scripts/roster.py identify 照片1.jpg 照片2.jpg     # 认照片里是什么卡（不写库）
  python3 scripts/roster.py identify 照片.jpg --keep 爸爸     # 认出后直接记成爸爸的保留卡
  python3 scripts/roster.py keep 爸爸 2-4-031                # 手动设保留卡（卡号/卡名/卡id 都行）
  python3 scripts/roster.py keep 猕猴桃 妙蛙種子
  python3 scripts/roster.py clear 小橙子
  python3 scripts/roster.py session 2026-12-26 --podium 爸爸,猕猴桃,小橙子
  python3 scripts/roster.py list
"""
import os, sys, json, argparse, datetime, difflib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
RJSON = os.path.join(DATA, 'roster.json')
RJS = os.path.join(DATA, 'roster.js')
CARDS_PATH = os.path.join(DATA, 'cards.json')

NAME_ALIAS = {
    '爸爸': '爸爸', 'cruise': '爸爸', 'wangzheng': '爸爸', '王拯': '爸爸',
    '猕猴桃': '猕猴桃', 'joey': '猕猴桃', 'ziyu': '猕猴桃', '猴': '猕猴桃',
    '小橙子': '小橙子', '橙子': '小橙子', 'iris': '小橙子', 'zixiao': '小橙子',
}
PLAYERS = ['爸爸', '猕猴桃', '小橙子']


def canon_player(s):
    k = (s or '').strip().lower()
    if s in NAME_ALIAS:
        return NAME_ALIAS[s]
    return NAME_ALIAS.get(k, (s or '').strip())


def load_cards():
    cs = json.load(open(CARDS_PATH, encoding='utf-8'))
    cs = cs['cards'] if isinstance(cs, dict) else cs
    return [c for c in cs if not c.get('hidden')]


def resolve_card(ref, cards):
    """把「卡号 / 中文名 / 卡 id」解析成一张卡（多候选时归一化大小写/空格后挑第一个）"""
    r = (ref or '').strip()
    if not r:
        return None
    for c in cards:
        if c['id'] == r:
            return c
    no = r.replace('－', '-').replace('—', '-').replace(' ', '')
    hits = [c for c in cards if c['no'] == no]
    if len(hits) == 1:
        return hits[0]
    if hits:
        return hits[0]
    hits = [c for c in cards if c['name'] == r]
    if hits:
        return hits[0]
    hits = [c for c in cards if r in c['name'] or c['name'] in r]
    if hits:
        return max(hits, key=lambda c: len(c['name']))
    names = [c['name'] for c in cards]
    near = difflib.get_close_matches(r, names, n=1, cutoff=0.5)
    if near:
        return next(c for c in cards if c['name'] == near[0])
    return None


def load_roster():
    if os.path.exists(RJSON):
        return json.load(open(RJSON, encoding='utf-8'))
    return {'updated': '', 'players': {p: {'keep': None, 'since': None} for p in PLAYERS}, 'sessions': []}


def save_roster(r):
    r['updated'] = datetime.date.today().isoformat()
    json.dump(r, open(RJSON, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    open(RJS, 'w', encoding='utf-8').write('window.MEZROSTER = ' + json.dumps(r, ensure_ascii=False) + ';\n')


def card_label(cards, cid):
    if not cid:
        return '（空）'
    c = next((x for x in cards if x['id'] == cid), None)
    return f"{c['name']}（{c['no']}）" if c else cid


def cmd_identify(args, cards, roster):
    sys.path.insert(0, os.path.join(ROOT, 'scripts'))
    import scan_photos as sp
    by_no, by_name = {}, {}
    for c in cards:
        by_no.setdefault(sp.norm(c['no']), []).append(c)
        by_name.setdefault(c['name'], []).append(c)
    hits, ambiguous, name_only, unknown = sp.scan(args.photos, by_no, by_name, all_candidates=False)
    print(f'照片 {len(args.photos)} 张')
    for photo, cid, no, name in hits:
        print(f'  ✅ {os.path.basename(photo)} → {name}（{no}）id={cid}')
    for photo, no, ids in ambiguous:
        print(f'  ⚠️ {os.path.basename(photo)} → 卡号 {no} 有 {len(ids)} 个候选：{ids}')
    for photo, name, ids in name_only:
        print(f'  ⚠️ {os.path.basename(photo)} → 名字「{name}」有 {len(ids)} 个候选：{ids}')
    for photo, lines in unknown:
        print(f'  ❓ {os.path.basename(photo)} → 认不出，OCR 前几行：{lines}')
    if args.keep and hits:
        who = canon_player(args.keep)
        cid = hits[0][1]
        set_keep(roster, cards, who, cid)
        print(f'  👑 已记 {who} 的保留卡：{card_label(cards, cid)}')
    return hits


def set_keep(roster, cards, player, cid, note=None):
    today = datetime.date.today().isoformat()
    roster['players'].setdefault(player, {'keep': None, 'since': None})
    roster['players'][player]['keep'] = cid
    roster['players'][player]['since'] = today
    if note:
        roster['players'][player]['note'] = note


def cmd_own(args, cards, roster):
    """记某个人手上有哪些卡（照片认出来的整份清单）"""
    who = canon_player(args.player)
    ids = []
    missing = []
    for ref in args.cards:
        c = resolve_card(ref, cards)
        if c:
            ids.append(c['id'])
        else:
            missing.append(ref)
    today = datetime.date.today().isoformat()
    roster['players'].setdefault(who, {'keep': None, 'since': None})
    roster['players'][who]['own'] = ids
    roster['players'][who]['ownSince'] = today
    save_roster(roster)
    print(f'{who} 记了 {len(ids)} 张：' + '、'.join(card_label(cards, i) for i in ids))
    if missing:
        print(f'⚠️ 没认出来的：{missing}')
    return 0


def cmd_keep(args, cards, roster):
    who = canon_player(args.player)
    c = resolve_card(args.card, cards)
    if not c:
        print(f'❌ 找不到卡：{args.card}')
        return 1
    set_keep(roster, cards, who, c['id'], args.note)
    save_roster(roster)
    print(f'👑 {who} 的保留卡 → {c["name"]}（{c["no"]}）')
    return 0


def cmd_clear(args, cards, roster):
    who = canon_player(args.player)
    roster['players'].setdefault(who, {'keep': None, 'since': None})
    roster['players'][who]['keep'] = None
    roster['players'][who]['since'] = None
    save_roster(roster)
    print(f'已清空 {who} 的保留卡')
    return 0


def cmd_session(args, cards, roster):
    date = args.date or datetime.date.today().isoformat()
    kept = {p: (roster['players'].get(p) or {}).get('keep') for p in PLAYERS}
    rec = {'date': date, 'podium': (args.podium or '').split(',') if args.podium else [], 'note': args.note or '', 'kept': kept}
    roster.setdefault('sessions', []).append(rec)
    save_roster(roster)
    print(f'已记录 {date} 场次；当前保留卡：' + ' / '.join(f'{p}={card_label(cards, kept[p])}' for p in PLAYERS))
    return 0


def cmd_list(args, cards, roster):
    print(f'最后更新：{roster.get("updated") or "(还没记录)"}')
    for p in PLAYERS:
        d = roster['players'].get(p) or {}
        print(f'  {p}: 保留卡 {card_label(cards, d.get("keep"))}  自 {d.get("since") or "-"}')
    ss = roster.get('sessions') or []
    print(f'场次记录：{len(ss)} 条')
    for s in ss[-5:]:
        print(f'  {s["date"]}  名次 {",".join(s.get("podium") or [])}  {s.get("note") or ""}')
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)

    p1 = sub.add_parser('identify'); p1.add_argument('photos', nargs='+'); p1.add_argument('--keep')
    p1b = sub.add_parser('own'); p1b.add_argument('player'); p1b.add_argument('cards', nargs='+')
    p2 = sub.add_parser('keep'); p2.add_argument('player'); p2.add_argument('card'); p2.add_argument('--note')
    p3 = sub.add_parser('clear'); p3.add_argument('player')
    p4 = sub.add_parser('session'); p4.add_argument('date', nargs='?'); p4.add_argument('--podium'); p4.add_argument('--note')
    sub.add_parser('list')

    a = ap.parse_args()
    cards = load_cards()
    roster = load_roster()
    fn = {'identify': cmd_identify, 'own': cmd_own, 'keep': cmd_keep, 'clear': cmd_clear, 'session': cmd_session, 'list': cmd_list}[a.cmd]
    rc = fn(a, cards, roster)
    sys.exit(rc or 0)


if __name__ == '__main__':
    main()
