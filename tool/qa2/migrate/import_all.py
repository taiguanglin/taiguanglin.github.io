"""把舊系統的資料匯入 `qa2_data/`，並產出對帳報告 `REPORT.md`。

可重複執行，結果只取決於輸入。會整批覆寫 `qa2_data/`，所以一旦有人在新系統
改過資料（`qa2_data/.frozen` 存在）就拒絕執行。

報告會公開，只能寫 ID 與數字，不可寫入提問內容或暱稱。
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "schema"))
import canonical  # noqa: E402
import sources as src  # noqa: E402
from sources import REFERENCE, REPO, containment, dice, grams, norm  # noqa: E402

OUT = REPO / "qa2_data"
REPORT = Path(__file__).resolve().parent / "REPORT.md"

SIGN = "Taiguanglin："
MISSING_Q = "（此问题丢失或未收集到）"

# 舊音頻資料併成一段、但範本收在不同章節的兩題：依文字標記拆開，新段沿用舊問答卡的 ID。
# cut＝(前段結束, 後段開始)，取自該場 SRT；None 表示無音訊。
SPLITS = [
    {"id": "question-4de0f01ae02d", "new": "question-7ced7852047e",
     "q": "也顺便求师父开示", "a": "提问请法也有功德", "asked_time": "10:27", "cut": None},
    {"id": "question-d66f8ef6710f", "new": "question-a8ff2ac83f25",
     "q": "在佛经中出现无生法忍", "a": "下一个问题，无生法忍", "asked_time": None, "cut": (1023.5, 1027.9)},
]
# 收場白只存了第一句的場次 → 有完整文字的 Excel 列
EDGE_TEXT = {("2025-01-18-wechat", "closing"): 4604}


def newline(text: str | None) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    return canonical.CONTROL.sub("", text).strip()      # 來源有一段結尾帶 NUL


def parse_when(raw: str | None) -> tuple[str | None, str | None]:
    """提問時間 → (日期, 時分)。只有時刻者日期為 None。"""
    text = (raw or "").replace("\xa0", " ").strip()
    m = re.match(r"(\d{4})[-./年](\d{1,2})[-./月](\d{1,2})日?(?:\s+|$)(.*)$", text)
    day, rest = (f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}", m[4]) if m else (None, text)
    t = re.match(r"(\d{1,2}):(\d{2})(?::(\d{2}))?$", rest.strip())
    clock = f"{int(t[1]):02d}:{t[2]}" + (f":{t[3]}" if t[3] else "") if t else None
    return day, clock


def title_key(path) -> tuple:
    return tuple(re.sub(r"^\d+", "", str(p)).replace("著", "着").strip() for p in path)


class Importer:
    def __init__(self) -> None:
        src.check_inputs()
        self.durations = json.loads((REFERENCE / "audio_durations.json").read_text(encoding="utf-8"))
        self.issues: dict[str, list[str]] = defaultdict(list)
        self.stats: dict[str, object] = {}
        self.sessions: list[dict] = []
        self.segs: dict[str, dict] = {}
        self.home: dict[str, dict] = {}
        self.merged: dict[str, str] = {}
        self.links: dict[str, list[str]] = defaultdict(list)
        self.raw: dict[str, tuple[str, str]] = {}
        self.excel_rows = src.load_excel()

    def ref(self, seg_id: str) -> str:
        return f"`{seg_id}`（{self.home[seg_id]['session_id']} #{self.segs[seg_id]['seq']}）"

    # ---------- 段落與音頻 ----------

    def parts(self, files: list[dict], spans) -> list[dict]:
        """舊時間軸上的區間 → 各檔案內的秒數；跨檔的區間會拆開。"""
        if len(files) == 1:
            return [{"file": files[0]["file"], "start": round(a, 3), "end": round(b, 3)} for a, b in spans]
        out = []
        for a, b in spans:
            base = 0.0
            for i, f in enumerate(files):
                last = i == len(files) - 1
                lo, hi = max(a, base), b if last else min(b, base + f["span"])
                if hi - lo > 0.05:
                    # 跨到下一檔時，前半段播到該檔真正的結尾
                    end = self.durations[f["file"]] if not last and b > base + f["span"] else hi - base
                    out.append({"file": f["file"], "start": round(lo - base, 3), "end": round(end, 3)})
                base += f["span"]
        return out

    def edge(self, item: dict | None, files: list[dict]) -> dict | None:
        if not item:
            return None
        timed = not item.get("zero") and item.get("start") is not None and item.get("end") is not None
        timed = timed and item["end"] > item["start"]
        text = newline(item.get("text") or item.get("text_preview"))
        parts = self.parts(files, [(item["start"], item["end"])]) if timed else []
        return {"text": text, "parts": parts} if text or parts else None

    def load_segments(self) -> None:
        n = 0
        groups: dict[str, dict] = {}
        counts = Counter()
        for folder, old in src.load_sessions():
            files = src.session_files(old)
            sid = old["session_id"]
            session = {
                "session_id": sid,
                "date": old["date"],
                "source": sid.split("-", 3)[3],
                "audio_files": [{"file": f["file"], "duration": self.durations[f["file"]]} for f in files],
                "opening": self.edge(old.get("opening"), files),
                "closing": self.edge(old.get("closing"), files),
                "segments": [],
            }
            self.sessions.append(session)
            for seq, g in enumerate(old["segments"], 1):
                n += 1
                counts[folder] += 1
                gid = g["question_id"]
                for card in g.get("chapter_question_ids") or []:
                    self.links[card].append(gid)
                q, a = newline(g["q_text"]), newline(g["answer_text"])
                self.raw[gid] = (q, a)
                if not q and newline(g.get("q_preview")):
                    q = newline(g["q_preview"])
                    self.issues["提問空白，改用 q_preview"].append(f"`{gid}`")
                none = bool(g.get("zero"))
                spans = [] if none else (g.get("parts") or [(g["start"], g["end"])])
                day, clock = parse_when(g.get("question_time"))
                seg = {
                    "id": gid, "n": n, "seq": seq,
                    "asker": {"name": g["questioner"].strip(), "anonymous": False},
                    "asked_on": day, "asked_time": clock, "answered_on": old["date"],
                    "verbatim": {"q": q, "a": a},
                    "book": {"q": "", "a": "", "status": "none", "origin": None, "model": None,
                             "rules_version": None, "reviewed_at": None, "checks": None},
                    "publish": {"in_book": True, "suggest_exclude": None},
                    "toc": {"new": None, "new_order": None, "legacy": None, "legacy_order": None},
                    "tags": [],
                    "audio": {"none": none, "parts": self.parts(files, spans), "tail": None,
                              "heard_at": (g.get("meta") or {}).get("lastPlayed")},
                    "images": [], "flags": [], "trad_overrides": [],
                }
                if none:
                    counts["none"] += 1
                    counts["none_with_start"] += g.get("start") is not None
                key = g.get("two_part_group")
                if key and key in groups:
                    first = groups[key]
                    for side in ("q", "a"):
                        first["verbatim"][side] = "\n".join(
                            t for t in (first["verbatim"][side], seg["verbatim"][side]) if t)
                    first["audio"]["parts"] += seg["audio"]["parts"]
                    self.merged[gid] = first["id"]
                    continue
                if key:
                    groups[key] = seg
                self.segs[gid] = seg
                self.home[gid] = session
                session["segments"].append(seg)
        self.fix_times()
        self.split_segments(n)
        self.complete_edges()
        self.stats.update(
            sessions=len(self.sessions), raw_segments=n, by_folder=dict(counts), segments=len(self.segs))

    def fix_times(self) -> None:
        fixes = json.loads((REFERENCE / "time_fixes.json").read_text(encoding="utf-8"))
        for gid, spans in fixes.items():
            if gid.startswith("_"):
                continue
            audio = self.segs[gid]["audio"]
            show = lambda v: "、".join(f"{a:g}–{b:g}" for a, b in v)  # noqa: E731
            before = [(p["start"], p["end"]) for p in audio["parts"]]
            audio["parts"] = self.parts([{"file": audio["parts"][0]["file"]}], spans)
            self.issues["音頻起訖與來源不同，已依 time_fixes.json 更正"].append(
                f"{self.ref(gid)}：{show(before)} → {show(spans)}")

    def split_segments(self, n: int) -> None:
        for i, rule in enumerate(SPLITS, 1):
            first = self.segs[rule["id"]]
            session = self.home[rule["id"]]
            second = json.loads(json.dumps(first))
            second.update(id=rule["new"], n=n + i, asked_time=rule["asked_time"] or first["asked_time"])
            for side in ("q", "a"):
                text = first["verbatim"][side]
                if text.count(rule[side]) != 1:
                    raise SystemExit(f"拆分標記不唯一：{rule['id']} {side}")
                at = text.index(rule[side])
                first["verbatim"][side], second["verbatim"][side] = text[:at].strip(), text[at:].strip()
            if rule["cut"]:
                (one,), (two,) = first["audio"]["parts"], second["audio"]["parts"]
                one["end"], two["start"] = rule["cut"]
            self.segs[second["id"]] = second
            self.home[second["id"]] = session
            session["segments"].insert(session["segments"].index(first) + 1, second)
            self.issues["一段拆成兩段（切點已由兩套辨識模型核對）" if rule["cut"] else "一段拆成兩段（無音訊）"].append(
                f"`{rule['id']}` → 另立 {self.ref(second['id'])}")

    def complete_edges(self) -> None:
        rows = {r["row"]: r for r in self.excel_rows}
        for (sid, place), number in EDGE_TEXT.items():
            edge = next(s for s in self.sessions if s["session_id"] == sid)[place]
            text = re.sub(r"^.*?说：\n", "", newline(rows[number]["a"]))
            if not norm(text).startswith(norm(edge["text"])):
                raise SystemExit(f"{sid} {place} 的補充文字與原文不符")
            edge["text"] = text
            self.issues["開場或收場文字不完整，取自 Excel"].append(f"`{sid}#{place}` ← 第 {number} 列")

    def edge_match(self, text: set) -> str | None:
        """文字是否為某場的開場或收場白。"""
        score, sid, place = max(
            (containment(text, grams(s[p]["text"])), s["session_id"], p)
            for s in self.sessions for p in ("opening", "closing") if s[p] and len(norm(s[p]["text"])) > 20)
        return f"{sid}#{place}" if score >= 0.4 else None

    def from_excel(self, text: str, side: str) -> str:
        """舊電子書的簡體頁混有繁體字，能在 Excel 找到同一段時改用 Excel 的文字。"""
        want = norm(text).replace("著", "着")
        for row in self.excel_rows:
            if want and norm(row[side]).replace("著", "着").endswith(want):
                source = newline(row[side])
                return source[-len(text):] if norm(source[-len(text):]).replace("著", "着") == want else source
        return text

    # ---------- 舊問答卡 ----------

    def target(self, gid: str) -> str:
        return self.merged.get(gid, gid)

    def map_cards(self) -> None:
        self.cards, self.nodes = src.load_cards()
        whole = {k: grams(s["verbatim"]["q"] + s["verbatim"]["a"]) for k, s in self.segs.items()}
        by_date = defaultdict(list)
        for k, s in self.segs.items():
            by_date[s["answered_on"]].append(k)
        how = Counter()
        self.anchors: dict[str, str] = {}
        self.card_of: dict[str, list[tuple[float, dict]]] = defaultdict(list)
        for card in self.cards:
            text = grams(card["q"] + card["a"])
            score = lambda k: (containment(text, whole[k]), dice(text, whole[k]))  # noqa: E731
            dest = None
            if card["qid"] in self.segs or card["qid"] in self.merged:
                dest, via = self.target(card["qid"]), "同一 ID"
            elif card["qid"] in self.links:
                dest, via = max(map(self.target, self.links[card["qid"]]), key=score), "既有章節連結"
            if dest is None or score(dest)[0] < 0.5:
                pool = by_date.get(card["when"][:10]) or []
                best = max(pool, key=score, default=None)
                if best is None or score(best)[0] < 0.6:
                    best = max(self.segs, key=score)
                if score(best)[0] >= 0.6:
                    if dest and best != dest:
                        self.issues["既有連結與內容不符，改依內容對應"].append(
                            f"`{card['qid']}`：`{dest}` → {self.ref(best)}")
                    if best != dest:
                        dest, via = best, "內容比對"
            if dest is None:
                dest, via = self.edge_match(text), "開場或收場"
            if dest is None:
                self.issues["舊問答卡沒有去處"].append(f"`{card['qid']}`（第 {card['chapter']} 章，{card['when'][:10]}）")
                continue
            how[via] += 1
            self.anchors[card["qid"]] = self.anchors[card["aid"]] = dest
            if "#" in dest:
                self.issues["舊問答卡對到開場或收場"].append(f"`{card['qid']}` → `{dest}`")
                continue
            self.card_of[dest].append((score(dest)[1], card))
            if score(dest)[0] < 0.5:
                self.issues["對應的內容相似度偏低"].append(f"`{card['qid']}` → {self.ref(dest)}")
        self.stats["cards"] = len(self.cards)
        self.stats["card_via"] = dict(how)
        shared = {k: len(v) for k, v in self.card_of.items() if len(v) > 1}
        self.stats["shared_extra"] = sum(shared.values()) - len(shared)
        for k, v in shared.items():
            self.issues["多張舊卡指向同一段"].append(f"{self.ref(k)}：{v} 張")
        orphans = [k for k in self.segs if k not in self.card_of]
        self.stats["segments_without_card"] = len(orphans)
        self.issues["沒有出現在舊電子書的段落"] = [self.ref(k) for k in orphans]

    def repair_text(self) -> None:
        """補回空白的提問或回答。只在來源空白時動作。"""
        for gid, seg in self.segs.items():
            v = seg["verbatim"]
            card = max(self.card_of.get(gid, []), key=lambda x: x[0], default=(0, None))[1]
            if not v["q"] and card and card["q"]:
                v["q"] = self.from_excel(newline(card["q"]), "q")
                self.issues["提問空白，取自舊電子書"].append(self.ref(gid))
            if not v["q"]:
                self.issues["沒有提問文字"].append(self.ref(gid))
            if v["a"] or not v["q"]:
                continue
            answer = self.from_excel(newline(card["a"]), "a") if card else ""
            if len(norm(v["q"])) < 15 and not answer:
                seg["publish"]["suggest_exclude"] = "只有標記文字，沒有問答內容"
                self.issues["只有標記文字（建議不收）"].append(self.ref(gid))
                continue
            repeated = containment(grams(answer), grams(v["q"])) >= 0.8
            tail = re.search(r"\n?\s*Taiguanglin\s*[：:]?\s*", v["q"])
            if tail and norm(v["q"][tail.end():]):
                v["q"], v["a"] = v["q"][:tail.start()].strip(), v["q"][tail.end():].strip()
                self.issues["回答混在提問欄，已拆開"].append(self.ref(gid))
            elif answer and not repeated:
                v["a"] = answer
                self.issues["回答空白，取自舊電子書"].append(self.ref(gid))
            elif repeated or not seg["asker"]["name"] or seg["asker"]["name"].lower().startswith(("tai", "师父", "師父")):
                v["q"], v["a"] = "", v["q"]
                self.issues["師父自白放在提問欄，已移到回答欄"].append(self.ref(gid))
            else:
                self.issues["沒有回答"].append(self.ref(gid))

    def fill_dates(self) -> None:
        """段落沒有提問日期時，舊卡或 Excel 若有不同於答疑日的日期就採用。"""
        for gid, seg in self.segs.items():
            if seg["asked_on"]:
                continue
            for _, card in self.card_of.get(gid, []):
                day, clock = parse_when(card["when"])
                if day and day < seg["answered_on"]:
                    seg["asked_on"] = day
                    seg["asked_time"] = seg["asked_time"] or clock
                    self.issues["提問日期取自舊電子書"].append(self.ref(gid))
                    break
        for gid, seg in self.segs.items():
            if seg["asked_on"] and seg["asked_on"] > seg["answered_on"]:
                self.issues["提問日期晚於答疑日期"].append(self.ref(gid))

    def attach_images(self) -> None:
        dest_dir = OUT / "images"
        dest_dir.mkdir(parents=True)
        used = Counter()
        for card in self.cards:
            for image in card["images"]:
                gid = self.anchors.get(card["qid"], "#")
                if "#" in gid:
                    self.issues["插圖沒有對應段落"].append(f"`{image['file']}`")
                    continue
                used[image["file"]] += 1
                self.segs[gid]["images"].append({**image, "alt": ""})
        for name in sorted(used):
            shutil.copyfile(REPO / "wenda2_ebook/assets/images" / name, dest_dir / name)
        unused = {p.name for p in (REPO / "wenda2_ebook/assets/images").glob("*.webp")} - set(used)
        self.issues["未被引用的插圖"] = [f"`{n}`" for n in sorted(unused)]
        self.stats["images"] = sum(used.values())

    # ---------- Excel 與舊目錄 ----------

    def match_excel(self) -> None:
        rows = self.excel_rows
        head, by_date = defaultdict(list), defaultdict(list)
        ga = {k: grams(s["verbatim"]["a"]) for k, s in self.segs.items()}
        gq = {k: grams(s["verbatim"]["q"]) for k, s in self.segs.items()}
        for k, s in self.segs.items():
            by_date[s["answered_on"]].append(k)
            if len(norm(s["verbatim"]["a"])) >= 8:
                head[norm(s["verbatim"]["a"])[:40]].append(k)
        how, taken = Counter(), {}
        self.excel: dict[str, dict] = {}
        pending = []
        for row in rows:
            hits = head.get(norm(row["a"])[:40], [])
            if len(hits) == 1 and hits[0] not in taken:
                taken[hits[0]] = row["row"]
                self.excel[hits[0]] = row
                how["答案前 40 字相同"] += 1
            else:
                pending.append(row)
        for row in pending:
            a, q = grams(row["a"]), grams(row["q"])

            def score(k: str) -> float:
                if not a:
                    return dice(q, gq[k])
                return 0.7 * max(dice(a, ga[k]), 0.95 * containment(a, ga[k]) if len(a) > 15 else 0) \
                    + 0.3 * containment(q, gq[k])

            pool = [k for k in by_date.get(row["date"], []) if k not in taken] or \
                   [k for k in self.segs if k not in taken]
            ranked = sorted(((round(score(k), 3), k) for k in pool), reverse=True)[:2]
            if ranked[0][0] < 0.6:
                pool = [k for k in self.segs if k not in taken]
                ranked = sorted(((round(score(k), 3), k) for k in pool), reverse=True)[:2]
            top = ranked[0]
            whole = a | q if len(a) < 5 else a
            host = max(by_date.get(row["date"], []) or list(self.segs),
                       key=lambda k: containment(whole, ga[k] | gq[k]))
            inside = containment(whole, ga[host] | gq[host])
            if top[0] < 0.6 and inside >= 0.9:
                how["內容包含在已對上的段落"] += 1
                self.issues["Excel 多列對到同一段"].append(f"第 {row['row']} 列 → {self.ref(host)}")
            elif top[0] < 0.6 and (edge := self.edge_match(a)):
                how["開場或收場"] += 1
                self.issues["Excel 列是開場或收場白"].append(f"第 {row['row']} 列 → `{edge}`")
            elif top[0] < 0.6:
                how["未對上"] += 1
                self.issues["Excel 未對上（人工清單）"].append(f"第 {row['row']} 列（{row['date']}）")
            elif len(ranked) > 1 and top[0] - ranked[1][0] < 0.02:
                how["同分"] += 1
                self.issues["Excel 同分（人工清單）"].append(
                    f"第 {row['row']} 列：{self.ref(top[1])}、{self.ref(ranked[1][1])}")
            else:
                how["相似度比對"] += 1
                taken[top[1]] = row["row"]
                self.excel[top[1]] = row
                if top[0] < 0.8:
                    self.issues["Excel 模糊吻合（建議抽查）"].append(
                        f"第 {row['row']} 列 → {self.ref(top[1])}，{top[0]:.2f}")
        for k, row in self.excel.items():
            if row["date"] != self.segs[k]["answered_on"]:
                self.issues["Excel 答疑日期與場次不同"].append(
                    f"第 {row['row']} 列 {row['date']} → {self.ref(k)}")
        self.stats["excel_rows"] = len(rows)
        self.stats["excel_via"] = dict(how)

    def build_legacy_toc(self) -> None:
        ids: dict[tuple, str] = {}
        self.legacy_nodes = []
        counter: Counter = Counter()

        def add(key: tuple, title: str) -> str:
            norm_key = (key[0], *title_key(key[1:]))
            if norm_key in ids:
                return ids[norm_key]
            parent = add(key[:-1], key[-2]) if len(key) > 1 else None
            counter[parent] += 1
            order = key[0] if parent is None else counter[parent]
            ids[norm_key] = f"l-{order:02d}" if parent is None else f"{parent}-{order:02d}"
            self.legacy_nodes.append(
                {"id": ids[norm_key], "title": title, "parent": parent, "order": order})
            return ids[norm_key]

        for node in self.nodes:
            add(node["key"], node["title"])
        published = set(ids.values())

        place = {}
        for i, card in enumerate(self.cards, 1):
            card["order"] = i
            place[card["qid"]] = ids[(card["key"][0], *title_key(card["key"][1:]))]
        excel_same = excel_diff = 0
        for gid, seg in self.segs.items():
            ranked = sorted(self.card_of.get(gid, []), key=lambda x: (-x[0], x[1]["order"]))
            row = self.excel.get(gid)
            excel_key = None
            if row:
                excel_key = (int(row["old"][0][:2]), *[re.sub(r"^\d+", "", t).strip() for t in row["old"][1:]])
            if ranked:
                card = ranked[0][1]
                seg["toc"]["legacy"], seg["toc"]["legacy_order"] = place[card["qid"]], card["order"]
                if excel_key:
                    same = ids.get((excel_key[0], *title_key(excel_key[1:]))) == place[card["qid"]]
                    excel_same += same
                    excel_diff += not same
            elif excel_key:
                seg["toc"]["legacy"] = add(excel_key, excel_key[-1])
            else:
                self.issues["沒有舊目錄位置"].append(self.ref(gid))
        self.stats["legacy_nodes"] = len(self.legacy_nodes)
        self.stats["legacy_added"] = len(set(ids.values()) - published)
        self.stats["excel_legacy_same"] = excel_same
        self.stats["excel_legacy_diff"] = excel_diff
        self.legacy_ids = ids

    def check_classified(self) -> None:
        """分類檔只用來交叉核對：發布版的位置就是由它產生的。"""
        rows = src.load_classified()
        cards = {c["qid"]: c for c in self.cards}
        ids = Counter(r["qid"] for r in rows)
        later = {k for k, s in self.segs.items() if s["answered_on"] >= "2025-06"}
        split = {f"{r['qid']}-{r['sub']}" for r in rows if r["split"]}
        direct = set(ids) & later
        by_split = (later - direct) & split
        missing = later - direct - by_split
        items = {}
        build = REPO / "tool/qa_split_ebook/build/items.jsonl"
        if build.exists():
            for line in build.read_text(encoding="utf-8").splitlines():
                x = json.loads(line)
                items[x.get("qid") or x.get("id")] = x
        reached = {self.anchors[c] for c in cards if c in self.anchors}
        self.stats["classified"] = {
            "rows": len(rows), "ids": len(ids), "direct": len(direct), "split": len(by_split)}
        for k in sorted(missing):
            state = "已由舊卡取得目錄" if k in reached else "無舊卡"
            self.issues["段落不在分類檔"].append(f"{self.ref(k)}：{state}")
        parents = {r["qid"] for r in rows if r["split"]}
        for qid in sorted(set(ids) - later):
            if qid in parents:
                how = "拆分前的母題，子題已各自對應"
            elif qid in self.anchors:
                how = f"舊卡 → `{self.anchors[qid]}`"
            else:
                how = "舊電子書也沒有這個 ID（重新分段前的舊識別碼）"
            self.issues["分類檔的 ID 不在段落中"].append(f"`{qid}`：{how}")
        for r in rows:
            gid = f"{r['qid']}-{r['sub']}" if r["split"] else r["qid"]
            gid = gid if gid in self.segs else self.anchors.get(r["qid"])
            if r["nr"]:
                if gid in self.segs:
                    self.segs[gid]["publish"]["suggest_exclude"] = "來源殘缺或未回應（分類時標記）"
                else:
                    self.issues["標記為殘缺但找不到段落"].append(f"`{r['qid']}`")

    # ---------- 範本與新目錄 ----------

    def import_template(self) -> None:
        items = src.load_template()
        pool = {k: self.excel[k] for k in self.excel if self.excel[k]["new"][:1] == ["03消业"]}
        gq = {k: grams(self.segs[k]["verbatim"]["q"]) for k in self.segs}
        ga = {k: grams(self.segs[k]["verbatim"]["a"]) for k in self.segs}
        parts = [("t-yili", "义理"), ("t-xiuxin", "修心"), ("t-xiaoye", "消业"), ("t-shenghuo", "生活"), ("t-qita", "其他")]
        self.new_nodes = [
            {"id": i, "title": t, "parent": None, "order": n} for n, (i, t) in enumerate(parts, 1)]
        ids: dict[tuple, str] = {}
        counter: Counter = Counter()

        def node(path: tuple) -> str:
            if not path:
                return "t-xiaoye"
            if path not in ids:
                parent = node(path[:-1])
                counter[parent] += 1
                title = re.sub(r"^(第\d+[章节]\s*|\d+\.\s*)", "", path[-1])
                ids[path] = f"{parent}-{counter[parent]:02d}"
                self.new_nodes.append(
                    {"id": ids[path], "title": title, "parent": parent, "order": counter[parent]})
            return ids[path]

        # 一對一配對：文字相似度為主，署名與日期相符時加分；分數高者先配
        pairs = []
        for number, item in enumerate(items, 1):
            q, a = grams(item["q_raw"]), grams(item["a_raw"])
            lost = norm(MISSING_Q) in norm(item["q_raw"])
            for k in pool:
                seg = self.segs[k]
                text = max(dice(a, ga[k]), 0.9 * containment(a, ga[k]))
                if not lost:
                    text = 0.7 * text + 0.3 * containment(q, gq[k])
                name = norm(seg["asker"]["name"])
                same_name = bool(name) and norm(item["q_raw"][:60]).startswith(name)
                same_date = (seg["asked_on"] or seg["answered_on"]) in item["q_raw"]
                if text > 0.05:
                    pairs.append((text + 0.15 * same_name + 0.15 * same_date, text, same_name and same_date, number, k))
        pairs.sort(key=lambda x: (-x[0], x[3], x[4]))
        used: dict[str, int] = {}
        chosen: dict[int, tuple] = {}
        for pair in pairs:
            if pair[3] not in chosen and pair[4] not in used:
                chosen[pair[3]] = pair
                used[pair[4]] = pair[3]
        orders: Counter = Counter()
        for number, item in enumerate(items, 1):
            leaf = node(tuple(item["path"]))
            orders[leaf] += 1
            if number not in chosen:
                self.issues["範本條目沒有對應"].append(f"第 {number} 條（{leaf}）")
                continue
            total, text, identified, _, gid = chosen[number]
            rival = max((p[0] for p in pairs if p[3] == number and p[4] != gid and p[4] not in used), default=0)
            if (text < 0.5 and not identified) or total - rival < 0.05:
                self.issues["範本對應把握較低（建議抽查）"].append(
                    f"第 {number} 條 → {self.ref(gid)}，相似度 {text:.2f}")
            seg = self.segs[gid]
            self.write_book(seg, item, number)
            seg["toc"]["new"], seg["toc"]["new_order"] = leaf, orders[leaf]
            seg["publish"]["suggest_exclude"] = None
        self.template_items = items
        self.template_used = used
        self.stats["template"] = len(items)
        self.stats["template_used"] = len(used)

        sections = {title_key(re.sub(r"^(第\d+[章节]\s*|\d+\.\s*)", "", p) for p in path): i for path, i in ids.items()}
        for gid, row in sorted(pool.items(), key=lambda x: x[1]["row"]):
            if gid in used:
                continue
            seg = self.segs[gid]
            seg["toc"]["new"] = sections.get(title_key(row["new"][1:]))
            share, number = max(
                (len(ga[gid] & grams(item["a_raw"])) / len(ga[gid]), i) for i, item in enumerate(items, 1))
            if share >= 0.6 and number in chosen:
                host = chosen[number][4]
                seg["publish"].update(in_book=False, suggest_exclude=f"範本已將內容併入 {host}")
                self.issues["範本已併入其他條目"].append(
                    f"Excel 第 {row['row']} 列 → {self.ref(gid)}，併入第 {number} 條 {self.ref(host)}")
                continue
            seg["publish"].update(in_book=False, suggest_exclude="消業篇定稿未收錄")
            self.issues["消業列未入書（請決定是否收錄）"].append(
                f"Excel 第 {row['row']} 列 → {self.ref(gid)}")

    def write_book(self, seg: dict, item: dict, number: int) -> None:
        q, a = item["q_raw"], item["a_raw"]
        date = re.search(r"（([\d\- :]+)）\s*$", q)
        body = q[:date.start()] if date else q
        name = re.match(r"([^：\n]{1,40})：", body)
        shown = (name[1] if name else "", date[1] if date else "")
        body = body[name.end():] if name else body
        sign = re.match(r"Taiguanglin?：", a)
        seg["book"].update(
            q=body, a=a[sign.end():] if sign else a, status="reviewed", origin="template")
        derived = (seg["asker"]["name"], seg["asked_on"] or seg["answered_on"])
        if shown != derived:
            seg["book"]["byline"] = {"name": shown[0], "date": shown[1]}
            kind = "署名" if shown[0] != derived[0] else "日期"
            self.issues[f"範本{kind}與段落資料不同（已保留範本寫法）"].append(f"第 {number} 條 → {self.ref(seg['id'])}")
        if sign and sign[0] != SIGN:
            self.issues["範本疑點"].append(f"第 {number} 條 → {self.ref(seg['id'])}：回答署名漏字，已視為回答")
        if not sign:
            self.issues["範本疑點"].append(f"第 {number} 條 → {self.ref(seg['id'])}：沒有回答")
        if a.count(SIGN) > 1:
            self.issues["範本疑點"].append(f"第 {number} 條 → {self.ref(seg['id'])}：{a.count(SIGN)} 個回答標記")
        if norm(MISSING_Q) in norm(q):
            self.issues["範本疑點"].append(f"第 {number} 條 → {self.ref(seg['id'])}：提問遺失")

    # ---------- 輸出 ----------

    def write(self) -> None:
        def save(path: Path, value, schema: str) -> None:
            spec = canonical.load_schema(schema)
            errors = canonical.validate(value, spec)
            if errors:
                raise SystemExit(f"{path.name} 格式錯誤：\n" + "\n".join(errors[:20]))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(canonical.dumps(value, spec), encoding="utf-8")

        for session in self.sessions:
            save(OUT / "segments" / f"{session['session_id']}.json", session, "segments")
        save(OUT / "toc/new.json", {"name": "new", "nodes": self.new_nodes}, "toc")
        save(OUT / "toc/legacy.json", {"name": "legacy", "nodes": self.legacy_nodes}, "toc")
        save(OUT / "legacy_redirects.json",
             {"anchors": dict(sorted(self.anchors.items())), "merged": dict(sorted(self.merged.items()))}, "redirects")
        plain = lambda v: json.dumps(v, ensure_ascii=False, indent=2) + "\n"  # noqa: E731
        front = OUT / "book/front_matter/xiaoye-preface.json"
        front.parent.mkdir(parents=True, exist_ok=True)
        front.write_text(plain({"part": "t-xiaoye", **src.load_preface()}), encoding="utf-8")
        (REFERENCE / "excel_new_toc.json").write_text(
            plain({k: self.excel[k]["new"] for k in sorted(self.excel)}), encoding="utf-8")

    def report(self) -> None:
        s = self.stats
        lines = [
            "# 階段 1 匯入對帳報告", "",
            "> 由 `import_all.py` 產生，請勿手改。本報告公開，只列 ID，不含提問內容。", "",
            "## 數量", "",
            "| 項目 | 數字 |", "|---|---|",
            f"| 場次 | {s['sessions']} |",
            f"| 原始段落 | {s['raw_segments']}（`audio_map2` {s['by_folder']['audio_map2']}＋`audio_map` {s['by_folder']['audio_map']}） |",
            f"| 匯入後段落 | {s['segments']} = {s['raw_segments']} − {len(self.merged)}（兩段合併）＋ {len(SPLITS)}（一段拆兩段） |",
            f"| 無音訊 | {s['by_folder']['none']}，其中 {s['by_folder']['none_with_start']} 段殘留起點，已忽略 |",
            f"| 舊問答卡 | {s['cards']}，可轉址 {len({c['qid'] for c in self.cards} & set(self.anchors))} |",
            f"| 插圖 | {s['images']} |",
            f"| Excel | {s['excel_rows']} 列，對上 {len(self.excel)} |",
            f"| 範本 | {s['template']} 條，匯入 {s['template_used']} |",
            f"| 舊目錄節點 | {s['legacy_nodes']}（{s['legacy_added']} 個只見於 Excel） |", "",
            "## 舊問答卡與段落的差額", "",
        ]
        edges = sum("#" in self.anchors.get(c["qid"], "") for c in self.cards)
        covered = s["segments"] - s["segments_without_card"]
        lines += [
            f"{s['cards']} 張 = {covered} 段各一張 ＋ {s['shared_extra']} 張與他卡共用段落"
            f" ＋ {edges} 張指向開場或收場 ＋ {len(self.issues['舊問答卡沒有去處'])} 張沒有去處", "",
            f"{s['segments']} 段 = {covered} 段有舊卡 ＋ {s['segments_without_card']} 段沒有舊卡", "",
            "對應方式：" + "、".join(f"{k} {v}" for k, v in s["card_via"].items()), "",
            "## Excel 與分類檔", "",
            "Excel 對應方式：" + "、".join(f"{k} {v}" for k, v in s["excel_via"].items()), "",
            f"Excel 舊目錄與舊電子書位置：相同 {s['excel_legacy_same']}，不同 {s['excel_legacy_diff']}"
            "（不同時以舊電子書為準）", "",
            f"分類檔 {s['classified']['rows']} 筆、{s['classified']['ids']} 個 ID；"
            f"直接對上 {s['classified']['direct']} 段，拆分子題對上 {s['classified']['split']} 段", "",
        ]
        for title, rows in self.issues.items():
            if rows:
                lines += [f"## {title}（{len(rows)}）", ""] + [f"- {r}" for r in rows] + [""]
        REPORT.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")

    def run(self) -> None:
        if (OUT / ".frozen").exists():
            raise SystemExit("qa2_data/ 已開始人工編輯（.frozen 存在），不可再匯入。")
        self.load_segments()
        self.map_cards()
        self.repair_text()
        self.fill_dates()
        self.match_excel()
        self.build_legacy_toc()
        self.check_classified()
        self.import_template()
        if OUT.exists():
            shutil.rmtree(OUT)
        self.attach_images()
        self.write()
        self.report()
        print(json.dumps(self.stats, ensure_ascii=False, indent=1))
        for title, rows in self.issues.items():
            if rows:
                print(f"{len(rows):5d}  {title}")


if __name__ == "__main__":
    Importer().run()
