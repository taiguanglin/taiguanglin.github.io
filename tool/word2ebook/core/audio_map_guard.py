"""Fail-fast guards for audio-map IDs shared by PDF and Word ebooks.

Both ebook pipelines inject play buttons by looking up stable HTML IDs in
JSON maps:

* PDF maps (``audio_map/*.json``) key each segment by one ``question_id``.
  A duplicate key is ambiguous — some loaders kept the first segment while
  another kept the last, silently giving the second ``-2`` HTML card either
  wrong audio or no button at all.
* Word maps (``audio_map2/*.json``) carry ``chapter_question_ids`` and
  ``chapter_answer_ids``.  A duplicate qid is valid only when the blocks are
  disambiguated by distinct answer IDs (same question split across chapters)
  or belong to one ``two_part_group`` (two-part playback).  Duplicate answer
  IDs are valid only inside the same ``two_part_group``.

The legacy ``-N`` suffix fallback remains supported by the injectors for maps
frozen before the suffix existed, but suffix stripping must not eat an
all-numeric hash (e.g. ``question-917197977776``).
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Iterable, Mapping, Tuple

_SUFFIXED_ID_RE = re.compile(r"^((?:question|answer)-.+)-\d+$")


class AudioMapConflictError(ValueError):
    """Raised when map entries cannot be resolved to a unique HTML block."""


def base_stable_id(value):
    """Strip an IDGenerator ``-2``/``-3`` suffix, preserving numeric hashes.

    ``question-917197977776`` is a complete 12-digit hash, not the suffix
    ``-977776`` of a base named ``question-9``.  Only IDs that already have a
    body after ``question-``/``answer-`` plus a trailing ``-N`` are suffixed.
    """
    if not isinstance(value, str):
        return value
    match = _SUFFIXED_ID_RE.match(value)
    return match.group(1) if match else value


def validate_pdf_records(records: Iterable[Tuple[str, str]]) -> None:
    """Reject duplicate non-empty PDF ``question_id`` keys.

    ``records`` yields ``(question_id, location)`` pairs from every PDF map
    segment.  The message is intentionally aggregate and actionable so the
    editor knows which entries collide and that the second HTML card should
    have its own exact ``-2`` ID.
    """
    occurrences = defaultdict(list)
    for qid, location in records:
        if qid:
            occurrences[qid].append(location)
    duplicates = {
        qid: locations
        for qid, locations in occurrences.items()
        if len(locations) > 1
    }
    if not duplicates:
        return

    lines = [
        "audio_map 有重複 question_id（每個 id 只能對應一個 HTML 區塊）：",
    ]
    for qid in sorted(duplicates):
        lines.append(f"  - {qid}: " + " | ".join(duplicates[qid]))
    lines.append(
        "修正：重複區塊的第二段必須改掛底稿實際發出的後綴 id"
        "（例如 question-…-2），notes 可留 qidfix 記號。"
    )
    raise AudioMapConflictError("\n".join(lines))


def validate_audio_map2_records(
    records: Iterable[Tuple[str, Mapping[str, Any]]],
) -> None:
    """Reject ambiguous duplicate qids/answer ids in ``audio_map2``.

    ``records`` yields ``(location, segment)`` pairs.  Allowed duplicate
    qids:
      * all carriers share the same non-empty ``two_part_group`` (legacy
        two-part playback); or
      * every carrier has non-empty, pairwise-disjoint
        ``chapter_answer_ids`` (same question split into two blocks that are
        keyed by answer IDs).

    Duplicate ``chapter_answer_ids`` are allowed only within the same non-empty
    ``two_part_group``.  Anything else can attach the wrong range or starve a
    card of its button, so fail before rendering.
    """
    q_occurrences = defaultdict(list)
    a_occurrences = defaultdict(list)

    for location, seg in records:
        qids = seg.get("chapter_question_ids") or []
        aids = seg.get("chapter_answer_ids") or []
        group = seg.get("two_part_group") or ""
        item = {
            "location": location,
            "qids": list(qids),
            "aids": list(aids),
            "group": group,
        }
        for qid in qids:
            if qid:
                q_occurrences[qid].append(item)
        for aid in aids:
            if aid:
                a_occurrences[aid].append(item)

    errors = []

    for qid in sorted(q_occurrences):
        carriers = q_occurrences[qid]
        if len(carriers) <= 1:
            continue
        groups = {c["group"] for c in carriers}
        if len(groups) == 1 and next(iter(groups)):
            continue
        answer_sets = [set(c["aids"]) for c in carriers]
        all_disjoint = all(answer_sets) and (
            sum(len(s) for s in answer_sets)
            == len(set().union(*answer_sets))
        )
        if all_disjoint:
            continue
        locations = " | ".join(
            f'{c["location"]} (q={c["qids"]}, a={c["aids"]}, '
            f'group={c["group"] or "-"})'
            for c in carriers
        )
        errors.append(f"  - qid {qid}: {locations}")

    for aid in sorted(a_occurrences):
        carriers = a_occurrences[aid]
        if len(carriers) <= 1:
            continue
        groups = {c["group"] for c in carriers}
        if len(groups) == 1 and next(iter(groups)):
            continue
        locations = " | ".join(
            f'{c["location"]} (q={c["qids"]}, group={c["group"] or "-"})'
            for c in carriers
        )
        errors.append(f"  - aid {aid}: {locations}")

    if not errors:
        return

    raise AudioMapConflictError(
        "audio_map2 有未消歧義的重複 qid/aid（可能造成錯播或缺播放鈕）：\n"
        + "\n".join(errors)
        + "\n合法例外：同一 two_part_group（兩段式播放），或同一 qid 由"
        "不同的 chapter_answer_ids 區分（跨章拆分）。"
    )
