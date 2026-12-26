#!/usr/bin/env python3
"""用 PokeAPI 的 CSV 把中文卡名映射成英文名（给「搜英文名」用）
输出 data/aliases.js: window.MEZALIAS = {"<卡id>": "English Name", ...}
"""
import csv, json, re, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "scripts" / "pokeapi"

# --- 读 PokeAPI CSV ---
species_en, species_zh = {}, {}
with open(CSV / "pokemon_species_names.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        sid, lang = int(row["pokemon_species_id"]), int(row["local_language_id"])
        if lang == 9: species_en[sid] = row["name"].strip()
        elif lang == 4: species_zh[sid] = row["name"].strip()

zh2en = {}
for sid, zh in species_zh.items():
    if sid in species_en: zh2en[zh] = species_en[sid]

# 别名补充（PokeAPI 与台湾官方译名差异 / 特殊字符）
EXTRA_ZH = {
    "謎擬Ｑ": "Mimikyu", "謎擬Q": "Mimikyu", "多邊獸Ｚ": "Porygon-Z", "多邊獸Ⅱ": "Porygon2",
    "焰白酋雷姆": "Kyurem (White)", "闇黑酋雷姆": "Kyurem (Black)",
}
zh2en.update(EXTRA_ZH)

PREFIX = {"伽勒爾": "Galarian", "阿羅拉": "Alolan", "洗翠": "Hisuian", "原始": "Primal",
          "超級": "Mega", "帕底亞": "Paldean", "太晶": "Terastal"}
# 括号里形态的英文（台湾译法 → 英文）
FORM_NOTE = {
    "騎白馬的樣子": "Ice Rider", "騎黑馬的樣子": "Shadow Rider",
    "連擊流": "Rapid Strike", "一擊流": "Single Strike",
    "百戰勇者": "Hero of Many Battles", "劍之王": "Crowned Sword", "盾之王": "Crowned Shield",
    "單身": "Solo", "群體": "School",
}


def norm(s):
    return unicodedata.normalize("NFKC", s).replace(" ", "").strip()


def lookup(base):
    """中文名 → 英文名（含前缀形态）"""
    b = norm(base)
    if b in zh2en:
        return zh2en[b]
    for p, pe in PREFIX.items():
        if b.startswith(p) and norm(b[len(p):]) in zh2en:
            return f"{pe} {zh2en[norm(b[len(p):])]}"
    # 后缀形态，例如 噴火龍X
    m = re.match(r"^(.*?)([XY])$", b)
    if m and norm(m.group(1)) in zh2en:
        return f"{zh2en[norm(m.group(1))]} {m.group(2)}"
    return None


def to_english(cn_name):
    s = unicodedata.normalize("NFKC", cn_name).strip()
    # 括号形态：蕾冠王 （騎白馬的樣子） / 武道熊師（連擊流）
    m = re.match(r"^(.*?)[（(](.*?)[）)]\s*$", s)
    if m:
        base, note = m.group(1).strip(), m.group(2).strip()
        en = lookup(base)
        if en:
            note_en = FORM_NOTE.get(note.replace(" ", ""))
            return f"{en} ({note_en})" if note_en else en
    return lookup(s)


def load_ts_chars():
    """繁→简单字表（OpenCC TSCharacters）：第一个候选是常用简体"""
    m = {}
    f = ROOT / "scripts" / "TSCharacters.txt"
    if not f.exists():
        return m
    for line in f.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) == 2:
            m[parts[0]] = parts[1].split(" ")[0]
    return m


def main():
    cards = json.load(open(ROOT / "data" / "cards.json", encoding="utf-8"))["cards"]
    ts = load_ts_chars()
    simp = {c["id"]: "".join(ts.get(ch, ch) for ch in c["name"]) for c in cards}
    out, missing = {}, {}
    for c in cards:
        en = to_english(c["name"])
        if en:
            out[c["id"]] = en
        else:
            missing[c["name"]] = missing.get(c["name"], 0) + 1
    print(f"cards: {len(cards)}  mapped: {len(out)}  missing names: {len(missing)}")
    for n, k in sorted(missing.items(), key=lambda x: -x[1]):
        print("  MISS", n, k)
    (ROOT / "data" / "aliases.js").write_text(
        "window.MEZALIAS = " + json.dumps(out, ensure_ascii=False) + ";\n"
        "window.MEZSIMPNAME = " + json.dumps(simp, ensure_ascii=False) + ";\n", encoding="utf-8")
    print("wrote data/aliases.js")


if __name__ == "__main__":
    main()
