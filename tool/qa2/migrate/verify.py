"""階段 1 驗收：直接拿原始來源與 `qa2_data/` 比對，不使用匯入程式的判斷結果。

人工開始編輯後口語稿會被修正，本檢查只在匯入當下有意義。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "schema"), str(ROOT / "migrate")]
import check_data  # noqa: E402
import sources as src  # noqa: E402

DATA = check_data.DATA

# 來源欄位空白或混欄，匯入時補字或移除署名的段落（REPORT.md 有逐一列出）
REPAIRED = {
    "question-54c260693682", "question-abac2d078a68",
    "question-0065a7ee447e", "question-e9648f6d7fdf", "question-22e2ca8ecd7b",
}


def squeeze(text: str | None) -> str:
    return re.sub(r"[\s\x00]+", "", text or "")


def main() -> int:
    fails: list[str] = []

    def expect(label: str, ok: bool, detail: str = "") -> None:
        print("✓" if ok else "✗", label, detail)
        if not ok:
            fails.append(label)

    errors = check_data.check()
    expect("格式與內部一致性", not errors, "; ".join(errors[:3]))

    sessions = check_data.load_segments()
    segs = {g["id"]: g for s in sessions for g in s["segments"]}
    redirects = json.loads((DATA / "legacy_redirects.json").read_text(encoding="utf-8"))
    anchors, merged = redirects["anchors"], redirects["merged"]

    # 口語稿：同一場所有文字依序相接後，必須與來源逐字相同
    raw_ids, changed = set(), set()
    old = {s["session_id"]: s for _, s in src.load_sessions()}
    expect("場次相同", set(old) == {s["session_id"] for s in sessions}, str(len(old)))
    for session in sessions:
        source = old[session["session_id"]]["segments"]
        raw_ids |= {g["question_id"] for g in source}
        groups: dict[str, list[str]] = {}
        for g in source:
            groups.setdefault(merged.get(g["question_id"], g["question_id"]), []).append(g)
        mine = {g["id"]: g["verbatim"] for g in session["segments"]}
        extra = [k for k in mine if k not in groups]
        for gid, parts in groups.items():
            want_q = squeeze("".join(p["q_text"] or "" for p in parts))
            want_a = squeeze("".join(p["answer_text"] or "" for p in parts))
            got_q, got_a = squeeze(mine[gid]["q"]), squeeze(mine[gid]["a"])
            if (want_q, want_a) == (got_q, got_a):
                continue
            tails = [(squeeze(mine[k]["q"]), squeeze(mine[k]["a"])) for k in extra]
            if any((want_q, want_a) == (got_q + q, got_a + a) for q, a in tails):
                continue  # 拆成兩段，接回後相同
            if not want_a and (got_q, got_a) == ("", want_q):
                continue  # 師父自白由提問欄移到回答欄
            changed.add(gid)
    gone = {i for i in raw_ids if i not in segs and i not in merged}
    expect("原始段落都有去處", not gone, f"{len(raw_ids)} 段")
    expect("口語稿逐字相同（已知補字除外）", changed == REPAIRED, f"例外 {sorted(changed ^ REPAIRED)}")

    # 時間：除拆分與分檔場次外，起訖與來源相同
    fixed = {k for k in json.loads((src.REFERENCE / "time_fixes.json").read_text(encoding="utf-8"))
             if not k.startswith("_")}
    drift = set()
    for sid, s in old.items():
        if len(s.get("media_parts") or []) > 1:
            continue
        for g in s["segments"]:
            gid = g["question_id"]
            if gid in merged or g.get("two_part_group"):
                continue
            want = [] if g.get("zero") else [list(p) for p in (g.get("parts") or [(g["start"], g["end"])])]
            got = [[p["start"], p["end"]] for p in segs[gid]["audio"]["parts"]]
            if len(want) != len(got) or any(abs(a - b) > 0.002 for w, h in zip(want, got) for a, b in zip(w, h)):
                drift.add(gid)
    allowed = fixed | {"question-d66f8ef6710f"}
    expect("音頻起訖與來源相同（拆分與已列出的更正除外）", drift == allowed, f"例外 {sorted(drift ^ allowed)}")

    cards, _ = src.load_cards()
    lost = [c["qid"] for c in cards if c["qid"] not in anchors or c["aid"] not in anchors]
    expect("舊問答卡全部可轉址", not lost, f"{len(cards)} 張")
    images = {i["file"] for c in cards for i in c["images"]}
    expect("插圖全部匯入", images == {p.name for p in (DATA / "images").iterdir()}, f"{len(images)} 張")

    # 範本：由資料組回 docx 文字，順序與內容都要相同
    toc = {n["id"]: n for n in json.loads((DATA / "toc/new.json").read_text(encoding="utf-8"))["nodes"]}

    def path_of(node_id: str) -> tuple:
        out = []
        while node_id:
            out.append(toc[node_id]["order"])
            node_id = toc[node_id]["parent"]
        return tuple(reversed(out))

    book = sorted((g for g in segs.values() if g["book"]["origin"] == "template"),
                  key=lambda g: (path_of(g["toc"]["new"]), g["toc"]["new_order"]))
    template = src.load_template()
    expect("範本條數", len(book) == len(template), str(len(book)))
    diff = []
    for number, (seg, item) in enumerate(zip(book, template), 1):
        line = seg["book"].get("byline") or {
            "name": seg["asker"]["name"], "date": seg["asked_on"] or seg["answered_on"]}
        q = (f"{line['name']}：" if line["name"] else "") + seg["book"]["q"]
        q += f"（{line['date']}）" if line["date"] else ""
        a = f"Taiguanglin：{seg['book']['a']}" if seg["book"]["a"] else ""
        if q != item["q_raw"].rstrip() or a != item["a_raw"].replace("Taiguangli：", "Taiguanglin：", 1):
            diff.append(number)
    expect("範本文字與順序相同", not diff, f"不同：{diff[:20]}")

    leak = [p.name for p in DATA.rglob("*.json")
            if re.search(r"/Users/|/home/|mp3_path|srt_file", p.read_text(encoding="utf-8"))]
    expect("沒有個人電腦路徑", not leak)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
