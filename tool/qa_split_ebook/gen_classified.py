#!/usr/bin/env python3
"""gen_classified.py — 產生 wenda2_ebook/（全分類正式版）（Word+PDF 全分類合併電子書）

就地轉換（2026-10-26 起，``wenda2_ebook_word/`` 中繼目錄已移除）：
本腳本是兩段式重建的 **stage 3**，SRC＝DST＝``wenda2_ebook/``——
必須先跑 stage 1（``tool/word2ebook/gen_all.py``，重建 21 章時間序底稿）
與 stage 2（``extract.py``，重抽 ``build/items.jsonl``），本腳本才把
01–12 章就地轉成分類合併版、13–21 章換成跳轉頁。直接在分類完的成品上
重跑會誤把分類內容當 Word 原章解析——腳本開頭有守門檢查。

輸出格式與 wenda2_ebook/ 完全一致（word2ebook 管線渲染）：
  簡/繁雙語、全量搜尋、TOC、閱讀設定、暗色模式、PWA——全部沿用 word2ebook 的
  HTMLGenerator / SearchIndexGenerator / StaticAssetsManager。

內容合併：
  1. Word 章（wenda2_ebook/01–12.html，stage 1 底稿）——解析 HTML，按 h2/h3/h4 標題映射到樹路徑
  2. PDF 分類條目（build/classified/*.jsonl）——已有 ch/l2/l3/l4 樹路徑
  2b. 補充條目（supplemental_items.json，版控 SoT）——PDF 有收錄但 qa-pair
      抽取遺漏的內容（例：小節尾「师父说」結尾開示），人工歸類到樹路徑
  3. 每個樹節點下：Word 條目＋ PDF 條目依「最終顯示日期」由舊到新合併輸出
     （推斷日期必須在排序前補上，否則該則會被當成無時間而排到最後）

HTML 大小控制（與 wenda2_ebook 相同）：
  CSS 的 content-visibility: auto 讓離屏 Q&A 不渲染，
  單章 2000+ 則也能流暢捲動（00-base.css 已內建）。

usage: ../../word_audio_map2/.venv/bin/python gen_classified.py
"""
import datetime
import json
import re
import sys
from html import escape as _html_escape
from pathlib import Path

from lxml import html as lhtml

ROOT = Path(__file__).resolve().parents[2]
W2E = ROOT / "tool" / "word2ebook"
# 就地流程（2026-10-26 起）：SRC＝DST。01–12 章先以 Word 底稿身分被讀取
# （stage 1 產物），組裝完成後整個目錄被重寫成分類合併版。
SRC = ROOT / "wenda2_ebook"
DST = ROOT / "wenda2_ebook"
BUILD = ROOT / "tool" / "qa_split_ebook" / "build"
# 分類結果的版控 SoT（47 批）；build/classified 是可重建的歷史工作目錄，
# 不能當唯一輸入，否則新 clone 會靜默退化成「只有 Word、沒有 PDF 條目」。
CLASSIFIED_DIR = ROOT / "tool" / "qa_split_ebook" / "classified"
TREE_FILE = BUILD / "self_batches" / "tree_compact.txt"
CHAPTERS = list(range(1, 13))

sys.path.insert(0, str(W2E))

from core.audio_map_guard import validate_pdf_records  # noqa: E402

# ── 樹 ──
NAME_TO_PATH = {}
PATH_TO_NAME = {}
for line in TREE_FILE.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("=="):
        continue
    parts = line.split(" ", 1)
    if len(parts) != 2:
        continue
    p, n = parts[0].strip(), parts[1].strip()
    if re.match(r"^\d{2}", p):
        NAME_TO_PATH[n] = p
        PATH_TO_NAME[p] = n

CH_TITLES = {}
for line in TREE_FILE.read_text(encoding="utf-8").splitlines():
    m = re.match(r"^== (\d{2})(.+?) ==$", line.strip())
    if m:
        CH_TITLES[int(m.group(1))] = m.group(2).strip()

# 樹順序（每章的 path 清單，按文檔序）
TREE_ORDER = {}
for p in PATH_TO_NAME:
    ch = int(p[:2])
    TREE_ORDER.setdefault(ch, []).append(p)
for ch in TREE_ORDER:
    TREE_ORDER[ch].sort(key=lambda x: tuple(int(v) for v in x.split("-")))


def clean_heading(text: str) -> str:
    """去掉標題尾部的計數括號：'起源(29)' → '起源'"""
    return re.sub(r"\s*[（(]\d+[）)]\s*$", "", text).strip()


# ────────────────────────────────────────────────────────────── #
# 來源 1：Word 章——提取 Q&A HTML 區塊與 heading                              #
# ────────────────────────────────────────────────────────────── #
def extract_word_blocks(ch: int) -> tuple[list[str], list[tuple[int, str, str]]]:
    """從 wenda2_ebook/NN.html 的 <main> 區提取 heading 和 Q&A 區塊。

    只走訪 <main>（避免誤抓側欄 TOC / header / nav）；
    class 用精確比對（"question" 不匹配 "question-meta"）。
    """
    src = SRC / f"{ch:02d}.html"
    if not src.exists():
        return [], []
    doc = lhtml.parse(str(src)).getroot()
    main = doc.find(".//main")
    if main is None:
        return [], []

    blocks = []
    toc_items = []

    for el in main.iter():
        tag = el.tag if isinstance(el.tag, str) else ""
        if tag in ("h1", "h2", "h3", "h4"):
            text = (el.text_content() or "").strip()
            hid = el.get("id") or ""
            if not text or "本章目录" in text or "目录" == text:
                continue
            level = int(tag[1])
            # h1 含章節計數「01自性与意识(324)」——去掉括號
            blocks.append(lhtml.tostring(el, encoding="unicode"))
            if level >= 2 and hid:
                toc_items.append((level, clean_heading(text), hid))
        elif tag == "p" and el.getparent() is main:
            # stage 1 的說明／提問段落（<p>）：本身不進發布版（與既有行為
            # 相同），但「只有回答、沒有提問」的孤立條目要靠它補回提問內容
            # ——留給 build_merged_chapter 使用。
            blocks.append(lhtml.tostring(el, encoding="unicode"))
        elif tag == "div":
            cls = el.get("class") or ""
            # ⚠️ 精確比對——不用 "in"，避免誤抓 question-meta / question-text / answer-text
            if cls == "question" or cls == "answer":
                html = lhtml.tostring(el, encoding="unicode")
                # 圖片是 question/answer div 的「兄弟節點」——word2ebook 的
                # _append_image 把圖接在區塊之後（div 與 div 之間），不在 div 內。
                # 只序列化 div 本體會把圖整個遺失（發布版 <img> 數為 0，
                # assets/images/ 卻有 64 個檔）。這裡把緊鄰的 <img> 一併收進
                # 該區塊，圖才會跟著 Q&A 進入發布版。
                imgs = []
                sib = el.getnext()
                while sib is not None and getattr(sib, "tag", None) == "img":
                    imgs.append(lhtml.tostring(sib, encoding="unicode"))
                    sib = sib.getnext()
                if imgs:
                    cut = html.rfind("</div>")
                    if cut > 0:
                        html = (html[:cut] + "\n" + "\n".join(imgs) + "\n"
                                + html[cut:])
                blocks.append(html)

    return blocks, toc_items


# PDF 條目合併：兩則分類條目合併成一則問答（同一段連續音訊、同一天同一提問人）。
# key＝保留的條目 qid；value＝併入並略過的 qid 清單。合併後沿用 key 的樹路徑／id，
# 文字依原順序串接。
PDF_MERGE_GROUPS = {
    "question-adece2c8513c": ["question-a0951a205496"],
}
_PDF_MERGED_AWAY = {qid for members in PDF_MERGE_GROUPS.values() for qid in members}


# ────────────────────────────────────────────────────────────── #
# 來源 2：PDF 分類條目                                                     #
# ────────────────────────────────────────────────────────────── #

# ────────────────────────────────────────────────────────────── #
# 音頻播放按鈕注入（讀 audio_map/*.json 的已校對時間）                     #
# ────────────────────────────────────────────────────────────── #
_AUDIO_MAP_DIR = ROOT / "audio_map"

_QA_PLAY_ICON = ('<span class="qa-play-icon"><svg aria-hidden="true" '
    'class="qa-play-speaker" focusable="false" height="1em" '
    'viewBox="0 0 24 24" width="1em"><path '
    'd="M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05'
    'c1.48-.73 2.5-2.25 2.5-4.02zM14 3.23v2.06c2.89.86 5 3.54 5 6.71'
    's-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z" '
    'fill="currentColor"></path></svg></span>')

def _fmt_tc(sec):
    """秒 → HH:MM:SS.mmm"""
    if sec is None:
        return "00:00:00.000"
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"

def load_audio_map_for_play():
    """讀 audio_map/*.json → {question_id: {file, start, end}}。

    平台與 stage 2 共用同一道守門：重複 question_id 直接失敗，不再讓後段
    靜默覆蓋前段（會使同 base 的 ``-2`` 卡失去播放鈕，或讓 base 卡播到
    第二段）。合法的兩段式播放（``parts``）在同一個 segment 上，不涉及
    重複 qid。
    """
    mapping = {}
    if not _AUDIO_MAP_DIR.exists():
        return mapping
    import urllib.parse

    records = []
    parsed = []
    for f in sorted(_AUDIO_MAP_DIR.glob("*.json")):
        if "qid_to_sep" in f.name:
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, Exception):
            continue
        for sess in d.get("sessions", []):
            audio = sess.get("audio_file", "")
            for seg in sess.get("segments", []):
                qid = seg.get("question_id", "")
                if not qid:
                    continue
                loc = (
                    f'{f.name} '
                    f'{sess.get("date") or sess.get("session_id") or ""}'
                    f'#{seg.get("index", "?")}'
                )
                records.append((qid, loc))
                parsed.append((audio, seg))
    validate_pdf_records(records)

    for audio, seg in parsed:
        if not audio:
            continue
        qid = seg.get("question_id", "")
        start = seg.get("start")
        end = seg.get("end")
        # 「零長度／師父未念」(zero: true) 沒有可播的聲音 → 不給播放鈕
        if seg.get("zero") is True:
            continue
        if not (start is not None and end is not None and end > start):
            continue
        # URL encode 音頻路徑（與 word2ebook 的注入器一致）
        encoded = urllib.parse.quote(f"../audio/{audio}")
        entry = {
            "audio": encoded,
            "start": start,
            "end": end,
        }
        # 「兩段式播放」：師父交錯作答時，一張卡的音檔切成
        # 兩個不連續視窗（parts），播放鈕帶 data-segments 連播。
        parts = seg.get("parts")
        if isinstance(parts, list) and len(parts) >= 2:
            entry["parts"] = parts
        mapping[qid] = entry
    return mapping

def inject_play_button(a_html: str, qid: str, audio_map: dict) -> str:
    """為 answer HTML 注入 qa-play 播放按鈕（有音頻數據時）。"""
    if qid not in audio_map:
        return a_html
    info = audio_map[qid]
    start, end = info["start"], info["end"]
    label = f"{_fmt_tc(start)} - {_fmt_tc(end)}"
    encoded = info["audio"]
    # 「兩段式播放」：parts = [[s1,e1],[s2,e2],…] → data-segments，
    # 08-qa-audio.js 依序播放、跳過中間未選範圍（比照 Word 章
    # audio_map2 two_part_group 先例的同一份 data 契約）。
    parts_attr = ""
    parts = info.get("parts")
    if isinstance(parts, list) and len(parts) >= 2:
        parts_attr = (
            ' data-segments="'
            + _html_escape(json.dumps(parts, separators=(",", ":")), quote=True)
            + '"'
        )
    btn = (f'<button aria-label="播放 {label}" class="qa-play qa-play--inline" '
           f'data-audio="{encoded}" data-end="{end}" data-label="{label}" '
           f'{parts_attr}'
           f'data-start="{start}" type="button">{_QA_PLAY_ICON}</button>')
    # 插入到 answerer span 之後（answer-meta 內）
    return a_html.replace('</span>\n</div>', f'</span>\n{btn}\n</div>', 1)


def _attach_imgs(html: str, imgs) -> str:
    """把 stage 2 收集的 <img> 插回 question / answer div 的內部末端。

    圖在 stage 1 底稿是 Q&A div 的兄弟節點（word2ebook 的 _append_image），
    stage 2 取 inner HTML 時會遺失，故由 stage 2 單獨收集、此處插回。
    插在 div 的最後一個 </div> 之前 → 圖隨著該問答一起輸出。
    """
    if not imgs or not html:
        return html
    cut = html.rfind("</div>")
    if cut <= 0:
        return html
    return html[:cut] + "\n" + "\n".join(imgs) + "\n" + html[cut:]


def _parts_to_html(parts) -> str:
    """段落清單（或含 \\n 的單一文字）→ 逐段包 <p>，還原轉錄的段落結構。

    stage 1 底稿的多段 Q/A＝一個 answer-text/question-text div 一段；
    舊版 "".join(parts) 把段落無縫黏成文字牆（無任何分隔——1,358 問、
    2,759 答受害），讀者看到的是整面不換行的長文。<p> 由全站 CSS
    （00-base.css `p { margin: 15px 0 }`）提供段距。外層 div id 不變，
    #answer-/#question- 錨點、搜尋索引（get_text() 逐字相同）與每日精選
    連結全部不受影響。空段自動略過。"""
    if isinstance(parts, str):
        parts = parts.split("\n")
    return "\n".join(f"<p>{t.strip()}</p>" for t in parts if t and t.strip())


def extract_pdf_items(_audio_map: dict = None) -> list[dict]:
    items_file = BUILD / "items.jsonl"
    if not items_file.exists():
        raise FileNotFoundError(
            f"找不到 stage 2 產物 {items_file}；請先執行 tool/qa_split_ebook/extract.py"
        )
    items_raw = {}
    for line in items_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        items_raw[d["seq"]] = d

    batch_files = sorted(CLASSIFIED_DIR.glob("batch_*.jsonl"))
    if not batch_files:
        raise FileNotFoundError(
            f"找不到版控分類結果 {CLASSIFIED_DIR}/batch_*.jsonl；"
            "不能產出缺少 PDF 條目的半套成品"
        )

    rows = []
    for f in batch_files:
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))

    # 覆蓋率守門（發布版永遠 12 章）：stage 2 抽出的每一則 PDF 問答都必須
    # 有分類紀錄（併入 01–12 章的某個樹路徑）。新 PDF 月份若還沒做分類，
    # 這裡必須失敗——否則新內容會被靜默丟掉，讀者只會看到「少了幾個月」。
    classified_seqs = {r["i"] for r in rows}
    missing_seqs = sorted(set(items_raw) - classified_seqs)
    if missing_seqs:
        print(
            f"❌ stage 2 抽出的 PDF 問答有 {len(missing_seqs)} 則尚未分類；"
            "發布版固定 12 章，PDF 內容必須先依 tool/qa_curation/ 準則併入 01–12 章。"
        )
        for seq in missing_seqs[:10]:
            it = items_raw[seq]
            print(f"   seq={seq}  {it.get('qid', '')}  {it.get('time', '')}")
        if len(missing_seqs) > 10:
            print(f"   …另有 {len(missing_seqs) - 10} 則")
        print(
            "   請先跑 classify 流程，把結果寫入 "
            f"{CLASSIFIED_DIR}/batch_*.jsonl，再重跑本腳本。"
        )
        raise SystemExit(1)

    if _audio_map is None:
        _audio_map = {}

    items_by_qid = {d.get("qid"): d for d in items_raw.values() if d.get("qid")}

    results = []
    for r in rows:
        seq = r["i"]
        it = items_raw.get(seq)
        if not it:
            continue
        if it["qid"] in _PDF_MERGED_AWAY:
            continue
        ch = r["ch"]
        parts = [f"{ch:02d}"]
        if r.get("l2"): parts.append(f"{r['l2']:02d}")
        if r.get("l3"): parts.append(f"{r['l3']:02d}")
        if r.get("l4"): parts.append(f"{r['l4']:02d}")
        path = "-".join(parts)

        suffix = f"-{r['sub']}" if r.get("split") and r.get("sub", 0) > 0 else ""
        qid = it["qid"] + suffix
        aid = (it["aid"] or it["qid"].replace("question-", "answer-")) + suffix

        if r.get("split") and r.get("sub", 0) > 0:
            q_html = fix_corrupted_text(qid, _wrap_qa(_parts_to_html(r.get("q", "")), qid, "question", clean_questioner(it.get("who","")), it.get("time","")))
            a_html = _wrap_qa(_parts_to_html(r.get("a", "")), aid, "answer", "Taiguanglin", "")
            a_html = _attach_imgs(a_html, it.get("a_imgs"))
            a_html = inject_play_button(a_html, qid, _audio_map)
        else:
            parts_src = [it]
            if it["qid"] in PDF_MERGE_GROUPS:
                parts_src += [items_by_qid[q] for q in PDF_MERGE_GROUPS[it["qid"]]]
            q_parts = [part for src in parts_src for part in (src.get("q_parts") or [])]
            a_parts = [part for src in parts_src for part in (src.get("a_parts") or [])]
            q_imgs = [img for src in parts_src for img in (src.get("q_imgs") or [])]
            a_imgs = [img for src in parts_src for img in (src.get("a_imgs") or [])]
            q_html = fix_corrupted_text(qid, _wrap_qa(_parts_to_html(q_parts), qid, "question", clean_questioner(it.get("who","")), it.get("time","")))
            q_html = _attach_imgs(q_html, q_imgs)
            a_html = _wrap_qa(_parts_to_html(a_parts), aid, "answer", "Taiguanglin", "")
            a_html = _attach_imgs(a_html, a_imgs)
            a_html = inject_play_button(a_html, qid, _audio_map)

        results.append({
            "qid": qid, "aid": aid, "path": path,
            "q_html": q_html, "a_html": a_html,
            "time": it.get("time", ""), "source": "pdf",
        })
    return results


def _wrap_qa(html: str, el_id: str, kind: str, who: str = "", time: str = "") -> str:
    """把 Q/A 內容包成 word2ebook 格式的 div（含 answerer/answer-meta）。"""
    if kind == "question":
        meta = f'<span class="questioner">{who}</span>'
        if time:
            meta += f'\n<span class="question-time">{time}</span>'
        return (f'<div class="question" id="{el_id}">\n'
                f'<div class="question-meta">{meta}</div>\n'
                f'<div class="question-text">{html}</div>\n</div>')
    else:
        return (f'<div class="answer" id="{el_id}">\n'
                f'<div class="answer-meta">\n<span class="answerer">Taiguanglin</span>\n</div>\n'
                f'<div class="answer-text">{html}</div>\n</div>')


# ────────────────────────────────────────────────────────────── #
# 來源 2b：補充條目（supplemental_items.json，版控 SoT）                    #
#                                                                  #
# 收錄 PDF 有收錄、但 extract.py（stage 2）只抽 article.qa-pair            #
# 而帶不進分類版的內容——例如月度章 h2 小節尾「师父说」的結尾開示：           #
# stage 1 渲染為小節尾 <p>（.qa-opening/.qa-closing 帶 play bar），        #
# stage 2 不抽、stage 3 就掉了。此檔由人工整理（文字＝stage 1 底稿         #
# 解析原文，僅加段落分隔），與 PDF 分類條目同一套包裝/排序/注入路徑。        #
# ────────────────────────────────────────────────────────────── #
SUPPLEMENTAL_FILE = Path(__file__).resolve().parent / "supplemental_items.json"


def load_supplemental_items(audio_map: dict) -> list[dict]:
    """supplemental_items.json → 與 extract_pdf_items 同構的條目清單。

    有 audio 欄位的條目以合成 qid 註冊進 audio_map（供 inject_play_button
    用同一條路徑注入播放鈕）——合成 qid（非 md5 十六進位）不會與 PDF
    真實 qid 相撞，也不寫回 audio_map/*.json。
    """
    if not SUPPLEMENTAL_FILE.exists():
        return []
    d = json.loads(SUPPLEMENTAL_FILE.read_text(encoding="utf-8"))
    import urllib.parse
    out = []
    for it in d.get("items", []):
        qid = it["qid"]
        aid = qid.replace("question-", "answer-", 1)
        q_html = _wrap_qa(it["q_html"], qid, "question", it.get("who", ""),
                         it.get("time", ""))
        a_html = _wrap_qa(it["a_html"], aid, "answer", "Taiguanglin", "")
        au = it.get("audio")
        if au and au.get("start") is not None and au.get("end") is not None:
            audio_map[qid] = {
                "audio": urllib.parse.quote(f"../audio/{au['file']}"),
                "start": au["start"],
                "end": au["end"],
            }
            a_html = inject_play_button(a_html, qid, audio_map)
        out.append({
            "qid": qid, "aid": aid, "path": it["path"],
            "q_html": q_html, "a_html": a_html,
            "time": it.get("time", ""), "source": "supplemental",
        })
    return out


# ────────────────────────────────────────────────────────────── #
# 來源 1b：Word 章裡「只有回答、沒有提問」的孤立條目                            #
#                                                                  #
# Word 彙總有 15 則回答前面沒有提問區塊（提問遺失或本來就沒有）。             #
# stage 1 把它們輸出成 <p>（說明／提問文字）＋ <div class="answer">；          #
# stage 3 過去丟掉 <p>、留下沒有日期也沒有提問的答案 → 該回答只能排該節最後、  #
# 視覺上黏在別的問答下面。orphan_answers.json（版控 SoT）提供提問日期，       #
# 讓這些條目補成一則正常問答（可依日期排序、會被包進自己的 qa-pair article）。 #
# ────────────────────────────────────────────────────────────── #
ORPHAN_FILE = Path(__file__).resolve().parent / "orphan_answers.json"


def load_orphan_dates() -> dict:
    """orphan_answers.json → {answer_id: YYYY-MM-DD}。"""
    if not ORPHAN_FILE.exists():
        return {}
    d = json.loads(ORPHAN_FILE.read_text(encoding="utf-8"))
    return {it["answer_id"]: it["date"] for it in d.get("items", [])}


_ORPHAN_DATES = load_orphan_dates()


def _paragraph_inner_html(p_html: str) -> str:
    """取出 <p>…</p> 的內文（去掉 <p> 標籤本身與其 id 屬性）。"""
    m = re.match(r"<p\b[^>]*>(.*)</p>\s*$", p_html, re.S)
    return m.group(1) if m else ""


def _orphan_question_html(a_html: str, ctx_html: str) -> str:
    """為「只有回答、沒有提問」的 Word 條目補一則帶日期的提問。

    提問內容＝stage 1 底稿前面那個 <p> 的原文（逐字保留，不改寫）；
    提問日期＝orphan_answers.json 的 SoT（工作表「答疑日期」＋內文日期
    交叉核對）。沒有日期、沒有 <p> 線索的條目回傳空字串 → 維持原行為。
    """
    if not ctx_html:
        return ""
    m = re.search(r'<div class="answer" id="([^"]+)"', a_html)
    if not m:
        return ""
    aid = m.group(1)
    date = _ORPHAN_DATES.get(aid)
    if not date:
        return ""
    text = _paragraph_inner_html(ctx_html)
    if not text.strip():
        return ""
    suffix = aid[len("answer-"):] if aid.startswith("answer-") else aid
    qid = f"question-orphan-{suffix}"
    # 提問者未知 → 空字串（與 question-a29eaf73334c 的處理一致）
    return _wrap_qa(text, qid, "question", "", date)


# ────────────────────────────────────────────────────────────── #
# 合併：Word blocks + PDF items → content_blocks + toc_items              #
# ────────────────────────────────────────────────────────────── #
def parse_time_parts(t: str):
    """解析時間字串 → (Y, M, D, h, m, s, has_clock, has_seconds)；失敗回 None。

    支援 YYYY-M-D、YYYY/M/D、DD-MM-YYYY（日先月後）、MM-DD-YYYY；
    時間可為 HH:MM 或 HH:MM:SS（微信後端時間戳只有 HH:MM:SS）。
    DD/MM 兩組都 ≤12 時依 Word 源檔慣例當「日先月後」。
    """
    s = (t or "").strip()
    m = re.match(
        r"(\d{4})[-/年.](\d{1,2})[-/月.](\d{1,2})日?"
        r"(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?$", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.match(
            r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})"
            r"(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?$", s)
        if not m:
            return None
        first, second, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if first > 12 and second <= 12:
            d, mo = first, second            # DD-MM-YYYY
        elif second > 12 and first <= 12:
            d, mo = second, first            # MM-DD-YYYY
        else:
            d, mo = first, second            # 皆 ≤12：依源檔當日先月後
    has_clock = m.group(4) is not None
    has_seconds = m.group(6) is not None
    hour, minute, second = (int(m.group(4) or 0), int(m.group(5) or 0),
                             int(m.group(6) or 0))
    try:
        datetime.date(y, mo, d)
    except ValueError:
        return None
    if hour > 23 or minute > 59 or second > 59:
        return None
    return (y, mo, d, hour, minute, second, has_clock, has_seconds)



def clean_questioner(who: str) -> str:
    """把 questioner 名字中被吸入的日期分離：'ZH 2025-07-11' → 'ZH'。"""
    return re.sub(r'\s*\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?\s*$', '', who).strip()


# 已知損壞條目修正表（question-id → 重建的問題文字）
_CORRUPTED_FIXES = {
    "question-e2659b929821":
        "师父，禅定是否就是回到我们原本的状态？我们曾经体验过这些境界，现在只是往回走？（原始問題文字因 Excel 儲存格引用污染而遺失，此為依據答案內容重建）",
}

def _clean_questioner_span(q_html: str) -> str:
    """清理 question HTML 中的 questioner 名字（去掉被吸入的日期）。"""
    def _fix(m):
        return f'<span class="questioner">{clean_questioner(m.group(1))}</span>'
    return re.sub(r'<span class="questioner">([^<]+)</span>', _fix, q_html)



# Word 01–12 章缺日期的 28 則。日期以「未分類答疑整理」工作表
# 「答疑汇总」欄 U 與 audio_map2 的 session.date 交叉核對；若題幹本身
# 明載提問時間，則以題幹時間為準（提問時間可能早於實際答疑場次）。
# PDF 僅有 HH:MM:SS 的 39 則不在此表：stage 2 會依所屬 PDF 小節日期補齊。
_INFERRED_DATES = {
    "question-b23973592ba7": "2024-02-24 19:34",  # 題幹明載 2 月 24 日 19:34
    "question-3e36e90ed714": "2024-02-23",
    "question-90da5d51d7dc": "2024-04-26",
    "question-4079d7f4070b": "2024-07-20",
    "question-22b01187c115": "2025-05-15",
    "question-86b0ac538acd": "2024-04-25",
    "question-a30cc9c4e9a7": "2024-07-20",
    "question-1cf4eea5e325": "2024-03-01",
    "question-68b110a1603a": "2024-03-14",
    "question-a29eaf73334c": "2024-11-11",
    "question-5742cd4c8474": "2024-02-11",
    "question-2c97cf33bd62": "2024-08-12",
    "question-fc1ec5d5c21b": "2024-03-18",
    "question-a4c08dac9c8f": "2025-01-17 19:02",  # 同一提問者、同一提問（原 question-a528a36e6ef1 修復後新 id）
    "question-36f022d174a3": "2025-01-17",
    "question-e2659b929821": "2024-03-02",
    "question-3adbb87b6522": "2025-01-17",
    "question-8d90ce3197b6": "2024-02-24 19:34",  # 題幹明載 2 月 24 日 19:34
    "question-3351f4b26436": "2024-03-28",
    "question-7d7737748d25": "2024-03-23",
    "question-f675e3775649": "2024-04-22",
    "question-88f63acdfa6f": "2024-02-11",
    "question-30a774ef0812": "2024-05-23",
    "question-dc5a336f83d6": "2024-05-23",
    "question-d76227293d13": "2024-02-23",
    "question-c886bb770d6d": "2024-03-29",
    "question-c85ec0f4008d": "2024-04-27",
    "question-6ed80c503f5f": "2024-02-22",
}

def infer_missing_date(qid: str, q_html: str) -> str:
    """為無日期或 HH:MM:SS only 的條目補上推斷的日期。"""
    if qid not in _INFERRED_DATES:
        return q_html
    full = _INFERRED_DATES[qid]
    # 情況1：已有 HH:MM:SS span → 替換為完整日期
    if re.search(r'<span class="question-time">\d{2}:\d{2}:\d{2}</span>', q_html):
        return re.sub(
            r'(<span class="question-time">)\d{2}:\d{2}:\d{2}(</span>)',
            r'\g<1>' + full + r'\g<2>',
            q_html)
    # 情況2：沒有 question-time span → 在 questioner 後新增
    if '<span class="question-time">' not in q_html:
        # 在 questioner span 之後插入 question-time
        return re.sub(
            r'(<span class="questioner">[^<]+</span>)',
            r'\g<1>\n<span class="question-time">' + full + '</span>',
            q_html, count=1)
    # 情況3：有 span 但內容為空
    return re.sub(
        r'(<span class="question-time">)\s*(</span>)',
        r'\g<1>' + full + r'\g<2>',
        q_html)

def fix_corrupted_text(qid: str, q_html: str) -> str:
    """修正已知損壞的問題文字。"""
    if qid in _CORRUPTED_FIXES:
        fixed = _CORRUPTED_FIXES[qid]
        # 替換 question-text div 的內容
        return re.sub(
            r'(<div class="question-text">)[^<]*(</div>)',
            r'\g<1>' + fixed + r'\g<2>',
            q_html)
    return q_html


# 題幹修正表（question-id → 正確的問題文字）
# ─────────────────────────────────────────────────────────────────────────
# 2024-11-11「監獄」題：Word 把「師父說」的轉場白與第 1 問寫在同一個段落
#   （問答錄2/wenda2_250810_截止25年5月17日答疑_含图版.docx 第 9519 段；
#    問答錄2/2024-2025 TAI师父答疑汇总 - 截止2025年7月12日.docx 第 22876 段）：
#     「师父说：贴吧的问题到这里结束了，11月11号微信的问题，从这边显示的从下面开始回答。
#       1、还有想问下在监狱的环境没有《地藏经》读，…主要是想让他以后能顺利往生。」
# stage 1 的提問者規則（任何「XXX：」開頭都算提問者）因此把整段當成
# 「師父说」這個提問者的問題，轉場白被併進題幹。
# 這裡只把轉場白摘掉、留下真正的題幹。**question-id 不變**（stage 3 沿用
# stage 1 的 id）→ audio_map2 的 chapter_question_ids / chapter_answer_ids
# 對應不受影響，播放鈕照常注入。
_QUESTION_TEXT_FIXES = {
    "question-a29eaf73334c": (
        "1、还有想问下在监狱的环境没有《地藏经》读，是让他每天念地藏王菩萨名号好，"
        "还是念阿弥陀佛好呢？ 主要是想让他以后能顺利往生。"
    ),
}

# 提問者修正表（question-id → 提問者；空字串＝該題在 Word 裡沒有姓名行）
# 「師父说」是轉場標記不是提問人，該題在 Word 裡沒有姓名行。
_QUESTIONER_FIXES = {
    "question-a29eaf73334c": "",
}

# Word 同題重複區塊修整（question-id → 要切除的 q／a 起始標記）。
# 例：2024-04-26「善敬」在 docx 06 章合併了兩題（布施供養＋無生法忍），
# 02 章又重複了第二題；前半段只留第一題／第一段回答，後半段由 02 章獨立呈現。
_WORD_QA_TRIMS = {
    "question-992802302559": {
        "q": "在佛经中出现无生法忍",
        "a": "下一个问题，无生法忍",
    },
}


def fix_word_pair(q_html: str, a_html: str) -> tuple[str, str]:
    """依 _WORD_QA_TRIMS 切掉 Word 區塊尾端重複的下一個問答內容。"""
    m = re.search(r'<div class="question" id="([^"]+)"', q_html or "")
    if not m:
        return q_html, a_html
    rule = _WORD_QA_TRIMS.get(m.group(1))
    if not rule:
        return q_html, a_html

    def _cut(html: str, cls: str, marker: str | None) -> str:
        if not marker or not html:
            return html
        pattern = re.compile(
            r'(<div class="' + cls + r'-text">)(.*?)(</div>)', re.S)

        def _repl(mm):
            body = mm.group(2)
            at = body.find(marker)
            if at < 0:
                return mm.group(0)
            body = re.sub(r'(?:<br\s*/?>\s*)+$', '', body[:at])
            return mm.group(1) + body + mm.group(3)

        return pattern.sub(_repl, html, count=1)

    return _cut(q_html, "question", rule.get("q")), _cut(a_html, "answer", rule.get("a"))


def fix_question_text(qid: str, q_html: str) -> str:
    """依 _QUESTION_TEXT_FIXES 覆寫問題文字（保留原本的 div 包裹）。"""
    if qid not in _QUESTION_TEXT_FIXES:
        return q_html
    fixed = _QUESTION_TEXT_FIXES[qid]
    return re.sub(
        r'(<div class="question-text">)(.*?)(</div>)',
        lambda m: m.group(1) + fixed + m.group(3),
        q_html, count=1, flags=re.S)


def fix_questioner(qid: str, q_html: str) -> str:
    """依 _QUESTIONER_FIXES 覆寫提問者 span 的內容（空字串＝無提問人）。"""
    if qid not in _QUESTIONER_FIXES:
        return q_html
    who = _QUESTIONER_FIXES[qid]
    return re.sub(
        r'(<span class="questioner">)[^<]*(</span>)',
        lambda m: m.group(1) + who + m.group(2),
        q_html, count=1)

_TIME_RE = re.compile(
    r'<span class="question-time">([^<]+)</span>')

def normalize_time_str(t: str) -> str:
    """把各種日期格式正規化為 YYYY-MM-DD [HH:MM[:SS]]（補零）。

    支援：YYYY-M-D、YYYY/M/D、DD-MM-YYYY（日先月後）、MM-DD-YYYY。
    ⚠️ 秒（HH:MM:SS）必須保留——部分微信問答的時間戳帶秒，
    舊版把整串視為「非日期」，導致該則被當成無時間而排到最前面。
    """
    t = t.strip()
    parts = parse_time_parts(t)
    if not parts:
        return t
    y, mo, d, hh, mm, ss, has_clock, has_seconds = parts
    date = f"{y:04d}-{mo:02d}-{d:02d}"
    if has_clock:
        date += f" {hh:02d}:{mm:02d}"
        if has_seconds:
            date += f":{ss:02d}"
    return date


def normalize_qa_time(html: str) -> str:
    """把 Q&A HTML 中的 question-time span 正規化。"""
    def _fix(m):
        return f'<span class="question-time">{normalize_time_str(m.group(1))}</span>'
    return _TIME_RE.sub(_fix, html)


def extract_time_key(html: str) -> tuple:
    """舊到新排序 key：無法解析日期 → (1,) 排最後。

    有日期時直接用年月日時間分量，Python 的遞增排序即得「舊到新」；
    同一秒的條目 key 相同，排序保持原始順序（stable sort）。
    ⚠️ 必須能解析 HH:MM:SS（秒）與 YYYY/M/D、DD-MM-YYYY 等格式。
    """
    m = _TIME_RE.search(html)
    if not m:
        return (1,)
    parts = parse_time_parts(m.group(1))
    if not parts:
        return (1,)
    y, mo, d, hh, mm, ss, _has_clock, _has_seconds = parts
    return (0, y, mo, d, hh, mm, ss)


_OLD_COUNT_RE = re.compile(r'<span class="chapter-qa-count">[^<]*</span>')

def strip_old_count(heading_html: str) -> str:
    """剝掉 heading 中舊的計數 span（避免 (21)(33) 雙計數）。"""
    return _OLD_COUNT_RE.sub('', heading_html)


def _prepare_question_html(q_html: str) -> str:
    """把提問 HTML 整理成「最終顯示」狀態（清理提問者、補日期、修正文字）。

    這一步必須在排序之前完成——排序依的是 question-time span，
    若推斷日期在排序後才補上，該則會被當成「無時間」而排到最前面。
    """
    if not q_html:
        return q_html
    q_html = _clean_questioner_span(normalize_qa_time(q_html))
    qid_m = re.search(r'id="(question-[^"]+)"', q_html)
    if qid_m:
        qid = qid_m.group(1)
        q_html = fix_corrupted_text(qid, q_html)
        # ⚠️ infer_missing_date 必須排在 fix_questioner 之前：
        #    它把 question-time span 插在 questioner span 之後，
        #    questioner 清空後其正則（[^<]+）就不再符合、日期會插不進去。
        q_html = infer_missing_date(qid, q_html)
        q_html = fix_questioner(qid, q_html)
        q_html = fix_question_text(qid, q_html)
        # 推斷日期可能帶秒（HH:MM:SS），再正規化一次以統一補零格式
        q_html = normalize_qa_time(q_html)
    return q_html


def build_merged_chapter(ch: int, word_blocks: list[str],
                          word_toc: list[tuple[int, str, str]],
                          pdf_items: list[dict]) -> tuple[list[str], list[tuple[int, str, str]]]:
    """合併 Word 區塊與 PDF 條目 → (content_blocks, toc_items)。

    - heading 剝掉舊計數 span（finalize_chapter 會加新的合併計數）
    - 每個小節內 Word + PDF 條目「依日期由舊到新」合併排序
      （日期＝最終顯示的 question-time，含推斷補上的日期；無法解析者排最後）
    - 日期正規化為 YYYY-MM-DD [HH:MM[:SS]]
    """
    heading_re = re.compile(r'<h([234])[^>]*id="([^"]+)"[^>]*>(.*?)</h\1>', re.S)
    qa_re = re.compile(r'<div class="(question|answer)"')

    path_data = {}
    path_order = []
    cur_path = f"{ch:02d}"
    cur_q = None
    # 最近一個 <p> 說明／提問文字（給「只有回答、沒有提問」的孤立條目用）
    pending_ctx = None

    def _ensure_path(p):
        if p not in path_data:
            path_data[p] = {"heading": None, "level": 0, "text": "", "anchor": "",
                            "pairs": [], "path": p}
            path_order.append(p)
        return path_data[p]

    for blk in word_blocks:
        hm = heading_re.match(blk)
        if hm:
            cur_q = None
            pending_ctx = None
            level = int(hm.group(1))
            hid = hm.group(2)
            text = re.sub(r'<[^>]+>', '', hm.group(3)).strip()
            clean = clean_heading(text)
            p = NAME_TO_PATH.get(clean) or NAME_TO_PATH.get(text)
            if p and p[:2] == f"{ch:02d}":
                cur_path = p
            pd_ = _ensure_path(cur_path)
            pd_["heading"] = blk
            pd_["level"] = level
            pd_["text"] = clean
            pd_["anchor"] = hid
            continue

        if blk.startswith("<p"):
            # <p> 說明／提問文字：不單獨輸出（與既有行為相同）；下一則
            # 「沒有提問的回答」會用它補回提問內容。
            pending_ctx = blk
            continue

        if qa_re.match(blk):
            if 'class="question"' in blk[:60]:
                cur_q = blk
                pending_ctx = None
            elif 'class="answer"' in blk[:60] and cur_q is not None:
                _ensure_path(cur_path)["pairs"].append((cur_q, blk))
                cur_q = None
                pending_ctx = None
            elif 'class="answer"' in blk[:60]:
                # 沒有提問的回答 → 用 <p> 原文＋orphan_answers.json 的日期
                # 補成一則正常問答（可依日期排序、會有自己的 qa-pair article）
                _ensure_path(cur_path)["pairs"].append(
                    (_orphan_question_html(blk, pending_ctx), blk))
                pending_ctx = None

    pdf_by_path = {}
    for it in pdf_items:
        if it["path"][:2] == f"{ch:02d}":
            pdf_by_path.setdefault(it["path"], []).append(
                (normalize_qa_time(it["q_html"]), it["a_html"]))

    content_blocks = []
    toc_items = []

    title = CH_TITLES.get(ch, f"{ch:02d}")
    h1_slug = f"{ch:02d}" + re.sub(r"[^a-z0-9]+", "-",
        re.sub(r"[（）()：:／/]", "", title).lower()).strip("-")[:30]
    content_blocks.append(f'<h1 id="{h1_slug}">{ch:02d}{title}</h1>')

    all_paths = list(path_order)
    for p in TREE_ORDER.get(ch, []):
        if p in pdf_by_path and p not in all_paths:
            all_paths.append(p)
    tree_set = set(TREE_ORDER.get(ch, []))
    in_tree = [p for p in all_paths if p in tree_set]
    not_in_tree = [p for p in all_paths if p not in tree_set]
    in_tree.sort(key=lambda x: TREE_ORDER[ch].index(x))
    ordered = in_tree + not_in_tree

    for p in ordered:
        pd_ = path_data.get(p)
        pdf_pairs = pdf_by_path.get(p, [])

        if pd_ and pd_["heading"]:
            content_blocks.append(strip_old_count(pd_["heading"]))
            toc_items.append((pd_["level"], pd_["text"], pd_["anchor"]))
        elif pdf_pairs and p in PATH_TO_NAME:
            name = PATH_TO_NAME[p]
            depth = len(p.split("-"))
            level = {2: 2, 3: 3, 4: 4}.get(depth, 4)
            content_blocks.append(f'<h{level} id="{p}">{name}</h{level}>')
            toc_items.append((level, name, p))

        all_pairs = (pd_["pairs"] if pd_ else []) + pdf_pairs
        # ⚠️ 排序前先做「最終顯示化」：清理提問者姓名、補上推斷日期、
        #    修正損壞文字。正文日期若在排序後才補，該則會被當成無時間
        #    而排到最後。排序規則為舊到新；同一日期保持來源順序。
        all_pairs = [fix_word_pair(_prepare_question_html(q), a) for q, a in all_pairs]
        all_pairs.sort(key=lambda qa: extract_time_key(qa[0]))

        for q_html, a_html in all_pairs:
            if q_html:
                content_blocks.append(q_html)
            content_blocks.append(normalize_qa_time(a_html))

    return content_blocks, toc_items


# ────────────────────────────────────────────────────────────── #
# 主流程——用 word2ebook 管線渲染                                          #
# ────────────────────────────────────────────────────────────── #
def main():
    from models.document_models import Chapter, ConversionConfig
    from core.chapter_finalizer import finalize_chapter
    from generators.html_generator import HTMLGenerator
    from generators.search_generator import SearchIndexGenerator
    from templates.static_assets import StaticAssetsManager
    from config.settings import DEFAULT_SETTINGS
    from utils.file_utils import FileManager
    import shutil as _sh
    import shutil

    # ── 守門：就地流程必須從 stage 1 底稿開始 ──────────────────────
    # 13.html 在底稿狀態＝完整月度章；在分類完成狀態＝跳轉頁。
    # 若已是跳轉頁，表示有人漏跑 stage 1 就重跑本腳本——01–12 章會被
    # 誤當成 Word 原章二次解析，直接擋下。
    probe = DST / "13.html"
    if probe.exists():
        probe_text = probe.read_text(encoding="utf-8")
        # 跳轉頁橫幅繁/簡兩形都算「已是跳轉頁」（2026-12-22 起簡體頁改用簡體橫幅）。
        if "此章節已重新分類" in probe_text or "此章节已重新分类" in probe_text:
            print("❌ wenda2_ebook/13.html 已是跳轉頁（分類完成的成品），"
                  "不是 stage 1 底稿。請先跑：")
            print("   cd tool/word2ebook && python3 gen_all.py   （stage 1）")
            print("   然後 extract.py（stage 2）再重跑本腳本（stage 3）。")
            return 1
    else:
        print("❌ 找不到 wenda2_ebook/13.html——請先跑 stage 1："
              "cd tool/word2ebook && python3 gen_all.py")
        return 1

    print("[gen_classified] 提取 Word 章…")
    all_chapters = []

    audio_map_for_play = load_audio_map_for_play()
    print(f"[gen_classified] 音頻映射（可注入播放鈕）：{len(audio_map_for_play)} 條")
    pdf_items = extract_pdf_items(audio_map_for_play)
    print(f"[gen_classified] PDF 分類條目：{len(pdf_items)} 條")
    if len(pdf_items) < 3000:
        print("❌ PDF 分類條目數量異常（預期至少 3,000）；拒絕產出缺少 PDF 內容的半套成品。")
        return 1
    supplemental = load_supplemental_items(audio_map_for_play)
    if supplemental:
        for it in supplemental:
            print(f"[gen_classified] 補充條目：{it['qid']} → {it['path']}")
    pdf_items += supplemental

    for ch in CHAPTERS:
        word_blocks, word_toc = extract_word_blocks(ch)
        ch_pdf = [x for x in pdf_items if x["path"][:2] == f"{ch:02d}"]
        blocks, toc = build_merged_chapter(ch, word_blocks, word_toc, ch_pdf)
        n_qa = sum(1 for b in blocks if 'class="question"' in b)
        print(f"  ch{ch:02d}: word_blocks={len(word_blocks)} + pdf={len(ch_pdf)} → {n_qa} 則")

        chapter = Chapter(
            title=f"{ch:02d}{CH_TITLES.get(ch, '')}",
            filename=f"{ch:02d}.html",
        )
        chapter = finalize_chapter(chapter, blocks, toc, DEFAULT_SETTINGS)
        all_chapters.append(chapter)

    # 輸出（就地流程：先把 stage 1 的 Word 章圖片搬到 build/ 暫存，
    # rmtree 之後再放回——SRC＝DST，不先搬就會連同舊產物一起被刪掉。）
    print("\n[gen_classified] 渲染（word2ebook 管線）…")
    img_stage = BUILD / "_stage_images"
    if img_stage.exists():
        shutil.rmtree(img_stage)
    if (DST / "assets" / "images").exists():
        shutil.move(str(DST / "assets" / "images"), str(img_stage))
    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True)

    config = ConversionConfig(
        input_file=ROOT / "問答錄2" / "wenda2_250810_截止25年5月17日答疑_含图版.docx",
        output_folder=DST,
        generate_search=True,
        generate_traditional=True,
        generate_simplified=True,
        pdf_files=[
            ROOT / "問答錄2" / "2025年6月-9月答疑合并（未分类）.pdf",
            ROOT / "問答錄2" / "2025年11月-2026年3月答疑合并（未分类）.pdf",
        ],
    )

    # File manager + HTML generator（正確的建構子參數）
    fm = FileManager(config.output_folder)
    fm.setup_output_directory(clean_existing=False)  # 已手動清過

    html_gen = HTMLGenerator(
        DEFAULT_SETTINGS, fm,
        input_file=config.input_file,
        extra_source_files=list(config.pdf_files),
    )
    html_gen.copy_favicon_after_setup()

    # 生成章節頁
    html_gen.generate_chapter_pages(all_chapters, generate_traditional=True, generate_simplified=True)
    print("✅ 章節頁完成")

    # 生成首頁（ConversionConfig 自帶 get_book_title）
    html_gen.generate_index_pages(all_chapters, config, generate_traditional=True, generate_simplified=True)
    print("✅ 首頁完成")

    # 搜尋索引（SearchIndexGenerator 需要 settings + file_manager）
    search_gen = SearchIndexGenerator(DEFAULT_SETTINGS, fm)
    search_gen.generate_search_indexes(all_chapters, generate_traditional=True, generate_simplified=True)
    print("✅ 搜尋索引完成")

    # 靜態資源（CSS/JS——從 word2ebook 的模組來源串接）
    from templates.static_assets import StaticAssetsManager
    import shutil as _sh
    assets_mgr = StaticAssetsManager()
    fm.write_file("assets/css/style.css", assets_mgr.get_full_css_content())
    fm.write_file("assets/js/script.js", assets_mgr.get_full_js_content())

    # 獨立 JS 檔案（word2ebook 來源）
    for src_name in [
        "assets/js/i18n-text.js",
        "assets/js/reading-prepaint.js",
        "assets/js/search-cache.js",
        "assets/js/jieba_rs_wasm.js",
        "assets/js/jieba_rs_wasm_bg.wasm",
        "assets/js/minisearch.min.js",
    ]:
        src_f = W2E / src_name
        if src_f.exists():
            (DST / src_name).parent.mkdir(parents=True, exist_ok=True)
            _sh.copy2(src_f, DST / src_name)

    # 圖片（Word 章引用的 assets/images/*.webp——stage 1 產物，
    # 稍早已搬到 build/_stage_images 暫存，現在放回。
    # ⚠️ fm.setup_output_directory() 已預建空的 assets/images/——shutil.move
    # 遇到既有目錄會把來源「搬進去」而不是改名，先刪掉空目錄再還原。）
    if img_stage.exists():
        target = DST / "assets" / "images"
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(img_stage), str(target))
    print("✅ 靜態資源完成")

    total = sum(1 for ch in all_chapters for _ in range(ch.content.count('class="question"')))

    # 舊章節 13-21 跳轉頁（外部已分享的 URL 不 404）
    #
    # SEO（2026-10-28）：這些頁原本只有 meta refresh，沒有 canonical／noindex，
    # 公開搜尋結果仍以舊標題把它們當成可索引內容。處置：
    #   · <meta name="robots" content="noindex, follow"> — 不進索引，但把
    #     連結權重流向總目錄（follow）。
    #   · <link rel="canonical"> 指向對應語系的總目錄 —— canonical 與 sitemap
    #     指向不同 URL 會互相矛盾，這裡兩者一致（跳轉頁不在 sitemap）。
    #   · 每頁唯一 title／description（原本 18 頁共用同一個標題）。
    #   · 跳轉延遲 3 秒 → 1 秒（crawler 與讀者都更快抵達目的地）。
    # GitHub Pages 無法自訂 301；若日後前面加了 CDN/edge redirect，可再升級
    # 成真正的永久轉址（見 tool/site_chrome/README.md）。
    _REDIRECT_TPL = """<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>{title}</title>
<meta name="description" content="{description}"/>
<meta name="robots" content="noindex, follow"/>
<link rel="canonical" href="{canonical}"/>
<meta http-equiv="refresh" content="1;url=index{suffix}.html"/>
<style>
body{{font-family:-apple-system,sans-serif;background:#f5f5f5;display:flex;justify-content:center;align-items:center;min-height:100vh;color:#333;text-align:center;padding:2rem}}
.box{{background:#fff;border-radius:12px;padding:3rem;box-shadow:0 4px 12px rgba(0,0,0,.08);max-width:500px}}
h1{{color:#e75480;font-size:1.3rem;margin-bottom:1rem}}
p{{line-height:1.8;margin-bottom:.5rem}}
a{{color:#e75480;font-weight:bold;text-decoration:none}}
a:hover{{text-decoration:underline}}
</style>
</head>
<body>
<div class="box">
<h1>{banner}</h1>
<p>{body_text}</p>
<p>{jump_line}</p>
<p><a href="index{suffix}.html">{jump_link}</a></p>
</div>
</body>
</html>"""
    _SITE_BASE = "https://taiguanglin.info/wenda2_ebook"
    for old_ch in range(13, 22):
        for suffix in ("", "_trad"):
            is_trad = bool(suffix)
            if is_trad:
                _title = f"第 {old_ch} 章已重新分類｜《坐禪之問答錄2》"
                _description = (
                    f"《坐禪之問答錄2》第 {old_ch} 章的內容已按主題重新分類到第 01–12 章，"
                    "本頁自動導向電子書總目錄。"
                )
                _body_text = f"第 {old_ch} 章的內容已按主題重新分類到第 01–12 章中。"
                _banner = "📌 此章節已重新分類"
                _jump_line = "將在 1 秒後自動跳轉到總目錄。"
                _jump_link = "👉 立即前往總目錄"
            else:
                _title = f"第 {old_ch} 章已重新分类｜《坐禅之问答录2》"
                _description = (
                    f"《坐禅之问答录2》第 {old_ch} 章的内容已按主题重新分类到第 01–12 章，"
                    "本页自动导向电子书总目录。"
                )
                _body_text = f"第 {old_ch} 章的内容已按主题重新分类到第 01–12 章中。"
                _banner = "📌 此章节已重新分类"
                _jump_line = "将在 1 秒后自动跳转到总目录。"
                _jump_link = "👉 立即前往总目录"
            page = _REDIRECT_TPL.format(
                ch=old_ch,
                suffix=suffix,
                lang="zh-Hant" if is_trad else "zh-Hans",
                title=_title,
                description=_description,
                banner=_banner,
                body_text=_body_text,
                jump_line=_jump_line,
                jump_link=_jump_link,
                canonical=f"{_SITE_BASE}/index{suffix}.html",
            )
            (DST / f"{old_ch:02d}{suffix}.html").write_text(page, encoding="utf-8")
    print("✅ 舊章節跳轉頁（13-21）完成")

    # sitemap.xml 同步更新（單一產生器：tool/site_chrome/sitemap.py）。
    # 跳轉頁帶 noindex → 產生器會自動排除，不會混進 sitemap。
    import importlib.util as _ilu

    _sitemap_py = ROOT / "tool" / "site_chrome" / "sitemap.py"
    _spec = _ilu.spec_from_file_location("_site_chrome_sitemap", _sitemap_py)
    _sitemap_mod = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_sitemap_mod)
    _sitemap_mod.write_sitemap()
    print("✅ sitemap.xml 已更新")

    # 發布版形狀守門：永遠 12 章；13–21 只能是跳轉頁，且不得出現在目錄。
    problems: list[str] = []
    for ch in range(1, 13):
        for suffix in ("", "_trad"):
            if not (DST / f"{ch:02d}{suffix}.html").exists():
                problems.append(f"缺少第 {ch:02d} 章{suffix}")
    for ch in range(13, 22):
        for suffix in ("", "_trad"):
            page = DST / f"{ch:02d}{suffix}.html"
            # 跳轉頁橫幅繁/簡兩形都算（2026-12-22 起簡體頁改用簡體橫幅）。
            text = page.read_text(encoding="utf-8") if page.exists() else ""
            if ("此章節已重新分類" not in text
                    and "此章节已重新分类" not in text):
                problems.append(f"{page.name} 不是跳轉頁")
    for idx_name in ("index.html", "index_trad.html"):
        idx = DST / idx_name
        if idx.exists() and 'href="13' in idx.read_text(encoding="utf-8"):
            problems.append(f"{idx_name} 仍列出第 13 章以後的章節")
    if problems:
        print("❌ 發布版章節形狀異常（應固定為 12 章）：")
        for problem in problems:
            print(f"   - {problem}")
        return 1

    print(f"\n[gen_classified] 完成 → {DST}（{total} 則，固定 12 章）")


if __name__ == "__main__":
    main()
