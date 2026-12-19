#!/usr/bin/env python3
"""qa_split_ebook 實驗管線 Step 1：抽取（extract）

把 wenda2_ebook/13–21.html（2025年6月後的未分類月度答疑，3,453 則）抽成
build/items.jsonl：每則一行，含 question/answer 的 HTML 與純文字、來源小節、
音檔段（鍵＝question_id，讀 audio_map/*.json——2026-10-26 起
audio_map/ 即單一 SoT，與校稿 UI／pdf_audio_map 共用同一份）。

本工具是兩段式重建的 **stage 2**：唯讀解析 wenda2_ebook/ 的 13–21 章底稿
（stage 1 由 tool/word2ebook/gen_all.py 產生）、不寫入 wenda2_ebook/、
不改 tool/word2ebook/ 任何檔案。

用法（用鎖版 venv）：
    ../../word_audio_map2/.venv/bin/python extract.py
"""
import json
import re
import sys
from pathlib import Path

from lxml import html as lhtml

# ── 日期補充（word2ebook 共用 SoT）─────────────────────────
_DATE_SUPPLEMENT = None
def date_supplement_lookup(qid: str) -> str:
    """question_id → 補充日期（來自音頻映射）；無映射回空字串。"""
    global _DATE_SUPPLEMENT
    if _DATE_SUPPLEMENT is None:
        supplement_file = ROOT / "tool/word2ebook" / "data" / "audio_dates_supplement.json"
        try:
            data = json.loads(supplement_file.read_text(encoding="utf-8"))
            _DATE_SUPPLEMENT = data.get("dates", {})
        except (FileNotFoundError, json.JSONDecodeError):
            _DATE_SUPPLEMENT = {}
    return _DATE_SUPPLEMENT.get(qid, "")

ROOT = Path(__file__).resolve().parents[2]
WORD2E_DIR = ROOT / "tool" / "word2ebook"
if str(WORD2E_DIR) not in sys.path:
    sys.path.insert(0, str(WORD2E_DIR))
from core.audio_map_guard import validate_pdf_records  # noqa: E402

# 就地流程（2026-10-26 起）：13–21 章是 stage 1（tool/word2ebook/gen_all.py）
# 寫進 wenda2_ebook/ 的時間序底稿，stage 3 會把它們換成跳轉頁。
SRC = ROOT / "wenda2_ebook"
AUDIO_DIR = ROOT / "audio_map"
BUILD = ROOT / "tool/qa_split_ebook" / "build"
CHAPTERS = list(range(13, 22))

# PDF 的微信貼文有時只保留「HH:MM:SS」；同一個 h2 標題則帶當日日期
# （例如「2025年11月10日 微信公众号」）。以小節標題補齊日期，避免把
# 39 則同場提問誤配到其他月份／舊的硬編推斷值。
_SESSION_DATE_RE = re.compile(
    r"(?P<year>20\d{2})\s*年\s*(?P<month>\d{1,2})\s*月\s*(?P<day>\d{1,2})\s*日"
)
_TIME_ONLY_RE = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?$")


def complete_time_from_section(time_text: str, section_title: str) -> str:
    """只有時刻的 PDF 提問時間，改由所屬小節日期補成完整時間。"""
    time_text = (time_text or "").strip()
    if not time_text or not _TIME_ONLY_RE.fullmatch(time_text):
        return time_text
    match = _SESSION_DATE_RE.search(section_title or "")
    if not match:
        return time_text
    date = "{year:04d}-{month:02d}-{day:02d}".format(
        year=int(match.group("year")),
        month=int(match.group("month")),
        day=int(match.group("day")),
    )
    return f"{date} {time_text}"


def inner_html(el) -> str:
    """元素 inner HTML（去掉最外層標籤）。"""
    s = lhtml.tostring(el, encoding="unicode")
    s = re.sub(r"^<[^>]+>", "", s)
    s = re.sub(r"<[^>]+>$", "", s.strip())
    return s.strip()


def sibling_imgs(el) -> list[str]:
    """Q&A 區塊裡的 <img>（兩種位置都要收）。

    ① 區塊的直屬子節點——PDF 章：word2ebook 的 pdf_parser 把圖放在
       question-text / answer-text 之後，但仍在 question / answer div 內。
    ② 區塊之後緊鄰的兄弟節點——Word 章：_append_image 把圖接在 div 之外。

    兩者都不在 question-text / answer-text 的 inner HTML 裡，只取
    inner_html() 會把圖整個遺失（stage 1 底稿 64 張圖在 stage 2 後只剩 0 張）。
    這裡另外收集，交給 stage 3 插回對應的 Q&A 區塊。"""
    out = []
    for img in el.xpath("./img"):
        out.append(lhtml.tostring(img, encoding="unicode"))
    sib = el.getnext()
    while sib is not None and getattr(sib, "tag", None) == "img":
        out.append(lhtml.tostring(sib, encoding="unicode"))
        sib = sib.getnext()
    return out


def plain_text(el) -> str:
    """給 LLM 用的純文字：<br/> → 換行、<img> → [配图]。"""
    for br in el.xpath(".//br"):
        br.text = "\n"
    for img in el.xpath(".//img"):
        img.text = "[配图]"
        for child in list(img):
            img.remove(child)
    t = "".join(el.itertext())
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def load_audio_map():
    """audio_map/*.json → {question_id: {file,start,end,sl,el}}。

    重複 question_id 直接中止（不再只印警告／默默取第一段）：PDF 映射只有
    qid 一個鍵，兩段共用同一 qid 會讓其中一張卡拿到別的段落或沒有按鈕。
    """
    if not AUDIO_DIR.exists():
        sys.exit(f"[extract] 找不到 {AUDIO_DIR}（單一 SoT；由 tool/pdf_audio_map/ 產生）")
    records = []
    parsed = []
    for f in sorted(AUDIO_DIR.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        for sess in data.get("sessions", []):
            audio_file = sess.get("audio_file") or ""
            for seg in sess.get("segments", []):
                qid = seg.get("question_id")
                if not qid:
                    continue
                loc = (
                    f'{f.name} '
                    f'{sess.get("date") or sess.get("session_id") or ""}'
                    f'#{seg.get("index", "?")}'
                )
                records.append((qid, loc))
                parsed.append((qid, audio_file, seg))
    validate_pdf_records(records)

    qmap = {}
    for qid, audio_file, seg in parsed:
        if seg.get("start") is None or seg.get("end") is None:
            continue  # 未對位段（無時間）不建按鈕
        qmap[qid] = {
            "file": audio_file,
            "start": seg.get("start"),
            "end": seg.get("end"),
            "sl": seg.get("start_label"),
            "el": seg.get("end_label"),
        }
    return qmap


def audio_for(qid: str, qmap: dict):
    """精確匹配（不剝 ``-N`` 後綴回退母條目）。

    後綴卡（拆分子題／去重卡）在 audio_map 有自己的區段；回退母條目會把
    其他卡片的音檔靜默掛上來。舊地圖若尚未補後綴鍵，應先修資料（守門
    ``validate_pdf_records`` 會擋下重複母鍵），而不是猜測。
    """
    return qmap.get(qid)


def extract_chapter(ch: int, qmap: dict, stats: dict):
    path = SRC / f"{ch}.html"
    doc = lhtml.parse(str(path)).getroot()
    main = doc.xpath("//main")[0]
    items = []
    cur_sec = None
    for el in main:
        if not isinstance(el.tag, str):
            continue
        if el.tag == "img" and items:
            # 頁面層級配圖：夾在兩個 qa-pair 之間，不屬於任何問答區塊。
            # 附在前一則答案後，否則 stage 3 只認 question/answer div，
            # 這張圖會整個遺失。
            items[-1]["a_imgs"].append(lhtml.tostring(el, encoding="unicode"))
            continue
        if el.tag == "h2" and el.get("id") != "chapter-toc-header":
            # h2 文字節點（避免吃到 span 計數）
            cur_sec = (el.text or "").strip()
        elif el.tag == "article" and "qa-pair" in (el.get("class") or ""):
            qs = el.xpath('./div[@class="question"]')
            ans = el.xpath('./div[@class="answer"]')
            if not qs or not ans:
                stats["no_qa_div"] += 1
                continue
            q, a = qs[0], ans[0]
            qid = q.get("id") or ""
            aid = a.get("id") or ""
            who_els = q.xpath('.//span[@class="questioner"]/text()')
            tm_els = q.xpath('.//span[@class="question-time"]/text()')
            qt_els = q.xpath('./div[@class="question-text"]')
            at_els = a.xpath('./div[@class="answer-text"]')
            if not qt_els or not at_els:
                stats["no_text_div"] += 1
                continue
            # 答案可能由多個 answer-text 段組成（實測 13.html 333 則對 1,397 段）
            q_parts = [inner_html(x) for x in qt_els]
            a_parts = [inner_html(x) for x in at_els]
            section_title = cur_sec or ""
            raw_time = tm_els[0].strip() if tm_els else ""
            question_time = complete_time_from_section(raw_time, section_title)
            if not question_time:
                question_time = date_supplement_lookup(qid)
            items.append({
                "seq": stats["seq"],
                "ch": ch,
                "qid": qid,
                "aid": aid,
                "sec": section_title,
                "who": (who_els[0].strip() if who_els else ""),
                "time": question_time,
                "q_parts": q_parts,
                "a_parts": a_parts,
                "q_imgs": sibling_imgs(q),
                "a_imgs": sibling_imgs(a),
                "q_text": "\n".join(plain_text(x) for x in qt_els),
                "a_text": "\n".join(plain_text(x) for x in at_els),
                "img": len(el.xpath(".//img")),
                "audio": audio_for(qid, qmap),
            })
            stats["seq"] += 1
    return items


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    qmap = load_audio_map()
    stats = {"seq": 0, "no_qa_div": 0, "no_text_div": 0}
    all_items = []
    for ch in CHAPTERS:
        items = extract_chapter(ch, qmap, stats)
        with_audio = sum(1 for it in items if it["audio"])
        print(f"[extract] ch{ch:02d}: {len(items):4d} 則（含音檔 {with_audio}）")
        all_items.extend(items)
    out = BUILD / "items.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for it in all_items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    missing_audio = [it["qid"] for it in all_items if not it["audio"]]
    print(f"[extract] 合計 {len(all_items)} 則 → {out}")
    print(f"[extract] 無音檔對位：{len(missing_audio)} 則"
          + (f"（例：{missing_audio[:3]}）" if missing_audio else ""))
    if stats["no_qa_div"] or stats["no_text_div"]:
        print(f"[extract] ⚠ 結構異常：{stats}")


if __name__ == "__main__":
    main()
