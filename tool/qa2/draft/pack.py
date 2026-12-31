#!/usr/bin/env python3
"""把手寫格式的書稿轉成 `check_draft.py` 讀的 JSONL。

    pack.py LIST.json OUT.jsonl DRAFT.txt [DRAFT.txt ...]

LIST.json 是 `[{"id": …}, …]`；草稿每段以 `@@ 序號 | 標記 | 建議不收理由` 開頭
（後兩欄可省略，多個標記用逗號分隔），提問與回答之間以單獨一行 `--` 分開。
"""

import json
import re
import sys
from pathlib import Path


def main():
    listing, out, *drafts = sys.argv[1:]
    ids = [row["id"] for row in json.loads(Path(listing).read_text(encoding="utf-8"))]
    rows = {}
    for draft in drafts:
        text = Path(draft).read_text(encoding="utf-8")
        for block in re.split(r"^@@ ", text, flags=re.M)[1:]:
            head, body = block.split("\n", 1)
            number, flags, exclude, *_ = [part.strip() for part in head.split("|")] + ["", ""]
            q, a = re.split(r"^--$", body, maxsplit=1, flags=re.M)
            key = ids[int(number) - 1]
            if key in rows:
                raise SystemExit(f"第 {number} 段重複")
            rows[key] = {"id": key, "q": q.strip(), "a": a.strip(),
                         "flags": [f.strip() for f in flags.split(",") if f.strip()],
                         "suggest_exclude": exclude or None}
    missing = [i for i, key in enumerate(ids, 1) if key not in rows]
    if missing:
        raise SystemExit(f"缺少第 {missing} 段")
    Path(out).write_text("".join(json.dumps(rows[key], ensure_ascii=False) + "\n" for key in ids), encoding="utf-8")
    print(len(rows), "段 →", out)


if __name__ == "__main__":
    main()
