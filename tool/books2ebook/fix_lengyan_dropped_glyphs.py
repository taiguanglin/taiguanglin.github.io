#!/usr/bin/env python3
"""補回《楞嚴經》docx→PDF 轉檔時被「圖片化」、因而抽不出文字的字。

背景
----
師父的 Word 用**修訂標記**（新增字）排《楞嚴經》，docx→PDF 轉檔時把這些
新增字轉成了**點陣影像**（35×33 px）放在修訂框裡。於是：

- PDF「看得到」那個字（但糊成一小塊），**文字層卻沒有它**；
- 電子書由 PDF 抽取文字 → 整段少一個字（例：第 14 期經文成了「郁之象」，
  正典應為「郁孛之象」；第 8 期章首經文成了「犹恃怜」）；
- 搜尋找不到、段落雜湊（pid）與音校 JSON 全部對不上。

全書共 **11 處**這類「掉字」：

- 10 處「郁孛」的「孛」：p194、p195、p204×4、p205×2、p206×2
  （正典 T0808：「頑虛還空，郁孛還塵」「郁孛之象」）；
- 1 處 p106「犹恃憫怜」的「憫」（師父版排作「猶恃愍憐」，影像為「憫」）。

做法
----
把每個點陣影像換成**真正的文字**：同一字型、同一字級、畫在同一位置。
文字必須畫在**影像原本的 content stream 位置**——用 PyMuPDF 的
`insert_text()` 會把 op  appended 到頁面最後，MuPDF 會把它算成另一個
block，抽出來的文字順序會錯、也接不回同一行（本工具的 op 搬位就是為此）。

字型：經文（KaiTi）用 macOS 華文楷體 STKaiti（= Windows 楷體的同源字型，
且 `parsers._SUTRA_FONTS_STD` 已認得 "STKaiti"）；講解（MicrosoftYaHei）
用 Hiragino Sans GB W3（與雅黑同為黑體，資源名沿用 "MicrosoftYaHei"，
`parsers._BODY_FONTS_STD` 認得）。

用法
----
    tool/word_audio_map2/.venv/bin/python tool/books2ebook/fix_lengyan_dropped_glyphs.py
    tool/word_audio_map2/.venv/bin/python tool/books2ebook/fix_lengyan_dropped_glyphs.py --check

`--check` 只報告會修哪幾處，不寫檔。工具**冪等**：修完再跑會顯示
「無須修正」。
"""

import argparse
import os
import re
import shutil
import sys
import tempfile

import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PDF = os.path.join(ROOT, "books", "09 Tai师父讲《楞严经》(未完).pdf")

KAITI = ("/System/Library/AssetsV2/com_apple_MobileAsset_Font8/"
         "88d6cc32a907955efa1d014207889413890573be.asset/AssetData/Kaiti.ttc")
# 講解處（黑體）用字：macOS 的 Heiti SC Medium（STHeiti Medium.ttc 的 #1）。
# ⚠️ **不可用 Hiragino Sans GB**：它是 CFF（CFF table）字型，fontTools 裁子集後
# PyMuPDF 內嵌會「有字碼無字形」——文字層抽得到字、畫面上卻是空白。
# STHeiti 是 glyf（TrueType）字型，裁子集後可正常顯示。
HEITI = "/System/Library/Fonts/STHeiti Medium.ttc"
HEITI_INDEX = 1          # #0＝Heiti TC Medium、#1＝Heiti SC Medium（簡體）

# 補字用的字型子集暫存目錄
_TMPDIR = tempfile.mkdtemp(prefix="lengyan-glyphs-")

# 修訂框（converter 用來框住「被圖片化的字」的 clip 矩形）
_BOX_RE = re.compile(r"([\d\.\-]+) ([\d\.\-]+) ([\d\.\-]+) ([\d\.\-]+) re W n")
# 影像繪製 op：q <sx> 0 0 <sx> <tx> <ty> cm /ImN Do Q
_IMG_OP_RE = re.compile(
    r"q ([\d\.]+) 0 0 ([\d\.]+) ([\d\.]+) ([\d\.]+) cm /Im(\d+) Do Q")
# insert_text() 產生的 op
_NEW_OP_RE = re.compile(r"q\nBT\n.*?ET\nQ\n", re.S)
# 文字區塊（BT…ET）與其座標矩陣
_BT_RE = re.compile(r"BT(.*?)ET", re.S)
_TM_RE = re.compile(
    r"([\d\.\-]+) ([\d\.\-]+) ([\d\.\-]+) ([\d\.\-]+) "
    r"([\d\.\-]+) ([\d\.\-]+) Tm")
# 內頁文字都包在這個縮放裡（docx→PDF 轉檔的固定包裝）
_SCALE_CM = ".24 0 0 .24 0 601.92 cm"


def _font_for(name):
    """回傳 (資源名, 字型檔, 字型索引) —— 依周邊文字的字型選同類字型。"""
    if "KaiTi" in name:
        return "STKaiti", KAITI, 0
    if "YaHei" in name:
        return "MicrosoftYaHei", HEITI, HEITI_INDEX
    raise ValueError("未知的周邊字型：%s" % name)


def _subset_font(fontfile, chars, font_number=0):
    """把系統字型（TTC，數 MB）裁成只剩用到的字形。

    不裁的話整套字型會被內嵌進 PDF（每頁一份 → 檔案暴增 30MB）。
    fontTools 放在 `tool/fonts/.pylibs`（與全站自架字型同一套）。
    """
    import sys
    pylibs = os.path.join(ROOT, "tool", "fonts", ".pylibs")
    if pylibs not in sys.path:
        sys.path.insert(0, pylibs)
    from fontTools.ttLib import TTFont
    from fontTools import subset

    out = os.path.join(_TMPDIR, "subset_%s_%d_%s.ttf"
                       % (os.path.basename(fontfile).replace(" ", "_"),
                          font_number, "".join(sorted(set(chars)))))
    if os.path.exists(out):
        return out
    font = TTFont(fontfile, fontNumber=font_number, lazy=True)
    opts = subset.Options()
    opts.set(layout_features=[], notdef_outline=True, recalc_bounds=False,
             drop_tables=["DSIG"])
    sub = subset.Subsetter(options=opts)
    sub.populate(text=chars)
    sub.subset(font)
    font.save(out)
    return out


def _char_for(page_no, prev_char, next_char):
    """掉字的字：正典「郁孛」；p106 為師父版的「憫」。不猜測，猜不到就報錯。"""
    if prev_char == "郁":
        return "孛"
    if (page_no, prev_char, next_char) == (106, "恃", "怜"):
        return "憫"
    raise ValueError("p%d 的「%s?%s」無法判定掉的是什麼字（需人工確認）"
                     % (page_no, prev_char, next_char))


def _instances(doc):
    """找出每頁的「掉字」實例：影像矩形剛好落在修訂框 clip 內。"""
    out = []
    for pno in range(len(doc)):
        page = doc[pno]
        cs = page.read_contents().decode("latin-1")
        boxes = [(float(a), float(b), float(c), float(d))
                 for a, b, c, d in _BOX_RE.findall(cs)]
        if not boxes:
            continue
        h = page.rect.height
        for info in page.get_images(full=True):
            xref = info[0]
            res_name = info[7]          # 頁面資源名（如 "Im1"），非 xref
            for rect in page.get_image_rects(xref):
                for (bx, by, bw, bh) in boxes:
                    # 框在 PDF 座標（y 向上），影像 rect 在頁面座標（y 向下）
                    if (abs(rect.x0 - bx) < 1.2
                            and abs(rect.y0 - (h - by - bh)) < 1.2):
                        out.append((pno + 1, xref, res_name, rect,
                                    bx, by, bw, bh))
    return out


def _neighbour(page, rect):
    """掉字左邊最近的一個字：回傳 (字, 字型, 字級, 基線 y)。

    修訂框的下緣即基線（框底比基線高約 0.6pt），用它鎖定同一行，
    免得抓到別行的字。
    """
    base_guess = rect.y1 + 0.6
    best = None
    for block in page.get_text("rawdict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                if abs(span["origin"][1] - base_guess) > 2.5:
                    continue
                for ch in span["chars"]:
                    bb = ch["bbox"]
                    if bb[2] <= rect.x0 + 1.0 and bb[0] < rect.x0:
                        if best is None or bb[2] > best[0]:
                            best = (bb[2], ch["c"], span["font"], span["size"],
                                    span["origin"][1], bb[0])
    if best is None:
        return None
    return best[1], best[2], best[3], best[4], best[5]


def _text_groups(cs):
    """解析 content stream 裡的文字區塊（BT…ET）及其起點座標（PDF 座標）。"""
    out = []
    for m in _BT_RE.finditer(cs):
        tm = _TM_RE.search(m.group(1))
        if not tm:
            continue
        e, f = float(tm.group(5)), float(tm.group(6))
        prefix = cs[max(0, m.start() - 300):m.start()]
        if _SCALE_CM in prefix:
            x, y = 0.24 * e, 0.24 * f + 601.92
        else:
            x, y = e, f
        out.append({"start": m.start(), "end": m.end(), "x": x, "y": y})
    return out


def _group_of(groups, x, y):
    """找出含 x 座標、基線 y 的那一段文字區塊（同一行、起點在 x 之前）。"""
    cand = [g for g in groups
            if abs(g["y"] - y) < 2.0 and g["x"] <= x + 1.0]
    if not cand:
        return None
    return max(cand, key=lambda g: g["x"])


def _next_char(page, rect, baseline):
    """掉字右邊最近的一個字（限同一基線，避免抓到別行的字）。"""
    best = None
    for block in page.get_text("rawdict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                if abs(span["origin"][1] - baseline) > 3:
                    continue
                for ch in span["chars"]:
                    bb = ch["bbox"]
                    if bb[0] >= rect.x1 - 1.0:
                        if best is None or bb[0] < best[0]:
                            best = (bb[0], ch["c"])
    return best[1] if best else ""


def plan(doc):
    """列出所有要修的實例（不寫檔）。"""
    rows = []
    for (page_no, xref, res_name, rect, bx, by, bw, bh) in _instances(doc):
        page = doc[page_no - 1]
        nb = _neighbour(page, rect)
        if nb is None:
            raise ValueError("p%d 的掉字框左側找不到字" % page_no)
        prev_char, font, size, baseline, prev_x = nb
        nxt = _next_char(page, rect, baseline)
        char = _char_for(page_no, prev_char, nxt)
        rows.append({
            "page": page_no, "xref": xref, "res_name": res_name, "rect": rect,
            "char": char, "prev": prev_char, "next": nxt,
            "font": font, "size": size, "baseline": baseline,
            "prev_x": prev_x,
            "resource": _font_for(font),
            # 字要置中在修訂框裡（框比字寬，是 converter 留的空間）
            "x": rect.x0 + (rect.width - size) / 2.0,
            "y": baseline,
        })
    return rows


def apply_fix(doc, rows):
    """把點陣影像換成文字：insert_text() 產生 op，再把 op 搬回影像原位。"""
    by_page = {}
    for row in rows:
        by_page.setdefault(row["page"], []).append(row)

    for page_no, items in by_page.items():
        page = doc[page_no - 1]
        orig_xrefs = list(page.get_contents())
        for row in items:
            resource, fontfile, font_number = row["resource"]
            subset_file = _subset_font(fontfile, row["char"], font_number)
            page.insert_text((row["x"], row["y"]), row["char"],
                             fontname=resource, fontfile=subset_file,
                             fontsize=row["size"], color=(0, 0, 0),
                             overlay=True)
        # insert_text() 會另開一個 content stream；取出裡面的 op，再把
        # /Contents 還原（否則同一個字會在頁尾被抽第二次）。
        new_xrefs = list(page.get_contents())[len(orig_xrefs):]
        if len(new_xrefs) != len(items):
            raise RuntimeError("p%d：新增 content stream 數量不符（%d ≠ %d）"
                               % (page_no, len(new_xrefs), len(items)))
        ops = [doc.xref_stream(x).decode("latin-1") for x in new_xrefs]
        doc.xref_set_key(page.xref, "Contents",
                         "[%s]" % " ".join("%d 0 R" % x for x in orig_xrefs))
        # 文字 op 要插在「前一個字」所在的文字區塊之後（順序才會對），
        # 影像 op 則整段刪掉（點陣圖已被真正的文字取代）。
        h = page.rect.height
        for xref in orig_xrefs:
            cs = doc.xref_stream(xref).decode("latin-1")
            changed = False
            for row, op in zip(items, ops):
                # 1) 刪掉影像 op
                for m in _IMG_OP_RE.finditer(cs):
                    if m.group(5) != row["res_name"].lstrip("Im"):
                        continue
                    sx, tx, ty = float(m.group(1)), float(m.group(3)), \
                        float(m.group(4))
                    if (abs(tx - row["rect"].x0) < 0.5
                            and abs((h - ty - sx) - row["rect"].y0) < 0.5):
                        cs = cs[:m.start()] + cs[m.end():]
                        changed = True
                        break
                # 2) 在前一個字（「郁」／「恃」）的區塊之後插入文字 op
                groups = _text_groups(cs)
                target = _group_of(groups, row["prev_x"], h - row["baseline"])
                if target is None:
                    raise RuntimeError("p%d：找不到「%s」所在的文字區塊"
                                       % (page_no, row["prev"]))
                pos = cs.find("Q", target["end"])
                if pos < 0:
                    raise RuntimeError("p%d：找不到文字區塊的結束 Q" % page_no)
                cs = cs[:pos + 1] + op + cs[pos + 1:]
                changed = True
            if changed:
                doc.update_stream(xref, cs.encode("latin-1"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只報告，不寫檔")
    ap.add_argument("--pdf", default=PDF, help="PDF 路徑（預設為正式檔）")
    args = ap.parse_args()

    target = os.path.abspath(args.pdf)
    if not os.path.exists(target):
        print("找不到 PDF：%s" % target)
        return 1
    doc = pymupdf.open(target)
    rows = plan(doc)
    if not rows:
        print("無須修正：全書找不到「圖片化的掉字」。")
        doc.close()
        return 0
    print("要修 %d 處：" % len(rows))
    for r in rows:
        print("  p%-4d %r（…%s□%s…）字級 %.2f 字型 %s → 補「%s」"
              % (r["page"], r["prev"] + "□" + r["next"], r["prev"], r["next"],
                 r["size"], r["font"], r["char"]))
    if args.check:
        doc.close()
        return 0

    apply_fix(doc, rows)
    tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False,
                                      dir=os.path.dirname(target))
    tmp.close()
    doc.save(tmp.name, garbage=4, deflate=True)
    doc.close()
    shutil.move(tmp.name, target)
    print("已修正並寫回：%s" % target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
