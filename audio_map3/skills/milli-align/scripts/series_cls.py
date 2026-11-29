#!/usr/bin/env python3
"""series_cls — 泛化 ebook cls 載入（milli-align skill §7.2 支援）.

`align_lengqie.load_ebook_cls()` 只吃 ebook/08.html（楞伽经( 樣式）。
本模組提供所有講經系列的同款 cls map：{lecture_no(str): [{"pid","cls"}…]}。
lengqie 仍走原路徑（golden 不可侵犯：行為 byte-level 等價）。

用法：
  from series_cls import lecture_cls
  cmap = lecture_cls("liuzutanjing", 5)   # {pid: cls}
"""
from __future__ import annotations

import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tool" / "jiangjing_para_map"))
from build_maps import parse_ebook  # noqa: E402

# series → (ebook html, basename 樣式)
SERIES_BOOKS = {
    "ganen": ("04.html", r"感恩与讲经\((\d+)\)"),
    "sishierzhang": ("07.html", r"四十二章经\((\d+)\)"),
    "lengqie": ("08.html", r"楞伽经\((\d+)\)"),
    "liuzutanjing": ("09.html", r"六祖坛经\((\d+)\)"),
    "lengyanjing": ("10.html", r"楞严经\((\d+)\)"),
}


def load_ebook_cls_series(series):
    """與 align_lengqie.load_ebook_cls 同款，共用完整 HTMLParser。

    舊 regex 在巢狀 sutra-pin 包層與重分段後會漏段／漏 class；必須與
    build_maps.parse_ebook 同源，不可再維護第二份段落解析器。
    """
    book, pat = SERIES_BOOKS[series]
    out = {}
    for lec in parse_ebook(ROOT / "ebook" / book):
        mn = re.search(pat, lec["basename"])
        if not mn:
            continue
        out[mn.group(1)] = [
            {"pid": p["pid"], "cls": "SUTRA" if "sutra-text" in p["cls"] else "COMM"}
            for p in lec["paragraphs"]
        ]
    return out


def lecture_cls(series, ln):
    """供 milli_audit.lecture_cls 委派：回 {pid: cls}，缺講次回 {}。"""
    try:
        return {c["pid"]: c["cls"] for c in load_ebook_cls_series(series)[str(ln)]}
    except (KeyError, FileNotFoundError):
        return {}


def para_count(series, ln):
    try:
        return len(load_ebook_cls_series(series)[str(ln)])
    except (KeyError, FileNotFoundError):
        return -1


if __name__ == "__main__":
    import json as _json
    for s in sorted(SERIES_BOOKS):
        m = load_ebook_cls_series(s)
        n_para = sum(len(v) for v in m.values())
        n_sutra = sum(1 for v in m.values() for c in v if c["cls"] == "SUTRA")
        print(f"{s}: {len(m)} lectures, {n_para} paras (SUTRA {n_sutra})")
