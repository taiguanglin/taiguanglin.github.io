"""產生 `tables/fold.json`（字形統一）與 `tables/pinyin.json`（單字讀音）。

只在要改規則時執行。產物進版控：讀音一變，整份同音索引都會跟著變，
所以不在每次建置時重算。讀音取該字在現有語料中最常見的讀法
（例如「藏」取 zàng，才能配到「地臧經」），語料沒有的字用預設讀音。

用法：$PY tool/qa2/site/tables.py [--audit]
"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(HERE), str(REPO / "tool/word2ebook")]
import qtext  # noqa: E402

KEEP = [[0x30, 0x39], [0x61, 0x7A], [0x3400, 0x4DBF], [0x4E00, 0x9FFF], [0x20000, 0x323AF]]

# OpenCC 字表沒有收，但本站繁簡轉換或使用者輸入會出現的寫法。每組第一個字為準。
EXTRA = """
念唸 嗔瞋 挂掛罣 粘黏 回迴廻 酸痠 烟菸煙 签籤簽籖 欲慾 占佔 周週 托託 向嚮曏 弥瀰彌 借藉
佣傭 雇僱 么麼麽幺 着著 棱稜 布佈 升昇陞 志誌 游遊 采採 杆桿 仿彷倣 坛壇罈 痴癡 岳嶽 群羣 峰峯
床牀 啖啗 咤吒 你妳 它牠祂 秘祕 晒曬 杯盃 泛氾汎 熏薰燻 炼煉鍊 喂餵 糍餈 糊餬 注註 蒙濛矇懞
凶兇 尸屍 强強彊 线線綫 裤褲袴 脚腳 却卻 污汙汚 赞贊讚 叹嘆歎 愈癒 丑醜 表錶 辟闢 冲沖衝 胡鬍
霉楣 腭颚顎 盘槃盤 谷穀 松鬆 制製 致緻 准準 朱硃 折摺 须須鬚 扎紮 几幾 里裡裏 台臺檯颱 才纔 卷捲 夸誇 舍捨 沈瀋
"""

# 語料統計會選到不合用的讀音時才列在這裡
SOUNDS = {"佛": "fo"}


def opencc_rows(name: str) -> list[tuple[str, list[str]]]:
    import opencc
    path = Path(opencc.__file__).parent / "dictionary" / name
    rows = (line.split("\t") for line in path.read_text(encoding="utf-8").splitlines() if "\t" in line)
    return [(a.strip(), b.split()) for a, b in rows]


def build_fold() -> dict:
    flat: dict[str, str] = {}

    def link(source: str, target: str) -> None:
        if len(source) == 1 == len(target) and source != target:
            flat.setdefault(source, target)

    for row in EXTRA.split():
        for c in row[1:]:
            link(c, row[0])
    for trad, simp in opencc_rows("TSCharacters.txt"):
        link(trad, simp[0])
    for name in ("TWVariants.txt", "HKVariants.txt", "JPVariants.txt"):
        for standard, variants in opencc_rows(name):
            for v in variants:
                link(v, flat.get(standard, standard))
    for simp, trads in opencc_rows("STCharacters.txt"):
        for t in trads:
            link(t, simp)
    for code in list(range(0xF900, 0xFB00)) + list(range(0x2F00, 0x2FD6)):
        link(chr(code), unicodedata.normalize("NFKC", chr(code)))

    # 全形、帶圈數字、帶調字母 → 小寫半形
    for code in [*range(0x41, 0x5B), *range(0xC0, 0x250), *range(0x1E00, 0x1F00),
                 *range(0x2460, 0x2469), *range(0xFF10, 0xFF1A), *range(0xFF21, 0xFF3B), *range(0xFF41, 0xFF5B)]:
        base = unicodedata.normalize("NFKD", chr(code).lower())[0]
        if base.isascii() and base.isalnum():
            link(chr(code), base)

    def final(c: str) -> str:
        seen = {c}
        while c in flat and flat[c] not in seen:
            c = flat[c]
            seen.add(c)
        return c

    roots = {c: final(c) for c in flat}
    # 循環（甲→乙→甲）時兩邊會各自停在對方，取碼位小者統一
    for c, t in roots.items():
        if roots.get(t, t) != t:
            roots[c] = roots[t] = min(c, t)
    roots = {c: roots.get(t, t) for c, t in roots.items()}
    return {"keep": KEEP, "rows": qtext.group({c: t for c, t in roots.items() if c != t})}


def corpus() -> list[str]:
    out = []
    for path in sorted((REPO / "qa2_data/segments").glob("*.json")):
        for seg in json.loads(path.read_text(encoding="utf-8"))["segments"]:
            out += [seg["verbatim"]["q"], seg["verbatim"]["a"], seg["book"]["q"], seg["book"]["a"]]
    return [t for t in out if t]


def build_pinyin(fold: dict) -> dict:
    from pypinyin import lazy_pinyin
    tables = qtext.Tables(fold, {"rows": []})
    common = {bytes([a, b]).decode("gb2312", "ignore") for a in range(0xB0, 0xF8) for b in range(0xA1, 0xFF)}
    chars = {tables.map.get(c, c) for c in common if c}
    counts: dict[str, Counter] = {}
    for text in corpus():
        han = "".join(c if "\u3400" <= c <= "\u9fff" else "\n" for c in text)
        for run in filter(None, han.split("\n")):
            sounds = lazy_pinyin(run)
            if len(sounds) != len(run):
                continue
            for c, s in zip(run, sounds):
                counts.setdefault(tables.map.get(c, c), Counter())[s] += 1
    chars |= set(counts)
    rows: dict[str, list[str]] = {}
    for c in sorted(chars):
        seen = counts.get(c)
        sound = SOUNDS.get(c) or min(seen, key=lambda s: (-seen[s], s)) if seen else lazy_pinyin(c)[0]
        sound = sound.replace("ü", "v")
        if sound.isascii() and sound.isalpha():
            rows.setdefault(sound, []).append(c)
    return {"rows": [[s, "".join(rows[s])] for s in sorted(rows)]}


def write(name: str, table: dict) -> None:
    head = f' "keep": {json.dumps(table["keep"])},\n' if "keep" in table else ""
    rows = ",\n".join(json.dumps(r, ensure_ascii=False) for r in table["rows"])
    qtext.TABLES.mkdir(exist_ok=True)
    (qtext.TABLES / name).write_text("{\n" + head + ' "rows": [\n' + rows + "\n]}\n", encoding="utf-8")


def audit() -> None:
    """列出語料轉繁後字形對不回簡體的字，供補 EXTRA。"""
    from utils.i18n_utils import I18nProcessor
    convert, tables = I18nProcessor().to_traditional, qtext.Tables.load()
    missed: Counter = Counter()
    for text in corpus():
        a, b = tables.fold(text)[0], tables.fold(convert(text))[0]
        if len(a) == len(b):
            missed.update((x, y) for x, y in zip(a, b) if x != y)
    for (x, y), n in missed.most_common(80):
        print(x, y, n)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", action="store_true")
    if parser.parse_args().audit:
        return audit()
    fold = build_fold()
    write("fold.json", fold)
    write("pinyin.json", build_pinyin(fold))


if __name__ == "__main__":
    main()
