#!/usr/bin/env python3
"""書稿自動檢查（DESIGN §7.3）。

    check_draft.py --template            # 套用在人工範本上，校準門檻
    check_draft.py FILE.jsonl            # 檢查草稿；每行 {"id","q","a"}，有失敗即 exit 1

「失敗」會讓 `checks.passed = false`；「提示」只供複查，不影響通過。
門檻以 820 條人工範本校準，結果見 README.md。
"""

import argparse
import collections
import difflib
import glob
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SEGMENTS = ROOT / "qa2_data" / "segments"

RATIO_MIN, RATIO_MAX = 0.6, 1.15
SHORT = 60          # 短於此字數的回答，比例沒有意義
NOVEL_HINT, NOVEL_MAX = 0.30, 0.42   # 書稿中來源沒有的相鄰兩字比例
OWN_BOOKS = {"坐禅", "坐禅1", "坐禅2", "坐禅问答录", "坐禅之问答录"}   # 口語稱「十年前的书」等，允許改寫為書名

DIGITS = {c: i for i, c in enumerate("零一二三四五六七八九")}
DIGITS.update({"〇": 0, "两": 2})
UNITS = {"十": 10, "百": 100, "千": 1000}
GRADE = re.compile(r"(?<=初[一二三])(?=[一二]?十[一二三四五六七八九]?岁)")      # 「初三十六岁」是初三、十六歲
NUMBER = re.compile(r"\d{1,2}(?:\.\d+)?[百千][万亿]*|\d+(?:\.\d+)?[万亿]*|[零〇一二两三四五六七八九十百千万亿]+")
NEGATION = re.compile(r"不|没|无|非|别|未|勿|莫")
TITLE = re.compile(r"《([^》]+)》")
MARKDOWN = re.compile(r"\*\*|^#{1,6} |^[-*] |```|^>|\[[^\]]*\]\(", re.M)
LEFTOVER = re.compile(r"以下是|整理后|书稿[:：]|作为AI|润色|优化后|改写")
MARKER = re.compile(r"^\s*[（(]?\d{1,2}(?:[）)、]|[.．](?!\d))", re.M)
PUNCT = re.compile(r"[\W_]+")


def cn_value(text):
    """中文數字轉整數；無法解讀（如「千万」「一一」）回傳 None。"""
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return float(text)
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([百千万亿]+)", text)
    if match:                               # 5百、36万亿
        scale = {"百": 10 ** 2, "千": 10 ** 3, "万": 10 ** 4, "亿": 10 ** 8}
        return float(match[1]) * math.prod(scale[c] for c in match[2])
    if len(text) > 1 and all(c in DIGITS for c in text):
        return float("".join(str(DIGITS[c]) for c in text))
    total = section = digit = 0
    seen = False
    for char in text:
        if char in DIGITS:
            digit, seen = DIGITS[char], True
        elif char in UNITS:
            section += (digit or (1 if char == "十" else 0)) * UNITS[char]
            seen = seen or char == "十"
            digit = 0
        else:
            if not seen:
                return None
            total = (total + section + digit) * (10 ** 4 if char == "万" else 10 ** 8)
            section = digit = 0
    return float(total + section + digit) if seen else None


def numbers(text):
    """十以上的數字，以及阿拉伯數字；個位中文數字多為虛指，不比對。"""
    found = collections.Counter()
    text = re.sub(r"(?<=\d)[,，](?=\d{3}(?!\d))", "", text)      # 5,000万
    text = GRADE.sub("，", text)
    text = re.sub(r"(?<=[一二两三四五六七八九])、(?=[百千万亿])", "", text)      # 一两、百
    for raw in NUMBER.findall(MARKER.sub("", TITLE.sub("", text))):
        if len(raw) == 2 and all(c in DIGITS for c in raw):
            continue                        # 「三五」「一二」是約數
        value = cn_value(raw)
        if value is None or (value < 10 and not raw[0].isdigit()):
            continue
        found[value] += 1
    return found


def bigrams(text):
    text = PUNCT.sub("", text)
    return [text[i:i + 2] for i in range(len(text) - 1)]


def traditional(text):
    """回傳簡體文字中的繁體字；沒有 opencc 時略過。"""
    try:
        import opencc
    except ImportError:
        return ""
    converter = traditional.__dict__.setdefault("cc", opencc.OpenCC("t2s"))
    keep = set("乾藉瞭著麽於馀吒")      # 吒：哪吒、僧伽吒经，簡體也用這個字
    return "".join(a for a in text if converter.convert(a) != a and a not in keep)


def simplified(text):
    """來源有少量繁體提問；轉成簡體再比對。沒有 opencc 時原樣回傳。"""
    try:
        import opencc
    except ImportError:
        return text
    return simplified.__dict__.setdefault("cc", opencc.OpenCC("t2s")).convert(text)


def restated(src_q, src_a):
    """回答開頭逐字複述提問的字數（依準則應刪除，不算漏內容）。"""
    q, a = PUNCT.sub("", src_q), PUNCT.sub("", src_a)
    end = same = 0
    for match in difflib.SequenceMatcher(None, q, a, autojunk=False).get_matching_blocks():
        if match.size < 3:
            continue
        if match.b - end > (30 if not end else 12):      # 開頭容許「下一個問題，某某」
            break
        end, same = match.b + match.size, same + match.size
    return end if same >= 10 else 0


def check(segment, q, a):
    """回傳 (失敗, 提示)。"""
    fails, hints = [], []
    src_q, src_a = (simplified(segment["verbatim"][k]) for k in "qa")
    source = src_q + "\n" + src_a
    plain = PUNCT.sub("", source)
    book = q + "\n" + a

    if src_a.strip() and not a.strip():
        fails.append("回答空白")
    if src_q.strip() and not q.strip():
        fails.append("提問空白")

    base = len(src_a) - restated(src_q, src_a)
    if base >= SHORT:
        if len(a) / base < RATIO_MIN:
            fails.append("回答過短 %.2f" % (len(a) / base))
        elif len(a) / len(src_a) > RATIO_MAX:
            fails.append("回答過長 %.2f" % (len(a) / len(src_a)))
    if len(src_q) >= SHORT:
        ratio = len(q) / len(src_q)
        if ratio < 0.5 or ratio > 1.2:
            hints.append("提問長度 %.2f" % ratio)

    have, src_values = numbers(book), set(numbers(re.sub(r"(?<=\d)\+(?=万)", "", source)))
    src_values |= {2000.0 + int(y) for y in re.findall(r"(?<!\d)([12]\d)年", source)}      # 17年 → 2017年
    small = {float(DIGITS[c]) for c in source if c in DIGITS}
    small |= {float(c) for c in re.findall(r"\d", source)}
    added = [v for v in have if v not in src_values and not (v < 10 and v in small)]
    if added:
        fails.append("新增數字 " + "、".join("%g" % v for v in added))
    lost = [v for v in numbers(src_a) if v not in have]
    if lost:
        hints.append("少了數字 " + "、".join("%g" % v for v in lost))

    for title in dict.fromkeys(TITLE.findall(book)):
        name = PUNCT.sub("", title)
        if name in plain:
            continue
        related = title in OWN_BOOKS or any(g in plain for g in bigrams(name) if g not in ("菩萨", "经文"))
        (hints if related else fails).append("改寫書名 《%s》" % title if related else "新增書名《%s》" % title)

    name = (segment["asker"]["name"] or "").strip()
    if len(name) >= 2 and re.match(re.escape(name) + r"\s*[，,。:：]", a):
        fails.append("回答以暱稱開頭")

    grams = bigrams(a)
    known = set(bigrams(source))
    if len(grams) >= SHORT:
        novel = sum(g not in known for g in grams) / len(grams)
        if novel > NOVEL_MAX:
            fails.append("新增文字過多 %.2f" % novel)
        elif novel > NOVEL_HINT:
            hints.append("新增文字 %.2f" % novel)

    neg_src, neg_book = len(NEGATION.findall(src_a)), len(NEGATION.findall(a))
    if neg_src >= 4 and not 0.6 <= neg_book / neg_src <= 1.2:
        hints.append("否定詞 %d→%d" % (neg_src, neg_book))

    if MARKDOWN.search(book):
        fails.append("含 Markdown")
    leftover = [m for m in LEFTOVER.findall(book) if m not in source]
    if leftover:
        fails.append("提示語殘留 " + "、".join(leftover))
    trad = traditional(book)
    if trad:
        fails.append("含繁體字 " + "".join(dict.fromkeys(trad)))
    return fails, hints


def load():
    segments = {}
    for path in sorted(glob.glob(str(SEGMENTS / "*.json"))):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        for segment in data["segments"]:
            segment["session_id"] = data["session_id"]
            segments[segment["id"]] = segment
    return segments


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", nargs="?")
    parser.add_argument("--template", action="store_true")
    args = parser.parse_args()
    segments = load()
    if args.template:
        rows = [(s, s["book"]["q"], s["book"]["a"]) for s in segments.values()
                if s["book"]["origin"] == "template"]
    elif args.file:
        rows = []
        for line in Path(args.file).read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                rows.append((segments[row["id"]], row["q"], row["a"]))
    else:
        parser.error("需要 FILE 或 --template")
    kinds, bad = collections.Counter(), 0
    for segment, q, a in rows:
        fails, hints = check(segment, q, a)
        bad += bool(fails)
        kinds.update("✗ " + re.split(r"[ 《]", f)[0] for f in fails)
        kinds.update("· " + h.split(" ")[0] for h in hints)
        if fails or (hints and args.file):
            print(segment["id"], "；".join(fails) or "通過", "｜", "；".join(hints))
    print("%d 段，未通過 %d（%.1f%%）" % (len(rows), bad, 100 * bad / max(1, len(rows))))
    for kind, count in kinds.most_common():
        print("  %s %d" % (kind, count))
    return 1 if bad and args.file else 0


if __name__ == "__main__":
    sys.exit(main())
