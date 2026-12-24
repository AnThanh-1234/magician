# ADR-014. Phân định ranh giới Tự xây (Core IP) và Tái sử dụng Module / API sẵn (Build vs. Reuse)

| Mục | Nội dung |
| :--- | :--- |
| **Trạng thái** | Đã duyệt (2026-12-24) |
| **Áp dụng cho** | SAD ([README.md](../../README.md)) v1.6, Lộ trình triển khai ([plan.md](../../plan.md)) |
| **Quyết định liên quan** | ADR-001 (Modular Monolith), ADR-003 (Runtime trên Postgres), ADR-004 (Postgres Queue), ADR-008 (Pin LLM), ADR-010 (Che PII), ADR-011–013 (Policy & Graph Patch) |

---

## 1. Bối cảnh & Vấn đề

Hệ thống **Agentic Workflow Compiler & Integration Platform** cần giải quyết đồng thời hai nhóm bài toán rất khác nhau trong quỹ nguồn lực giới hạn (**2–3 người, ~12 tuần tới bản Demo end-to-end**):

1. **Nhóm bài toán đặc thù tạo lợi thế cạnh tranh (Differentiators & Safety Invariants):** biên dịch quy trình tiếng Việt sang Policy/Graph IR có báo cáo độ phủ 100%, kiểm chứng tĩnh đa tầng (`V/S/A/J/G/T/M/C/E`), chấm điểm tất định kèm kiểm chứng trích dẫn, phê duyệt theo lô chống TOCTOU, và thực thi chống gửi trùng qua Ledger.
2. **Nhóm bài toán hạ tầng kỹ thuật phổ thông (Commodity Plumbing):** bóc tách văn bản từ PDF CV 2 cột / xuất từ Canva, nhận diện và thay thế PII tiếng Việt hai chiều, lập lịch worker bất đồng bộ trên PostgreSQL, xoay vòng token đăng nhập SSO, retry/circuit-breaker HTTP, và dàn trang tự động (auto-layout) cho đồ thị DAG trên giao diện web.

Nếu **tự viết từ đầu** nhóm (2), đội phát triển sẽ mất hơn 50% quỹ thời gian vào các lỗi biên không mang lại giá trị khác biệt (vỡ cột PDF, race-condition ở vòng lặp heartbeat worker, lỗ hổng phiên đăng nhập, đồ thị đè lên nhau trên UI — xem rủi ro R6, R8, R10). Ngược lại, nếu **ủy thác nhóm (1)** cho các framework agent đa dụng (LangGraph, CrewAI, AutoGen) hoặc nền tảng kéo thả có sẵn (n8n, Dify), hệ thống sẽ không thể đảm bảo các bất biến an toàn ở mức cơ sở dữ liệu và trình biên dịch tĩnh.

---

## 2. Nguyên tắc Phân định (3 Tiêu chí)

Mọi thành phần trong kiến trúc được xếp vào đúng một trong ba nhóm dựa trên 3 câu hỏi:

1. **Có chứa bất biến an toàn hoặc tài sản trí tuệ cốt lõi (Core IP) không?**
   * Nếu **Có** → **TỰ XÂY 100% (Build In-house)**. Không phụ thuộc vào abstraction của framework agent bên ngoài.
2. **Có thư viện mã nguồn mở chín muồi chạy nội bộ (in-process hoặc ngay trên PostgreSQL, không đẻ thêm hạ tầng vận hành mới) không?**
   * Nếu **Có** → **TÁI SỬ DỤNG MODULE MỞ (Reuse Open-Source)**, bọc sau một interface mỏng của dự án.
3. **Nếu dùng API đám mây bên ngoài (Managed API), dữ liệu đi qua đó có nằm trong vùng an toàn pháp lý (đã che PII, hoặc có DPA doanh nghiệp cam kết không lưu/train) không?**
   * Nếu **Thỏa mãn** và giúp tiết kiệm ≥ 2 tuần nhân công hoặc vượt trội chất lượng (LLM, OCR bố cục phức tạp, OIDC) → **DÙNG API / DỊCH VỤ SẴN (Managed API)**.

---

## 3. Ma trận Quyết định Chi tiết (Build vs. Reuse vs. Managed API)

### 3.1. Nhóm 1 — Tự xây 100% (Core IP & Safety Engine)

| Khối chức năng | Phạm vi tự xây | Lý do không dùng sẵn |
| :--- | :--- | :--- |
| **Contracts & Static Validator** (`contracts/`, `backend/validator/`) | Toàn bộ JSON Schema v1.6 và các bộ luật `V01–V11` (dominator, kiểu dữ liệu, cổng duyệt `content`), `S01–S06`, `A01–A04`, `J01–J03`, `G01–G05`, `T01–T03`, `M01–M03`, `C01–C02`, `E01–E02`. | Không framework workflow nào kiểm chứng tĩnh được quan hệ chéo giữa *DAG Dominator ↔ Policy Slot ↔ Job Relation ↔ TOCTOU Manifest*. |
| **Compiler Orchestration & Báo cáo độ phủ SOP** (`ai-compiler`) | Điều phối 7 giai đoạn biên dịch, sinh câu hỏi làm rõ (Requirement Resolution), gắn nhãn độ phủ từng câu SOP (`✅ / ❓ / ⚠️`, 0% bỏ sót âm thầm), vòng tự sửa tối đa 2 lần từ `Issue` của Validator. | Đây là trải nghiệm **Reverse Onboarding** đặc trưng của sản phẩm (DD-01 mục 11.1). |
| **Chấm điểm tất định & Kiểm chứng bằng chứng** (`scoring_policy_evaluate`) | Đối chiếu `evidence_quote` là chuỗi con của `redacted_text` (chuẩn hóa khoảng trắng + Unicode NFC); tính điểm nhóm, knockout, cấp bậc phù hợp và ánh xạ `tier → route`. | Đảm bảo **QS-11 (Determinism)**: điểm số do code quyết định 100%, đổi ngưỡng tính lại tức thì không tốn LLM. |
| **State Machine nghiệp vụ, OR-join & Preview Run** (`runtime_engine`) | Bảng chuyển trạng thái `WORKFLOW_RUNS` / `RUN_ITEMS` / `NODE_EXECUTIONS`, lan truyền `SKIPPED` qua các nhánh không được chọn (dead-path elimination ở OR-join), chế độ `SKIPPED: PREVIEW`. | Gắn chặt với ngữ nghĩa từ chối cấp item (không hủy cả run, QS-07) và chế độ chạy thử an toàn (QS-10). |
| **Multi-step Approval, TOCTOU Manifest & Execution Ledger** (`policy_engine`, `execution_ledger`) | Phân giải `APPROVAL_TASKS` theo `role + relation` của từng `JobRequisition`; giao thức 2 pha `T1 (kiểm tra lại canonical SHA-256 + consume manifest + INSERT ledger) → Call → T2`; `Reconciler` đối soát `UNKNOWN`. | Cần kiểm soát tuyệt đối ranh giới transaction PostgreSQL và partial unique index (`uniq_effective_logical_op`, QS-01, QS-02, QS-08). |
| **Readiness Engine** (`permission_checklist`) | Tổng hợp kết quả Static Validator + trạng thái sống của tenant (hạn token OAuth, tồn tại user đủ điều kiện cho mọi bước duyệt, hạn mức CV/tháng) thành huy hiệu **Xanh / Vàng / Đỏ**. | Liên kết trực tiếp mô hình cấu hình 3 tầng (Pack → Tenant → Job) với trạng thái vận hành. |

---

### 3.2. Nhóm 2 — Tái sử dụng Thư viện / Module Mã nguồn mở (Chạy nội bộ)

| Phân hệ | Module chốt dùng | Thay thế cho cách tự làm | Giá trị mang lại & Quy tắc tích hợp |
| :--- | :--- | :--- | :--- |
| **Bóc tách PDF có cấu trúc** (`cv_ingestion`) | **`Docling`** (IBM, MIT) hoặc **`PyMuPDF4LLM`** (fast-path cho PDF chuẩn) | Đọc text thô bằng `PyMuPDF.get_text()` (dễ trộn chữ giữa 2 cột của CV). | Giữ thứ tự đọc cột/bảng của CV 2 cột; chạy hoàn toàn local trước khi chạm tới LLM. Bọc sau interface `DocumentExtractor`. |
| **Khung che PII & Vault hai chiều** (`pii_redactor`) | **`Microsoft Presidio`** (`presidio-analyzer` + `presidio-anonymizer`) + **Custom VN Recognizers** + **Local VN NER (ONNX)** (`underthesea` / PhoBERT NER) | Tự viết toàn bộ engine quản lý vị trí span chồng lấn, sinh token `[[NAME_1]]` và khôi phục ngược. | Presidio cung cấp khung chuẩn quản lý thực thể, độ tin cậy và phép thế hai chiều; bổ sung regex SĐT/CCCD/MXH Việt Nam và NER chạy CPU nội bộ (**0 byte PII gửi ra ngoài**). |
| **Vận chuyển Job trên PostgreSQL** (`worker`) | **`PgQueuer`** hoặc **`Procrastinate`** (chạy thuần trên PostgreSQL `FOR UPDATE SKIP LOCKED` + `LISTEN/NOTIFY`) | Tự code vòng lặp worker pool, thread heartbeat, tín hiệu dừng an toàn (graceful shutdown) và backoff scheduler từ đầu. | Giữ nguyên quyết định **không dùng Redis** (ADR-004), giảm độ trễ nhận việc xuống mức mili-giây nhờ `LISTEN/NOTIFY`, giảm mạnh rủi ro bug đồng thời (R6). *Lưu ý:* thư viện chỉ làm tầng đánh thức/claim; trạng thái nghiệp vụ vẫn nằm ở `NODE_EXECUTIONS` và `TOOL_EXECUTION_LEDGER`. |
| **ORM, Migration & Schema Validation** | **`SQLAlchemy 2.0` (async)** + **`asyncpg`** + **`Alembic`** + **`Pydantic v2`** + **`jsonschema` / `referencing`** | Viết raw SQL rời rạc và tự quản lý script migration. | Quản lý context `with_tenant()` nhất quán cho RLS (`SET LOCAL app.tenant_id`), kiểm tra kiểu chặt ở biên API. |
| **Độ bền tích hợp & Mật mã** (`integration-gateway`) | **`tenacity`** (retry theo `Retry-After`), **`pybreaker`** (circuit breaker), **`cryptography`** (`AESGCM` cho envelope encryption) | Tự viết vòng lặp `sleep`/retry, bộ đếm lỗi và hàm mã hóa token. | Đúng chuẩn công nghiệp, dễ cấu hình theo từng provider, không tự viết mật mã. |
| **Observability & Che log** | **`structlog`** (kèm processor tự động redact theo danh sách khóa nhạy cảm) + **`opentelemetry-api/sdk`** | Dùng `logging` chuỗi văn bản thông thường. | Log JSON có cấu trúc, gắn `trace_id`/`run_id`, chặn rò rỉ token và PII vào file log (QS-09, SAD 9.6). |
| **Giao diện Graph & Bảng duyệt lô** (`web/`) | **`@xyflow/react`** (React Flow v12) + **`elkjs`** (auto-layout DAG & subgraph `foreach`) + **`@tanstack/react-table`** + **`shadcn/ui`** + **`openapi-typescript`** | Tự tính tọa độ `(x, y)` cho node, tự viết bảng chỉnh sửa hàng loạt và tự gõ lại kiểu TypeScript của API. | Graph IR chỉ lưu ngữ nghĩa không lưu tọa độ nên `elkjs` là mảnh ghép bắt buộc để vẽ đẹp cả graph gốc lẫn bản diff sau khi áp `Graph Patch`. |

---

### 3.3. Nhóm 3 — Dùng Managed API / SDK Ngoài (Có kiểm soát biên giới dữ liệu)

| Năng lực | Dịch vụ / SDK chốt dùng | Phương án dự phòng / Mở rộng | Ràng buộc an toàn & Pháp lý |
| :--- | :--- | :--- | :--- |
| **LLM Biên dịch & Đánh giá CV** (`ai_gateway`) | **`anthropic` Python SDK** (`claude-opus-5-5` cho Compiler, `claude-haiku-5-5` cho Runtime; bật **Structured Outputs**, **Prompt Caching**, **Message Batches API**) | Nâng riêng node `score_cv` lên `claude-sonnet-5-5` nếu tập golden dataset cho thấy Haiku lệch > 1 mức anchor. | **Chỉ nhận `redacted_text`** và template có placeholder. `AiGateway` quét regex SĐT/email lần cuối trước khi phát request HTTP (chốt chặn cứng cho QS-09). |
| **OCR Fallback cho CV ảnh / scan / Canva vỡ font** (`cv_ingestion`) | **Google Cloud Document AI** (hoặc **Azure Document Intelligence**) với cam kết Enterprise DPA (không lưu trữ, không dùng dữ liệu khách hàng để huấn luyện) | **`Tesseract` (`vie` + `eng`)** giữ làm chế độ chạy offline khi phát triển local / môi trường không mở mạng. | Chỉ kích hoạt khi `Docling` trích xuất được < 200 ký tự hợp lệ hoặc phát hiện lỗi bảng mã font. Chạy trong vùng ingestion nội bộ **trước** bước `Presidio`, kết quả thô không lưu log và được đưa ngay vào `pii_redactor`. |
| **Xác thực người dùng & SSO** (`auth`) | **`Authlib`** (Google OIDC + phiên `HttpOnly` gọn cho bản Demo Docker Compose); sẵn sàng cắm **Managed Auth (`Clerk` / `Logto` / `Supabase Auth`)** khi mở SaaS | Self-host `Logto` nếu khách hàng doanh nghiệp yêu cầu dữ liệu tài khoản đặt tại khu vực chỉ định. | Backend không tự viết giao thức OIDC/PKCE; chỉ xác thực token rồi suy ra `(user_id, tenant_id, role)` từ DB nội bộ để gán vào phiên RLS. |
| **Kết nối Email & Lịch** (`adapters`) | **MVP/Demo:** `google-auth-oauthlib` + `google-api-python-client` (Gmail & Google Calendar trực tiếp) | **Sau MVP (mở rộng đa nền tảng):** cắm **`Nango`** (open-source unified OAuth proxy) + **Microsoft Graph API** cho Outlook / Microsoft 365. | Bọc hoàn toàn sau `CapabilityAdapter` (`email.send`, `calendar.freebusy`, `calendar.book`). Thay đổi hoặc thêm Outlook không làm đổi bất kỳ dòng nào của Graph IR hay Policy (hóa giải R12). |

---

## 4. Ranh giới Tin cậy Dữ liệu Cá nhân (PII Trust Boundary)

Sơ đồ dưới đây quy định rõ module/API nào được phép xử lý dữ liệu gốc có PII và module/API nào bị cô lập hoàn toàn khỏi PII:

```mermaid
flowchart LR
  subgraph PII_ZONE["Vùng chứa PII (Kiểm soát theo DPA của Tenant)"]
    CV["File CV gốc<br/>(MinIO / S3)"] --> EXT["DocumentExtractor<br/>(Docling / Cloud OCR có DPA)"]
    EXT --> RED["PiiRedactor<br/>(Presidio + Local VN NER)"]
    RED -->|"Ghi mã hóa AES-GCM"| VAULT[("CANDIDATES.pii_vault<br/>(PostgreSQL + RLS)")]
    VAULT -->|"Điền placeholder nội bộ"| RND["Artifact Renderer<br/>(RenderedEmail v1..vn)"]
    RND -->|"Sau khi verify Manifest Hash"| GMAIL["CapabilityAdapter<br/>(Gmail / Outlook API)"]
  end

  subgraph SAFE_ZONE["Vùng đã khử PII (0 PII — An toàn cho LLM)"]
    RED -->|"Chỉ truyền redacted_text"| GW["Internal AI Gateway<br/>(Regex Guard + Budget + Cache)"]
    GW -->|"Structured Outputs"| ANTH["Anthropic API<br/>(Opus 5.5 / Haiku 5.5)"]
    ANTH -->|"EmailTemplate ({{candidate_name}})"| RND
  end
```

---

## 5. Quy tắc Bọc Phụ thuộc (Anti-Corruption Layer)

Để việc dùng thư viện/API sẵn không khóa chặt kiến trúc về sau, code trong `backend/` bắt buộc tuân thủ 4 quy tắc:

1. **Không rò rỉ kiểu của thư viện ngoài vào `contracts/`:** Graph IR, Policy, Artifact, Manifest và Outbox Event chỉ dùng các kiểu JSON chuẩn đã định nghĩa trong `contracts/`.
2. **Mỗi phụ thuộc ngoài đi qua đúng 1 Port/Protocol Python (`typing.Protocol`):**
   * `DocumentExtractor` (ẩn `Docling` / `Document AI` / `Tesseract`);
   * `PiiRedactor` (ẩn `Presidio` + model NER);
   * `LlmClient` trong `AiGateway` (ẩn `anthropic` SDK);
   * `CapabilityAdapter` (ẩn `google-api-python-client` / `Microsoft Graph`);
   * `AuthProvider` (ẩn `Authlib` / `Clerk` / `Logto`).
3. **Thư viện Queue không nắm quyền phán quyết trạng thái nghiệp vụ:** `PgQueuer`/`Procrastinate` chỉ chịu trách nhiệm đẩy và nhận thông điệp `node_execution_id` / `run_id`. Mọi quyết định chuyển trạng thái, kiểm tra lease và chống gửi trùng đều do transaction trên `NODE_EXECUTIONS`, `APPROVAL_MANIFEST_STATE` và `TOOL_EXECUTION_LEDGER` quyết định.
4. **Dễ dàng chạy kiểm thử không cần mạng (Offline CI):** Tất cả các Port ở mục (2) đều có bản `Fake/Deterministic Adapter` dùng trong unit test và chaos test (Phase 2).

---

## 6. Hệ quả & Đánh đổi

* **Tích cực:**
  * Tiết kiệm ước tính **4–5 tuần nhân công** trong lộ trình 12 tuần, cho phép đội tập trung tối đa vào độ tin cậy của Runtime Ledger, chất lượng Compiler sinh Policy và trải nghiệm Batch Approval.
  * Giảm mạnh xác suất thất bại ở 3 rủi ro kỹ thuật lớn nhất: CV Canva 2 cột (R8), sót PII tiếng Việt (R10) và bug đồng thời ở hàng đợi tự viết (R6).
  * Kiến trúc giữ nguyên tính gọn nhẹ khi demo: `docker-compose up` vẫn chỉ gồm 4 container (`app`, `worker`, `postgres`, `minio`).
* **Đánh đổi cần quản lý:**
  * `Docling` và model NER tiếng Việt (ONNX) làm tăng kích thước Docker image của `worker` thêm khoảng 400–700 MB → khắc phục bằng cách tách multi-stage build và tải sẵn trọng số model vào image lúc build CI.
  * Dùng Cloud Document OCR cho nhánh fallback CV ảnh đòi hỏi bổ sung tên nhà cung cấp hạ tầng Cloud (Google Cloud / Microsoft Azure) vào danh sách **Sub-processor** trong văn bản DPA mà `tenant_admin` xác nhận ở bước 2 của onboarding (SAD mục 5.6 & 9.5).
