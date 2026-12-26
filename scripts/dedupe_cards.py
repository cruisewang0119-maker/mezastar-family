#!/usr/bin/env python3
"""去重：同一个 (编号 + 卡名) 在多个弹重复收录的「随机卡匣」（R-1-x / R-2-x），只保留最新一弹的那张。

判断依据：
- R-1-1 皮卡丘 在星塵 4/3/2/1 弹都有，六维数值完全相同、卡图逐像素一致 → 同一张卡，留着就是一排重复
- 經典卡匣 5 张是不同宝可梦（帝牙盧卡 / 露奈雅拉 / 酋雷姆 / 夢幻 / 妙蛙花），数值也不同 → 不算重复，全部保留
- 保留规则：取 set 顺序里最靠前（最新）的那一张；其余在 cards.json 标 hidden，cards.js 里直接不出现
"""
import json, os, collections

ROOT = os.path.expanduser('~/mezastar-family')
JSON_PATH = os.path.join(ROOT, 'data/cards.json')
JS_PATH = os.path.join(ROOT, 'data/cards.js')
SET_ORDER = ['13', '12', '11', '10', '9', '8', '7', '2', '6']

def main():
    d = json.load(open(JSON_PATH))
    cards = d['cards']
    # 清理旧标记，保证可重复运行
    for c in cards:
        c.pop('hidden', None)
        c.pop('mergedFrom', None)

    groups = collections.defaultdict(list)
    for c in cards:
        groups[(c['no'], c['name'])].append(c)

    dropped = []
    for (no, name), items in groups.items():
        if len(items) < 2:
            continue
        items.sort(key=lambda c: SET_ORDER.index(c['set']) if c['set'] in SET_ORDER else 99)
        keep, rest = items[0], items[1:]
        keep['mergedFrom'] = [c['id'] for c in rest]
        for c in rest:
            c['hidden'] = True
            dropped.append((c['id'], c['setTitle'], no, name))

    visible = [c for c in cards if not c.get('hidden')]
    json.dump({'sets': d['sets'], 'cards': cards}, open(JSON_PATH, 'w'), ensure_ascii=False)
    open(JS_PATH, 'w').write('window.MEZASTAR = ' + json.dumps(
        {'sets': d['sets'], 'cards': visible}, ensure_ascii=False) + ';\n')

    print(f'去重前 {len(cards)} 张 → 去重后 {len(visible)} 张（隐藏 {len(dropped)} 张）')
    by_no = collections.Counter(x[2] for x in dropped)
    for no, n in by_no.items():
        kept = [c for c in visible if c['no'] == no]
        print(f'  {no}: 去掉 {n} 张，保留 {len(kept)} 张 →', ' / '.join(f"{c['setTitle']} {c['name']}" for c in kept))

if __name__ == '__main__':
    main()
