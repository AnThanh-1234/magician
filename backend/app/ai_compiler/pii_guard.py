"""Chốt chặn 0-PII (QS-09) chạy ngay trước khi gửi HTTP tới mọi LLM bên ngoài."""

from __future__ import annotations

import re
from dataclasses import dataclass

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# Số điện thoại Việt Nam: 03/05/07/08/09 + 8 số, hoặc +84/84 + 9 số (có thể cách bằng dấu cách/gạch/chấm)
_VN_PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.-]?\d){9}(?!\d)")
# CCCD 12 số hoặc CMND 9 số đứng độc lập
_VN_ID_RE = re.compile(r"(?<!\d)(?:0\d{11}|\d{9})(?!\d)")
# Placeholder hợp lệ đã được Presidio thay thế (VD: [[NAME_1]], [[PHONE_1]], [[EMAIL_1]])
_PLACEHOLDER_RE = re.compile(r"\[\[[A-Z_]+_\d+\]\]")


@dataclass(frozen=True)
class PiiFinding:
    kind: str
    excerpt: str


class PiiLeakError(ValueError):
    """Ném ra khi phát hiện PII chưa được che trước khi gọi LLM."""

    def __init__(self, findings: list[PiiFinding]):
        self.findings = findings
        kinds = sorted({f.kind for f in findings})
        super().__init__(f"Chặn gọi LLM do phát hiện PII chưa che: {kinds}")


def scan_pii(text: str) -> list[PiiFinding]:
    """Quét email, SĐT Việt Nam và số CCCD/CMND còn sót trong văn bản."""
    cleaned = _PLACEHOLDER_RE.sub("", text)
    findings: list[PiiFinding] = []
    for m in _EMAIL_RE.finditer(cleaned):
        findings.append(PiiFinding("email", _mask(m.group(0))))
    for m in _VN_PHONE_RE.finditer(cleaned):
        digits = re.sub(r"\D", "", m.group(0))
        if digits.startswith(("03", "05", "07", "08", "09", "843", "845", "847", "848", "849")):
            findings.append(PiiFinding("vn_phone", _mask(m.group(0))))
    for m in _VN_ID_RE.finditer(cleaned):
        findings.append(PiiFinding("vn_national_id", _mask(m.group(0))))
    return findings


def assert_zero_pii(*texts: str) -> None:
    """Chốt chặn cứng QS-09: nếu phát hiện bất kỳ PII nào thì chặn ngay lập tức."""
    all_findings: list[PiiFinding] = []
    for t in texts:
        if t:
            all_findings.extend(scan_pii(t))
    if all_findings:
        raise PiiLeakError(all_findings)


def _mask(raw: str) -> str:
    """Không bao giờ đưa nguyên văn PII vào thông báo lỗi hoặc log."""
    if len(raw) <= 4:
        return "****"
    return f"{raw[:2]}***{raw[-2:]}"
