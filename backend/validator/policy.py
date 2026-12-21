"""Phát hiện thuộc tính nhạy cảm trong tiêu chí sàng lọc (luật V11, SAD 9.5)."""

from __future__ import annotations

import re
import unicodedata


def normalize_tokens(text: str) -> list[str]:
    """Bỏ dấu tiếng Việt, chữ thường, tách theo từ: 'Năm_sinh ứng viên' → ['nam', 'sinh', 'ung', 'vien']."""
    lowered = text.lower().replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", lowered)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.findall(r"[a-z0-9]+", stripped)


def find_sensitive_terms(text: str, terms: list[str]) -> list[str]:
    """Trả về các cụm nhạy cảm xuất hiện nguyên cụm (theo từ) trong text."""
    tokens = normalize_tokens(text)
    found = []
    for term in terms:
        term_tokens = normalize_tokens(term)
        n = len(term_tokens)
        if n and any(tokens[i : i + n] == term_tokens for i in range(len(tokens) - n + 1)):
            found.append(term)
    return found
