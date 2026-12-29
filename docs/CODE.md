# CẤU TRÚC MÃ NGUỒN & HƯỚNG DẪN PHÁT TRIỂN (CODE GUIDE)

> Tài liệu này dành cho lập trình viên. Kiến trúc hệ thống xem tại [README.md](../README.md); lộ trình công việc xem tại [plan.md](../plan.md).

---

## 1. Cây Thư mục Monorepo

```text
SAD/
├── README.md                           # [ĐÃ CÓ] Tài liệu Kiến trúc Hệ thống duy nhất (SAD v2.0 tinh gọn)
├── plan.md                             # [ĐÃ CÓ] Lộ trình triển khai MVP & checklist kiểm chứng khách hàng
├── docs/
│   ├── CODE.md                         # [ĐÃ CÓ] File này: cấu trúc code, Ports & Adapters, 45 luật Validator
│   └── images/                         # [ĐÃ CÓ] 6 cặp ảnh sơ đồ cốt lõi (.png 2x + .svg vector)
├── .github/workflows/ci.yml            # [ĐÃ CÓ] Ruff + python -m validator + gen_invalid_examples + Pytest
│
├── contracts/                          # [ĐÃ CÓ 100%] Nguồn sự thật JSON Schema Draft 2020-12 (0 dòng code)
│   ├── core/
│   │   ├── pack.json , capabilities.json , capability.schema.json , agent_template.schema.json
│   │   ├── graph_ir/                   # graph.schema.json (execution_profile, rule_slot), expression, graph_patch
│   │   ├── policy/                     # scoring_policy, approval_policy, presets, learned_rule, sensitive_terms
│   │   ├── approval/                   # artifact.schema.json, manifest.schema.json
│   │   ├── run/ , events/              # config_snapshot + envelope & 4 Outbox events
│   │   ├── llm/ , org/                 # byok_config + org_hierarchy & scoped_agent (Roadmap Enterprise)
│   │   └── types/                      # ArtifactRef, EmailTemplate, RenderedEmail, PolicyRef
│   └── domain_packs/
│       ├── order_inbox/                # [ĐÃ CÓ] Pack Gói Lite: Chat → Bóc đơn + Learned Rules → Sheet + Calendar + Undo
│       └── hr/                         # [ĐÃ CÓ] Pack Gói Enterprise: Sàng lọc CV + Scoring/Approval + 26 mẫu sai
│
├── backend/
│   ├── pyproject.toml                  # [ĐÃ CÓ] Dependencies, pytest & ruff (line-length = 140)
│   ├── validator/                      # [ĐÃ CÓ 100%] 45 luật kiểm chứng tĩnh (0 phụ thuộc DB/mạng)
│   │   ├── __main__.py                 # CLI `python -m validator <files> [--json]` (tự nhận diện 15 loại JSON)
│   │   ├── registry.py , schema_types.py , policy.py
│   │   ├── validate.py                 # V01–V11 (DAG, dominator, V09 phân biệt Lite Undo vs. Enterprise Approval)
│   │   ├── policies.py , templates.py , bindings.py , patches.py
│   │   ├── learned_rules.py            # L01–L04 (AST tại rule_slot, cấm lách content, chặn RULE_CONFLICT)
│   │   ├── org_agents.py               # O01–O04 (cây ORG_UNITS, Least Privilege, DAG handoff liên Agent)
│   │   └── runtime.py                  # M01–M03 (Manifest SHA-256), C01–C02, E01–E02, B01–B03 (BYOK)
│   ├── app/ , worker/ , db/            # [MVP P1–P3] FastAPI + DBOS Durable Worker + Nango + Docling/Presidio
│   ├── tools/                          # [ĐÃ CÓ] gen_invalid_examples.py, gen_architecture_diagrams.py
│   └── tests/                          # [ĐÃ CÓ] 188 unit tests (test_contracts, policies, templates, bindings,
│                                       #         patches, runtime_contracts, lite_and_learned_rules, org_and_scoped_agents)
└── web/                                # [MVP Track F] Next.js + @xyflow/react + elkjs + TanStack Table
```

---

## 2. Kiến trúc Phân lớp & Anti-Corruption Layer (Ports & Adapters)

![Hình 05 — Kiến trúc Phân lớp & Ports/Adapters](images/05_monorepo_and_ports.png)

**3 Quy tắc khóa sạch mã nguồn:**
1. **`validator/` và `domain/` không bao giờ import `db/`, `app/`, `worker/` hay SDK ngoài.** Chạy test toàn bộ trong < 2 giây không cần Docker.
2. **Mọi thư viện mở & API đám mây đều bọc sau 5 `typing.Protocol` trong `backend/ports/`:**
   * `DocumentExtractor` (ẩn `Docling` / Cloud OCR / `Tesseract`)
   * `PiiRedactor` (ẩn `Microsoft Presidio` + Local VN NER)
   * `LlmClient` (ẩn `anthropic` SDK + chốt chặn regex 0-PII)
   * `CapabilityAdapter` (ẩn `Nango` / Gmail / Google Sheets / Calendar / Telegram / Outlook)
   * `AuthProvider` (ẩn `Authlib` / `Clerk` / `Logto`)
3. **Mọi lệnh DB đi qua `with_tenant(tenant_id)`** chạy `SET LOCAL app.tenant_id` để ép PostgreSQL `FORCE RLS` tự động; mọi Port đều có bản `Fake/Chaos Adapter` để test sập giữa T1–T2 hoàn toàn offline.
4. **Quy tắc DBOS 0-PII:** Tham số và giá trị trả về của `@DBOS.workflow` / `@DBOS.step` **chỉ được chứa UUID/metadata** (`tenant_id`, `run_id`, `candidate_id`, `artifact_id`), tuyệt đối không truyền raw CV/PII; schema `dbos` dùng role `dbos_sys` tách biệt khỏi role `app` bị ép `FORCE RLS`.

---

## 3. Kiến trúc Static Validator (`backend/validator/` — 45 Luật Tĩnh)

![Hình 06 — Luồng Kiểm chứng Tĩnh 45 Luật](images/06_validator_pipeline.png)

| Nhóm | Mã luật | Bất biến cốt lõi được bảo vệ |
| :--- | :---: | :--- |
| **Graph IR** | `V01–V11` | Schema chặt; duy nhất `id`/`policy_slot`/`rule_slot`; DAG & ranh giới `foreach`; đủ nhánh `switch` enum; `ref` từ **dominator**; khớp kiểu; model pin; `V09` (Enterprise: bắt buộc `human_approval(content)` · Lite: chỉ cho `lite_auto_allowed` + bắt buộc `notify_undo_node`); cấm từ nhạy cảm. |
| **Policy & Template** | `S01–S06`, `A01–A04`, `T01–T03`, `J01–J03`, `G01–G05` | Thang điểm & tổng trọng số = 100; duyệt `content` cấm bỏ qua bằng `when`; đối xứng 1-1 câu hỏi onboarding ↔ biến/connector/slot; kiểm chéo Job ↔ Policy; áp `Graph Patch` tiền tố `x_` tất định (`resolved_hash`). |
| **Runtime & BYOK** | `M01–M03`, `C01–C02`, `E01–E02`, `B01–B03` | Canonical SHA-256 (Unicode NFC) chống TOCTOU; Config Snapshot & 4 Outbox Events; BYOK chỉ mở cho Enterprise, cấm khóa thô, bắt buộc kiểm tra Structured Outputs. |
| **Learned Rules & Org** | `L01–L04`, `O01–O04` | Kiểm kiểu `Expression AST` tại `rule_slot`, cấm lách duyệt `content`, chặn `RULE_CONFLICT`; cây `ORG_UNITS` không chu trình, khóa quyền tối thiểu `tool_call ⊆ allowed_capabilities`, cấm vòng lặp handoff liên Agent. |

---

## 4. Lệnh Phát triển Thường dùng

```powershell
# Chạy toàn bộ 188 unit tests (từ thư mục backend/)
cd backend
python -m pytest -q

# Kiểm tra tĩnh bất kỳ file hợp đồng nào (tự nhận diện 15 loại JSON)
python -m validator ../contracts/domain_packs/order_inbox/examples/poultry_order_lite.v1_7.json
python -m validator ../contracts/domain_packs/hr/examples/hr_screening.v1_6.json --json

# Sinh lại 26 mẫu lỗi Graph IR (khi đổi hr_screening.v1_6.json)
python tools/gen_invalid_examples.py

# Sinh lại trọn bộ 6 cặp ảnh sơ đồ kiến trúc (.svg + .png 2x)
python tools/gen_architecture_diagrams.py
```
