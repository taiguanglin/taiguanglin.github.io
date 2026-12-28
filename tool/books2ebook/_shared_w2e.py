"""books2ebook 載入 word2ebook 共用模組的單一入口。

兩套電子書共用以下 SoT（全部住在 ``tool/word2ebook/``）：

- ``utils/env_guard.py``：鎖版 venv 自動切換 + PyMuPDF 版本守門
- ``utils/i18n_utils.py``：簡繁轉換與一對多修正層（繁中頁／i18n）
- ``utils/image_markup.py``：圖片 WebP 編碼與寬高解析（全站圖片政策）
- ``templates/static_assets.py``：CSS/JS 模組串接（共用資產清單的來源）

為什麼用 ``spec_from_file_location`` 而不是一般 import：兩個工具都有名為
``config`` 的模組（一邊是套件、一邊是單檔），同時放進 sys.path 會互相遮蔽。
全部載入邏輯集中在這裡，避免各模組各自複製 10 行 boilerplate 後路徑漂移。

⚠️ 本模組不得 import 任何第三方套件（gen_all 必須在鎖版 venv re-exec 前
就先載入 env_guard）。
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

TOOL_DIR = Path(__file__).resolve().parent
WORD2EBOOK_DIR = TOOL_DIR.parent / "word2ebook"

_CACHE: dict[str, ModuleType] = {}


def _load(rel_path: str, module_name: str) -> ModuleType:
    cached = _CACHE.get(module_name)
    if cached is not None:
        return cached
    path = WORD2EBOOK_DIR / rel_path
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"無法載入共用模組：{path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _CACHE[module_name] = module
    return module


def load_env_guard() -> ModuleType:
    return _load("utils/env_guard.py", "_w2e_env_guard")


def load_image_markup() -> ModuleType:
    return _load("utils/image_markup.py", "_shared_image_markup")


def load_i18n_processor():
    return _load("utils/i18n_utils.py", "_shared_taiwan_i18n").I18nProcessor()


def load_static_assets() -> ModuleType:
    return _load("templates/static_assets.py", "_w2e_static_assets")
