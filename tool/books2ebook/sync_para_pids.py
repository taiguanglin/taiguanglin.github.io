#!/usr/bin/env python3
"""對齊 `audio_map3/<series>.json` 的段落 pid 與已建置的 `ebook/<book>.html`。

為什麼需要這支工具
------------------
電子書段落的 `id` 是**文字雜湊**：`p-` + `md5(段落文字 + 段序)`[:8]
（見 `html_generator.py` 的 `slug_id`）。所以任何改動段落文字的正規化
（空白掃描、標點、繁簡…）都會換掉 pid，而 `audio_map3` 裡已校對好的
`start/end/confirmed` 是掛在 **pid** 上 → 重建 `ebook/` 之後那幾段會
**靜默失去 `data-start`**：注入器只是查不到對應元素，不會報錯。
真實案例：`2251ec4`（時間戳／冒號格式掃描）改了十來段（`67 年`→`67年`），
四十二章有 10 個 confirmed 段就這樣失去跟播；後續 rebuild 又讓楞伽／六祖／
楞嚴共 25 段（皆為尚未 reviewed 的講次）pid 失效——不先修好，等那些講次
校對完成時同樣會整批漏掉。

用法
----
    # 只檢查（測試失敗時先跑這個，看要動哪幾筆）
    tool/word_audio_map2/.venv/bin/python tool/books2ebook/sync_para_pids.py

    # 確認無誤後套用（只改 pid 與 text，其餘欄位原封不動）
    ... sync_para_pids.py --apply
    ... sync_para_pids.py --series lengqie --apply

比對規則
--------
* **先按「文件順序」對齊**（JSON 段序 vs 電子書段落順序），再用文字核對：
  段落 pid 帶段序（`md5(文字 + 段序)`），所以**任何一處合併／拆分都會讓
  後面所有段落的 pid 連帶換掉**；只靠文字配對會在「同一段文字出現多次」時
  產生歧義（實測《楞嚴經》有 79 筆），按順序對齊則沒有歧義。
* 對齊結果三種：
  1. **一對一**（文字相同）→ 只改 `pid`（文字相同則不需改）。
  2. **多對一（合併）**→ 舊的數段併成新的一段：文字取電子書的文字，
     時間取各舊段的**聯集**（零寬段不參與聯集——它的 start 只是錨點）；
     `conf` 取最小值、`confirmed` 只有在**所有**舊段都 confirmed 時才保留。
  3. **其他形狀**（舊 1 段 → 新數段＝拆分、插入、刪除）→ **不自動處理**，
     印出交人判。
* 舊版「文字唯一命中」的配對仍保留為對齊失敗時的後援。
* 除合併外只改 `pid` 與 `text`：`start`／`end`／`conf`／`method`／
  `confirmed`／`zero` 一律不動。零寬段（`zero: true` 或 `end <= start`）
  照樣可以重新配對——它們的 pid 同樣會失效，只是沒有時間可注入。
* 套用後請重建 `ebook/`（`cd tool/books2ebook && python3 gen_all.py`）
  並跑 `pytest tool/books2ebook/tests` 驗收（`test_follow_along_build.py`
  會直接檢查「reviewed 講次的每一段都有 data-start」）。
"""

import argparse
import difflib
import json
import os
import re
import sys
from html.parser import HTMLParser

TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(TOOL_DIR, "..", ".."))

# series → ebook 書號（與 config.BOOKS 的 BookConfig.series / number 對應）
SERIES_BOOKS = {
    "ganen": "04",
    "sishierzhang": "07",
    "lengqie": "08",
    "liuzutanjing": "09",
    "lengyanjing": "10",
}

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
             "link", "meta", "param", "source", "track", "wbr"}


def norm(text):
    """比對用正規化：去掉所有空白（PDF 抽取的換行／半形空白會漂移）。"""
    return re.sub(r"\s+", "", text or "")


class _ParagraphCollector(HTMLParser):
    """收集 `.para-block` 元素的 id → 純文字（只用標準庫，不依賴 lxml）。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0          # 目前已開啟的 .para-block 層數（0 = 不在段內）
        self.pid = None
        self.buf = []
        self.paras = {}

    def handle_starttag(self, tag, attrs):
        if tag in VOID_TAGS:
            return
        a = dict(attrs)
        if tag in ("p", "div") and "para-block" in (a.get("class") or "").split():
            if self.depth == 0:
                self.pid = a.get("id")
                self.buf = []
            self.depth += 1

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if tag in ("p", "div") and self.depth > 0:
            self.depth -= 1
            if self.depth == 0 and self.pid:
                self.paras[self.pid] = "".join(self.buf)

    def handle_data(self, data):
        if self.depth:
            self.buf.append(data)


def read_paragraph_index(html_path):
    p = _ParagraphCollector()
    with open(html_path, encoding="utf-8") as f:
        p.feed(f.read())
    return p.paras


def _is_zero_span(para):
    """零寬段（師父沒念）：`zero: true` 或 end <= start。"""
    if para.get("zero"):
        return True
    start, end = para.get("start"), para.get("end")
    if start is None or end is None:
        return False
    return end <= start


def _merge_times(entries):
    """合併多段的時間：取非零寬段的聯集；全部零寬則沿用第一段的錨點。"""
    real = [e for e in entries if not _is_zero_span(e)]
    if real:
        return (min(e["start"] for e in real), max(e["end"] for e in real), False)
    first = entries[0]
    return (first.get("start"), first.get("end"), True)


def _region_mapping(old_texts, new_texts):
    """在一個「有變動的區段」內，用**字元層比對**推導新舊段落的對應。

    段落層的 SequenceMatcher 會把「數處合併」併成一個粗略的 replace，
    而且《楞嚴經》這類書裡經文與講解是**交錯排印**的：同一段經文被切成
    兩塊、中間夾著師父的講解，合併後新段落的文字＝舊兩塊經文**跳過講解**
    串接起來的結果 → 純粹的順序對齊表不出來。

    故先把區段內的新舊文字各自接成一條字串（記住每個字屬於哪一段），
    再做字元層比對：由「相同字元的配對」回推段落對應。
    回傳 {old_index: set(new_index)}。
    """
    def _owners(texts):
        owner = []
        for i, t in enumerate(texts):
            owner.extend([i] * len(t))
        return owner

    o_owner = _owners(old_texts)
    n_owner = _owners(new_texts)
    o_all = "".join(old_texts)
    n_all = "".join(new_texts)
    mapping = {}
    sm = difflib.SequenceMatcher(a=o_all, b=n_all, autojunk=False)
    for a0, b0, size in sm.get_matching_blocks():
        for k in range(size):
            key = (o_owner[a0 + k], n_owner[b0 + k])
            mapping[key] = mapping.get(key, 0) + 1
    return mapping


def _lcs_len(a, b):
    """最長公共連續子字串長度（用 diff 的最長匹配區塊近似）。"""
    if not a or not b:
        return 0
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    return max([n for _, _, n in sm.get_matching_blocks()] or [0])


def _region_groups(old_seq, new_seq, o_idx, n_idx):
    """變動區段內分組：回傳 (groups, unresolved)。

    groups     : {new_index: [old_index, ...]}（新段落由哪些舊段落合成）
    unresolved : [(old_index, [new_index, ...])]（對不上的舊段）
    """
    o_texts = [old_seq[k] for k in o_idx]
    n_texts = [new_seq[k] for k in n_idx]
    mapping = _region_mapping(o_texts, n_texts)
    o_map = {local: global_ for local, global_ in enumerate(o_idx)}
    n_map = {local: global_ for local, global_ in enumerate(n_idx)}
    groups = {}
    unresolved = []
    per_old = {}
    for (oi, nj), count in mapping.items():
        per_old.setdefault(oi, {})[nj] = count
    prev_nj = None
    for oi in range(len(o_texts)):
        cand = per_old.get(oi, {})
        if not cand:
            best, best_score = None, 0
            for nj in range(len(n_texts)):
                score = _lcs_len(o_texts[oi], n_texts[nj])
                if score > best_score:
                    best, best_score = nj, score
            if best is None or best_score < max(4, len(o_texts[oi]) * 0.4):
                unresolved.append(o_map[oi])
                continue
            cand = {best: best_score}
        if len(cand) == 1:
            nj = next(iter(cand))
        else:
            mx = max(cand.values())
            tops = sorted(nj for nj, c in cand.items() if c == mx)
            if len(tops) > 1 and prev_nj is not None:
                tops.sort(key=lambda nj: (0 if nj >= prev_nj else 1,
                                         abs(nj - prev_nj)))
            nj = tops[0]
        groups.setdefault(n_map[nj], []).append(o_map[oi])
        prev_nj = nj
    return groups, unresolved


def plan_migration(series):
    """比對 JSON 與電子書，回傳要做的動作（不寫檔）。"""
    book = SERIES_BOOKS.get(series)
    if not book:
        raise SystemExit("未知系列：%s（沒有對應的電子書）" % series)
    json_path = os.path.join(REPO_ROOT, "audio_map3", "%s.json" % series)
    html_path = os.path.join(REPO_ROOT, "ebook", "%s.html" % book)
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    html_paras = read_paragraph_index(html_path)
    html_items = list(html_paras.items())          # 文件順序
    json_items = []
    for num in sorted(data.get("lectures", {}), key=lambda x: int(x)):
        for para in data["lectures"][num].get("paragraphs") or []:
            json_items.append((num, para))
    old_seq = [norm(p.get("text", "")) for _, p in json_items]
    new_seq = [norm(t) for _, t in html_items]
    updates, merges, problems, notes = [], [], [], []
    assign = []
    covered = set()
    sm = difflib.SequenceMatcher(a=old_seq, b=new_seq, autojunk=False)
    plan = {"series": series, "json_path": json_path, "html_path": html_path,
            "data": data, "updates": updates, "merges": merges,
            "problems": problems, "notes": notes,
            "json_items": json_items, "assign": assign}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                num, para = json_items[i1 + k]
                new_pid, new_text = html_items[j1 + k]
                covered.add(i1 + k)
                assign.append({"new_index": j1 + k, "old_index": i1 + k,
                               "old_pid": para.get("pid"),
                               "new_pid": new_pid, "new_text": new_text})
                if para.get("pid") != new_pid or para.get("text") != new_text:
                    updates.append({"lecture": num, "para": para,
                                    "old_pid": para.get("pid"),
                                    "new_pid": new_pid, "new_text": new_text})
        elif tag == "replace":
            groups, unresolved = _region_groups(
                old_seq, new_seq, list(range(i1, i2)), list(range(j1, j2)))
            for oi, cands in unresolved:
                problems.append({"lecture": json_items[oi][0], "kind": "unresolved",
                                 "text": old_seq[oi][:60],
                                 "detail": "舊段對不上新段落（候選 %s）" % cands})
                covered.add(oi)
            for nj in range(j1, j2):
                if nj not in groups:
                    notes.append({"lecture": json_items[i1][0] if i1 < len(json_items) else "?",
                                  "kind": "insert",
                                  "text": new_seq[nj][:60],
                                  "detail": "電子書新增段落（舊段被拆開）→ 以零寬佔位"})
                    assign.append({"new_index": nj, "old_index": None,
                                   "old_pid": None,
                                   "new_pid": html_items[nj][0],
                                   "new_text": html_items[nj][1],
                                   "placeholder": True})
            for nj, olds in sorted(groups.items()):
                olds = sorted(olds)
                nums = {json_items[oi][0] for oi in olds}
                if len(nums) > 1:
                    problems.append({"lecture": json_items[olds[0]][0],
                                     "kind": "cross-lecture",
                                     "text": old_seq[olds[0]][:60],
                                     "detail": "合併跨越講次邊界，需人工處理"})
                    covered.update(olds)
                    continue
                if len(olds) == 1:
                    oi = olds[0]
                    num, para = json_items[oi]
                    new_pid, new_text = html_items[nj]
                    assign.append({"new_index": nj, "old_index": oi,
                                   "old_pid": para.get("pid"),
                                   "new_pid": new_pid, "new_text": new_text})
                    if para.get("pid") != new_pid or para.get("text") != new_text:
                        updates.append({"lecture": num, "para": para,
                                        "old_pid": para.get("pid"),
                                        "new_pid": new_pid, "new_text": new_text})
                    covered.add(oi)
                    continue
                entries = [json_items[oi][1] for oi in olds]
                start, end, zero = _merge_times(entries)
                new_pid, new_text = html_items[nj]
                assign.append({"new_index": nj, "old_index": olds[0],
                               "old_pid": entries[0].get("pid"),
                               "new_pid": new_pid, "new_text": new_text,
                               "merged": [json_items[oi][1] for oi in olds]})
                merges.append({"lecture": json_items[olds[0]][0], "entries": entries,
                               "new_pid": new_pid, "new_text": new_text,
                               "start": start, "end": end, "zero": zero})
                covered.update(olds)
        elif tag == "delete":
            problems.append({"lecture": json_items[i1][0], "kind": "delete",
                             "text": old_seq[i1][:60],
                             "detail": "電子書已無對應段落"})
        elif tag == "insert":
            problems.append({"lecture": json_items[i1][0] if i1 < len(json_items) else "?",
                            "kind": "insert",
                            "text": new_seq[j1][:60],
                            "detail": "電子書新增段落（需重新對時）"})
    # 對齊不到的舊段：退回「文字唯一命中」配對；仍不唯一 → 交人判
    inv = {}
    for pid, text in html_paras.items():
        inv.setdefault(norm(text), []).append(pid)
    for idx, (num, para) in enumerate(json_items):
        if idx in covered:
            continue
        cands = inv.get(norm(para.get("text", "")), [])
        if len(cands) == 1:
            updates.append({"lecture": num, "para": para,
                            "old_pid": para.get("pid"),
                            "new_pid": cands[0], "new_text": para.get("text", "")})
        else:
            problems.append({"lecture": num, "kind": "ambiguous",
                             "text": para.get("text", "")[:60],
                             "detail": "文字命中 %d 個候選，需人工判斷" % len(cands)})
    return plan


def find_stale(series):
    """回傳 (json_path, html_path, stale)；stale 每筆為 dict。"""
    book = SERIES_BOOKS.get(series)
    if not book:
        raise SystemExit("未知系列：%s（沒有對應的電子書）" % series)
    json_path = os.path.join(REPO_ROOT, "audio_map3", "%s.json" % series)
    html_path = os.path.join(REPO_ROOT, "ebook", "%s.html" % book)
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    html_paras = read_paragraph_index(html_path)
    inv = {}
    for pid, text in html_paras.items():
        inv.setdefault(norm(text), []).append(pid)

    stale = []
    for num in sorted(data.get("lectures", {}), key=lambda x: int(x)):
        for para in data["lectures"][num].get("paragraphs") or []:
            pid = para.get("pid")
            if not pid or pid in html_paras:
                continue
            cands = inv.get(norm(para.get("text", "")), [])
            stale.append({"lecture": num, "pid": pid,
                          "text": para.get("text", ""),
                          "cands": cands,
                          "new_text": html_paras[cands[0]] if len(cands) == 1 else None})
    return json_path, html_path, stale


def _detect_indent(raw):
    """偵測原檔縮排（音校 UI 存回用 1 空格、build_maps.py 用 2 空格），
    照原樣寫回才不會整檔重排、產生數萬行無謂 diff。"""
    m = re.search(r"\n( +)\"", raw)
    return len(m.group(1)) if m else 2


def _dump(data, indent, trailing_newline):
    out = json.dumps(data, ensure_ascii=False, indent=indent)
    return out + ("\n" if trailing_newline else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description="同步 audio_map3 段落 pid")
    ap.add_argument("--series", help="只處理某一系列（預設全部五系列）")
    ap.add_argument("--apply", action="store_true",
                    help="實際改寫 pid/text（預設只檢查）")
    args = ap.parse_args(argv)

    series_list = [args.series] if args.series else sorted(SERIES_BOOKS)
    total = ambiguous = applied = 0
    for series in series_list:
        plan = plan_migration(series)
        book = SERIES_BOOKS[series]
        ups, mgs, probs = plan["updates"], plan["merges"], plan["problems"]
        if not (ups or mgs or probs):
            print("OK  %s：pid 與 ebook/%s.html 完全一致" % (series, book))
            continue
        total += len(ups) + len(mgs)
        print("WARN %s：%d 段 pid 對不上、%d 處需合併、%d 筆待人工處理"
              % (series, len(ups), len(mgs), len(probs)))
        for row in probs:
            ambiguous += 1
            print("  ?  L%-3s [%s] %s" % (row["lecture"], row["kind"], row["detail"]))
            print("       %s" % row["text"])
        for row in plan.get("notes", []):
            print("  ·  L%-3s [%s] %s" % (row["lecture"], row["kind"], row["detail"]))
            print("       %s" % row["text"])
        for m in mgs:
            print("  ~  L%-3s 合併 %d 段 → %s（時間取聯集）"
                  % (m["lecture"], len(m["entries"]), m["new_pid"]))
            print("       %s" % m["new_text"][:56])
        structural = [r for r in probs if r["kind"] != "ambiguous"]
        if not args.apply or (not ups and not mgs) or structural:
            if args.apply and structural:
                print("  !! 有結構性差異（新增／刪除／拆分），不自動套用，請人工處理")
            continue
        n_upd, n_merge, n_new = apply_plan(plan)
        applied += n_upd + n_merge
        print("  => 已改寫 %s：更新 %d 筆、合併 %d 筆、新增佔位 %d 筆"
              % (plan["json_path"], n_upd, n_merge, n_new))
        if plan.get("unreviewed"):
            print("  !! 受影響講次已標回未校對（reviewed=false）：L%s"
                  % ", L".join(str(n) for n in plan["unreviewed"]))
    if applied:
        print("\n下一步：cd tool/books2ebook && python3 gen_all.py"
              "（重建後再跑 pytest tool/books2ebook/tests）")
    elif total:
        print("\n合計 %d 筆待重新配對%s。"
              % (total, "，其中 %d 筆有歧義需人工判斷" % ambiguous if ambiguous else ""))
    return 1 if ambiguous else 0


def apply_plan(plan):
    """套用計畫：依**新電子書的段落順序**重建 JSON 的段落清單。

    回傳 (更新筆數, 合併筆數, 新增佔位筆數)。
    """
    data = plan["data"]
    assign = sorted(plan["assign"], key=lambda a: a["new_index"])
    by_lecture = {}
    cur = None
    for a in assign:
        if a.get("old_index") is not None:
            cur = plan["json_items"][a["old_index"]][0]
        by_lecture.setdefault(cur, []).append(a)
    # 段落**結構**變動（合併／拆分）的講次：人工校對過的時間對位已不再
    # 可靠 → 把 reviewed 標回 false，等人重新複核（規則 13：reviewed 是
    # 跟播的唯一開關，不能留著舊的「已校對」假象）。
    affected = set(m["lecture"] for m in plan["merges"])
    affected |= set(n["lecture"] for n in plan.get("notes", []))
    plan["unreviewed"] = []
    for num in sorted(affected):
        lec = data.get("lectures", {}).get(num)
        if lec and lec.get("reviewed"):
            lec["reviewed"] = False
            plan["unreviewed"].append(num)
    return _write_back(plan, data, by_lecture)


def _write_back(plan, data, by_lecture):
    """把重建後的段落寫回 JSON（保留原本縮排與結尾換行）。"""
    n_upd = n_merge = n_new = 0
    for lect, items in by_lecture.items():
        lec = data.get("lectures", {}).get(lect)
        if lec is None:
            continue
        out = []
        for a in items:
            if a.get("merged"):
                entries = a["merged"]
                merged = dict(entries[0])
                merged["pid"] = a["new_pid"]
                merged["text"] = a["new_text"]
                start, end, zero = _merge_times(entries)
                merged["start"] = start
                merged["end"] = end
                if zero:
                    merged["zero"] = True
                else:
                    merged.pop("zero", None)
                confs = [e.get("conf") for e in entries
                         if isinstance(e.get("conf"), (int, float))]
                if confs:
                    merged["conf"] = min(confs)
                merged["confirmed"] = all(e.get("confirmed") for e in entries)
                out.append(merged)
                n_merge += 1
                continue
            if a.get("placeholder"):
                out.append({"pid": a["new_pid"], "text": a["new_text"],
                            "start": 0, "end": 0, "conf": 0, "method": "miss",
                            "confirmed": False, "zero": True})
                n_new += 1
                continue
            para = plan["json_items"][a["old_index"]][1]
            if para.get("pid") != a["new_pid"] or para.get("text") != a["new_text"]:
                n_upd += 1
            para["pid"] = a["new_pid"]
            para["text"] = a["new_text"]
            out.append(para)
        lec["paragraphs"] = out
    with open(plan["json_path"], encoding="utf-8") as f:
        raw = f.read()
    with open(plan["json_path"], "w", encoding="utf-8") as f:
        f.write(_dump(data, _detect_indent(raw), raw.endswith("\n")))
    return n_upd, n_merge, n_new


if __name__ == "__main__":
    sys.exit(main())
