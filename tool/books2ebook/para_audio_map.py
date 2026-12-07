"""講經「段落級」音檔時間對齊（audio_map3）載入器。

由對齊工具產出 ``<repo>/audio_map3/<series>.json``；``<series>`` 與
``audio_map.AUDIO_MAP`` 的主鍵一致（ganen / sishierzhang / lengqie /
liuzutanjing / lengyanjing）。內容是「段落元素 pid → 起訖秒數」的映射，
可接受以下任一常見形狀（寬鬆解析，缺檔/缺段一律回空，不打斷 build）：

* ``{"p-sXXXXXXXX": {"start": 12.3, "end": 45.6}, ...}``
* ``{"p-sXXXXXXXX": [12.3, 45.6], ...}``
* ``{"paragraphs": [{"id"|"pid": "p-sXXX", "start": ..., "end": ...}, ...]}``
* ``{"lectures": {"1": {"paragraphs": [{"pid","start","end",...}, ...]}, ...}}``
  （``tool/jiangjing_para_map`` 產出的正式格式；跨講次展平成單一 pid 映射）

段落可帶 ``"zero": true``（audio_map3 校稿 UI 的「零長度」checkbox：師父沒念的
經文段，音檔長度為零）。此類段落與 ``start == end`` 的零寬段一律不注入
``data-start``/``data-end``，而是加上 ``data-para-zero="true"``；前端 09b 據此
讓讀者點擊後自動從同講的下一個可播放段落開始。缺時間、負起點、負長度與未校對
講次不加此標記，避免把未完成或異常資料誤當成已確認的零長度段落。
"""

import json
import os

try:
    from config import REPO_ROOT
except ImportError:  # 供 -c 單獨載入等邊界情境
    REPO_ROOT = os.path.abspath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", ".."))

_CACHE = {}
_ZERO_CACHE = {}


def _norm_entry(pid, val):
    """把單筆對齊資料正規化成 (pid, start, end)；失敗回 None。"""
    if not pid:
        return None
    start = end = None
    if isinstance(val, dict):
        if val.get("zero") is True:
            return None
        start, end = val.get("start"), val.get("end")
    elif isinstance(val, (list, tuple)) and len(val) >= 2:
        start, end = val[0], val[1]
    try:
        start = float(start)
        end = float(end)
    except (TypeError, ValueError):
        return None
    if start < 0 or end <= start:
        return None
    return pid, start, end


def _is_zero_entry(val):
    """是否為已確認的零長度段（zero:true 或有效數值的 start == end）。"""
    if isinstance(val, dict) and val.get("zero") is True:
        return True
    if isinstance(val, dict):
        start, end = val.get("start"), val.get("end")
    elif isinstance(val, (list, tuple)) and len(val) >= 2:
        start, end = val[0], val[1]
    else:
        return False
    try:
        start = float(start)
        end = float(end)
    except (TypeError, ValueError):
        return False
    return start >= 0 and end == start


def _read_data(series):
    path = os.path.join(REPO_ROOT, "audio_map3", "%s.json" % series)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _entries(data):
    """依各支援格式產生 (pid, value)；lectures 格式只取 reviewed 講次。"""
    if not isinstance(data, dict):
        return
    if isinstance(data.get("lectures"), dict):
        # reviewed=true 是唯一開關：未校對講次的時間與零長度標記都不注入。
        for lect in data["lectures"].values():
            if not isinstance(lect, dict) or not lect.get("reviewed"):
                continue
            for item in lect.get("paragraphs") or []:
                if isinstance(item, dict):
                    yield item.get("pid") or item.get("id"), item
    elif isinstance(data.get("paragraphs"), list):
        for item in data["paragraphs"]:
            if isinstance(item, dict):
                yield item.get("pid") or item.get("id"), item
    else:
        yield from data.items()


def load_series(series):
    """載入某系列的 pid → (start, end) 映射；無檔/解析失敗回空 dict。"""
    if not series:
        return {}
    if series in _CACHE:
        return _CACHE[series]
    out = {}
    for pid, val in _entries(_read_data(series)):
        r = _norm_entry(pid, val)
        if r:
            out[r[0]] = (r[1], r[2])
    _CACHE[series] = out
    return out


def load_zero_series(series):
    """載入已校對零長度段的 pid 集合（以 dict 表示），供點擊跳段使用。"""
    if not series:
        return {}
    if series in _ZERO_CACHE:
        return _ZERO_CACHE[series]
    out = {}
    for pid, val in _entries(_read_data(series)):
        if pid and _is_zero_entry(val):
            out[pid] = True
    _ZERO_CACHE[series] = out
    return out


def para_time_attrs(series, pid):
    """回傳段落的播放時間或零長度標記；未命中／未校對則回空字串。"""
    if not series or not pid:
        return ""
    hit = load_series(series).get(pid)
    if hit:
        return ' data-start="%.3f" data-end="%.3f"' % hit
    if pid in load_zero_series(series):
        return ' data-para-zero="true"'
    return ""
