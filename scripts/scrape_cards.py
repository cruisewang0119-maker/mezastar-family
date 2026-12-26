import re, json, sys, urllib.request, time

BASE = "https://pokemonmezastar.com.tw"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"}

def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', 'replace')

def parse(cid):
    h = fetch(f"{BASE}/cassette/{cid}")
    m = re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
    if not m: return None, []
    data = json.loads(m.group(1))
    def res(i): return data[i] if isinstance(i, int) and i < len(data) else i
    title = None
    cards = []
    for v in data:
        if isinstance(v, dict) and set(v) == {'id', 'title'} and res(v['id']) == cid:
            title = res(v['title'])
        if isinstance(v, dict) and 'serial_number' in v:
            cards.append({
                'no': res(v.get('serial_number')),
                'name': res(v.get('name')),
                'img': res(v.get('image')),
                'back': res(v.get('back_image')),
            })
    # dedupe by no
    seen, out = set(), []
    for c in cards:
        if c['no'] and c['no'] not in seen:
            seen.add(c['no']); out.append(c)
    return title, out

if __name__ == '__main__':
    ids = [13, 12, 11, 10, 9, 8, 7, 2, 6]
    all_data = {}
    for cid in ids:
        try:
            t, cs = parse(cid)
            all_data[str(cid)] = {'id': cid, 'title': t, 'cards': cs}
            print(cid, t, len(cs), cs[0]['no'] if cs else '', cs[0]['name'] if cs else '')
        except Exception as e:
            print(cid, 'ERR', e)
        time.sleep(0.6)
    json.dump(all_data, open('/Users/cruisewang/mezastar-family/data/cards_raw.json', 'w'), ensure_ascii=False, indent=1)
    print('total', sum(len(v['cards']) for v in all_data.values()))
