"""Tra cứu kiểu dữ liệu theo đường dẫn trong JSON Schema, có hỗ trợ kiểu dùng chung `types/<Name>.json`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

TYPE_REF_PREFIX = "types/"
TYPE_REF_SUFFIX = ".json"
NUMERIC = ("number", "integer")


class UnknownTypeError(Exception):
    pass


def named_type(schema: Any) -> str | None:
    """`{"$ref": "types/CvDocument.json"}` → `"CvDocument"`."""
    if not isinstance(schema, dict):
        return None
    ref = schema.get("$ref")
    if isinstance(ref, str) and ref.startswith(TYPE_REF_PREFIX) and ref.endswith(TYPE_REF_SUFFIX):
        return ref[len(TYPE_REF_PREFIX) : -len(TYPE_REF_SUFFIX)]
    return None


@dataclass(frozen=True)
class Resolved:
    schema: dict[str, Any]
    type_name: str | None  # tên kiểu dùng chung, nếu trường này trỏ tới một kiểu có tên

    @property
    def json_type(self) -> str | None:
        t = self.schema.get("type")
        return t if isinstance(t, str) else None

    def describe(self) -> str:
        return self.type_name or self.json_type or "không xác định"


class TypeResolver:
    def __init__(self, types: dict[str, dict[str, Any]]):
        self._types = types

    def deref(self, schema: dict[str, Any]) -> Resolved:
        name = None
        for _ in range(32):
            ref_name = named_type(schema)
            if ref_name is None:
                return Resolved(schema, name)
            if ref_name not in self._types:
                raise UnknownTypeError(ref_name)
            name = ref_name
            schema = self._types[ref_name]
        raise UnknownTypeError("chuỗi $ref quá dài hoặc lặp vòng")

    def at_path(self, schema: dict[str, Any], parts: list[str]) -> Resolved | None:
        current = self.deref(schema)
        for part in parts:
            if current.json_type != "object":
                return None
            props = current.schema.get("properties", {})
            if part not in props:
                return None
            current = self.deref(props[part])
        return current


def compatible(actual: str | None, declared: str) -> bool:
    if actual == declared:
        return True
    return declared == "number" and actual == "integer"


def literal_matches(value: Any, declared: str) -> bool:
    if declared == "string":
        return isinstance(value, str)
    if declared == "boolean":
        return isinstance(value, bool)
    if declared == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if declared == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if declared == "array":
        return isinstance(value, list)
    if declared == "object":
        return isinstance(value, dict)
    return False
