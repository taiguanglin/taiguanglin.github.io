"""由 `qa2_data/` 產生讀者網站。同一來源重建的結果逐位元相同，且只改寫有變動的檔案。

用法：$PY tool/qa2/site/build.py [--data DIR] [--out DIR] [--changes N]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import indexer  # noqa: E402
import model  # noqa: E402
import pages  # noqa: E402
import qtext  # noqa: E402
import strings  # noqa: E402

DATA = model.REPO / "qa2_data"
OUT = HERE.parent / "build/site"
MANIFEST = "build_manifest.json"
COMMON = 1000       # 出現在這麼多段的相鄰兩字，查詢時排在後面才用


def compact(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def lines(rows: list) -> str:
    """每項一行的 JSON 陣列，改一項只動一行。"""
    return "[\n" + ",\n".join(map(compact, rows)) + "\n]\n" if rows else "[]\n"


def runs(numbers: list[int]) -> list[list[int]]:
    """[3,4,5,9] → [[3,3],[9,1]]（起始序號, 個數）。"""
    out: list[list[int]] = []
    for n in numbers:
        if out and out[-1][0] + out[-1][1] == n:
            out[-1][1] += 1
        else:
            out.append([n, 1])
    return out


def record(seg, lang: str, tables) -> dict:
    other = "t" if lang == "s" else "s"
    fold = [[tables.fold(t)[0] for t in seg.text[x]] for x in (lang, other)]
    edits = {i: indexer.diff(a, b) for i, (a, b) in enumerate(zip(*fold)) if a != b}
    row = {"n": seg.n, "id": seg.id, "day": seg.session, "who": seg.name, "asked": seg.asked_on,
           "time": seg.asked_time, "status": seg.status,
           "text": seg.text[lang] if seg.status != "none" else seg.text[lang][:2],
           "parts": [[p["file"], p["start"], p["end"]] for p in seg.parts],
           "new": seg.new, "old": seg.legacy}
    if seg.anonymous:
        row["anon"] = 1
    if seg.tags:
        row["tags"] = seg.tags
    if seg.images:
        row["img"] = [[i["file"], i["place"], i["width"], i["height"], i["alt"]] for i in seg.images]
    if edits:
        row["alt"] = edits
    return row


def text_files(site) -> dict[str, str]:
    chunks: dict[int, list] = {}
    for seg in sorted(site.segs, key=lambda s: s.n):
        chunks.setdefault(seg.n // model.CHUNK, []).append(seg)
    return {f"data/{lang}/{k}.json": lines([record(s, lang, site.tables) for s in rows])
            for lang in "st" for k, rows in chunks.items()}


def view_files(site, book: pages.Pages) -> dict[str, str]:
    files = {}
    for name in ("new", "legacy"):
        rows: dict[str, list] = {}
        for seg in site.segs:       # 已照日期排好
            if getattr(seg, name):
                rows.setdefault(getattr(seg, name), []).append(seg.n)
        depth: dict[str | None, list] = {}
        for node in sorted(site.toc[name], key=lambda x: x["order"]):
            depth.setdefault(node["parent"], []).append(node["id"])

        def walk(parent):
            for key in depth.get(parent, []):
                yield [key, parent, book.titles["s"][key], book.titles["t"][key], rows.get(key, [])]
                yield from walk(key)

        files[f"data/{name}.json"] = lines(list(walk(None)))

    files["data/sessions.json"] = lines([[d["id"], runs(d["ns"]), int("opening" in d), int("closing" in d)]
                                         for d in site.sessions])
    for day in site.sessions:
        for lang in "st":
            edge = {k: [day[k][lang], [[p["file"], p["start"], p["end"]] for p in day[k]["parts"]]]
                    for k in ("opening", "closing") if k in day}
            if edge:
                files[f"data/day/{day['id']}.{lang}.json"] = compact(edge) + "\n"

    status = {k: [s.n for s in sorted(site.segs, key=lambda s: s.n) if s.status == k] for k in ("reviewed", "ai")}
    files["data/status.json"] = compact({k: qtext.pack(v) for k, v in status.items()}) + "\n"
    files["data/tags.json"] = lines([[t["id"], t["name"], site.trad(t["name"]), t["group"], site.trad(t["group"]),
                                      qtext.pack(sorted(s.n for s in site.segs if t["id"] in s.tags))] for t in site.tags])
    files["data/synonyms.json"] = lines(site.synonyms)
    return files


def id_files(site) -> dict[str, str]:
    """段落與舊錨點 → 目前所在位置，依 ID 雜湊分成 256 個小檔。"""
    place = {s.id: [s.n, s.new or s.legacy or s.session] for s in site.segs}
    rows = {key: [key, *at] for key, at in place.items()}
    days = {d["id"] for d in site.sessions}
    for key, target in site.redirects.items():
        if key == target or key in place:
            continue
        day, _, edge = target.partition("#")
        if target in place:
            rows[key] = [key, *place[target], target]
        elif day in days:
            rows[key] = [key, 0, day, edge]
        else:
            site.report.setdefault("dead_redirects", []).append(key)
    shards: dict[str, list] = {f"{i:02x}": [] for i in range(qtext.SHARDS)}
    for key in sorted(rows):
        shards[qtext.shard(key)].append(rows[key])
    return {f"data/id/{k}.json": lines(v) for k, v in shards.items() if v}


def index_files(site) -> dict[str, str]:
    files = indexer.build(site)
    common = []
    for path, text in files.items():
        if path.startswith("data/idx/g/"):
            for row in text.splitlines():
                term, lists = row.split("\t")
                if sum(c >= "w" or c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ-_" for c in lists if c != ";") >= COMMON:
                    common.append(term)
    files["data/idx/common.txt"] = "".join(sorted(common)) + "\n"
    return files


def asset_files(ui: dict) -> tuple[dict[str, str], str]:
    """JS 與 CSS。sw.js 對這兩種檔案是先讀快取，所以網址要帶版本。"""
    files = {f"assets/{p.name}": p.read_text(encoding="utf-8") for p in sorted((HERE / "assets").iterdir())
             if p.suffix in (".js", ".css")}
    files["assets/ui.js"] = f"// strings.py 產生，勿手改\nexport default {json.dumps(ui, ensure_ascii=False, indent=1)};\n"
    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(name.encode() + b"\0" + files[name].encode() + b"\0")
    version = digest.hexdigest()[:10]
    for name in files:
        if name.endswith(".js"):
            files[name] = re.sub(r"((?:from|import)\s*\(?\s*')(\./[\w.-]+\.js)(')", rf"\1\2?v={version}\3", files[name])
    return files, version


def source_commit(data: Path) -> str | None:
    """最後一次改動資料的提交。資料有未提交的修改時沒有提交可對應，回傳 None。"""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(data), *args], capture_output=True, text=True, check=True).stdout.strip()
    try:
        if git("status", "--porcelain", "--", "."):
            return None
        return git("log", "-1", "--format=%H", "--", ".") or None
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def manifest(site, files: dict, data: Path) -> str:
    hashes = {s.id: hashlib.sha256(json.dumps(site.sources[s.id], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
              for s in site.segs}
    public = sorted(p for p in files if p.endswith(".html") and 'content="noindex' not in files[p])
    head = {"source_commit": source_commit(data), "pages": public, "report": {
        "segments": site.report["segments"], "status": site.report["status"],
        "without_new_toc": len(site.report["no_new_toc"]), "ai_withheld": len(site.report["ai_withheld"])}}
    return json.dumps(head, ensure_ascii=False, indent=1)[:-2] + ',\n "segments": {\n' + \
        ",\n".join(f'  "{k}": "{hashes[k]}"' for k in sorted(hashes)) + "\n }\n}\n"


def leaks(site, files: dict) -> list[str]:
    """匿名暱稱若仍出現在任何產物就列出檔名。`common` 類的暱稱是一般詞語，不在此列。"""
    out = []
    for path, text in files.items():
        if isinstance(text, str) and not path.startswith(("assets/", "data/idx/")):
            out += [path for name in site.secrets if name in text]
    return sorted(set(out))


def render(data: Path) -> tuple[dict, object]:
    from utils.i18n_utils import I18nProcessor
    site = model.load(data)
    ui = strings.tables(I18nProcessor().opencc_t2s.convert)
    assets, version = asset_files(ui)
    book = pages.Pages(site, ui, version)
    files: dict[str, str | bytes] = {**assets, **book.build(), **text_files(site), **view_files(site, book),
                                     **id_files(site), **index_files(site)}
    files["data/fold.json"] = json.dumps(qtext.fold_table(site.variants), ensure_ascii=False, separators=(",", ":")) + "\n"
    files["data/pinyin.json"] = compact(qtext.read(qtext.TABLES / "pinyin.json")) + "\n"
    found = leaks(site, files)
    if found:
        raise SystemExit("匿名暱稱仍出現在：" + "、".join(found[:10]))
    images = {i["file"] for s in site.segs for i in s.images}
    files |= {f"img/{name}": (data / "images" / name).read_bytes() for name in sorted(images)}
    files[MANIFEST] = manifest(site, files, data)
    return files, site


def write(files: dict, out: Path) -> list[tuple[str, str, int]]:
    """只寫有變動的檔案並刪除多餘的，回傳 [(動作, 路徑, 位元組)]。"""
    if out.exists() and any(out.iterdir()) and not (out / MANIFEST).exists():
        raise SystemExit(f"{out} 不是建置產物，拒絕覆寫")
    changes = []
    old = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} if out.exists() else set()
    for path in sorted(files):
        value = files[path]
        raw = value.encode() if isinstance(value, str) else value
        target = out / path
        if path in old and target.read_bytes() == raw:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        changes.append(("改" if path in old else "增", path, len(raw)))
    for path in sorted(old - set(files)):
        (out / path).unlink()
        changes.append(("刪", path, 0))
    return changes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--changes", type=int, default=20, help="最多列出幾個變動的檔案")
    args = parser.parse_args()
    files, site = render(args.data)
    changes = write(files, args.out)
    r = site.report
    print(f"{r['segments']} 段，{len(files)} 檔；書稿狀態 {r['status']}")
    print(f"變動 {len(changes)} 檔，共 {sum(c[2] for c in changes):,} 位元組")
    for action, path, size in changes[:args.changes]:
        print(f"  {action} {path} {size:,}")
    print(f"沒有新目錄位置：{len(r['no_new_toc'])} 段；新舊目錄都沒有：{'、'.join(r['no_toc_at_all']) or '無'}")
    for key, label in (("ai_withheld", "檢查未通過而不發布的 AI 稿"), ("lost_trad_overrides", "失效的繁體例外"),
                       ("unknown_tags", "標籤表沒有的標籤"), ("dead_redirects", "找不到目標的舊錨點")):
        if r.get(key):
            print(f"{label}：{len(r[key])}　{r[key][:10]}")
    if r["anonymous"]["names"]:
        print(f"匿名：{r['anonymous']}")


if __name__ == "__main__":
    main()
