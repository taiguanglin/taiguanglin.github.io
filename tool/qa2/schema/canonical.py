"""qa2_data 的固定序列化與格式驗證。

`canonical.mjs` 是同一套規則的 JavaScript 版，兩邊共用同一份 JSON Schema，
並以 `tests/fixtures/canonical_cases.json` 驗證輸出逐位元相同。

規則：鍵順序依 schema 的 `properties`；沒有列出的鍵依字典序；縮排 2 格；
整數值的浮點數寫成整數；結尾一個換行。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA_DIR = Path(__file__).resolve().parent
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")      # Word 與 EPUB 不接受這些字元


def load_schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


def _resolve(schema: dict, root: dict) -> dict:
    ref = schema.get("$ref")
    if not ref:
        return schema
    node = root
    for part in ref.removeprefix("#/").split("/"):
        node = node[part]
    return node


def canonicalize(value, schema: dict, root: dict | None = None):
    root = root or schema
    schema = _resolve(schema, root)
    if isinstance(value, dict):
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties")
        extra = extra if isinstance(extra, dict) else {}
        keys = [k for k in props if k in value] + sorted(k for k in value if k not in props)
        return {k: canonicalize(value[k], props.get(k, extra), root) for k in keys}
    if isinstance(value, list):
        return [canonicalize(v, schema.get("items", {}), root) for v in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def dumps(value, schema: dict) -> str:
    return json.dumps(canonicalize(value, schema), ensure_ascii=False, indent=2) + "\n"


_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
    "integer": lambda v: not isinstance(v, bool)
    and (isinstance(v, int) or (isinstance(v, float) and v.is_integer())),
    "number": lambda v: not isinstance(v, bool) and isinstance(v, (int, float)),
}


def validate(value, schema: dict, root: dict | None = None, path: str = "$") -> list[str]:
    """只支援本專案 schema 用到的關鍵字。錯誤訊息只含路徑，不含內容。"""
    root = root or schema
    schema = _resolve(schema, root)
    types = schema.get("type")
    if types:
        types = [types] if isinstance(types, str) else types
        if not any(_TYPES[t](value) for t in types):
            return [f"{path}: 型別應為 {'/'.join(types)}"]
    errors: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: 不在允許值內")
    if isinstance(value, str) and "pattern" in schema and not re.search(schema["pattern"], value):
        errors.append(f"{path}: 格式不符")
    if isinstance(value, str) and CONTROL.search(value):
        errors.append(f"{path}: 含控制字元")
    if "minimum" in schema and _TYPES["number"](value) and value < schema["minimum"]:
        errors.append(f"{path}: 小於下限")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        errors += [f"{path}: 缺少 {k}" for k in schema.get("required", []) if k not in value]
        for k, v in value.items():
            if k in props:
                errors += validate(v, props[k], root, f"{path}.{k}")
            elif extra is False:
                errors.append(f"{path}: 多出 {k}")
            elif isinstance(extra, dict):
                errors += validate(v, extra, root, f"{path}.{k}")
    if isinstance(value, list) and "items" in schema:
        for i, v in enumerate(value):
            errors += validate(v, schema["items"], root, f"{path}[{i}]")
    return errors
