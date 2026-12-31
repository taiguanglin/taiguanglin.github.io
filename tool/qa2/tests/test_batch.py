"""draft/batch.py：寫入前擋下格式錯誤，且不覆寫使用者處理過的內容。"""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "draft"), str(ROOT / "schema")]
import batch  # noqa: E402
import canonical  # noqa: E402
import check_data  # noqa: E402

SPEC = canonical.load_schema("segments")
QUESTION, ANSWER = "师父，打坐时腿疼怎么办？", "腿疼就忍一忍，慢慢就好了，不要着急。"


class Box:
    """一場兩段的資料：第一段沒有書稿，第二段也沒有；內容都是虛構的。"""

    def __init__(self, folder):
        self.data, self.batches = folder / "data", folder / "batches"
        shutil.copytree(check_data.DATA / "toc", self.data / "toc")
        (self.data / "segments").mkdir(parents=True)
        self.batches.mkdir()
        source = next(p for p in sorted((check_data.DATA / "segments").glob("*.json"))
                      if len(batch.read(p)["segments"]) >= 2)
        session = batch.read(source)
        session["segments"] = session["segments"][:2]
        for seg in session["segments"]:
            seg["verbatim"] = {"q": QUESTION, "a": ANSWER}
            seg["book"] = dict.fromkeys(seg["book"]) | {"q": "", "a": "", "status": "none"}
            seg["asker"]["name"], seg["images"] = "測試者", []
            seg["tags"], seg["flags"], seg["trad_overrides"] = [], [], []
            seg["toc"].update(new=None, new_order=None)
        self.path = self.data / "segments" / source.name
        self.save(session)
        batch.structure(self.data)
        self.leaf = "忍耐与延长时间"
        (self.batches / "b001.json").write_text(json.dumps(
            [{"id": s["id"], "source": batch.digest(s)} for s in session["segments"]]), encoding="utf-8")
        self.write("txt", f"@@ 1\n{QUESTION}\n--\n腿疼就忍一忍，慢慢就好了。\n@@ 2 | unclear\n{QUESTION}\n--\n{ANSWER}\n")
        self.write("labels.txt", f"1 | {self.leaf} | 双盘\n2 | {self.leaf} | 双盘;打坐时间 | 低\n")
        self.write("review.txt", "1 | 通過\n2 | 通過\n")

    def write(self, kind, text):
        (self.batches / f"b001.{kind}").write_text(text, encoding="utf-8")

    def save(self, session):
        self.path.write_text(canonical.dumps(session, SPEC), encoding="utf-8")

    def edit(self, change):
        session = batch.read(self.path)
        change(session["segments"])
        self.save(session)

    def apply(self):
        batch.apply(["b001"], self.data, self.batches, "test-model")
        return batch.read(self.path)["segments"]


@pytest.fixture
def box(tmp_path):
    return Box(tmp_path)


def test_apply_writes_book_toc_and_tags(box):
    first, second = box.apply()
    assert first["book"]["status"] == "ai" and first["book"]["checks"]["passed"]
    assert first["book"]["model"] == "test-model" and first["book"]["rules_version"] == batch.rules_version()
    assert first["toc"]["new_order"] == batch.AFTER_TEMPLATE + first["n"]
    assert len(second["tags"]) == 2 and second["flags"] == ["low_confidence", "unclear"]
    before = box.path.read_bytes()
    box.apply()
    assert box.path.read_bytes() == before


def test_structure_keeps_existing_ids(box):
    files = [box.data / "toc/new.json", box.data / "tags.json"]
    before = [f.read_bytes() for f in files]
    batch.structure(box.data)
    assert [f.read_bytes() for f in files] == before
    assert (box.data / ".frozen").exists()      # 擋下會清掉書稿的重新匯入


@pytest.mark.parametrize("text, passed", [("", False), ("1 | 漏了一句\n2 | 通過\n", False), ("1 | 通過\n", True)])
def test_review_decides_passed(box, text, passed):
    box.write("review.txt", text)
    assert box.apply()[0]["book"]["checks"]["passed"] is passed


def test_failed_check_is_kept_but_not_passed(box):
    box.write("txt", f"@@ 1\n{QUESTION}\n--\n**腿疼**就忍一忍。\n@@ 2\n{QUESTION}\n--\n{ANSWER}\n")
    book = box.apply()[0]["book"]
    assert book["status"] == "ai" and not book["checks"]["passed"] and "含 Markdown" in book["checks"]["issues"]


@pytest.mark.parametrize("kind, text", [
    ("txt", f"@@ 1\n{QUESTION}\n--\n{ANSWER}\n"),
    ("txt", f"@@ 1\n{QUESTION}\n{ANSWER}\n@@ 2\n{QUESTION}\n--\n{ANSWER}\n"),
    ("labels.txt", "1 | 沒有這一節 | 双盘\n2 | 忍耐与延长时间 | 双盘\n"),
    ("labels.txt", "1 | 忍耐与延长时间 | 沒有這個標籤\n2 | 忍耐与延长时间 | 双盘\n"),
    ("labels.txt", "1 | 忍耐与延长时间 | 双盘\n"),
])
def test_format_errors_write_nothing(box, kind, text):
    before = box.path.read_bytes()
    box.write(kind, text)
    with pytest.raises(SystemExit):
        box.apply()
    assert box.path.read_bytes() == before


def test_reviewed_book_and_user_choices_are_kept(box):
    other = batch.leaf_names(batch.read(box.data / "toc/new.json")["nodes"])["换腿"]

    def user(segs):
        segs[0]["book"].update(q="问", a="答", status="reviewed", origin="manual", reviewed_at="2027-01-01 09:00")
        segs[0]["toc"].update(new=other, new_order=3)
        segs[0]["tags"] = ["tag-001"]
    box.edit(user)
    first = box.apply()[0]
    assert (first["book"]["a"], first["book"]["status"]) == ("答", "reviewed")
    assert (first["toc"]["new"], first["toc"]["new_order"], first["tags"]) == (other, 3, ["tag-001"])


def test_ai_book_edited_by_user_is_kept(box):
    box.apply()
    box.edit(lambda segs: segs[0]["book"].update(a="使用者改过的回答"))
    assert box.apply()[0]["book"]["a"] == "使用者改过的回答"


def test_changed_source_is_not_written(box):
    box.edit(lambda segs: segs[0]["verbatim"].update(a=ANSWER + "还有一句。"))
    first, second = box.apply()
    assert first["book"]["status"] == "none" and first["toc"]["new"] is None
    assert second["book"]["status"] == "ai"
