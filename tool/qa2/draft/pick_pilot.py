#!/usr/bin/env python3
"""挑選 50 段試稿 → `build/pilot.json`（固定種子，可重現）。

五大篇各佔固定名額；同一篇內輪流取不同來源、年代與長度。
2025-05 以前的篇別取自 Excel 新目錄，之後的由舊目錄節點多數決推得。
"""

import collections
import json
import random
import re
from pathlib import Path

from check_draft import ROOT, load

QUOTA = {"义理": 15, "修心": 17, "消业": 6, "生活": 6, "其他": 6}
SEED = 20270101


def main():
    segments = load()
    rows = json.loads((ROOT / "tool/qa2/migrate/reference/excel_new_toc.json").read_text(encoding="utf-8"))
    part_of = {key: re.sub(r"^\d+", "", path[0]) for key, path in rows.items()}
    votes = collections.defaultdict(collections.Counter)
    for key, part in part_of.items():
        if key in segments:
            votes[segments[key]["toc"]["legacy"]][part] += 1

    def part(segment):
        if segment["id"] in part_of:
            return part_of[segment["id"]]
        vote = votes.get(segment["toc"]["legacy"])
        return vote.most_common(1)[0][0] if vote else None

    def bucket(segment):
        size = len(segment["verbatim"]["a"])
        return (segment["session_id"].split("-")[3], segment["session_id"][:4],
                "短" if size < 150 else "中" if size < 600 else "長")

    rng, picked = random.Random(SEED), []
    for name, quota in QUOTA.items():
        groups = collections.defaultdict(list)
        for segment in segments.values():
            if segment["book"]["origin"] != "template" and part(segment) == name \
                    and segment["verbatim"]["q"].strip() and len(segment["verbatim"]["a"]) >= 30:
                groups[bucket(segment)].append(segment["id"])
        keys = sorted(groups)
        rng.shuffle(keys)
        chosen, seen = [], collections.Counter()
        while len(chosen) < quota:
            key = min((k for k in keys if groups[k]), key=lambda k: (seen[k], keys.index(k)))
            chosen.append(groups[key].pop(rng.randrange(len(groups[key]))))
            seen[key] += 1
        picked += [{"id": i, "part": name} for i in chosen]
    out = Path(__file__).resolve().parent / "build" / "pilot.json"
    out.write_text(json.dumps(picked, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(picked), "段 →", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
