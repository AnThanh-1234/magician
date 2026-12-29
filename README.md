# Agentic Workflow Compiler & Integration Platform (SAD v2.0 — Tinh Gọn)

> **Toàn bộ dự án chỉ có đúng 3 tài liệu tham khảo (không trùng lặp):**
> 1. **Tài liệu này (`README.md`)** — Kiến trúc hệ thống, mô hình sản phẩm 2 gói, stack mã nguồn mở GitHub, ERD (tách MVP vs. Roadmap), an toàn thực thi & hợp đồng Graph IR.
> 2. **[docs/CODE.md](docs/CODE.md)** — Cấu trúc mã nguồn Monorepo, Ports & Adapters, bảng 45 luật Static Validator và lệnh phát triển.
> 3. **[plan.md](plan.md)** — Kế hoạch triển khai MVP 10–12 tuần (tối ưu bằng thư viện mở) & checklist phỏng vấn khách hàng.

---

## 1. Tầm nhìn & Mô hình 2 Gói trên cùng 1 Core Engine

Xây dựng nền tảng chuyển đổi mô tả công việc bằng **ngôn ngữ tự nhiên (Prompt / SOP tiếng Việt)** thành **AI Agent Workflow** thực thi an toàn trên các công cụ sẵn có (Zalo/Messenger/Telegram, Google Sheets, Gmail, Calendar, ATS/ERP) mà **không cần kiến thức vẽ sơ đồ kỹ thuật như n8n/Make**.

![Hình 01 — Ngữ cảnh Hệ thống (C4 Level 1)](docs/images/01_system_context.png)

### 1.1. Hai chế độ vận hành (`execution_profile`) trên cùng một ô nhập Prompt

![Hình 03 — Gói Lite vs. Enterprise & Cơ chế 3 Lớp Học Quy tắc Ngoại lệ](docs/images/03_lite_vs_enterprise_and_learned_rules.png)

| Yếu tố | Gói Lite / Starter (`execution_profile: "lite"`) | Gói Enterprise (`execution_profile: "enterprise"`) |
| :--- | :--- | :--- |
| **Đối tượng & Mẫu chuẩn** | Hộ kinh doanh, chủ shop, đội vận hành nhỏ · Pack mẫu: `order_inbox` (nhận đơn Chat → ghi Sheet + đặt Lịch) | Doanh nghiệp vừa & lớn (100–1000+ người), Headhunter · Pack mẫu: `hr` (sàng lọc 100 CV, duyệt nhiều cấp) |
| **Luồng từ Prompt** | Gõ 1–2 câu → hỏi tối đa 1–2 câu bắt buộc → **Chạy ngay, kèm Thông báo + nút Undo** | Nhập SOP/JD → Requirement Resolution + Báo cáo độ phủ 100% (`✅/❓/⚠️`) → Preview → **Duyệt trước mới gửi** |
| **An toàn (`V09`)** | Tự chạy capability `lite_auto_allowed` có `undo_capability`, bắt buộc nối `notify_undo_node` báo chủ | Chặn duyệt trước 100% qua `Approval Manifest` chống TOCTOU + `Tool Execution Ledger` |
| **Token AI & Hạ tầng** | Cloud SaaS trọn gói, **ẩn hoàn toàn API Key** | Hỗ trợ **BYOK** (Anthropic/Azure/Bedrock/`vLLM` nội bộ, luật `B01–B03`) & **Self-Hosted Docker** (giữ kín source lõi, mở MCP/Webhook SDK) |

### 1.2. Học quy tắc từ tình huống đặc biệt (`Learned Rules`) & Đề xuất Chủ động 3 Nhịp
1. **Phát hiện bất thường (4 tín hiệu chống LLM tự tin ảo):** Vi phạm ngưỡng cứng (`order_guardrail_evaluate` / `scoring_policy_evaluate`), mảng yêu cầu ngoài luồng tường minh `unhandled_intents[]` (mua chịu, mặc cả, đổi đơn sát giờ), mâu thuẫn dữ liệu, hoặc mẫu lặp lại `>= 2` lần.
2. **Checkpoint 3 lựa chọn:** *(1) Chỉ xử lý lần này (One-off)* · *(2) Duyệt & Đề xuất nhớ cho lần sau* (sinh bản nháp `Learned Rule` diễn giải bằng 1 câu tiếng Việt cho người dùng xác nhận phạm vi) · *(3) Từ chối / Chỉnh sửa*.
3. **Đề xuất Chủ động 3 Nhịp (`Proactive Edge-Case Engine` — không làm phiền lúc tạo):**
   * *Nhịp 1 — Giả lập nền sau khi tạo (Pre-flight What-If):* Workflow vẫn chạy ngay; AI chạy ngầm tự sinh 4–6 kịch bản rủi ro theo ngành (VD: đặt quá giờ cắt đơn, đổi/hủy đơn, ghi nợ) dưới dạng thẻ gợi ý *"Xem sau"* có nút chọn nhanh 1 chạm.
   * *Nhịp 2 — Quan sát âm thầm khi chạy (0 USD LLM):* Ghi nhận vào DB các mẫu lặp khi người dùng bấm `Undo`/sửa tay, `Human Takeover`, hoặc `unhandled_intents` lặp `>= 2` lần.
   * *Nhịp 3 — Đề xuất tối ưu định kỳ (`schedule.cron` Digest):* Cuối ngày/tuần gom mẫu gửi 1 thẻ tối đa 2–3 `Learned Rule` đề xuất kèm **Impact Preview** (chạy thử ngược trên đơn/CV cũ để chứng minh không làm hỏng các ca bình thường).
4. **Lưu tách lớp khỏi Graph IR (`L01–L04`):** Mọi quy tắc (kể cả AI tự đề xuất) đều gắn qua `rule_slot` dùng `Expression AST` chuẩn; cấm gắn vào cổng duyệt nội dung (`purpose = content`) và tự chặn `RULE_CONFLICT` trước khi bật `active`.

### 1.3. Phân cấp Tổ chức Động & Đa Agent theo Phân vùng (Roadmap Enterprise)
Thay vì hardcode vai trò theo phòng HR, lõi chỉ quản lý **8 quyền nguyên tử** (`org.manage`, `connector.manage`, `workflow.edit`, `agent.manage`, `policy.manage`, `approval.decide`, `ops.resolve`, `data.view`); doanh nghiệp tự định nghĩa cây `ORG_UNITS` + `CUSTOM_ROLES` và tạo nhiều **`Scoped Agents`** trong từng phân vùng. Mỗi Agent nghỉ tốn **0 USD**, lúc chạy **rẻ hơn 1 Super Agent** (prompt gọn, tận dụng Prompt Caching, khóa quyền tối thiểu `O03`) và chuyển giao việc liên phòng bằng **JSON Event Handoff (`O04`)** thay vì để LLM chat vòng vo.

---

## 2. Kiến trúc Container & Tối ưu MVP bằng Mã nguồn mở GitHub

Thay vì tự xây lại từ con số 0 (quá tải với đội 2–3 người), hệ thống chỉ **tự xây 100% Core IP & Safety** (`contracts/`, `Static Validator`, Compiler + SOP Coverage, `scoring_policy_evaluate`, TOCTOU Manifest & Ledger) và tái sử dụng các dự án mã nguồn mở GitHub chín muồi chạy ngay trên PostgreSQL:

![Hình 02 — Kiến trúc Container & Stack Mã nguồn mở](docs/images/02_container_architecture.png)

| Khối chức năng | Quyết định | Dự án GitHub / Công nghệ chốt dùng | Giảm độ phức tạp MVP |
| :--- | :--- | :--- | :--- |
| **Contracts, Validator & Compiler** | **Tự xây 100%** | `contracts/` (JSON Schema) + `backend/validator/` (45 luật) + `anthropic` SDK (Structured Outputs + Prompt Caching) | Bảo vệ 100% bất biến an toàn & báo cáo độ phủ SOP |
| **Durable Execution & Queue** | **Dùng thư viện mở** | **`dbos-inc/dbos-transact-py`** (MIT) — hoặc `PgQueuer` / `Procrastinate` chạy trực tiếp trên **PostgreSQL ≥ 15** | **Tiết kiệm 3–4 tuần:** tự động checkpoint & resume sau crash ngay trên Postgres, **0 Redis, 0 Temporal cluster** |
| **Unified OAuth & Connectors** | **Dùng thư viện mở** | **`NangoHQ/nango`** (self-hosted) cho Gmail, Google Sheets, Calendar, Telegram, Outlook + `tenacity` / `pybreaker` | **Tiết kiệm 2–3 tuần:** lo trọn gói OAuth refresh, rate-limit và mở sẵn đường sang Microsoft Outlook (R12) |
| **Đọc PDF CV 2 cột & OCR** | **Dùng thư viện mở** | **`docling-project/docling`** (IBM, MIT) + fallback Cloud Document AI (có DPA) / `Tesseract` offline | Giải quyết CV Canva 2 cột bị vỡ bố cục (R8) |
| **Che PII tiếng Việt hai chiều** | **Dùng thư viện mở** | **`microsoft/presidio`** + Custom Regex VN + Local VN NER (ONNX CPU) | Khung thay thế `[[NAME_1]]` ↔ `pii_vault` chuẩn, **0 byte PII gửi ra LLM** (QS-09) |
| **Auth & SSO** | **Dùng dịch vụ/lib** | `Authlib` (Google OIDC) cho Demo · `Clerk` / `Logto` khi lên SaaS | Không tự code xoay vòng refresh token & PKCE |
| **Web Studio Canvas & Grid** | **Dùng thư viện mở** | Next.js + **`xyflow/xyflow`** (`@xyflow/react`) + **`elkjs`** (auto-layout DAG) + `@tanstack/react-table` + `shadcn/ui` | Vẽ tự động mọi Graph IR & bảng Batch Approval 100 dòng mượt |
| **Tham khảo thiết kế HITL** | *Tham khảo* | `langgenius/dify` (Human Input Node), `activepieces/activepieces` (Piece OAuth UX) | Học UX tạm dừng/tiếp tục luồng và kết nối 1 chạm |

### 2.1. Chiến lược Kết nối 3 Tầng (API/Nango → MCP → Browser Extension cho Zalo cá nhân)

Để tránh chi phí cao, dễ khóa nick, gửi nhầm khách và lộ PII qua ảnh chụp màn hình của các **Computer-Use / GUI Agent kéo chuột**, hệ thống phân tầng kết nối rõ ràng:

* **Tầng 1 — API / Webhook (`Nango`, mặc định):** Dùng cho mọi kênh có API chính chủ (**Telegram Bot, Zalo OA, Gmail, Google Sheets, Google Calendar, Outlook**). Tốc độ < 1s, chi phí cực thấp, hỗ trợ `idempotency_key` và che PII 100% trước LLM.
* **Tầng 2 — MCP / REST:** Kết nối hệ thống nội bộ doanh nghiệp (ERP, CRM, ATS) qua giao thức chuẩn hóa.
* **Tầng 3 — Chrome Extension / Local Browser Agent (Fallback cho nền tảng khóa API):** Dành riêng cho **Zalo cá nhân, Facebook Messenger cá nhân, TopCV** hoặc web nội bộ cũ không có API:
  * **Gói Lite:** Extension nhẹ chạy ngay trên tab Zalo Web/Messenger chủ shop đang mở — đọc **DOM text** (nhanh và rẻ hơn chụp ảnh màn hình 20 lần) → đẩy về Core Engine bóc đơn → **ghi Google Sheet & tạo Google Calendar bằng API thật**, rồi **điền sẵn câu trả lời vào ô chat (Assisted Draft)** để chủ bấm gửi hoặc bật tự gửi có giới hạn, tránh click nhầm khách và hạn chế văng phiên QR/khóa nick.
  * **Gói Enterprise:** Không dùng screenshot gửi Cloud Vision LLM (tránh lộ PII); chỉ dùng tự động hóa trình duyệt tất định (Playwright) hoặc model Vision chạy on-premise cho tác vụ tần suất thấp.

---

## 3. Mô hình Dữ liệu: Tách rạch ròi MVP (16 Bảng) vs. Roadmap

Mọi bảng đều có `tenant_id` và bật `ENABLE / FORCE ROW LEVEL SECURITY` (`SET LOCAL app.tenant_id` qua helper `with_tenant()`, tách 2 role DB `migrator` và `app`; schema hệ thống `dbos` tách riêng role `dbos_sys`). Để tránh over-engineering, **MVP 12 tuần chỉ migrate đúng 16 bảng cốt lõi**:

```mermaid
erDiagram
  TENANTS ||--o{ USERS : has
  TENANTS ||--o{ CONNECTORS : configures
  TENANTS ||--o{ WORKFLOWS : owns
  TENANTS ||--o{ CONVERSATION_SESSIONS : tracks
  WORKFLOWS ||--o{ WORKFLOW_VERSIONS : freezes
  WORKFLOWS ||--o{ LEARNED_RULES : evolves
  WORKFLOW_VERSIONS ||--o{ WORKFLOW_RUNS : executes
  WORKFLOW_RUNS ||--o{ RUN_ITEMS : splits
  TENANTS ||--o{ CANDIDATES : stores
  CANDIDATES ||--o{ RUN_ITEMS : item_of
  RUN_ITEMS ||--o{ ARTIFACTS : renders
  RUN_ITEMS ||--o{ APPROVAL_TASKS : gates
  ARTIFACTS ||--o{ APPROVAL_MANIFESTS : freezes
  APPROVAL_MANIFESTS ||--o| TOOL_EXECUTION_LEDGER : authorizes
  TENANTS ||--o{ OUTBOX_EVENTS : emits
  TENANTS ||--o{ AUDIT_LOGS : records
```

| Nhóm bảng | 16 Bảng triển khai ngay ở MVP | Mở rộng ở Phase 2+ / Enterprise (đã có JSON Schema sẵn) |
| :--- | :--- | :--- |
| **1. Tenant & Auth (3)** | `TENANTS`, `USERS`, `CONNECTORS` (OAuth + mã hóa AES-GCM) | `TENANT_SETTINGS`, `USER_INVITATIONS`, `LLM_PROVIDER_CONFIGS` (BYOK) |
| **2. Workflow & Rule (3)** | `WORKFLOWS` (chứa mẫu + `patches`), `WORKFLOW_VERSIONS`, `LEARNED_RULES` | `INSTALLED_AGENTS`, `ONBOARDING_ANSWERS`, `COMPILER_RUNS` |
| **3. Nghiệp vụ & Run (4)** | `CONVERSATION_SESSIONS` (ngữ cảnh chat nhiều lượt & `ai_paused_until`), `CANDIDATES` (`pii_vault`, `consent`), `WORKFLOW_RUNS` (`config_snapshot`, `budget`), `RUN_ITEMS` | `DEPARTMENTS`, `JOB_REQUISITIONS`, `JOB_MEMBERS`, `SCORING_POLICIES`, `APPROVAL_POLICIES`, `JOB_POLICY_BINDINGS` *(MVP lưu policy trong `WORKFLOWS.config` JSONB)* |
| **4. An toàn & Sổ cái (4)** | `ARTIFACTS` (PK tổ hợp `tenant_id, artifact_id, version`), `APPROVAL_TASKS`, `APPROVAL_MANIFESTS` (gồm trạng thái consume), `TOOL_EXECUTION_LEDGER` | `NODE_EXECUTIONS` (nếu không dùng bảng checkpoint có sẵn của DBOS), `APPROVAL_TASK_ASSIGNEES`, `APPROVAL_MANIFEST_STATE` |
| **5. Sự kiện & Kiểm toán (2)** | `OUTBOX_EVENTS`, `AUDIT_LOGS` (append-only hash chain, `REVOKE UPDATE, DELETE`) | `OUTBOX_DEAD_LETTERS`, `PROCESSED_EVENTS`, `ORG_UNITS`, `CUSTOM_ROLES`, `ORG_MEMBERSHIPS`, `SCOPED_AGENTS` |

---

## 4. An toàn Thực thi, Chống TOCTOU, Ledger & Bảo vệ PII

![Hình 04 — Thực thi An toàn, Chống TOCTOU & Đối soát Crash-Safe](docs/images/04_safe_runtime_toctou_ledger.png)

1. **LLM nhận định — Code quyết định:** LLM chỉ xếp mức tiêu chí kèm trích nguyên văn `evidence_quote` (hoặc bóc `OrderExtraction` kèm `missing_fields[]` / `unhandled_intents[]`). Hàm tất định (`scoring_policy_evaluate` / `order_guardrail_evaluate`) kiểm tra chuỗi con chống bịa và tính kết quả cuối cùng.
2. **Chống gửi trùng ngay lúc `INSERT` (`TOOL_EXECUTION_LEDGER`):**
   ```sql
   CREATE UNIQUE INDEX uniq_effective_logical_op
   ON tool_execution_ledger (tenant_id, run_id, node_id, item_index, logical_operation_id)
   WHERE status IN ('PENDING', 'DISPATCHING', 'UNKNOWN', 'SUCCEEDED');
   ```
   Giao thức 2 pha không giữ DB lock khi gọi mạng: **Pha T1** (tính lại canonical SHA-256 Unicode NFC của `ARTIFACTS(id, version)`, so khớp `manifest.artifact_hash` để chặn 100% TOCTOU, `INSERT ledger(DISPATCHING)`, consume manifest) → **External Call** (Gmail `Message-ID = f(idempotency_key)` / Calendar `event.id`) → **Pha T2** (`SUCCEEDED` / `RETRY_WAIT`). Worker sập giữa Call & T2 chuyển `UNKNOWN` → **Reconciler** đối soát ở mốc 1, 3, 5 phút (0 gửi trùng).
3. **Bảo vệ PII & Quyền xóa (Nghị định 13/2023):** `Docling` + `Microsoft Presidio` + Local VN NER chạy nội bộ thay PII bằng `[[NAME_1]]`, lưu PII thật mã hóa AES-256-GCM trong `pii_vault`. `AiGateway` quét regex chốt chặn lần cuối đảm bảo **0 PII gửi tới LLM**. `AUDIT_LOGS` chỉ lưu UUID `candidate_id` → khi xóa ứng viên (`POST /v1/candidates/{id}/erase`), xóa `pii_vault` và file gốc mà không làm gãy chuỗi băm kiểm toán.

### 4.1. Chốt chặn Kỹ thuật & Nghiệp vụ Thực tế (Pre-Code Hardening)

| Hạng mục | Rủi ro / Lỗ hổng thực tế | Cơ chế chốt chặn bắt buộc |
| :--- | :--- | :--- |
| **Hội thoại nhiều lượt & Human Takeover (MVP)** | Khách nhắn 2–3 tin rời mới đủ thông tin; hoặc chủ shop tự nhảy vào trả lời mà AI vẫn trả lời đè | Bảng `CONVERSATION_SESSIONS` gom nháp đơn 30–60 phút theo `conversation_id`; phát hiện tin từ người thật → đặt `ai_paused_until` (AI tự im lặng) |
| **Vòng đời Sửa/Hủy & Năng lực đáp ứng (MVP)** | Khách đổi giờ/thêm món/hủy đơn sau khi chốt; nhận vống đơn quá giờ cắt đơn hoặc vượt tồn kho | Tra cứu đơn cũ theo SĐT (`sheet.update_row` / nhánh `modify_or_cancel`); `order_guardrail_evaluate` kiểm cứng `cutoff_time` & `daily_capacity` trước khi tự chốt |
| **Báo cáo tổng hợp cuối ngày (MVP)** | Chủ shop / quản lý bị ngập 40–50 thông báo lẻ từng đơn/CV | Hỗ trợ `schedule.cron` (VD: 20h mỗi tối gom toàn bộ đơn ngày mai gửi 1 bảng Digest duy nhất cho Chủ & Kho) |
| **Google Sheets Idempotency & Formula Injection (MVP)** | Google Sheets API không có `idempotency_key` gốc; tin nhắn khách lạ có thể nhồi `=IMPORTXML(...)` | Nhúng cột `idempotency_key` vào dòng ghi để Reconciler đối soát 50 dòng cuối; sanitize mọi chuỗi bắt đầu bằng `=`, `+`, `-`, `@` |
| **DBOS 0-PII & Anti-Loop / Webhook HMAC (MVP)** | DBOS lưu JSON args vào `dbos.*` (khó xóa PII); bot lặp vô hạn ở `chat.reply_sender`; giả mạo webhook | `@DBOS.workflow`/`@step` **chỉ truyền UUID** (0 PII); rate-limit tối đa 3 lượt hỏi bù/phiên; bắt buộc HMAC + replay ≤ 5 phút; Saga Compensation khi lỗi giữa Sheet & Calendar |
| **Nghiệp vụ Enterprise mở rộng (Phase 2)** | Trưởng phòng đi công tác tắc duyệt; giá bán khác nhau theo hạng khách; khách nhắn đa kênh bị trùng | Ủy quyền duyệt tạm thời (**Delegation / OOO**); tra bảng giá & xác nhận cọc QR (B2B); chuẩn hóa SĐT `+84` / Email chống trùng đa kênh |

---

## 5. Các Quyết định Kiến trúc Cốt lõi (ADR Rút gọn)

| ADR | Quyết định | Lý do chính |
| :--- | :--- | :--- |
| **01** | Modular Monolith (`app` + `worker`) + PostgreSQL duy nhất | Đội 2–3 người; không gánh chi phí vận hành Microservices/Redis/Kafka |
| **02** | Graph IR JSON Schema + Static Validator 45 luật (`contracts/`) | Ngăn LLM sinh luồng lỗi hoặc bỏ qua bước duyệt trước khi chạy |
| **03** | Tận dụng `DBOS` (Postgres) + `Nango` + `Docling` + `Presidio` + `elkjs` | Cắt ~60% khối lượng code hạ tầng; tập trung 100% vào lõi an toàn & Compiler |
| **04** | Chống gửi trùng bằng `at-least-once + Ledger Partial Unique Index + Reconciler` | Trung thực với bản chất API ngoài; chặn trùng ngay từ DB |
| **05** | Pin 2 model Anthropic (`claude-opus-5-5` Compiler, `claude-haiku-5-5` Runtime) | Chi phí < 0.01 USD/CV, dễ kiểm thử hồi quy, dùng Structured Outputs + Cache |
| **06** | Artifact có version + TOCTOU Approval Manifest + Che PII trước LLM | Sửa được email khi duyệt lô, gửi đúng bản đã duyệt, 0 PII lộ sang LLM |
| **07** | Policy-as-Data (`Scoring/Approval Policy`) + Graph Patch tiền tố `x_` | 90% khác biệt nằm ở Policy; sửa cấu trúc bằng Patch vẫn nâng cấp mẫu được |
| **08** | 1 Core Engine — 2 `execution_profile` (`lite` vs. `enterprise`) | Lite chạy ngay + Undo cho SME; Enterprise duyệt chặt + BYOK + Self-Hosted Docker |
| **09** | `Learned Rules` tách khỏi `Graph IR` qua `rule_slot` + kiểm xung đột `L04` | Học được ca lạ trong lúc chạy mà không làm rối đồ thị gốc |
| **10** | Cây tổ chức động (`ORG_UNITS`) + `Scoped Agents` chuyển giao qua JSON Event | Không hardcode role HR; rẻ hơn 1 Super Agent, tránh x5–x10 token chat tự do |

---

## 6. Đặc tả Graph IR & Mẫu Chuẩn (CI Kiểm tra Đồng bộ)

* **Hai mẫu đối chứng trong `contracts/domain_packs/`:**
  * **Gói Lite (`order_inbox`):** [poultry_order_lite.v1_7.json](contracts/domain_packs/order_inbox/examples/poultry_order_lite.v1_7.json) (`execution_profile: "lite"`, nhận đơn Zalo/Messenger/Telegram → bóc đơn & bắt `unhandled_intents` → hỏi bù / hỏi chủ ca lạ / tự ghi Google Sheet + đặt Calendar + báo chủ kèm Undo).
  * **Gói Enterprise (`hr`):** [hr_screening.v1_6.json](contracts/domain_packs/hr/examples/hr_screening.v1_6.json) (bên dưới — được CI đối chiếu giống hệt từng ký tự).

### 6.1. Mẫu Graph IR Enterprise hợp lệ (`contracts/domain_packs/hr/examples/hr_screening.v1_6.json`)

```json
{
  "schema_version": "1.6",
  "workflow_id": "wf_hr_screening",
  "workflow_version": 6,
  "inputs_schema": {
    "type": "object",
    "properties": {
      "job_id": {
        "type": "string",
        "minLength": 1
      }
    },
    "required": [
      "job_id"
    ],
    "additionalProperties": false
  },
  "variables": {
    "company_name": {
      "type": "string",
      "source": "tenant_config"
    }
  },
  "nodes": [
    {
      "id": "trigger_1",
      "type": "trigger",
      "event_source": "manual.upload",
      "trigger_schema": {
        "type": "object",
        "properties": {
          "attachments": {
            "type": "array",
            "items": {
              "$ref": "types/CvDocument.json"
            },
            "minItems": 1
          }
        },
        "required": [
          "attachments"
        ],
        "additionalProperties": false
      },
      "timeout_ms": 10000,
      "retry_policy": {
        "max_attempts": 1,
        "backoff": "none",
        "retry_on": []
      },
      "on_error": "fail_workflow"
    },
    {
      "id": "screen_each_cv",
      "type": "foreach",
      "items": {
        "ref": "trigger.attachments",
        "type": "array"
      },
      "item_var": "cv",
      "entry": "parse_cv",
      "body": [
        "parse_cv",
        "score_cv",
        "route_candidate",
        "shortlist_review",
        "mark_talent_pool",
        "log_rejected",
        "log_reviewer_rejected",
        "draft_email",
        "hr_approve_email",
        "send_email"
      ],
      "max_concurrency": 15,
      "on_item_failure": "continue"
    },
    {
      "id": "parse_cv",
      "type": "llm_task",
      "prompt_template": "cv_parser_v2",
      "input_mapping": {
        "cv_text": {
          "ref": "item.cv.redacted_text",
          "type": "string"
        }
      },
      "output_schema": "CandidateProfile",
      "model_policy": {
        "model_id": "claude-haiku-5-5",
        "effort": "low"
      },
      "timeout_ms": 30000,
      "retry_policy": {
        "max_attempts": 3,
        "backoff": "exponential",
        "retry_on": [
          "TIMEOUT",
          "RATE_LIMIT"
        ]
      },
      "on_error": "continue"
    },
    {
      "id": "score_cv",
      "type": "llm_task",
      "prompt_template": "cv_screening_v2",
      "input_mapping": {
        "profile": {
          "ref": "nodes.parse_cv.output",
          "type": "object"
        },
        "scoring_policy": {
          "ref": "job.scoring_policy",
          "type": "object"
        },
        "open_levels": {
          "ref": "job.open_levels",
          "type": "array"
        }
      },
      "output_schema": "ScreeningResult",
      "post_process": "scoring_policy_evaluate",
      "model_policy": {
        "model_id": "claude-haiku-5-5",
        "effort": "medium"
      },
      "timeout_ms": 30000,
      "retry_policy": {
        "max_attempts": 3,
        "backoff": "exponential",
        "retry_on": [
          "TIMEOUT",
          "RATE_LIMIT"
        ]
      },
      "on_error": "continue"
    },
    {
      "id": "route_candidate",
      "type": "switch",
      "on": {
        "ref": "nodes.score_cv.output.route",
        "type": "string"
      }
    },
    {
      "id": "shortlist_review",
      "type": "human_approval",
      "purpose": "decision",
      "approval_mode": "batch",
      "policy_slot": "shortlist_review",
      "subject": {
        "ref": "nodes.score_cv.output",
        "type": "object"
      },
      "render_context": {
        "candidate_id": {
          "ref": "item.cv.candidate_id",
          "type": "string"
        }
      }
    },
    {
      "id": "mark_talent_pool",
      "type": "tool_call",
      "capability": "candidate.update_status",
      "capability_version": "1.0",
      "logical_operation_id": "op_mark_talent_pool_v1",
      "input_mapping": {
        "candidate_id": {
          "ref": "item.cv.candidate_id",
          "type": "string"
        },
        "status": {
          "value": "talent_pool",
          "type": "string"
        },
        "reason_code": {
          "ref": "nodes.score_cv.output.reason_code",
          "type": "string"
        }
      },
      "timeout_ms": 10000,
      "retry_policy": {
        "max_attempts": 3,
        "backoff": "exponential",
        "retry_on": [
          "TIMEOUT",
          "5XX"
        ]
      },
      "on_error": "continue"
    },
    {
      "id": "log_rejected",
      "type": "tool_call",
      "capability": "candidate.update_status",
      "capability_version": "1.0",
      "logical_operation_id": "op_mark_screened_out_v1",
      "input_mapping": {
        "candidate_id": {
          "ref": "item.cv.candidate_id",
          "type": "string"
        },
        "status": {
          "value": "screened_out",
          "type": "string"
        },
        "reason_code": {
          "ref": "nodes.score_cv.output.reason_code",
          "type": "string"
        }
      },
      "timeout_ms": 10000,
      "retry_policy": {
        "max_attempts": 3,
        "backoff": "exponential",
        "retry_on": [
          "TIMEOUT",
          "5XX"
        ]
      },
      "on_error": "continue"
    },
    {
      "id": "log_reviewer_rejected",
      "type": "tool_call",
      "capability": "candidate.update_status",
      "capability_version": "1.0",
      "logical_operation_id": "op_mark_rejected_by_reviewer_v1",
      "input_mapping": {
        "candidate_id": {
          "ref": "item.cv.candidate_id",
          "type": "string"
        },
        "status": {
          "value": "rejected_by_reviewer",
          "type": "string"
        }
      },
      "timeout_ms": 10000,
      "retry_policy": {
        "max_attempts": 3,
        "backoff": "exponential",
        "retry_on": [
          "TIMEOUT",
          "5XX"
        ]
      },
      "on_error": "continue"
    },
    {
      "id": "draft_email",
      "type": "llm_task",
      "prompt_template": "invite_email_template_v2",
      "input_mapping": {
        "job_title": {
          "ref": "job.title",
          "type": "string"
        },
        "company_name": {
          "ref": "vars.company_name",
          "type": "string"
        },
        "highlights": {
          "ref": "nodes.score_cv.output.highlights",
          "type": "array"
        }
      },
      "output_schema": "EmailTemplate",
      "model_policy": {
        "model_id": "claude-haiku-5-5",
        "effort": "low"
      },
      "timeout_ms": 20000,
      "retry_policy": {
        "max_attempts": 3,
        "backoff": "exponential",
        "retry_on": [
          "TIMEOUT",
          "RATE_LIMIT"
        ]
      },
      "on_error": "continue"
    },
    {
      "id": "hr_approve_email",
      "type": "human_approval",
      "purpose": "content",
      "approval_mode": "batch",
      "policy_slot": "hr_approve_email",
      "approval_scope": "email.send",
      "artifact_source": {
        "ref": "nodes.draft_email.output",
        "type": "object"
      },
      "render_context": {
        "candidate_id": {
          "ref": "item.cv.candidate_id",
          "type": "string"
        }
      },
      "editable": true
    },
    {
      "id": "send_email",
      "type": "tool_call",
      "capability": "email.send",
      "capability_version": "1.0",
      "logical_operation_id": "op_send_invite_v1",
      "requires_approval": "hr_approve_email",
      "input_mapping": {
        "email": {
          "ref": "nodes.hr_approve_email.output.approved_artifact",
          "type": "object"
        }
      },
      "timeout_ms": 15000,
      "retry_policy": {
        "max_attempts": 3,
        "backoff": "exponential",
        "retry_on": [
          "TIMEOUT",
          "5XX"
        ]
      },
      "on_error": "pause_for_reconciliation"
    }
  ],
  "edges": [
    {
      "from": "trigger_1",
      "to": "screen_each_cv"
    },
    {
      "from": "parse_cv",
      "to": "score_cv"
    },
    {
      "from": "score_cv",
      "to": "route_candidate"
    },
    {
      "from": "route_candidate",
      "to": "shortlist_review",
      "when": "case:advance"
    },
    {
      "from": "route_candidate",
      "to": "shortlist_review",
      "when": "case:review"
    },
    {
      "from": "route_candidate",
      "to": "shortlist_review",
      "when": "case:manual_review"
    },
    {
      "from": "route_candidate",
      "to": "mark_talent_pool",
      "when": "case:hold"
    },
    {
      "from": "route_candidate",
      "to": "log_rejected",
      "when": "case:reject"
    },
    {
      "from": "shortlist_review",
      "to": "draft_email",
      "when": "approved"
    },
    {
      "from": "shortlist_review",
      "to": "log_reviewer_rejected",
      "when": "rejected"
    },
    {
      "from": "shortlist_review",
      "to": "mark_talent_pool",
      "when": "timed_out"
    },
    {
      "from": "draft_email",
      "to": "hr_approve_email"
    },
    {
      "from": "hr_approve_email",
      "to": "send_email",
      "when": "approved"
    }
  ],
  "budget": {
    "base": {
      "llm_calls": 10,
      "tokens": 20000,
      "cost_usd": 0.02
    },
    "per_item": {
      "llm_calls": 3,
      "tokens": 12000,
      "cost_usd": 0.01
    },
    "max_execution_time_ms": 3600000
  }
}
```

---

## 7. API Contract & Tiêu chí Chất lượng Trọng tâm

* **API cốt lõi (REST JSON, suy ra `tenant_id` từ session):**
  * `POST /v1/compilations` · `GET /v1/compilations/{id}/events` (SSE) · `POST /v1/workflows/{id}/versions` (Publish khi Readiness Xanh)
  * `POST /v1/runs` (`mode: "live" | "preview"`) · `GET /v1/runs/{id}`
  * `POST /v1/approvals/{id}/decisions` (Hỗ trợ 3 lựa chọn: *One-off* / *Approve & Propose Learned Rule* / *Reject-Edit*) · `POST /v1/runs/{id}/undo` (Gói Lite)
  * `POST /v1/learned-rules/{id}/confirm` · `GET /v1/operations?status=UNKNOWN` · `POST /v1/candidates/{id}/erase`
* **Chỉ số bắt buộc vượt qua trước Demo:** 0 email/đơn ghi trùng khi kill worker ở 5 thời điểm (**QS-01/08**); 100% chặn sửa lén artifact sau duyệt (**QS-02**); 0 PII trong request gửi LLM (**QS-09**); Preview run gửi 0 thao tác ngoài (**QS-10**); Chi phí < 0.01 USD/lượt (**QS-05**).
