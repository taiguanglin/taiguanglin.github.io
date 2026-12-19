"""Inject ``.qa-play`` buttons into ebook chapter HTML from audio map JSON.

PDF chapters (13–21) come from the site-root ``audio_map/*.json`` (single
SoT shared with the editorial UI at ``/audio_map/``; same files also feed
``tool/qa_split_ebook``); Word chapters
(01–12) come from the reviewed chronological maps in ``audio_map2/*.json``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from core.audio_map_guard import (
    base_stable_id,
    validate_audio_map2_records,
    validate_pdf_records,
)
from core.qa_play_markup import (
    audio_url,
    render_closing_meta_bar,
    render_inline_answerer_play,
    render_opening_meta_bar,
)
from models.document_models import Chapter


DEFAULT_MAP_DIR = Path(__file__).resolve().parents[3] / "audio_map"
# Reviewed chronological Word↔audio maps (audio_map2/) are the source for Word
# chapters 01–12. The legacy data/audio_map_word/*.json flow has been removed.
DEFAULT_AUDIO_MAP2_DIR = Path(__file__).resolve().parents[3] / "audio_map2"

H2_RE = re.compile(
    r'<h2 id="([^"]+)">\s*(\d{4})年(\d{1,2})月(\d{1,2})日\s+([^<]+?)'
    r'(?:<span[^>]*>.*?</span>)?\s*</h2>',
    re.S,
)
QUESTION_OPEN_RE = re.compile(r'<div class="question"(?=[\s>])')
QUESTION_ID_RE = re.compile(r'<div class="question" id="([^"]+)"')
# Answer block that follows a question; used to look a segment up by the
# block's own ``answer-…`` id (chapter_answer_ids) instead of the question id.
ANSWER_ID_RE = re.compile(r'<div class="answer" id="([^"]+)"')
# The answerer name span (Taiguanglin) inside an answer block; the play button is
# inserted inline right after it, on the same line, adding no vertical height.
ANSWERER_RE = re.compile(r'<span class="answerer">([^<]*)</span>')


def _base_id(qid: Optional[str]) -> Optional[str]:
    """去掉 IDGenerator 的去重后缀（-2、-3…），返回基底 id。

    生成器对重复出现的同基底 id 追加 ``-{n}`` 后缀；音档映射（audio_map /
    audio_map2 的 ``question_id`` / ``chapter_question_ids`` /
    ``chapter_answer_ids``）冻结的仍是基底 id，查找未中时以基底重试。
    只剥真正的后缀——不能把全数字 12 位 hash（``question-917197977776``）
    误当成 ``question`` 的數字後綴。
    """
    if not qid:
        return qid
    return base_stable_id(qid)


def _has_been_listened(item: Optional[dict]) -> bool:
    """True when audio_map editorial UI recorded a listen (``meta.lastPlayed``)."""
    if not item or not isinstance(item, dict):
        return False
    meta = item.get("meta")
    if not isinstance(meta, dict):
        return False
    return bool(meta.get("lastPlayed"))


def _seg_parts(item: Optional[dict]) -> Optional[List[Tuple[float, float]]]:
    """Extra playback windows for one card（「兩段式播放」特殊情況）.

    audio_map segments may carry ``parts`` — a list of ``[start, end]``
    windows（按時間排序，第一段即該段本身的範圍）. The player
    (``08-qa-audio.js``) plays them in order via ``data-segments``,
    skipping whatever lies in between. Used when the teacher interleaves
    two answers so one card's audio is split into two non-adjacent
    windows — the audio_map2 precedent (2024-03-26 唐偉,
    ``two_part_group``) works the same way via the word-chapter path.
    """
    raw = item.get("parts") if isinstance(item, dict) else None
    if not isinstance(raw, list) or len(raw) < 2:
        return None
    out: List[Tuple[float, float]] = []
    for p in raw:
        try:
            s, e = float(p[0]), float(p[1])
        except (TypeError, ValueError, IndexError):
            return None
        if e > s:
            out.append((s, e))
    return out or None


def _is_audio_map2_reviewed(item: Optional[dict]) -> bool:
    """True when a human actually listened to this audio_map2 segment.

    audio_map2 completion is now keyed on the editorial UI's 「最後播放」 record
    (``meta.lastPlayed``), not on ``status``: machine-aligned (``status=auto``/
    ``manual``) segments without a listen record must NOT show a button.
      ``meta.lastPlayed`` present  → human listened → show button
      ``meta.lastPlayed`` absent   → not yet listened → no button
    """
    if not item or not isinstance(item, dict):
        return False
    if item.get("start") is None:
        return False
    # 「零長度」段（師父未念，audio_map2 UI 勾選寫回 zero: true）：無音可播，
    # 與零寬段相同，不注入播放鈕。
    if item.get("zero") is True:
        return False
    return _has_been_listened(item)


def _is_audio_map_reviewed(item: Optional[dict]) -> bool:
    """PDF 章（``audio_map/*.json``）的同一套「可播」判定。

    與 ``_is_audio_map2_reviewed`` 相同語意：要有「最後播放」紀錄，
    且不得是校稿 UI 勾選的「零長度／師父未念」（``zero: true``）——
    零音段沒有可播的聲音，注入播放鈕只會得到空白音檔。
    """
    if not item or not isinstance(item, dict):
        return False
    if item.get("start") is None:
        return False
    if item.get("zero") is True:
        return False
    return _has_been_listened(item)


def _range_tuple(item: Optional[dict]) -> Optional[Tuple[float, float, str]]:
    if not item:
        return None
    if item.get("status") == "missing":
        return None
    start = item.get("start")
    end = item.get("end")
    if start is None or end is None:
        return None
    label = item.get("start_label") and item.get("end_label")
    if label:
        label = f"{item['start_label']} - {item['end_label']}"
    else:
        label = f"{float(start):.3f} - {float(end):.3f}"
    return (float(start), float(end), label)


def load_maps(map_dir: Path = DEFAULT_MAP_DIR) -> Dict[str, dict]:
    """Load all month maps keyed by ``section_id`` → session dict.

    Duplicate PDF ``question_id`` keys are rejected before injection: one id
    can only point at one HTML card, otherwise first-wins vs last-wins loaders
    disagree and a ``-2`` card silently loses its button or plays the wrong
    segment.
    """
    by_section: Dict[str, dict] = {}
    if not map_dir.is_dir():
        return by_section
    records = []
    for path in sorted(map_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for session in data.get("sessions") or []:
            sid = session.get("section_id")
            if sid:
                by_section[sid] = session
            for seg in session.get("segments") or []:
                qid = seg.get("question_id")
                if qid:
                    loc = (
                        f'{path.name} '
                        f'{session.get("date") or session.get("session_id") or ""}'
                        f'#{seg.get("index", "?")}'
                    )
                    records.append((qid, loc))
    validate_pdf_records(records)
    return by_section


def inject_html(content: str, by_section: Dict[str, dict]) -> str:
    """Insert qa-meta-bar markup into chapter body HTML."""
    if not by_section or not content:
        return content

    matches = list(H2_RE.finditer(content))
    if not matches:
        return content

    parts: List[str] = []
    cursor = 0
    for i, m in enumerate(matches):
        section_id = m.group(1)
        section_start = m.start()
        section_end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
        parts.append(content[cursor:section_start])

        section = content[section_start:section_end]
        session = by_section.get(section_id)
        if session:
            section = _inject_section(section, session)
        parts.append(section)
        cursor = section_end

    parts.append(content[cursor:])
    return "".join(parts)


def _inject_section(section: str, session: dict) -> str:
    # Strip any previously injected meta bars and inline answerer buttons so
    # rebuild is idempotent.
    section = re.sub(
        r'<div class="qa-meta-bar[^"]*"[^>]*>.*?</div>\s*',
        "",
        section,
        flags=re.S,
    )
    section = re.sub(
        r'<button class="qa-play qa-play--inline"[^>]*>.*?</button>\s*',
        "",
        section,
        flags=re.S,
    )

    audio_rel = audio_url(session.get("audio_file") or "")
    segments = session.get("segments") or []
    # Opening play button follows whether the first Q&A segment was listened to.
    first_segment_listened = _is_audio_map_reviewed(segments[0] if segments else None)

    opening = session.get("opening")
    opening_range = _range_tuple(opening) if first_segment_listened else None
    opening_bar = render_opening_meta_bar(
        opening_range, audio_rel, hide_if_missing=True
    )
    if opening_bar:
        section = re.sub(
            r"(</h2>\s*)",
            r"\1" + opening_bar + "\n",
            section,
            count=1,
        )

    # Build lookup by question_id and by index order
    by_qid = {s.get("question_id"): s for s in segments if s.get("question_id")}

    # Walk questions in document order. For each listened segment, insert an
    # inline play button right after the answerer name (Taiguanglin) of the
    # answer that follows that question — no separate meta-bar line, no number.
    q_matches = list(QUESTION_OPEN_RE.finditer(section))
    injections: List[Tuple[int, str]] = []
    for q_index, qm in enumerate(q_matches, start=1):
        id_m = re.match(r'<div class="question" id="([^"]+)"', section[qm.start():])
        qid = id_m.group(1) if id_m else None
        seg = by_qid.get(qid)
        if seg is None and qid:
            seg = by_qid.get(_base_id(qid))
        if seg is None and q_index <= len(segments):
            seg = segments[q_index - 1]
        if not (seg and _is_audio_map_reviewed(seg)):
            continue
        answer_end = q_matches[q_index].start() if q_index < len(q_matches) else len(section)
        answer_region = section[qm.end():answer_end]
        am = ANSWERER_RE.search(answer_region)
        if not am:
            continue
        button = render_inline_answerer_play(
            _range_tuple(seg), audio_rel, hide_if_missing=True,
            parts=_seg_parts(seg),
        )
        if button:
            abs_pos = qm.end() + am.end()
            injections.append((abs_pos, button))
    # Apply in reverse order so earlier offsets stay valid
    for pos, button in sorted(injections, reverse=True):
        section = section[:pos] + button + section[pos:]

    # Closing play button: require closing itself to have been listened to.
    # Insert *above* the closing paragraph(s), mirroring opening (bar then text).
    closing = session.get("closing")
    if closing and _is_audio_map_reviewed(closing):
        closing_bar = render_closing_meta_bar(
            _range_tuple(closing), audio_rel, hide_if_missing=True
        )
        if closing_bar:
            section = _insert_closing_bar(section, closing_bar)
    return section


def _insert_closing_bar(section: str, closing_bar: str) -> str:
    """Place closing meta bar immediately before trailing closing ``<p>`` prose."""
    # Content after the last question block (answer + optional trailing <p>).
    last_q = None
    for m in QUESTION_OPEN_RE.finditer(section):
        last_q = m
    if last_q is None:
        m_nav = re.search(r'<div class="(?:back-to-top|nav-footer)"', section)
        if m_nav:
            return section[: m_nav.start()] + closing_bar + "\n" + section[m_nav.start() :]
        return section.rstrip() + "\n" + closing_bar + "\n"

    after_q = section[last_q.start() :]
    # Prefer first bare <p> after the last answer closes (closing prose).
    ans = re.search(r'class="answer-text"', after_q)
    search_from = 0
    if ans:
        close = re.search(r"</div>\s*</div>", after_q[ans.start() :])
        if close:
            search_from = ans.start() + close.end()
    trailing = after_q[search_from:]
    p_m = re.search(r"<p(?:\s[^>]*)?>", trailing)
    if p_m:
        abs_pos = last_q.start() + search_from + p_m.start()
        return section[:abs_pos] + closing_bar + "\n" + section[abs_pos:]

    m_nav = re.search(r'<div class="(?:back-to-top|nav-footer)"', section)
    if m_nav:
        return section[: m_nav.start()] + closing_bar + "\n" + section[m_nav.start() :]
    return section.rstrip() + "\n" + closing_bar + "\n"


def inject_chapters(chapters: List[Chapter], map_dir: Optional[Path] = None) -> int:
    """Apply audio maps to chapter contents in-place. Returns #chapters modified."""
    by_section = load_maps(map_dir or DEFAULT_MAP_DIR)
    if not by_section:
        return 0
    changed = 0
    for ch in chapters:
        if not ch.content:
            continue
        # Only PDF month chapters contain date+source h2s we map
        new_content = inject_html(ch.content, by_section)
        if new_content != ch.content:
            ch.content = new_content
            changed += 1
    return changed


# ---------------------------------------------------------------------------
# Word-chapter injection (keyed by stable question id, no date h2 sections)
# ---------------------------------------------------------------------------


def _iter_am2_segments(map_dir: Path):
    """Yield ``(path, session, segment)`` triples from every month JSON."""
    if not map_dir.is_dir():
        return
    for path in sorted(map_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for session in data.get("sessions") or []:
            for seg in session.get("segments") or []:
                yield path, session, seg


def _load_word_maps(
    map_dir: Path,
) -> Tuple[Dict[str, dict], Dict[str, dict]]:
    """Single pass over audio_map2/*.json → ``(by_qid, by_answer)``.

    by_qid: ebook ``question_id`` → segment; by_answer: ebook block's own
    ``answer-…`` id (segments' ``chapter_answer_ids``) → segment.

    Why by_answer: the ebook occasionally splits ONE Word question into TWO
    blocks in TWO different chapters that share the same ``question-…`` id
    (by_qid can only give both blocks the same range).  When audio_map2 was
    re-split so each block has its own segment, each segment carries the same
    ``chapter_question_ids`` entry but a distinct ``chapter_answer_ids``
    entry — the answer id is the only key that tells the two blocks apart.

    Two-part playback: a question answered in two non-contiguous audio spans
    (with an unrelated question in between) is split into segments sharing the
    same ``two_part_group``; their ranges are re-joined onto the start-role
    member (first occurrence wins in both maps) so the single play button
    plays front→back, skipping the interleaved segment.
    """
    by_qid: Dict[str, dict] = {}
    by_answer: Dict[str, dict] = {}
    two_part_groups: Dict[str, List[dict]] = {}
    link_records = []
    for path, session, seg in _iter_am2_segments(map_dir):
        qids = seg.get("chapter_question_ids") or []
        aids = seg.get("chapter_answer_ids") or []
        if not qids and not aids:
            continue
        loc = (
            f'{path.name} '
            f'{session.get("date") or session.get("session_id") or ""}'
            f'#{seg.get("index", "?")}'
        )
        link_records.append((loc, seg))
        audio_file = session.get("audio_file") or ""
        media_parts = session.get("media_parts") or []
        if not audio_file and media_parts:
            audio_file = media_parts[0].get("audio_file") or ""
        resolved = dict(seg)
        resolved["audio_file"] = audio_file
        if seg.get("two_part_group"):
            two_part_groups.setdefault(seg["two_part_group"], []).append(resolved)
        for qid in qids:
            # First occurrence wins; duplicates share one range anyway.
            by_qid.setdefault(qid, resolved)
        for aid in aids:
            # First occurrence wins (mirrors by_qid).
            by_answer.setdefault(aid, resolved)
    # Reject ambiguous duplicate links before they can silently pick the wrong
    # segment (first/last-wins differences used to starve suffixed cards).
    validate_audio_map2_records(link_records)
    # Re-join two-part ranges onto the "start" segment (it wins in the maps
    # via first occurrence).
    for group, members in two_part_groups.items():
        parts = [
            (m.get("start"), m.get("end"))
            for m in members
            if m.get("start") is not None and m.get("end") is not None
        ]
        parts.sort(key=lambda p: p[0] if p[0] is not None else float("inf"))
        if len(parts) >= 2:
            qids0 = members[0].get("chapter_question_ids") or []
            aids0 = members[0].get("chapter_answer_ids") or []
            if qids0 and qids0[0] in by_qid:
                by_qid[qids0[0]]["parts"] = parts
            if aids0 and aids0[0] in by_answer:
                by_answer[aids0[0]]["parts"] = parts
    return by_qid, by_answer


def load_word_maps_from_audio_map2(
    map_dir: Path = DEFAULT_AUDIO_MAP2_DIR,
) -> Dict[str, dict]:
    """Load the reviewed chronological maps (audio_map2/*.json) keyed by ebook
    ``question_id`` → segment (with ``audio_file`` resolved from its session).

    audio_map2 segments carry ``chapter_question_ids`` (a list of ebook theme-
    chapter question ids, already frozen into the JSONs — the script that wrote
    them, ``tool/word_audio_map2/link_chapters.py``, has been removed).
    Every question id in that list maps to the same reviewed segment/range.
    """
    by_qid, _ = _load_word_maps(map_dir)
    return by_qid


def load_word_answer_maps_from_audio_map2(
    map_dir: Path = DEFAULT_AUDIO_MAP2_DIR,
) -> Dict[str, dict]:
    """Same as :func:`load_word_maps_from_audio_map2` but keyed by the ebook
    block's own ``answer-…`` id (segments' ``chapter_answer_ids``) — see
    :func:`_load_word_maps` for why this second key exists.
    """
    _, by_answer = _load_word_maps(map_dir)
    return by_answer


def inject_word_html_from_audio_map2(
    content: str,
    by_qid: Dict[str, dict],
    by_answer: Optional[Dict[str, dict]] = None,
) -> str:
    """Insert an inline play button after every mapped answer's answerer name.

    The gate is the audio_map2 review state: a segment counts only when a human
    actually listened to it (``meta.lastPlayed``) and it has a non-null range.
    The button is placed directly after ``<span class="answerer">Taiguanglin</span>``
    — no separate meta-bar line, no number — so page height is unchanged.

    ``by_answer`` (optional, keyed by the block's own ``answer-…`` id via
    ``chapter_answer_ids``) takes precedence over ``by_qid`` when the answer
    block that follows a question carries a known id.  This disambiguates the
    same-qid-in-two-chapters case, where each block must play its own half.

    A second pass injects into answer blocks that have **no question div at
    all** — the question was submitted as a screenshot (``<img alt="…">``) or
    replaced by a "（此問題丟失）" placeholder, so the block is addressable only
    by its own ``answer-…`` id.  Answer divs already reached by the
    question-driven pass are skipped, so no block ever gets two buttons.
    """
    if (not by_qid and not by_answer) or not content:
        return content

    # Strip any previously injected inline buttons for idempotency.
    content = re.sub(
        r'<button class="qa-play qa-play--inline"[^>]*>.*?</button>\s*',
        "",
        content,
        flags=re.S,
    )

    # Collect (absolute position, button) injections keyed to answers that
    # follow a matched question, then apply in reverse order.
    q_matches = list(QUESTION_ID_RE.finditer(content))
    injections: List[Tuple[int, str]] = []
    claimed_answers: set = set()
    for i, m in enumerate(q_matches):
        answer_end = q_matches[i + 1].start() if i + 1 < len(q_matches) else len(content)
        seg = None
        if by_answer:
            # Prefer the block's own answer id (same qid may back two blocks).
            am_id = ANSWER_ID_RE.search(content, m.end(), answer_end)
            if am_id:
                claimed_answers.add(am_id.start())
                seg = by_answer.get(am_id.group(1))
                if seg is None:
                    seg = by_answer.get(_base_id(am_id.group(1)))
        if seg is None:
            seg = by_qid.get(m.group(1))
            if seg is None:
                seg = by_qid.get(_base_id(m.group(1)))
        if not (seg and _is_audio_map2_reviewed(seg)):
            continue
        answer_region = content[m.end():answer_end]
        am = ANSWERER_RE.search(answer_region)
        if not am:
            continue
        button = render_inline_answerer_play(
            _range_tuple(seg),
            audio_url(seg.get("audio_file") or ""),
            hide_if_missing=True,
            parts=[(p[0], p[1]) for p in seg.get("parts") or [] if p[0] is not None and p[1] is not None] or None,
        )
        if button:
            injections.append((m.end() + am.end(), button))

    # ---- blocks with no ``<div class="question">`` of their own -------------
    # The ebook renders a screenshot of the question (``<img alt="…">``) or a
    # "（此問題丟失）" placeholder instead of a question div, so those blocks are
    # addressed by their own ``answer-…`` id via ``chapter_answer_ids`` and have
    # no question-driven pass at all.  Any answer div already reached above is
    # skipped so a block never gets two buttons.
    if by_answer:
        a_matches = list(ANSWER_ID_RE.finditer(content))
        for i, am_id in enumerate(a_matches):
            if am_id.start() in claimed_answers:
                continue
            seg = by_answer.get(am_id.group(1))
            if seg is None:
                seg = by_answer.get(_base_id(am_id.group(1)))
            if not (seg and _is_audio_map2_reviewed(seg)):
                continue
            # The answerer name must belong to THIS block: stop at the next
            # answer div and never reach into the next question block.
            block_end = a_matches[i + 1].start() if i + 1 < len(a_matches) else len(content)
            next_q = next((q.start() for q in q_matches if q.start() > am_id.start()), block_end)
            block_end = min(block_end, next_q)
            am = ANSWERER_RE.search(content, am_id.end(), block_end)
            if not am:
                continue
            button = render_inline_answerer_play(
                _range_tuple(seg),
                audio_url(seg.get("audio_file") or ""),
                hide_if_missing=True,
                parts=[(p[0], p[1]) for p in seg.get("parts") or [] if p[0] is not None and p[1] is not None] or None,
            )
            if button:
                injections.append((am.end(), button))

    if not injections:
        return content
    for pos, button in sorted(injections, reverse=True):
        content = content[:pos] + button + content[pos:]
    return content


def inject_word_chapters(chapters: List[Chapter]) -> int:
    """Apply audio_map2 word maps to chapter contents in-place.

    Returns the number of chapters modified. Word chapters 01–12 always source
    play buttons from the reviewed chronological maps (audio_map2/).
    PDF month chapters (13–21) are handled by :func:`inject_chapters` and
    contain date+source ``<h2>`` sections; they SHALL be skipped here so this
    pass does not strip the inline buttons the PDF pass already added.
    """
    by_qid, by_answer = _load_word_maps(DEFAULT_AUDIO_MAP2_DIR)
    if not by_qid:
        return 0
    changed = 0
    for ch in chapters:
        if not ch.content or 'class="question"' not in ch.content:
            continue
        # Skip PDF-sourced month chapters — they carry date+source h2 headings.
        if H2_RE.search(ch.content):
            continue
        new_content = inject_word_html_from_audio_map2(ch.content, by_qid, by_answer)
        if new_content != ch.content:
            ch.content = new_content
            changed += 1
    return changed
