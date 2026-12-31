"""產生管理頁的共用檔 `shared/`，或把整頁複製到公開目錄。

  build.py                 重建 shared/（schema 副本、固定序列化、簡繁對照表）
  build.py --check         只檢查 shared/ 是否為最新
  build.py --out qa2_admin 只複製上線需要的檔案（不含 dev/、README、本檔）

`shared/canonical.js` 與 `*.schema.json` 是 `tool/qa2/schema/` 的逐位元副本，不要在這裡改。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SCHEMA = HERE.parent / "schema"
SHARED = HERE / "shared"
COPIES = {
    "canonical.js": SCHEMA / "canonical.mjs",
    "segments.schema.json": SCHEMA / "segments.schema.json",
    "toc.schema.json": SCHEMA / "toc.schema.json",
}
PUBLIC = ["index.html", "admin.css", "js", "shared"]


def s2t_table() -> str:
    """瀏覽器預覽用的對照表：逐字表，加上「逐字轉會轉錯」的詞。規則以發布用的 Python 版為準。"""
    sys.path.insert(0, str(REPO / "tool/word2ebook"))
    import opencc
    from utils import i18n_utils
    from utils.i18n_utils import I18nProcessor

    i18n = I18nProcessor()
    convert = i18n.to_traditional
    folder = Path(opencc.__file__).parent / "dictionary"

    def keys(*names):
        lines = [line for name in names for line in (folder / name).read_text(encoding="utf-8").splitlines()]
        return [line.split("\t")[0] for line in lines if "\t" in line]

    # 發布版另有自己的修正表；鍵是繁體，要換回簡體才會出現在原文裡。
    fixes = [*i18n.variant_char_map, *i18n_utils._CONTEXT_FIXES, *i18n_utils._TRAD_FINAL_FIXES]
    fixes += [i18n.opencc_t2s.convert(k) for k in fixes]
    singles = keys("STCharacters.txt", "TSCharacters.txt", "TWVariants.txt") + [k for k in fixes if len(k) == 1]
    chars = {c: convert(c) for c in singles}
    chars = {c: t for c, t in chars.items() if t != c and len(t) == 1}
    words = {}
    for word in keys("STPhrases.txt", "TWPhrases.txt") + [k for k in fixes if len(k) > 1]:
        right = convert(word)
        if right != "".join(chars.get(c, c) for c in word):
            words[word] = right
    # 較短的詞已經能得到同樣結果時，不必再列長詞。
    for word in sorted(words, key=len, reverse=True):
        rest = {k: v for k, v in words.items() if k != word and k in word} if len(word) > 2 else {}
        if rest and replace(word, chars, rest) == words[word]:
            del words[word]
    # 看前後文的修正，依發布版的順序套在轉換結果上。這些正規式兩種語言寫法相同。
    rules = [[getattr(i18n_utils, name).pattern, right] for name, right in (
        ("_ONLY_OVERCONVERT_RE", "只"), ("_HOU_OVERCONVERT_RE", "後"), ("_LI_INSIDE_RE", "裡"),
        ("_YUN_SAY_RE", "云"), ("_MIAN_FACE_RE", "面"), ("_XIAN_ALL_RE", "咸"))]
    return json.dumps({"chars": chars, "words": words, "rules": rules}, ensure_ascii=False, indent=0, sort_keys=True) + "\n"


def replace(text, chars, words):
    out, i = [], 0
    longest = max(map(len, words), default=1)
    while i < len(text):
        for size in range(min(longest, len(text) - i), 1, -1):
            if text[i:i + size] in words:
                out.append(words[text[i:i + size]])
                i += size
                break
        else:
            out.append(chars.get(text[i], text[i]))
            i += 1
    return "".join(out)


def expected() -> dict[str, bytes]:
    files = {name: source.read_bytes() for name, source in COPIES.items()}
    files["s2t.json"] = s2t_table().encode("utf-8")
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    files = expected()
    stale = [n for n, data in files.items()
             if not (SHARED / n).exists() or (SHARED / n).read_bytes() != data]
    if args.check or args.out:
        for name in stale:
            print("✗ 需要重建：shared/" + name)
        if stale:
            return 1
    else:
        SHARED.mkdir(exist_ok=True)
        for name in stale:
            (SHARED / name).write_bytes(files[name])
        print("更新", "、".join(stale) if stale else "無變動")
    if args.out:
        for name in PUBLIC:
            source, target = HERE / name, args.out / name
            if source.is_dir():
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(source, target)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(source, target)
        print("已複製到", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
