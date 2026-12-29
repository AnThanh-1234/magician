"""Sinh bộ 6 ảnh sơ đồ Kiến trúc Hệ thống & Kiến trúc Code (.svg + .png 2x) vào docs/images/.

Chạy lại bất cứ lúc nào:
    python backend/tools/gen_architecture_diagrams.py
"""

from __future__ import annotations

import html
import re
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "docs" / "images"

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

PALETTES = {
    "blue": {"fill": "#EFF6FF", "stroke": "#2563EB", "title": "#1E3A8A", "badge": "#DBEAFE"},
    "indigo": {"fill": "#EEF2FF", "stroke": "#4F46E5", "title": "#312E81", "badge": "#E0E7FF"},
    "green": {"fill": "#ECFDF5", "stroke": "#059669", "title": "#064E3B", "badge": "#D1FAE5"},
    "amber": {"fill": "#FFFBEB", "stroke": "#D97706", "title": "#78350F", "badge": "#FEF3C7"},
    "red": {"fill": "#FFF1F2", "stroke": "#E11D48", "title": "#881337", "badge": "#FFE4E6"},
    "slate": {"fill": "#F1F5F9", "stroke": "#475569", "title": "#0F172A", "badge": "#E2E8F0"},
    "purple": {"fill": "#FAF5FF", "stroke": "#7C3AED", "title": "#4C1D95", "badge": "#F3E8FF"},
    "teal": {"fill": "#F0FDFA", "stroke": "#0D9488", "title": "#134E4A", "badge": "#CCFBF1"},
    "white": {"fill": "#FFFFFF", "stroke": "#CBD5E1", "title": "#0F172A", "badge": "#F1F5F9"},
}

ARROW_COLORS = {
    "slate": "#475569",
    "blue": "#2563EB",
    "green": "#059669",
    "red": "#E11D48",
    "amber": "#D97706",
    "indigo": "#4F46E5",
    "purple": "#7C3AED",
    "teal": "#0D9488",
}

_TOKEN_RE = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*)")


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def plain_text(text: str) -> str:
    return text.replace("**", "").replace("`", "")


def rich_tspans(text: str) -> str:
    """Chuyển `code` và **bold** thành <tspan> đẹp, không còn ký tự markdown thô."""
    parts: list[str] = []
    pos = 0
    for m in _TOKEN_RE.finditer(text):
        if m.start() > pos:
            parts.append(esc(text[pos : m.start()]))
        tok = m.group(0)
        if tok.startswith("`"):
            inner = esc(tok[1:-1])
            parts.append(f'<tspan font-family="Consolas, monospace" font-weight="600" fill="#0F172A">{inner}</tspan>')
        else:
            inner = esc(tok[2:-2])
            parts.append(f'<tspan font-weight="700" fill="#0F172A">{inner}</tspan>')
        pos = m.end()
    if pos < len(text):
        parts.append(esc(text[pos:]))
    return "".join(parts)


class SvgCanvas:
    def __init__(self, width: int, height: int, title: str, subtitle: str):
        self.width = width
        self.height = height
        self.title = title
        self.subtitle = subtitle
        self.elements: list[str] = []

    def group_box(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        title: str,
        theme: str = "slate",
        dashed: bool = False,
        tag: str | None = None,
    ) -> None:
        p = PALETTES[theme]
        dash = ' stroke-dasharray="7,5"' if dashed else ""
        self.elements.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" '
            f'fill="{p["fill"]}" fill-opacity="0.68" stroke="{p["stroke"]}" stroke-width="2"{dash}/>'
        )
        max_title_w = w - 34
        plain_t = plain_text(title)
        fit = f' textLength="{max_title_w}" lengthAdjust="spacingAndGlyphs"' if len(plain_t) * 7.6 > max_title_w else ""
        self.elements.append(
            f'<text x="{x + 18}" y="{y + 26}" font-family="Segoe UI, Arial, sans-serif" '
            f'font-size="13.8" font-weight="700" fill="{p["title"]}"{fit}>{rich_tspans(title)}</text>'
        )
        if tag:
            tw = max(74, int(len(tag) * 6.8 + 20))
            tx = x + w - tw - 16
            ty = y - 11
            self.elements.append(
                f'<rect x="{tx}" y="{ty}" width="{tw}" height="21" rx="10.5" '
                f'fill="{p["badge"]}" stroke="{p["stroke"]}" stroke-width="1.4"/>'
            )
            self.elements.append(
                f'<text x="{tx + tw / 2}" y="{ty + 14.5}" text-anchor="middle" '
                f'font-family="Segoe UI, Arial, sans-serif" font-size="10.8" font-weight="700" '
                f'fill="{p["title"]}">{esc(tag)}</text>'
            )

    def card(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        title: str,
        lines: list[str] | None = None,
        theme: str = "white",
        badge: str | None = None,
        mono_title: bool = False,
    ) -> None:
        p = PALETTES[theme]
        self.elements.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" '
            f'fill="#FFFFFF" stroke="{p["stroke"]}" stroke-width="1.8" filter="url(#shadow)"/>'
        )
        self.elements.append(f'<rect x="{x}" y="{y}" width="{w}" height="5.5" rx="3" fill="{p["stroke"]}"/>')
        t_font = "Consolas, monospace" if mono_title else "Segoe UI, Arial, sans-serif"
        t_size = 12.6 if mono_title else 13.2
        max_title_w = w - 26
        plain_t = plain_text(title)
        est_t = len(plain_t) * (7.3 if mono_title else 7.1)
        t_fit = f' textLength="{max_title_w}" lengthAdjust="spacingAndGlyphs"' if est_t > max_title_w else ""
        self.elements.append(
            f'<text x="{x + 13}" y="{y + 25}" font-family="{t_font}" '
            f'font-size="{t_size}" font-weight="700" fill="{p["title"]}"{t_fit}>{rich_tspans(title)}</text>'
        )
        if badge:
            bw = max(56, int(len(badge) * 6.5 + 16))
            bx = x + w - bw - 10
            by = y - 10
            self.elements.append(
                f'<rect x="{bx}" y="{by}" width="{bw}" height="19" rx="9.5" '
                f'fill="{p["badge"]}" stroke="{p["stroke"]}" stroke-width="1.3"/>'
            )
            self.elements.append(
                f'<text x="{bx + bw / 2}" y="{by + 13.2}" text-anchor="middle" '
                f'font-family="Segoe UI, Arial, sans-serif" font-size="10.2" font-weight="700" '
                f'fill="{p["title"]}">{esc(badge)}</text>'
            )
        max_line_w = w - 26
        for idx, line in enumerate(lines or []):
            plain_l = plain_text(line)
            est_w = len(plain_l) * 6.35
            l_fit = f' textLength="{max_line_w}" lengthAdjust="spacingAndGlyphs"' if est_w > max_line_w else ""
            self.elements.append(
                f'<text x="{x + 13}" y="{y + 45 + idx * 17}" font-family="Segoe UI, Arial, sans-serif" '
                f'font-size="11.4" fill="#334155"{l_fit}>{rich_tspans(line)}</text>'
            )

    def pill(self, cx: int, cy: int, text: str, theme: str = "blue", w: int | None = None) -> None:
        p = PALETTES[theme]
        plain_p = plain_text(text)
        pw = w or max(90, int(len(plain_p) * 6.9 + 30))
        max_tw = pw - 24
        fit = f' textLength="{max_tw}" lengthAdjust="spacingAndGlyphs"' if len(plain_p) * 6.7 > max_tw else ""
        self.elements.append(
            f'<rect x="{cx - pw / 2}" y="{cy - 14}" width="{pw}" height="28" rx="14" '
            f'fill="{p["badge"]}" stroke="{p["stroke"]}" stroke-width="1.5"/>'
        )
        self.elements.append(
            f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" '
            f'font-family="Segoe UI, Arial, sans-serif" font-size="11.3" font-weight="700" '
            f'fill="{p["title"]}"{fit}>{rich_tspans(text)}</text>'
        )

    def arrow(
        self,
        points: list[tuple[int, int]],
        label: str | None = None,
        color: str = "slate",
        dashed: bool = False,
        label_pos: tuple[int, int] | None = None,
    ) -> None:
        stroke = ARROW_COLORS[color]
        pts = " ".join(f"{x},{y}" for x, y in points)
        dash = ' stroke-dasharray="6,4"' if dashed else ""
        self.elements.append(
            f'<polyline points="{pts}" fill="none" stroke="{stroke}" stroke-width="2" '
            f'stroke-linejoin="round" marker-end="url(#arrow-{color})"{dash}/>'
        )
        if label:
            if label_pos is not None:
                lx, ly = label_pos
            else:
                mid = len(points) // 2
                p1, p2 = points[mid - 1], points[mid]
                lx, ly = (p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2 - 7
            lw = max(46, int(len(label) * 6.3 + 14))
            self.elements.append(
                f'<rect x="{lx - lw / 2}" y="{ly - 11.5}" width="{lw}" height="17" rx="5" '
                f'fill="#FFFFFF" fill-opacity="0.96" stroke="{stroke}" stroke-width="1"/>'
            )
            self.elements.append(
                f'<text x="{lx}" y="{ly + 1}" text-anchor="middle" '
                f'font-family="Segoe UI, Arial, sans-serif" font-size="10.3" font-weight="600" '
                f'fill="{stroke}">{esc(label)}</text>'
            )

    def render(self) -> str:
        markers = "\n".join(
            f'    <marker id="arrow-{name}" viewBox="0 0 10 10" refX="8.5" refY="5" '
            f'markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">'
            f'<path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{hex_color}"/></marker>'
            for name, hex_color in ARROW_COLORS.items()
        )
        body = "\n  ".join(self.elements)
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" viewBox="0 0 {self.width} {self.height}">
  <defs>
    <filter id="shadow" x="-4%" y="-4%" width="108%" height="112%">
      <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#0F172A" flood-opacity="0.07"/>
    </filter>
    <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.9" fill="#CBD5E1" fill-opacity="0.55"/>
    </pattern>
{markers}
  </defs>
  <rect width="{self.width}" height="{self.height}" fill="#F8FAFC"/>
  <rect width="{self.width}" height="{self.height}" fill="url(#grid)"/>
  <rect x="0" y="0" width="{self.width}" height="68" fill="#0F172A"/>
  <text x="28" y="30" font-family="Segoe UI, Arial, sans-serif" font-size="19" font-weight="700"
        fill="#FFFFFF">{esc(self.title)}</text>
  <text x="28" y="52" font-family="Segoe UI, Arial, sans-serif" font-size="12.5"
        fill="#94A3B8">{esc(self.subtitle)}</text>
  <text x="{self.width - 24}" y="42" text-anchor="end" font-family="Consolas, monospace"
        font-size="11.5" fill="#64748B">SAD v2.0 · 3 Docs · 6 Diagrams</text>
  {body}
</svg>
"""


# ===========================================================================
# 1. C4 Level 1 — System Context
# ===========================================================================
def build_01_system_context() -> SvgCanvas:
    c = SvgCanvas(
        1280,
        700,
        "Hình 01. Ngữ cảnh Hệ thống (C4 Level 1 — System Context)",
        "Các nhóm vai trò tùy biến theo cây tổ chức từng doanh nghiệp (Gói Lite & Enterprise) và các hệ thống tích hợp bên ngoài",
    )

    c.group_box(24, 96, 314, 574, "Tác nhân (Vai trò Động theo Tổ chức)", theme="slate", tag="Dynamic Roles")
    c.card(
        40,
        138,
        282,
        92,
        "Người Vận hành / Chủ Cơ sở",
        [
            "Quyền: `workflow.edit`, `agent.manage`",
            "Nhập Prompt tạo Scoped Agent, chạy thử,",
            "bấm Undo (Lite) hoặc duyệt lô (Enterprise)",
        ],
        theme="blue",
    )
    c.card(
        40,
        246,
        282,
        92,
        "Quản lý Phân vùng / Trưởng Module",
        [
            "Quyền: `policy.manage`, `approval.decide`",
            "VD: Trưởng ca bán hàng, HR Manager, Kế toán",
            "Cấu hình Policy phân vùng & Learned Rules",
        ],
        theme="blue",
    )
    c.card(
        40,
        354,
        282,
        92,
        "Người Duyệt Theo Cây Tổ Chức",
        [
            "`org_selector`: `head_of_unit` / `manager_of`",
            "VD: Hiring Manager, Giám đốc vùng, Trưởng kho",
            "Chỉ thấy đúng dữ liệu thuộc đơn vị mình",
        ],
        theme="teal",
    )
    c.card(
        40,
        462,
        282,
        88,
        "Quản trị CNTT & Vận hành (IT / Ops)",
        [
            "Quyền: `org.manage`, `connector.manage`",
            "Ký DPA, gắn BYOK AI Token, cài On-Premise",
            "Docker & xử lý thao tác trạng thái UNKNOWN",
        ],
        theme="amber",
    )
    c.card(
        40,
        564,
        282,
        90,
        "Khách hàng / Ứng viên (Bên ngoài)",
        [
            "Nhắn đặt hàng (Zalo/Messenger/Telegram)",
            "hoặc nộp CV kèm Consent · Quyền xóa dữ liệu",
            "theo Nghị định 13/2023/NĐ-CP",
        ],
        theme="red",
    )

    c.group_box(450, 126, 380, 514, "Agentic Workflow Platform", theme="indigo", tag="Core Platform")
    c.card(
        468,
        174,
        344,
        104,
        "Reverse Onboarding & AI Compiler",
        [
            "Dịch Prompt / SOP / JD → Policy & Graph IR",
            "Báo cáo độ phủ SOP 100% (✅ / ❓ / ⚠️)",
            "Static Validator 45 luật + Readiness Xanh/Vàng/Đỏ",
        ],
        theme="indigo",
        badge="TỰ XÂY",
    )
    c.card(
        468,
        300,
        344,
        106,
        "Privacy & CV Ingestion Pipeline",
        [
            "Bóc tách PDF 2 cột (Docling) + Consent Gate",
            "Che PII hai chiều (Presidio + Local VN NER)",
            "Lưu mã hóa `pii_vault`, chỉ xuất `redacted_text`",
        ],
        theme="red",
        badge="0 PII LEAK",
    )
    c.card(
        468,
        428,
        344,
        112,
        "Crash-Safe Runtime & Policy Engine",
        [
            "Chấm điểm tất định `scoring_policy_evaluate`",
            "Lite Undo / Enterprise TOCTOU Manifest",
            "Tool Execution Ledger (T1→Call→T2) + Reconciler",
        ],
        theme="green",
        badge="TỰ XÂY",
    )
    c.pill(640, 592, "PostgreSQL FORCE RLS + DBOS Durable + Hash Audit", theme="amber", w=346)

    c.group_box(942, 96, 314, 574, "Hệ thống Ngoài (External Systems)", theme="slate", tag="OSS + APIs")
    c.card(
        958,
        138,
        282,
        104,
        "LLM API / BYOK / Local vLLM",
        [
            "`claude-opus-5-5` (Compiler) · `haiku` (Runtime)",
            "Enterprise BYOK (Anthropic/OpenAI/Local)",
            "Structured Outputs · Chỉ nhận văn bản 0 PII",
        ],
        theme="purple",
        badge="0 PII",
    )
    c.card(
        958,
        262,
        282,
        104,
        "Nango Unified OAuth & Connectors",
        [
            "Google Workspace: Gmail, Sheet, Calendar",
            "Chat: Telegram / Zalo / Messenger Webhook",
            "Mở rộng: Microsoft 365 / Outlook",
        ],
        theme="green",
        badge="Nango OSS",
    )
    c.card(
        958,
        386,
        282,
        102,
        "Cloud Document OCR & OIDC Auth",
        [
            "Google Document AI / Azure OCR (có DPA)",
            "Fallback khi CV là ảnh chụp / Canva vỡ font",
            "Google OIDC SSO (`Authlib` / `Clerk` / `Logto`)",
        ],
        theme="amber",
        badge="DPA Bound",
    )
    c.card(
        958,
        508,
        282,
        112,
        "ATS / ERP & Kênh Tuyển dụng",
        [
            "Tier 2: ATS/ERP doanh nghiệp qua REST / MCP",
            "Tier 3: TopCV / VietnamWorks / Facebook",
            "(Forward email về Gmail hoặc Assisted Draft)",
        ],
        theme="slate",
        badge="Tier 2 & 3",
    )

    c.arrow([(322, 184), (468, 210)], "Prompt / Undo", "blue", label_pos=(395, 186))
    c.arrow([(322, 292), (468, 245)], "Policy / Rules", "blue", label_pos=(395, 266))
    c.arrow([(322, 400), (468, 462)], "Duyệt theo cây", "green", label_pos=(395, 422))
    c.arrow([(322, 506), (468, 506)], "BYOK / OAuth", "amber", label_pos=(395, 498))
    c.arrow([(322, 608), (395, 608), (395, 355), (468, 355)], "Đơn Chat / CV", "red", dashed=True, label_pos=(395, 588))

    c.arrow([(812, 224), (958, 190)], "HTTPS (0 PII)", "purple", label_pos=(885, 198))
    c.arrow([(812, 468), (885, 468), (885, 314), (958, 314)], "Sheet / Mail / Lịch", "green", label_pos=(885, 298))
    c.arrow([(812, 352), (885, 352), (885, 436), (958, 436)], "CV scan (DPA)", "amber", dashed=True, label_pos=(885, 422))
    c.arrow([(812, 514), (958, 560)], "REST / MCP", "slate", dashed=True, label_pos=(885, 548))
    return c


# ===========================================================================
# 2. C4 Level 2 — Container & Deployment Architecture (DBOS + Nango)
# ===========================================================================
def build_02_container() -> SvgCanvas:
    c = SvgCanvas(
        1280,
        760,
        "Hình 02. Kiến trúc Container & Hạ tầng Triển khai (C4 Level 2 — Modular Monolith + DBOS + Nango)",
        "Tối ưu MVP bằng DBOS (durable execution trên Postgres) & Nango (unified OAuth), không cần Redis/Kafka/Temporal",
    )

    c.card(
        410,
        92,
        460,
        82,
        "Web Studio — Next.js + @xyflow/react + elkjs + TanStack Table",
        [
            "Ô nhập Prompt (Lite/Enterprise) · Báo cáo độ phủ SOP · Canvas DAG",
            "Bảng Batch Approval (tô sáng `untrusted`) · Cài đặt BYOK & Ops UNKNOWN",
        ],
        theme="blue",
        badge="Frontend",
    )

    c.group_box(28, 220, 595, 244, "Tiến trình 1: backend `app` (FastAPI Async Server)", theme="blue", tag="Deployable #1")
    c.card(
        46,
        262,
        180,
        184,
        "1. platform-api",
        [
            "• Auth & RBAC/ABAC",
            "• Tenant & DPA gate",
            "• Agent & Org Units",
            "• Job & Policy CRUD",
            "• Readiness Engine",
            "• Batch Approval API",
            "• Lite Undo / Rules",
        ],
        theme="blue",
        mono_title=True,
    )
    c.card(
        238,
        262,
        185,
        184,
        "2. ai-compiler",
        [
            "• Prompt / SOP / JD",
            "• Policy & Patch Gen",
            "• Coverage `✅/❓/⚠️`",
            "• Static Validator",
            "  (45 luật tĩnh)",
            "• Vòng tự sửa (≤ 2)",
            "• Stream tiến độ SSE",
        ],
        theme="indigo",
        mono_title=True,
    )
    c.card(
        435,
        262,
        170,
        184,
        "4. integration-gw",
        [
            "• Nango Proxy Client",
            "• Envelope AES-GCM",
            "• Capability Router",
            "• `tenacity` Retry",
            "• `pybreaker` CB",
            "• Render PII nội bộ",
            "• Gmail/Sheet/Chat",
        ],
        theme="teal",
        mono_title=True,
    )

    c.group_box(657, 220, 595, 244, "Tiến trình 2: backend `worker` (DBOS Durable Execution)", theme="green", tag="DBOS OSS")
    c.card(
        675,
        262,
        180,
        184,
        "cv_ingestion & PII",
        [
            "• Kiểm tra file/consent",
            "• `Docling` PDF 2 cột",
            "• Cloud OCR fallback",
            "• `Presidio` + VN NER",
            "• Mã hóa `pii_vault`",
            "• Sinh `CvDocument`",
        ],
        theme="red",
        mono_title=True,
    )
    c.card(
        867,
        262,
        185,
        184,
        "3. runtime_engine",
        [
            "• DBOS `@workflow/@step`",
            "• `foreach` conc=15",
            "• `switch` & OR-join",
            "• Expression AST eval",
            "• `scoring_evaluate`",
            "• `Learned Rules` slot",
            "• Budget & Preview",
        ],
        theme="green",
        mono_title=True,
    )
    c.card(
        1064,
        262,
        170,
        184,
        "ledger & reconciler",
        [
            "• Verify SHA-256 (T1)",
            "• Consume Manifest",
            "• Insert Ledger",
            "• Quét quá hạn lease",
            "• Đối soát 1/3/5 phút",
            "• Outbox Publisher",
            "• Đẩy DLQ > 5 lỗi",
        ],
        theme="amber",
        mono_title=True,
    )

    c.group_box(28, 522, 830, 212, "PostgreSQL ≥ 15 — Trung tâm Hạ tầng (15 Bảng MVP · 36 Bảng Roadmap)", theme="amber", tag="FORCE RLS")
    c.card(
        46,
        562,
        190,
        154,
        "Dữ liệu Đa Tenant",
        [
            "15 bảng lõi MVP + RLS",
            "`SET LOCAL app.tenant_id`",
            "Role `app` ≠ `migrator`",
            "Workflow, Policy, Run,",
            "Candidate `pii_vault`",
        ],
        theme="amber",
    )
    c.card(
        248,
        562,
        188,
        154,
        "DBOS Durable State",
        [
            "Checkpoint step tự động",
            "trên Postgres nội tại",
            "Tự replay khi worker sập",
            "Không cần cài Redis,",
            "RabbitMQ hay Temporal",
        ],
        theme="green",
    )
    c.card(
        448,
        562,
        192,
        154,
        "Manifest & Ledger",
        [
            "`APPROVAL_MANIFESTS`",
            "`TOOL_EXECUTION_LEDGER`",
            "Partial Unique Index chặn",
            "gửi trùng ngay lúc INSERT",
            "trước khi gọi API ngoài",
        ],
        theme="green",
    )
    c.card(
        652,
        562,
        188,
        154,
        "Outbox & Hash Audit",
        [
            "`OUTBOX_EVENTS` + DLQ",
            "`LEARNED_RULES`",
            "`AUDIT_LOGS` append-only",
            "`REVOKE UPDATE, DELETE`",
            "Chuỗi băm `prev_hash`",
        ],
        theme="slate",
    )

    c.group_box(884, 522, 368, 212, "Lưu trữ File, OAuth Proxy & Dịch vụ Ngoài", theme="slate", tag="Storage & APIs")
    c.card(
        902,
        562,
        162,
        154,
        "MinIO / S3 & Nango",
        [
            "MinIO: CV PDF & SOP",
            "Nango (self-hosted):",
            "giữ OAuth & refresh",
            "token cho Gmail, Sheet,",
            "Calendar, Telegram",
        ],
        theme="teal",
    )
    c.card(
        1074,
        562,
        160,
        154,
        "Anthropic & BYOK",
        [
            "`AiGateway` (0 PII)",
            "Opus 5.5 / Haiku 5.5",
            "Enterprise BYOK Key",
            "hoặc Local `vLLM`",
            "Cloud Document OCR",
        ],
        theme="purple",
    )

    c.arrow([(520, 174), (240, 220)], "REST + SSE (HTTPS)", "blue", label_pos=(355, 194))
    c.arrow([(640, 174), (640, 198), (520, 198), (520, 262)], "Nango OAuth", "teal", label_pos=(585, 194))
    c.arrow([(160, 464), (160, 522)], "SQL + RLS + Enqueue", "amber", label_pos=(160, 492))
    c.arrow([(342, 522), (342, 492), (765, 492), (765, 464)], "DBOS Durable Queue", "green", label_pos=(645, 492))
    c.arrow([(960, 446), (960, 476), (500, 476), (500, 446)], "Gọi CapabilityAdapter", "blue", label_pos=(430, 492))
    c.arrow([(545, 446), (545, 506), (1154, 506), (1154, 562)], "LLM API (0 PII)", "purple", label_pos=(1154, 492))
    c.arrow([(810, 446), (810, 506), (983, 506), (983, 562)], "MinIO / Nango", "teal", dashed=True, label_pos=(955, 492))
    return c


# ===========================================================================
# 3. Dual Profile (Lite vs. Enterprise) & Learned Rules
# ===========================================================================
def build_03_lite_vs_enterprise_and_learned_rules() -> SvgCanvas:
    c = SvgCanvas(
        1280,
        760,
        "Hình 03. Kiến trúc 2 Gói (Lite vs. Enterprise), Học Quy tắc Ngoại lệ & BYOK / Self-Hosted",
        "Cùng 1 ô nhập Prompt & Core Engine: Lite chạy ngay kèm Undo; Enterprise duyệt chặt, gắn BYOK AI Key & cài On-Premise Docker",
    )

    c.group_box(
        28,
        94,
        1224,
        294,
        "1. Cùng Một Ô Nhập Prompt & Graph IR — Hai Chế Độ Vận Hành (`execution_profile`)",
        theme="blue",
        tag="1 Core · 2 Profiles",
    )
    c.card(
        48,
        140,
        244,
        226,
        "Ô Nhập Prompt Thống Nhất",
        [
            "Người dùng mô tả việc bằng",
            "tiếng Việt tự nhiên (không cần",
            "biết vẽ sơ đồ như n8n/Make)",
            "",
            "• Chủ trại gà / shop bán lẻ:",
            "  gõ 1–2 câu mô tả nhận đơn",
            "• Doanh nghiệp vừa & lớn:",
            "  dán SOP / JD tuyển dụng",
        ],
        theme="indigo",
        badge="Natural Prompt",
    )
    c.card(
        322,
        140,
        436,
        226,
        "Gói Lite / Starter (`execution_profile = 'lite'`)",
        [
            "• **Triết lý:** Prompt → Hỏi tối đa 1–2 câu → **Chạy ngay + Undo**",
            "• **Luồng mẫu (`order_inbox`):** Đợi tin nhắn Zalo/Messenger/Telegram",
            "  → Bóc đơn (`OrderExtraction`) → Thiếu giờ/địa chỉ tự hỏi khách",
            "  → Đủ thì tự ghi **Google Sheet** + đặt **Google Calendar**",
            "• **An toàn V09 Lite:** Bắt buộc nối `notify_undo_node` bắn thẻ tóm tắt",
            "  cho chủ kèm nút **[Sửa] / [Hủy - Undo]** (`sheet.void_row`)",
            "• **Token AI & Hạ tầng:** Cloud SaaS trọn gói, **ẩn hoàn toàn API Key**",
        ],
        theme="green",
        badge="SME / Hộ KD",
    )
    c.card(
        788,
        140,
        444,
        226,
        "Gói Enterprise (`execution_profile = 'enterprise'`)",
        [
            "• **Triết lý:** Prompt/SOP → Chốt Policy đa tầng → **Duyệt trước mới gửi**",
            "• **Luồng mẫu (`hr`):** Sàng lọc lô 100 CV đã che PII → `ScoringPolicy`",
            "  đa nhóm/anchors → HM chọn shortlist → HR duyệt Batch Email",
            "• **An toàn V09 Enterprise:** Đóng băng `Approval Manifest` chống TOCTOU",
            "  + `Tool Execution Ledger` (`T1→Call→T2`) + `FORCE RLS`",
            "• **BYOK (`B01–B03`):** UI gắn khóa AI riêng / Local `vLLM` + Ping kiểm tra",
            "• **On-Premise:** Giao **Docker Image đóng gói + MCP SDK** (giữ kín mã lõi)",
        ],
        theme="purple",
        badge="B2B / On-Prem",
    )

    c.arrow([(292, 210), (322, 210)], None, "green")
    c.arrow([(292, 290), (308, 290), (308, 376), (772, 376), (772, 255), (788, 255)], None, "purple")

    c.group_box(
        28,
        416,
        1224,
        316,
        "2. Cơ chế 3 Lớp Bắt Tình huống Đặc biệt & Học Quy tắc Cho Lần Sau (`Learned Rules` — L01..L04)",
        theme="amber",
        tag="Self-Improving",
    )
    c.card(
        48,
        462,
        270,
        246,
        "Lớp 1: Bắt Tình huống Đặc biệt",
        [
            "Kết hợp 4 tín hiệu chống đoán mò:",
            "1. **Ràng buộc cứng:** đơn > hạn mức,",
            "   sát giờ giao, link lạ ngoài allowlist",
            "2. **Mảng `unhandled_intents`:**",
            "   xin ghi nợ, mặc cả, đổi đơn sát giờ",
            "3. **Mâu thuẫn / Độ tin cậy thấp**",
            "4. **Mẫu lặp lại >= 2 lần** chưa có rule",
        ],
        theme="red",
        badge="4 Triggers",
    )
    c.card(
        346,
        462,
        284,
        246,
        "Lớp 2: Xin Ý Kiến 3 Lựa Chọn",
        [
            "Tạm dừng riêng ca lạ, hỏi chủ/quản lý:",
            "",
            "• **[1] Chỉ xử lý lần này (One-off):**",
            "  chạy cho `run_id` hiện tại, không lưu",
            "• **[2] Duyệt & Nhớ cho lần sau:**",
            "  sinh bản nháp `Learned Rule` kèm câu",
            "  mô tả tiếng Việt để chủ chốt phạm vi",
            "• **[3] Từ chối / Chỉnh sửa payload**",
        ],
        theme="amber",
        badge="3 Choices",
    )
    c.card(
        658,
        462,
        278,
        246,
        "Lớp 3: Kiểm chứng Tĩnh L01–L04",
        [
            "Không bao giờ tự sửa ngầm `Graph IR`!",
            "• `L01–L02`: kiểm kiểu `Expression AST`",
            "  tại `rule_slot`, cấm từ nhạy cảm",
            "• `L03`: cấm gắn vào cổng duyệt",
            "  nội dung `purpose = content`",
            "• `L04`: **chặn xung đột (`CONFLICT`)**",
            "  nếu mâu thuẫn với quy tắc đã học cũ",
        ],
        theme="indigo",
        badge="Conflict Guard",
    )
    c.card(
        964,
        462,
        268,
        246,
        "Kho `LEARNED_RULES` Đang Chạy",
        [
            "Lưu tách lớp khỏi `Graph IR` gốc:",
            "• Khóa: `(workflow_id, rule_slot)`",
            "• Đánh giá theo thứ tự `priority`",
            "• **Gói Lite:** xác nhận 1 chạm ngay",
            "  trên Zalo / Telegram",
            "• **Gói Enterprise:** quản lý duyệt",
            "  + chạy regression trên golden cases",
        ],
        theme="green",
        badge="Active Memory",
    )

    c.arrow([(318, 585), (346, 585)], None, "red")
    c.arrow([(630, 585), (658, 585)], None, "amber")
    c.arrow([(936, 585), (964, 585)], None, "green")
    return c


# ===========================================================================
# 4. Safe Runtime Execution, TOCTOU Manifest & Crash-Safe Ledger
# ===========================================================================
def build_04_safe_runtime() -> SvgCanvas:
    c = SvgCanvas(
        1280,
        760,
        "Hình 04. Luồng Thực thi An toàn, Chống TOCTOU & Đối soát Crash-Safe (T1 → Call → T2)",
        "Mọi thao tác gửi ra ngoài bắt buộc qua duyệt nội dung gắn hash phiên bản và Sổ cái Ledger chống gửi trùng ngay lúc INSERT",
    )

    c.group_box(
        28,
        94,
        1224,
        212,
        "Giai đoạn A: Sàng lọc Từng Ứng viên trong `foreach` (Concurrency = 15, Cô lập lỗi từng Item)",
        theme="blue",
        tag="Per-Item Flow",
    )
    c.card(
        48,
        140,
        210,
        144,
        "1. parse_cv (Haiku 5.5)",
        ["Đọc `item.cv.redacted_text`", "Trích `CandidateProfile`", "(kỹ năng, kinh nghiệm, học vấn)", "Không thấy họ tên/SĐT/email"],
        theme="indigo",
    )
    c.card(
        282,
        140,
        235,
        144,
        "2. score_cv + post_process",
        ["LLM chỉ xếp mức + trích dẫn", "`evidence_quote` từ CV;", "`scoring_policy_evaluate` kiểm", "chuỗi con & tính điểm/tier/route"],
        theme="green",
        badge="Tất định",
    )
    c.card(
        541,
        140,
        215,
        144,
        "3. switch + shortlist_review",
        ["Rẽ nhánh theo enum `route`:", "`advance | review | manual`", "→ HM của đúng Job duyệt", "`hold` → Pool · `reject` → Loại"],
        theme="teal",
    )
    c.card(
        780,
        140,
        215,
        144,
        "4. draft_email + Render PII",
        ["LLM sinh `EmailTemplate`", "chứa `{{candidate_name}}`;", "Worker nội bộ lấy `pii_vault`", "render `ARTIFACTS (v1)`"],
        theme="purple",
    )
    c.card(
        1019,
        140,
        213,
        144,
        "5. Batch Approval",
        ["HR xem bảng email đã render,", "tô sáng vùng `untrusted`;", "Sửa dòng → tạo `version = v2`", "Duyệt → đóng băng `MANIFEST`"],
        theme="amber",
        badge="TOCTOU Freeze",
    )

    c.arrow([(258, 212), (282, 212)], None, "blue")
    c.arrow([(517, 212), (541, 212)], None, "green")
    c.arrow([(756, 212), (780, 212)], None, "green")
    c.arrow([(995, 212), (1019, 212)], None, "purple")

    c.group_box(
        28,
        336,
        815,
        394,
        "Giai đoạn B: Giao thức Ghi 2 Pha Không Giữ DB Transaction Khi Gọi API Ngoài",
        theme="green",
        tag="Zero Duplicate",
    )
    c.card(
        48,
        384,
        242,
        170,
        "Pha T1 (DB Transaction #1)",
        [
            "1. Load `ARTIFACTS(id, v2)`",
            "2. Tính lại canonical SHA-256,",
            "   so khớp `manifest.artifact_hash`",
            "3. Kiểm tra hạn, connector, policy",
            "4. `INSERT ledger (DISPATCHING)`",
            "   (Unique Index chặn dòng thứ 2!)",
            "5. Consume `manifest_state` · COMMIT",
        ],
        theme="green",
        badge="BEGIN..COMMIT",
    )
    c.card(
        318,
        384,
        232,
        170,
        "External Call (Ngoài DB Tx)",
        [
            "Gọi `GmailAdapter.send()`",
            "Đặt header chuẩn RFC 5322:",
            "`Message-ID:`",
            "`<{idempotency_key}@domain>`",
            "(Calendar: đặt `event.id`)",
            "Timeout 15s + Circuit Breaker",
        ],
        theme="blue",
        badge="No DB Lock",
    )
    c.card(
        578,
        384,
        244,
        170,
        "Pha T2 (DB Transaction #2)",
        [
            "• **200 OK** → `ledger = SUCCEEDED`,",
            "  lưu `external_reference_id`,",
            "  `NODE_EXECUTIONS = SUCCEEDED`",
            "• **Lỗi tạm thời (429/5xx)** →",
            "  `RETRY_WAIT` trên **cùng** `ledger_id`",
            "• **Lỗi cứng (4xx)** → `FAILED`",
        ],
        theme="green",
        badge="BEGIN..COMMIT",
    )

    c.card(
        48,
        578,
        774,
        132,
        "Chốt chặn chống TOCTOU (QS-02 & QS-14)",
        [
            (
                "• Nếu ai đó sửa lén bảng `ARTIFACTS` sau khi duyệt (ví dụ đổi `to:"
                " hacker@evil.com`), bước T1 tính lại SHA-256 sẽ thấy lệch `artifact_hash`"
            ),
            "  → **Chặn thực thi 100%**, vô hiệu hóa Manifest, ghi `AUDIT_LOGS` append-only và yêu cầu phê duyệt lại.",
            "• Nếu quy trình có 2 bước duyệt nội dung (HR → HM) mà HR sửa tạo `v2`, phê duyệt ở `v1` tự chuyển `SUPERSEDED`.",
        ],
        theme="red",
        badge="100% Blocked",
    )

    c.arrow([(1125, 284), (1125, 318), (168, 318), (168, 384)], "Manifest hợp lệ", "amber", label_pos=(640, 316))
    c.arrow([(290, 468), (318, 468)], None, "green")
    c.arrow([(550, 468), (578, 468)], None, "blue")

    c.group_box(866, 336, 386, 394, "Giai đoạn C: Xử lý Worker Sập (Reconciler)", theme="red", tag="Crash Recovery")
    c.card(
        886,
        384,
        346,
        150,
        "1. Phát hiện Sập Giữa Call & T2",
        [
            "Worker bị kill ngay sau khi gửi Gmail",
            "→ Dòng `DISPATCHING` quá hạn lease 60s",
            "→ Chuyển `UNKNOWN` + phát sự kiện",
            "  `operation.unknown` cảnh báo Operator",
            "→ Các ứng viên khác vẫn chạy bình thường!",
        ],
        theme="red",
    )
    c.card(
        886,
        554,
        346,
        156,
        "2. Đối soát ở Mốc 1, 3 và 5 Phút",
        [
            "Tìm trên Gmail bằng `rfc822msgid:<key>`",
            "kèm đối chiếu nhãn `SENT`:",
            "• **Tìm thấy:** cập nhật `SUCCEEDED` (0 trùng)",
            "• **Sau 5 phút không thấy:** kiểm tra lại",
            "  `artifact_hash` rồi gửi lại trên **cùng**",
            "  `ledger_id` & cùng `Message-ID`",
        ],
        theme="amber",
    )

    c.arrow([(434, 554), (434, 566), (852, 566), (852, 456), (886, 456)], "Crash / Timeout!", "red", dashed=True, label_pos=(640, 564))
    c.arrow([(1059, 534), (1059, 554)], None, "amber")
    return c


# ===========================================================================
# 5. Code Architecture — Hexagonal / Ports & Adapters
# ===========================================================================
def build_05_monorepo_and_ports() -> SvgCanvas:
    c = SvgCanvas(
        1280,
        740,
        "Hình 05. Kiến trúc Phân lớp & Anti-Corruption Layer (Hexagonal / Ports & Adapters)",
        "Mọi thư viện mở (DBOS, Nango, Docling, Presidio) và API đám mây nằm ở lớp vỏ Adapter; lõi nghiệp vụ thuần Python",
    )

    c.group_box(
        28,
        96,
        1224,
        614,
        "Quy tắc Phụ thuộc Một Chiều: Adapter Ngoài  ──▶  Application Ports (typing.Protocol)  ──▶  Domain Core",
        theme="slate",
        tag="Clean Architecture",
    )

    c.group_box(52, 146, 250, 540, "Driving Adapters (Đầu vào)", theme="blue")
    c.card(
        70,
        188,
        214,
        104,
        "FastAPI Routers (`app/api`)",
        ["REST JSON + SSE Streaming", "Pydantic v2 Request/Response", "Middleware gắn `trace_id`"],
        theme="blue",
    )
    c.card(
        70,
        312,
        214,
        104,
        "DBOS Durable Worker",
        ["Postgres Durable Execution", "Tự replay step khi crash", "Gọi UseCase theo `tenant_id`"],
        theme="green",
    )
    c.card(
        70,
        436,
        214,
        104,
        "CLI & CI (`validator/__main__`)",
        ["`python -m validator <files>`", "Kiểm tra tĩnh 45 luật toàn bộ", "contracts không cần mở DB"],
        theme="indigo",
    )
    c.card(
        70,
        560,
        214,
        100,
        "Scheduler / Reconciler Tick",
        ["Quét dòng `DISPATCHING` quá", "hạn lease & TTL của Approval"],
        theme="amber",
    )

    c.group_box(334, 146, 536, 540, "Lõi Ứng dụng & Nghiệp vụ (100% Tự xây — Core IP)", theme="green", tag="0 SDK Leak")
    c.card(
        358,
        188,
        488,
        140,
        "Application Use-Cases (Điều phối Giao dịch & Bảo mật)",
        [
            "• `CompileWorkflowUseCase` (Prompt/SOP → Policy/Graph + báo cáo độ phủ)",
            "• `IngestCandidateUseCase` (Consent gate → Extract → Redact → `pii_vault`)",
            "• `ExecuteRunNodeUseCase` (FSM, `foreach`, `switch` OR-join, Lite Undo)",
            "• `DecideApprovalUseCase` & `DispatchLedgerActionUseCase` (`T1 → Call → T2`)",
        ],
        theme="blue",
    )
    c.card(
        358,
        350,
        488,
        162,
        "Domain Core (Thuần Python — Tất định 100%)",
        [
            "• `StaticValidator` (`V01–V11`, `S/A/J/G/T`, `L01–L04`, `O01–O04`, `M/C/E/B`)",
            "• `scoring_policy_evaluate()` + đối chiếu chuỗi con `evidence_quote`",
            "• `ExpressionAstEvaluator` (13 toán tử allowlist, không dùng `eval()`)",
            "• `canonical_sha256()` (Unicode NFC) & `apply_patches()` (`resolved_hash`)",
            "• `ReadinessCalculator` (Xanh / Vàng / Đỏ) & Bảng chuyển trạng thái FSM",
        ],
        theme="green",
        badge="Pure Python",
    )
    c.card(
        358,
        534,
        488,
        130,
        "5 Outbound Ports (`typing.Protocol`)",
        [
            "`DocumentExtractor` · `PiiRedactor` · `LlmClient` · `CapabilityAdapter` · `AuthProvider`",
            "+ `UnitOfWork / RlsRepository` (`with_tenant(tenant_id)` tự động `SET LOCAL`)",
        ],
        theme="indigo",
        badge="Protocols",
    )

    c.group_box(902, 146, 326, 540, "Driven Adapters (OSS & API)", theme="purple", tag="Swappable")
    c.card(
        920,
        190,
        290,
        88,
        "Docling / CloudOcrExtractor",
        ["Thực thi `DocumentExtractor`", "`Docling` local + Document AI / `Tesseract`"],
        theme="amber",
        badge="OSS + API",
    )
    c.card(
        920,
        294,
        290,
        88,
        "PresidioVnRedactor",
        ["Thực thi `PiiRedactor`", "`Microsoft Presidio` + Local VN NER ONNX"],
        theme="red",
        badge="OSS",
    )
    c.card(
        920,
        398,
        290,
        88,
        "Anthropic / BYOK Gateway",
        ["Thực thi `LlmClient`", "Anthropic SDK / BYOK / `vLLM` + 0-PII Guard"],
        theme="purple",
        badge="Managed/BYOK",
    )
    c.card(
        920,
        502,
        290,
        80,
        "Nango (Gmail / Sheet / Telegram)",
        ["Thực thi `CapabilityAdapter`", "Nango OAuth Proxy + `tenacity` + `pybreaker`"],
        theme="teal",
        badge="Nango OSS",
    )
    c.card(
        920,
        598,
        290,
        72,
        "Fake & Chaos Test Adapters",
        ["Giả lập sập giữa T1–T2 · Chạy CI 100% offline"],
        theme="slate",
        badge="Testing",
    )

    c.arrow([(284, 240), (358, 240)], None, "blue")
    c.arrow([(284, 364), (358, 280)], None, "green")
    c.arrow([(284, 488), (358, 430)], None, "indigo")
    c.arrow([(602, 328), (602, 350)], None, "green")
    c.arrow([(602, 328), (602, 534)], None, "indigo")

    c.arrow([(920, 234), (846, 568)], None, "amber", dashed=True)
    c.arrow([(920, 338), (846, 584)], None, "red", dashed=True)
    c.arrow([(920, 442), (846, 600)], None, "purple", dashed=True)
    c.arrow([(920, 542), (846, 616)], None, "teal", dashed=True)
    c.arrow([(920, 634), (846, 632)], None, "slate", dashed=True)
    return c


# ===========================================================================
# 6. Code Architecture — Static Validator Internal Pipeline (backend/validator/)
# ===========================================================================
def build_06_validator_pipeline() -> SvgCanvas:
    c = SvgCanvas(
        1280,
        720,
        "Hình 06. Kiến trúc Bên trong backend/validator/ (Đã Triển khai Hoàn chỉnh — 45 Luật Tĩnh)",
        "Luồng nạp Registry đa gói, phân loại 15 loại tài liệu và chuỗi kiểm tra Fail-Fast trả về Issue có cấu trúc (188 unit tests)",
    )

    c.group_box(28, 96, 285, 592, "1. Nạp Hợp đồng & Tiện ích Lõi", theme="indigo", tag="Foundation")
    c.card(
        46,
        140,
        249,
        166,
        "registry.py (`load_registry`)",
        [
            "• Nạp `contracts/core/` + mọi",
            "  `contracts/domain_packs/*/`",
            "• Khởi tạo `Draft202012Validator`",
            "  với `referencing.Registry`",
            "• Lưu types, capabilities, models,",
            "  routes, relations, policies",
        ],
        theme="indigo",
        mono_title=True,
    )
    c.card(
        46,
        326,
        249,
        160,
        "schema_types.py (`TypeResolver`)",
        [
            "• Phân giải `$ref: types/<T>.json`",
            "  chống lặp vòng (tối đa 32 bước)",
            "• Tra kiểu theo dot-path `at_path()`",
            "• Kiểm tra tương thích kiểu",
            "  (`integer` tương thích `number`)",
        ],
        theme="blue",
        mono_title=True,
    )
    c.card(
        46,
        506,
        249,
        160,
        "policy.py (`find_sensitive_terms`)",
        [
            "• Bỏ dấu tiếng Việt (Unicode NFD)",
            "• Tách từ chuẩn hóa chữ thường",
            "• Khớp nguyên cụm từ nhạy cảm",
            "  (không bắt nhầm 'tiếng Anh'",
            "  hay 'page' thành 'ảnh' / 'age')",
        ],
        theme="red",
        mono_title=True,
    )

    c.group_box(340, 96, 590, 592, "2. Các Bộ Kiểm tra Chuyên biệt (`__main__.detect`)", theme="green", tag="45 Rules")
    c.card(
        360,
        140,
        550,
        166,
        "validate.py — Đồ thị Graph IR (`V01–V11`)",
        [
            "• **Pha Cấu trúc (Dừng sớm nếu lỗi):** `V01` JSON Schema → `V02` Trùng id/slot →",
            "  `V03` Đích tham chiếu tồn tại → `V04` Đúng 1 trigger, DAG không chu trình, `foreach`",
            "• **Pha Ngữ nghĩa:** `V05` Phủ đủ nhánh `switch` enum → `V06` Phân giải `ref` theo **Dominator**",
            "  → `V07` Khớp kiểu từng trường → `V08` Registry & model pin → `V09` Lite Undo / Enterprise",
            "  Approval trên mọi đường tới `external` → `V10` Timeout/retry → `V11` Cấm từ nhạy cảm",
        ],
        theme="green",
        mono_title=True,
    )
    c.card(
        360,
        322,
        266,
        110,
        "policies.py (`S01–S06`, `A01–A04`)",
        [
            "• Thang liên tục, đủ anchors, tổng",
            "  trọng số = 100, tier phủ kín 0–100",
            "• Duyệt `content` cấm bỏ qua bằng",
            "  `when`; kiểm kiểu AST trong `when`",
        ],
        theme="teal",
        mono_title=True,
    )
    c.card(
        644,
        322,
        266,
        110,
        "templates.py (`T01–T03`)",
        [
            "• JSON Pointer trỏ đúng vị trí,",
            "  giá trị khớp `default`",
            "• Biến `tenant_config`, connector",
            "  và `policy_slot` khớp câu hỏi",
        ],
        theme="blue",
        mono_title=True,
    )
    c.card(
        360,
        448,
        266,
        104,
        "bindings.py (`J01–J03`)",
        ["• Kiểm chéo `JobRequisition` ↔", "  Template ↔ Scoring/Approval", "• Đủ người cho mọi `relation`"],
        theme="purple",
        mono_title=True,
    )
    c.card(
        644,
        448,
        266,
        104,
        "patches.py (`G01–G05`)",
        ["• Áp patch `insert/remove/set`", "• Kiểm quyền `removable`/`editable`", "• Chạy lại `V01–V11` + `graph_hash`"],
        theme="indigo",
        mono_title=True,
    )
    c.card(
        360,
        568,
        550,
        100,
        "learned_rules (`L01–L04`), org_agents (`O01–O04`) & runtime (`M/C/E/B`)",
        [
            "• `Learned Rules`: kiểm AST & chặn `RULE_CONFLICT` · `Org & Agents`: Least Privilege & cấm vòng lặp handoff",
            "• `Manifest` SHA-256 chống TOCTOU · `Config Snapshot` · `Outbox Events` · `Enterprise BYOK`",
        ],
        theme="amber",
        mono_title=True,
    )

    c.group_box(958, 96, 294, 592, "3. Đầu ra & Nơi Tiêu thụ", theme="amber", tag="Consumers")
    c.card(
        976,
        140,
        258,
        134,
        "Đối tượng `Issue` Chuẩn hóa",
        [
            "`rule`: `'V09' | 'S03' | 'M02'...`",
            "`node_id`: `'send_email' | None`",
            "`path`: `'/nodes/11/input_mapping'`",
            "`message`: Tiếng Việt rõ ràng",
            "Xuất text hoặc `--json`",
        ],
        theme="amber",
    )
    c.card(
        976,
        296,
        258,
        114,
        "GitHub Actions CI (`ci.yml`)",
        ["Chặn PR nếu mẫu hợp lệ bị lỗi", "hoặc 26 mẫu `invalid/*.json`", "không bị bắt đúng mã luật"],
        theme="slate",
    )
    c.card(
        976,
        432,
        258,
        114,
        "AI Compiler Self-Repair",
        ["Đưa danh sách `Issue` JSON", "trở lại prompt của Opus 5.5", "để tự sửa tối đa 2 vòng"],
        theme="indigo",
    )
    c.card(
        976,
        568,
        258,
        100,
        "Web Studio Readiness UI",
        ["Hiển thị huy hiệu Đỏ ngay trên", "node/trường bị lỗi trên Canvas"],
        theme="blue",
    )

    c.arrow([(295, 222), (360, 222)], None, "indigo")
    c.arrow([(295, 405), (360, 252)], None, "blue")
    c.arrow([(295, 585), (360, 376)], None, "red")
    c.arrow([(910, 207), (976, 207)], None, "green")
    c.arrow([(910, 376), (944, 376), (944, 207), (976, 207)], None, "green")
    c.arrow([(910, 500), (944, 500), (944, 207), (976, 207)], None, "indigo")
    c.arrow([(910, 618), (944, 618), (944, 207), (976, 207)], None, "amber")
    c.arrow([(1105, 274), (1105, 296)], None, "amber")
    c.arrow([(1105, 410), (1105, 432)], None, "slate", dashed=True)
    c.arrow([(1105, 546), (1105, 568)], None, "indigo", dashed=True)
    return c


DIAGRAMS = [
    ("01_system_context", build_01_system_context),
    ("02_container_architecture", build_02_container),
    ("03_lite_vs_enterprise_and_learned_rules", build_03_lite_vs_enterprise_and_learned_rules),
    ("04_safe_runtime_toctou_ledger", build_04_safe_runtime),
    ("05_monorepo_and_ports", build_05_monorepo_and_ports),
    ("06_validator_pipeline", build_06_validator_pipeline),
]


def find_browser() -> Path | None:
    for p in CHROME_CANDIDATES:
        if p.is_file():
            return p
    return None


def render_png(browser: Path, svg_path: Path, png_path: Path, width: int, height: int, profile_dir: str) -> None:
    wrapper = f"""<!doctype html>
<html>
<head><meta charset="utf-8"><style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  html, body {{ width: {width}px; height: {height}px; overflow: hidden; background: #F8FAFC; }}
  img {{ display: block; width: {width}px; height: {height}px; }}
</style></head>
<body><img src="{svg_path.as_uri()}"/></body>
</html>"""
    with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as tmp:
        tmp.write(wrapper)
        html_path = Path(tmp.name)
    try:
        cmd = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--disable-crash-reporter",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            f"--user-data-dir={profile_dir}",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--window-size={width},{height + 120}",
            f"--screenshot={png_path}",
            html_path.as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        from PIL import Image

        with Image.open(png_path) as im:
            target_w, target_h = width * 2, height * 2
            if im.size != (target_w, target_h):
                cropped = im.crop((0, 0, min(im.width, target_w), min(im.height, target_h)))
                cropped.save(png_path, optimize=True)
    finally:
        html_path.unlink(missing_ok=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    browser = find_browser()
    with tempfile.TemporaryDirectory(prefix="agy_svg_chrome_", ignore_cleanup_errors=True) as profile_dir:
        for name, builder in DIAGRAMS:
            canvas = builder()
            svg_path = OUT_DIR / f"{name}.svg"
            png_path = OUT_DIR / f"{name}.png"
            svg_path.write_text(canvas.render(), encoding="utf-8")
            if browser is not None:
                render_png(browser, svg_path, png_path, canvas.width, canvas.height, profile_dir)
                print(f"Generated {svg_path.name} + {png_path.name} ({canvas.width * 2}x{canvas.height * 2}px)")
            else:
                print(f"Generated {svg_path.name} (browser not found for PNG)")


if __name__ == "__main__":
    main()
