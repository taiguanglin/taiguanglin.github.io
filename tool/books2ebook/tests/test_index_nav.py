"""Index page header links to both the old 12-chapter and new qa2 editions."""

import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent.parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import html_generator  # noqa: E402


def test_index_header_links_old_and_new_qa():
    simp = html_generator.render_index([], [], False)
    assert '<a href="../wenda2_ebook/index.html">📚 问答录2</a>' in simp
    assert '<a href="../qa2/index.html">新版问答录2</a>' in simp

    trad = html_generator.render_index([], [], True)
    assert '<a href="../wenda2_ebook/index_trad.html">📚 問答錄2</a>' in trad
    assert '<a href="../qa2/index_trad.html">新版問答錄2</a>' in trad
