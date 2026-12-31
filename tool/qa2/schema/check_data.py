"""檢查 `qa2_data/` 的格式與內部一致性。發布前必跑；錯誤訊息只寫 ID，不寫內容。

用法：python3 tool/qa2/schema/check_data.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import canonical  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "qa2_data"


def load_segments(data: Path = DATA) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((data / "segments").glob("*.json"))]


def check_toc(name: str, toc: dict) -> list[str]:
    errors = []
    nodes = {n["id"]: n for n in toc["nodes"]}
    if len(nodes) != len(toc["nodes"]):
        errors.append(f"toc/{name}: 節點 ID 重複")
    for node in toc["nodes"]:
        seen, at = set(), node
        while at["parent"]:
            if at["id"] in seen or at["parent"] not in nodes:
                errors.append(f"toc/{name}: {node['id']} 的上層不存在或循環")
                break
            seen.add(at["id"])
            at = nodes[at["parent"]]
    slots = Counter((n["parent"], n["order"]) for n in toc["nodes"])
    errors += [f"toc/{name}: {parent} 底下順序 {order} 重複" for (parent, order), c in slots.items() if c > 1]
    return errors


def check(data: Path = DATA) -> list[str]:
    errors: list[str] = []

    def read(path: Path, schema: str) -> dict:
        text = path.read_text(encoding="utf-8")
        value, spec = json.loads(text), canonical.load_schema(schema)
        name = path.relative_to(data)
        errors.extend(f"{name}: {e}" for e in canonical.validate(value, spec))
        if canonical.dumps(value, spec) != text:
            errors.append(f"{name}: 不是固定序列化格式")
        return value

    sessions = [read(p, "segments") for p in sorted((data / "segments").glob("*.json"))]
    tocs = {name: read(data / f"toc/{name}.json", "toc") for name in ("new", "legacy")}
    redirects = read(data / "legacy_redirects.json", "redirects")
    if errors:
        return errors  # 格式不對時，後面的檢查沒有意義

    for name, toc in tocs.items():
        errors += check_toc(name, toc)
    node_ids = {name: {n["id"] for n in toc["nodes"]} for name, toc in tocs.items()}

    ids: Counter = Counter()
    numbers: Counter = Counter()
    used_images = set()
    for session in sessions:
        lengths = {f["file"]: f["duration"] for f in session["audio_files"]}
        for seg in session["segments"]:
            sid = seg["id"]
            ids[sid] += 1
            numbers[seg["n"]] += 1
            audio, book = seg["audio"], seg["book"]
            if audio["none"] != (not audio["parts"]):
                errors.append(f"{sid}: 無音訊標記與區間不符")
            for part in audio["parts"]:
                if part["file"] not in lengths:
                    errors.append(f"{sid}: 音檔不屬於本場")
                elif not part["start"] < part["end"] <= lengths[part["file"]] + 1:
                    errors.append(f"{sid}: 音頻區間不合理")
            if (book["status"] == "none") != (book["origin"] is None):
                errors.append(f"{sid}: 書稿狀態與來源不符")
            if book["status"] == "none" and (book["q"] or book["a"]):
                errors.append(f"{sid}: 沒有書稿狀態卻有書稿文字")
            if book["status"] == "ai" and not book["checks"]:
                errors.append(f"{sid}: AI 稿沒有檢查結果")
            for name in ("new", "legacy"):
                if seg["toc"][name] and seg["toc"][name] not in node_ids[name]:
                    errors.append(f"{sid}: {name} 目錄節點不存在")
            for image in seg["images"]:
                used_images.add(image["file"])
                if not (data / "images" / image["file"]).exists():
                    errors.append(f"{sid}: 缺少插圖 {image['file']}")
    errors += [f"{k}: 段落 ID 重複" for k, c in ids.items() if c > 1]
    errors += [f"序號 {k} 重複" for k, c in numbers.items() if c > 1]
    errors += [f"插圖 {p.name} 沒有被引用"
               for p in sorted((data / "images").glob("*")) if p.name not in used_images]

    places = {f"{s['session_id']}#{p}" for s in sessions for p in ("opening", "closing") if s[p]}
    for kind in ("anchors", "merged"):
        errors += [f"轉址 {k} 指向不存在的 {v}"
                   for k, v in redirects[kind].items() if v not in ids and v not in places]
    return errors


def main() -> int:
    errors = check()
    for e in errors[:50]:
        print("✗", e)
    print(f"qa2_data：{len(errors)} 個錯誤" if errors else "qa2_data：通過")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
