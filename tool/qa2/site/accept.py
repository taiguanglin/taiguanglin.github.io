"""以全部資料驗收網站與搜尋（IMPLEMENTATION §5.3）。會建置四次，約需數分鐘。

用法：$PY tool/qa2/site/accept.py [--keep DIR]
任何一項未達標即結束碼 1。產物放在暫存目錄，不影響 `build/site/`。
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402
import model  # noqa: E402
import qtext  # noqa: E402

NODE = HERE.parent / "tests/fixtures/site_search.mjs"
SAME = [["眾生", "衆生", "众生"], ["雙盤", "双盘"], ["裏面", "裡面", "里面"], ["唸佛", "念佛"]]
HINTS = [("双蟠", {"s": "双盘", "t": "雙盤"}), ("地臧经", {"s": "地藏经", "t": "地藏經"})]
MISSING = ["量子纠缠态叠加原理", "xyzzy", "区块链挖矿"]
LIMIT = 300_000
SAMPLES = 200
failed: list[str] = []


def report(ok: bool, name: str, detail: str = "") -> None:
    print(f"{'通過' if ok else '未過'}　{name}　{detail}", flush=True)
    if not ok:
        failed.append(name)


def run_build(data: Path, out: Path, seed: str) -> str:
    """雜湊種子不同，才驗得出是否依賴集合的順序。"""
    done = subprocess.run([sys.executable, str(HERE / "build.py"), "--data", str(data), "--out", str(out), "--changes", "999"],
                          capture_output=True, text=True, env={**os.environ, "PYTHONHASHSEED": seed})
    if done.returncode:
        raise SystemExit(done.stderr)
    return done.stdout


def search(site: Path, jobs: list[dict]) -> list[dict]:
    done = subprocess.run(["node", str(NODE)], capture_output=True, text=True, encoding="utf-8",
                          input=json.dumps({"assets": str(site / "assets"), "site": str(site), "jobs": jobs}))
    if done.returncode:
        raise SystemExit(done.stderr)
    return json.loads(done.stdout)


def tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def linked(target: Path, change) -> Path:
    """資料的副本：只有 change 改到的場次是新檔案，其餘用連結。"""
    target.mkdir()
    for p in build.DATA.iterdir():
        if p.name != "segments":
            (target / p.name).symlink_to(p)
    (target / "segments").mkdir()
    for p in sorted((build.DATA / "segments").glob("*.json")):
        value = json.loads(p.read_text(encoding="utf-8"))
        if change(value):
            (target / "segments" / p.name).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        else:
            (target / "segments" / p.name).symlink_to(p)
    return target


# ---- 搜尋 ----

def ids(result: dict, size: int = 10) -> list[str]:
    return [x["id"] for x in result["found"][:size]]


def check_queries(site: Path) -> list[int]:
    words = [q for group in SAME for q in group] + [q for q, _ in HINTS] + MISSING
    rows = search(site, [{"lang": lang, "q": q} for q in words for lang in "st"])
    got = {(q, lang): rows[2 * i + k] for i, q in enumerate(words) for k, lang in enumerate("st")}
    for group in SAME:
        seen = {(got[q, lang]["total"], *ids(got[q, lang], 40)) for q in group for lang in "st"}
        report(len(seen) == 1 and got[group[0], "s"]["total"] > 0, "／".join(group), f"{got[group[0], 's']['total']} 段，簡繁頁相同")
    for q, want in HINTS:
        hints = {lang: got[q, lang]["hint"] for lang in "st"}
        right = all(want[lang] in "".join(x["marked"]) for lang in "st" for x in got[q, lang]["found"][:10])
        report(hints == want and right and ids(got[q, "s"]) == ids(got[q, "t"]), q, f"建議 {hints['s']}／{hints['t']}")
    for q in MISSING:
        report(not got[q, "s"]["found"] and not got[q, "t"]["found"], q, "沒有結果")
    return [r["bytes"]["index"] for r in rows]


def snippets(segs: list, lang: str, low: int, high: int, count: int, rng: random.Random) -> list[tuple]:
    """隨機片段：(段落, 文字)。只取連續的漢字，口語稿與書稿都會抽到。"""
    out = []
    while len(out) < count:
        seg = rng.choice(segs)
        text = rng.choice([t for t in seg.text[lang] if t] or [""])
        size = rng.randint(low, high)
        if len(text) < size:
            continue
        at = rng.randrange(len(text) - size + 1)
        piece = text[at:at + size]
        if all("一" <= c <= "鿿" for c in piece):
            out.append((seg, piece))
    return out


def check_typos(site_dir: Path, site) -> list[int]:
    """同音錯字與任意錯字分開計算。錯字不得與原字同形（例如簡繁之差）。"""
    pinyin = qtext.read(qtext.TABLES / "pinyin.json")["rows"]
    alike = {c: chars for _, chars in pinyin for c in chars}
    usual = [c for c, n in Counter("".join(t for s in site.segs for t in s.text["s"])).most_common(1500) if "一" <= c <= "鿿"]
    sizes, rng = [], random.Random(20261231)

    def wrong(c: str, by_sound: bool) -> str | None:
        fold = site.tables.fold(c)[0]
        pool = [x for x in (alike.get(fold, "") if by_sound else usual) if site.tables.fold(x)[0] != fold]
        return rng.choice(pool) if pool else None

    for lang in "st":
        for by_sound, label in ((False, "任意錯字"), (True, "同音錯字")):
            jobs, wanted = [], []
            while len(jobs) < SAMPLES:
                (seg, piece), = snippets(site.segs, lang, 6, 12, 1, rng)
                at = rng.randrange(len(piece))
                bad = wrong(piece[at], by_sound)
                if bad:
                    jobs.append({"lang": lang, "q": piece[:at] + bad + piece[at + 1:]})
                    wanted.append((seg, piece))
            rows = search(site_dir, jobs)
            sizes += [r["bytes"]["index"] for r in rows]
            miss = [(job["q"], seg, piece) for job, (seg, piece), r in zip(jobs, wanted, rows) if seg.id not in ids(r)]
            rate = 1 - len(miss) / SAMPLES
            report(rate >= .9, f"{label} {'簡' if lang == 's' else '繁'}", f"前 10 名命中 {rate:.1%}（{SAMPLES} 個片段）")
            for q, seg, piece in miss[:4]:
                same = sum(any(piece in t for t in s.text[lang]) for s in site.segs)
                print(f"　　未中：{q}（原文 {piece}，{same} 段有同樣文字）")
    return sizes


def check_long(site_dir: Path, site) -> list[int]:
    rng, sizes = random.Random(7), []
    for label in ("漏一字", "多一字"):
        jobs, wanted = [], []
        for seg, piece in snippets(site.segs, "s", 13, 24, SAMPLES, rng):
            at = rng.randrange(1, len(piece) - 1)
            jobs.append({"lang": "s", "q": piece[:at] + (piece[at + 1:] if label == "漏一字" else "的" + piece[at:])})
            wanted.append(seg.id)
        rows = search(site_dir, jobs)
        sizes += [r["bytes"]["index"] for r in rows]
        rate = sum(want in ids(r, 3) for want, r in zip(wanted, rows)) / SAMPLES
        report(rate >= .95, f"長句{label}", f"前 3 名命中 {rate:.1%}（{SAMPLES} 句，13～24 字）")
    return sizes


# ---- 建置 ----

def check_edit(work: Path, site_dir: Path, site) -> None:
    """各改一段書稿、一段口語稿，列出變動的檔案。"""
    book = next(s.id for s in site.segs if s.status == "reviewed" and len(s.text["s"][3]) > 200)
    spoken = next(s.id for s in site.segs if s.id != book and len(s.text["s"][1]) > 200)
    for label, key, kind in (("書稿", book, "book"), ("口語稿", spoken, "verbatim")):
        def change(day, key=key, kind=kind):
            for seg in day["segments"]:
                if seg["id"] == key:
                    seg[kind]["a"] = seg[kind]["a"][:50] + "這裡補上一句說明" + seg[kind]["a"][50:]
                    return True
            return False
        out = work / f"edit-{kind}"
        shutil.copytree(site_dir, out)
        lines = run_build(linked(work / f"data-{kind}", change), out, "3").splitlines()
        at = next(i for i, x in enumerate(lines) if x.startswith("變動"))
        files = [x.split() for x in lines[at + 1:] if x.startswith("  ")]
        kinds = Counter(p.split("/")[2] if p.startswith("data/idx/") else "其他" for _, p, _ in files)
        report(len(files) < 80, f"改一段{label}", f"{lines[at]}（索引 g {kinds['g']}、p {kinds['p']}、u {kinds['u']} 片）")
        for action, path, size in files:
            if not path.startswith("data/idx/"):
                print(f"　　{action} {path} {size}")
        shutil.rmtree(out)


def check_names(work: Path, site) -> None:
    """把一位真實提問者設為匿名，再到所有產物裡找。暱稱不印出。"""
    spoken = Counter()
    for s in site.segs:
        if len(s.name) >= 3 and s.name in s.text["s"][1]:
            spoken[s.name] += 1
    name = spoken.most_common(1)[0][0]

    def change(day):
        rows = [s for s in day["segments"] if s["asker"]["name"].strip() == name]
        for s in rows:
            s["asker"]["anonymous"] = True
        return bool(rows)

    out = work / "anon"
    run_build(linked(work / "data-anon", change), out, "4")
    spellings = {x.encode() for x in (name, site.trad(name), name.lower(), name.upper())}
    left = [p for p, raw in tree(out).items() if any(x in raw for x in spellings)]
    report(not left, "匿名", f"暱稱原本在 {spoken[name]} 段回答裡被唸到，設為匿名後 {len(left)} 個檔案仍有")
    shutil.rmtree(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", type=Path, help="產物留在這個（不存在的）目錄")
    args = parser.parse_args()
    work = args.keep or Path(tempfile.mkdtemp(prefix="qa2-site-"))
    work.mkdir(exist_ok=True)
    try:
        first, second = work / "first", work / "second"
        run_build(build.DATA, first, "1")
        run_build(build.DATA, second, "2")
        a, b = tree(first), tree(second)
        report(a == b, "重建零差異", f"{len(a)} 檔，{sum(map(len, a.values())) / 1e6:.1f} MB")
        shutil.rmtree(second)
        site = model.load(build.DATA)
        lost = {s.id for s in site.segs} - {r["id"] for p, raw in a.items() if p.startswith("data/s/") for r in json.loads(raw)}
        report(not lost, "每段都有資料", f"{len(site.segs)} 段，另有 {len(site.report['no_new_toc'])} 段只能從舊目錄、日期、搜尋找到")
        sizes = check_queries(first) + check_typos(first, site) + check_long(first, site)
        sizes.sort()
        report(sizes[-1] <= LIMIT, "首次搜尋下載量",
               f"{len(sizes)} 次查詢，中位 {sizes[len(sizes) // 2] / 1000:.0f} KB，最大 {sizes[-1] / 1000:.0f} KB（gzip，不含結果內文）")
        check_edit(work, first, site)
        check_names(work, site)
    finally:
        if not args.keep:
            shutil.rmtree(work)
    print("全部通過" if not failed else f"未過 {len(failed)} 項：{'、'.join(failed)}")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
