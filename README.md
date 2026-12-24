# TÀI LIỆU KIẾN TRÚC HỆ THỐNG (SAD v1.6)

**Tên dự án:** Agentic Workflow Compiler & Integration Platform
**Phiên bản:** 1.6 (Execution-Safe / Policy-as-Data / Privacy-Consistent / Demo & Thesis Ready)
**Mô hình tài liệu:** C4 Model + arc42 (đầy đủ 12 mục, xem bảng ánh xạ)
**Gói nghiệp vụ mẫu (Wedge #1):** HR Recruitment Agent

## Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung chính |
| :--- | :--- | :--- |
| **v1.0** | — | Kiến trúc 6 microservices, ý tưởng Reverse Onboarding, Graph IR và HR Agent. |
| **v1.1** | — | Modular Monolith + Worker (4 deployable), Compiler Pipeline 7 giai đoạn, RLS, 3-Tier Integration. |
| **v1.2** | — | Risk-Hardened: Tool Execution Ledger (`UNKNOWN`), Approval Manifest chống TOCTOU, Transactional Outbox, Expression AST, Observability. |
| **v1.3** | 2026-12-21 | Đủ 12 mục arc42, sơ đồ C4/Sequence/State Machine, Graph IR gốc (`edges`, `foreach`, error handling), Phạm vi Demo, ADR, Quality Scenarios, Risk Register. |
| **v1.4** | 2026-12-21 | Manifest gắn `ledger_id`, partial unique index, Batch Approval, ERD, Graph F1, chỉnh budget, tách phase Frontend, trách nhiệm consent. |
| **v1.5** | 2026-12-21 | **Chặn gửi trùng ngay lúc INSERT** (partial index trên mọi trạng thái hiệu lực). **Artifact có version**: gửi đúng bản đã duyệt. **Phân loại capability** `none/internal/external`. **Từ chối ở cấp item** không hủy cả run. **PII nhất quán**: LLM chỉ thấy văn bản đã che PII, email dùng template có placeholder, audit log chỉ lưu ID. Thêm phạm vi `inputs.*`, tách `parse_cv`/`score_cv`, budget theo item, chiến lược OCR, Auth/RBAC/chủ sở hữu connector, cửa sổ đối soát Gmail, ERD đầy đủ `tenant_id`, Readiness Xanh/Vàng/Đỏ, API contract, tiêu chí hoàn thành demo, lộ trình có frontend chạy song song. Mẫu Graph IR được kiểm tra bằng validator trong CI. |
| **v1.5.1** | 2026-12-21 | **Người dùng mục tiêu:** tách 4 vai trò (người dùng / người duyệt / người mua / người chặn), định nghĩa khách hàng mục tiêu (ICP) và tiêu chí loại trừ, 6 giả định H1–H6 cần kiểm chứng (`research/interview_guide.md`). Thêm **2 cách vào** cho Reverse Onboarding (dán SOP hoặc hội thoại từ base graph). Thêm R11 (doanh nghiệp không có SOP viết sẵn), R12 (chỉ hỗ trợ Gmail). |
| **v1.5.2** | 2026-12-21 | **Đăng ký & onboarding agent** (mục 5.6): danh mục mẫu agent trong Domain Pack (`templates/`, kiểm tra bằng luật T01–T03 trong CI), luồng 8 bước từ đăng ký tới agent chạy được, **chạy thử (preview run)** không gửi gì ra ngoài, onboarding có người hỗ trợ ở MVP, thỏa thuận xử lý dữ liệu (DPA), gói & hạn mức. Thêm 4 bảng vào ERD, sequence (4), API onboarding, QS-06/QS-10, R13. Capability có thêm `connector_provider`. |
| **v1.5.3** | 2026-12-21 | **Chốt model (ADR-008):** Claude Opus 5.5 cho Compiler (ít lần gọi, cần hiểu nghiệp vụ), Claude Haiku 5.5 cho runtime (`parse_cv`, `score_cv`, `draft_email`). Bỏ `temperature` (model mới không nhận tham số này), thay bằng `effort`. Danh sách model được phép nằm trong `contracts/core/pack.json`, validator (V08) chặn graph dùng model khác. Hạ mục tiêu chi phí xuống < 0.01 USD/CV và cập nhật budget. |
| **v1.6** | 2026-12-21 | **Tùy biến quy trình theo doanh nghiệp** (thiết kế chi tiết: [DD-01](docs/design/DD-01_tuy_bien_quy_trinh.md)). Graph IR v1.6: node `switch` (kiểm tra phủ đủ nhánh), `human_approval` tách `decision`/`content` và trỏ tới `policy_slot`, nhánh `rejected`/`timed_out`, phạm vi ref `job.*`, V06 dùng dominator (OR-join). **Scoring Policy** thay Rubric (thang mức + anchor, nhóm, knockout, cấp bậc, tier → route). **Approval Policy** + 4 preset (HR tự quyết / HM chọn, HR gửi / HM duyệt email / thêm trưởng phòng cho senior). Role `hiring_manager`. Job Requisition là đơn vị cấu hình. **Graph patch** để tenant sửa graph mà vẫn nâng cấp được mẫu. Luật mới S01–S06, A01–A04, J01–J03, G01–G05. ADR-011–013, QS-11–16. |
| **v1.6.1** | 2026-12-24 | **Hợp nhất ERD v1.6, hoàn tất Contracts Phase 0 & chốt ADR-014 (Build vs. Reuse):** hợp nhất ERD mục 5.3 và DD-01 mục 15 thành một mô hình dữ liệu duy nhất (`WORKFLOWS` gộp `TENANT_WORKFLOWS`, `APPROVAL_TASKS` thay `APPROVAL_CHECKPOINTS`, khóa chính tổ hợp cho `ARTIFACTS`). Bổ sung JSON Schema và luật validator cho `approval/artifact`, `approval/manifest` (`M01–M03`), `run/config_snapshot` (`C01–C02`), `events/*` (`E01–E02`). Chốt ma trận Tự xây vs. Tái sử dụng thư viện/API ([ADR-014](docs/design/ADR-014_build_vs_reuse.md)). |

### Ánh xạ mục tài liệu ↔ arc42

| arc42 | Mục trong tài liệu |
| :--- | :--- |
| §1 Introduction & Goals | 1 |
| §2 Constraints | 2 |
| §3 Context & Scope | 3 |
| §4 Solution Strategy | 4 |
| §5 Building Block View | 5 |
| §6 Runtime View | 7 |
| §7 Deployment View | 8 |
| §8 Crosscutting Concepts | 9 (và 6: đặc tả Graph IR) |
| §9 Architecture Decisions | 10 |
| §10 Quality Requirements | 11 |
| §11 Risks & Technical Debt | 12 |
| §12 Glossary | 15 |
| *(bổ sung)* | 13 Phạm vi Demo · 14 Lộ trình · Phụ lục A: API Contract |

---

## 1. Giới thiệu & Mục tiêu (arc42 §1)

### 1.1. Tầm nhìn sản phẩm
Xây dựng nền tảng cho phép doanh nghiệp chuyển đổi mô tả quy trình nghiệp vụ (ngôn ngữ tự nhiên / tài liệu SOP) thành một **AI Agent Workflow** thực thi an toàn trên các hệ thống sẵn có (Email, Calendar, ATS/ERP nội bộ).

Điểm khác biệt cốt lõi là **Reverse Onboarding**: hệ thống tự biên dịch SOP thành **Graph IR**, tự phát hiện **công cụ/quyền OAuth, dữ liệu cấu hình và chính sách nghiệp vụ còn thiếu**, hiển thị **Readiness Badge** và yêu cầu người dùng hoàn thiện trước khi cho phép thực thi.

Có **hai cách vào** (vì nhiều doanh nghiệp không có quy trình viết sẵn, R11):
* **(a) Dán SOP:** người dùng đưa văn bản quy trình có sẵn.
* **(b) Hội thoại từ mẫu:** bắt đầu từ **base graph** của Domain Pack (ví dụ "Sàng lọc CV & mời phỏng vấn"); hệ thống hỏi lần lượt các câu như *"Bạn lọc CV theo tiêu chí gì? Ai duyệt email? Gửi từ hộp thư nào?"*, rồi điền vào graph. Cả hai đều đi qua cùng một pipeline (Requirement Resolution → Static Validation).

### 1.2. Mục tiêu chất lượng (Quality Goals)
1. **Đơn giản hóa vận hành ở MVP, mở rộng đa nghiệp vụ:** **Modular Monolith + Worker** (4 khối logic, gộp thành 2 tiến trình ở Demo profile). Mỗi nghiệp vụ (HR, Sales, CSKH...) được đóng gói thành **Domain Pack**.
2. **An toàn thực thi (Safety & Approval Integrity):** Mọi capability có `side_effect = external` bắt buộc đi qua Policy Engine và Approval Manifest bất biến, gắn với **đúng version artifact đã duyệt**. Approval được kiểm tra lại **ngay tại thời điểm thực thi** để chống TOCTOU. Có **Batch Approval** để duyệt nhanh mà vẫn giữ hash riêng cho từng email.
3. **Tính xác định (Determinism):** Quy tắc cứng (điểm, tier, route theo Scoring Policy, rẽ nhánh) chạy bằng **Expression AST** và hàm hậu xử lý tất định. LLM chỉ đánh giá từng tiêu chí, **bắt buộc kèm bằng chứng**; LLM không quyết định điểm cuối cùng.
4. **Tính đúng đắn khi gặp lỗi (Fault Tolerance & Reconciliation):** Không tuyên bố *exactly-once* với API bên ngoài. Dùng **at-least-once + idempotent execution + Tool Execution Ledger + reconciliation**. Mỗi thao tác logic chỉ có tối đa **một** lần thực thi đang hiệu lực, do DB đảm bảo.
5. **Độ chính xác biên dịch (Compilation Fidelity):** Graph IR phải phản ánh đúng ngữ nghĩa SOP. Chỗ nào mơ hồ thì hỏi lại, không tự đoán. Đo bằng golden dataset (30 SOP ở cuối Phase 1, 50 ở Demo, ≥150 ở Roadmap).
6. **Bảo vệ dữ liệu cá nhân (Privacy by Design):** LLM chỉ nhận văn bản **đã che PII**. PII thật chỉ được điền vào ở bước render nội bộ, và có thể xóa theo yêu cầu của ứng viên.

### 1.3. Stakeholders

Bốn vai trò phía khách hàng **không phải cùng một người**, nên mỗi vai trò cần một thông điệp riêng:

| Vai trò | Là ai | Kỳ vọng chính | Role trong hệ thống |
| :--- | :--- | :--- | :--- |
| **Người dùng hằng ngày** | Chuyên viên tuyển dụng (recruiter) | Bớt việc đọc CV và gửi mail; dễ dùng; thấy được bằng chứng khi AI đánh giá | `workflow_editor` |
| **Người duyệt / thiết lập quy trình** | Trưởng nhóm tuyển dụng / HR Manager | Kiểm soát chất lượng, duyệt hàng loạt nhanh, không gửi nhầm hoặc gửi trùng, có báo cáo | `hr_manager` |
| **Người quyết định mua** | Giám đốc nhân sự / CEO (doanh nghiệp vừa) | Tiết kiệm được bao nhiêu giờ và tiền; không có rủi ro pháp lý | — |
| **Người có thể chặn** | IT / bảo mật | Quyền truy cập Gmail, dữ liệu đi đâu, ai xem được CV, có audit log | `tenant_admin` |

Các bên liên quan khác:

| Stakeholder | Kỳ vọng chính |
| :--- | :--- |
| **Ứng viên** (gián tiếp, chủ thể dữ liệu) | Dữ liệu cá nhân được bảo vệ, được đánh giá công bằng và minh bạch, có quyền yêu cầu xóa |
| **Hội đồng / Nhà đầu tư** | Kiến trúc khả thi, nhất quán, an toàn khi gặp lỗi, chi phí hợp lý, mở rộng được |

**Thông điệp:** recruiter cần nghe "bớt việc"; HR Manager và IT cần nghe "an toàn, có duyệt, có audit"; người mua cần nghe "tiết kiệm X giờ/tháng".

### 1.4. Chỉ số thành công (Success Metrics)

| Chỉ số | Mục tiêu MVP |
| :--- | :--- |
| Thời gian sàng lọc 100 CV (kể cả thời gian duyệt) | Từ ~10 giờ thủ công xuống < 30 phút |
| Tỷ lệ SOP biên dịch chạy được sau ≤ 3 câu hỏi làm rõ | ≥ 80% |
| Số lần gửi trùng / gửi sai sau approval | 0 |
| Chi phí LLM trung bình mỗi CV | < 0.01 USD (Claude Haiku 5.5, ADR-008) |

### 1.5. Khách hàng mục tiêu (ICP) & giả định cần kiểm chứng

**Khách hàng mục tiêu chính cho MVP:** doanh nghiệp **tuyển nhiều vị trí văn phòng** (ngân hàng, bảo hiểm, BPO, outsource IT, chuỗi giáo dục):
* quy mô 100–1000 nhân sự;
* tuyển từ 20 vị trí/tháng, nhận từ 300 CV/tháng trở lên, CV dạng file/email;
* đội tuyển dụng 2–10 người;
* **dùng Google Workspace**;
* chưa có ATS tích hợp AI, hoặc ATS chỉ dùng để lưu trữ.

**Phân khúc thay thế, kiểm chứng song song:** **công ty cung ứng nhân sự / headhunter** (5–50 người). Lý do: khối lượng CV rất lớn, CV gắn trực tiếp với doanh thu, và mỗi khách hàng của họ có một quy trình riêng, khớp đúng với ý tưởng "quy trình → workflow".

**Loại trừ ở MVP:**

| Đặc điểm | Lý do |
| :--- | :--- |
| Chỉ dùng Outlook / Microsoft 365 | MVP chỉ có adapter Gmail (R12) |
| Tuyển dưới 10 vị trí/tháng | Mức độ đau thấp, Excel + email là đủ |
| Ứng viên nộp chủ yếu qua Zalo, điện thoại, form giấy (lao động phổ thông) | Không có CV dạng file để xử lý |
| Tập đoàn lớn cần SSO, on-prem, quy trình mua dài | Ngoài khả năng của đội ở giai đoạn này |

**Giả định cần kiểm chứng** qua 10–20 cuộc phỏng vấn (kịch bản và quy tắc ra quyết định: [`research/interview_guide.md`](research/interview_guide.md)):

| # | Giả định | Nếu sai thì |
| :--- | :--- | :--- |
| H1 | Sàng lọc CV là việc tốn thời gian nhất của recruiter | Đổi điểm vào sang bước đau hơn |
| H2 | Nhận ≥ 300 CV/tháng qua email hoặc file | Chuyển phân khúc sang agency |
| H3 | Dùng Gmail / Google Workspace | Làm adapter Outlook sớm (R12) |
| H4 | Quy trình mô tả được thành các bước + tiêu chí | Cách vào chính là hội thoại từ mẫu (R11) |
| H5 | Họ lo AI gửi sai / chấm sai; có bước duyệt thì yên tâm | Pitch nhấn vào tốc độ thay vì an toàn |
| H6 | Sẵn sàng trả tiền / dùng thử | Xem lại phân khúc **trước** Phase 2 |

---

## 2. Ràng buộc (arc42 §2)

| Loại | Ràng buộc |
| :--- | :--- |
| **Kỹ thuật** | PostgreSQL ≥ 15 (RLS, queue, `pgvector` ở Roadmap). LLM qua API, không tự host model ở MVP. **Chốt 1 provider (Anthropic) với 2 model pinned** (ADR-008): Claude Opus 5.5 cho Compiler, Claude Haiku 5.5 cho runtime, để tính được chi phí và tái lập kết quả. |
| **Tích hợp** | Gmail restricted scopes cần Google OAuth verification + CASA khi lên production. MVP/demo dùng chế độ *Testing* (tối đa 100 test user; refresh token hết hạn sau 7 ngày, phải kết nối lại trước buổi demo). |
| **Pháp lý** | Nghị định 13/2023/NĐ-CP và Luật Bảo vệ dữ liệu cá nhân (cần kiểm tra văn bản và hiệu lực chính thức tại thời điểm triển khai). |
| **Tổ chức** | Đội phát triển 2–3 người; demo trong khoảng 11–13 tuần. |
| **Ngôn ngữ** | SOP, CV và giao diện tiếng Việt là ưu tiên số một. |

---

## 3. Ngữ cảnh & Phạm vi Hệ thống (arc42 §3 — C4 Level 1)

### 3.1. Sơ đồ System Context

```mermaid
flowchart LR
  HR[HR User] -->|HTTPS| P[Agentic Workflow Platform]
  IT[IT / Admin] -->|HTTPS| P
  HM[Hiring Manager] -->|Email / Form| P
  C[Ứng viên] -.->|CV qua Email / Upload| P
  P -->|OAuth 2.0 / REST| G[Gmail / Google Calendar]
  P -->|REST / MCP| ATS[ATS / ERP nội bộ]
  P -->|HTTPS API - văn bản đã che PII| LLM[LLM Provider]
```

### 3.2. Các tác nhân & Hệ thống ngoài

| Tác nhân / Hệ thống ngoài | Vai trò | Giao tiếp |
| :--- | :--- | :--- |
| **HR / Business User** | Nhập SOP, trả lời câu hỏi làm rõ, kết nối OAuth, duyệt email (đơn lẻ hoặc **Batch Approval**). | Web Studio (HTTPS) |
| **IT / Admin** | Quản lý user/role, connector, adapter/MCP nội bộ, xử lý thao tác `UNKNOWN`. | Web Studio; VS Code Ext. *(Future Work)* |
| **Hiring Manager / Interviewer** | Gửi yêu cầu tuyển dụng, tiêu chí và lịch trống. | Email / Form / Calendar |
| **Ứng viên (chủ thể dữ liệu)** | Nộp CV qua email hoặc form upload; có quyền yêu cầu xóa dữ liệu. | Email / Upload PDF |
| **External Systems (3-Tier)** | Gmail/Outlook, Google/Outlook Calendar, Facebook, TopCV, ATS/ERP nội bộ. | OAuth 2.0 / REST / MCP / Assisted Draft |
| **LLM Provider** | Biên dịch SOP → Graph IR, trích xuất và đánh giá CV (đã che PII), soạn template email. | Internal AI Gateway (pin model version; Anthropic API) |

### 3.3. Nguồn CV & Phạm vi tích hợp thực tế
TopCV và Facebook là nguồn CV chính ở Việt Nam nhưng không có API công khai cho bên thứ ba, nên thuộc **Tier 3**.
* **In scope (MVP):** **upload thủ công** (dùng cho demo) hoặc **hộp thư Gmail nhận CV** (ứng viên gửi trực tiếp, hoặc TopCV/VietnamWorks forward về).
* **Out of scope (Roadmap):** tích hợp API trực tiếp TopCV/VietnamWorks/Facebook.

---

## 4. Chiến lược Kiến trúc & Technology Stack (arc42 §4)

### 4.1. Định hướng cốt lõi
1. **Modular Monolith + Worker:** ranh giới module theo bounded context, tránh chi phí vận hành của microservices ở MVP.
2. **PostgreSQL làm trung tâm hạ tầng:** dữ liệu quan hệ, RLS multi-tenant, queue (`FOR UPDATE SKIP LOCKED`), Transactional Outbox, Ledger. Không dùng Redis ở MVP.
3. **Graph IR làm trung tâm:** SOP được biên dịch về định dạng trung gian có kiểu chặt, độc lập với LLM và với runtime.
4. **Contract-first:** JSON Schema của Graph IR, Capability và kiểu dữ liệu nằm trong `contracts/`, tách **`contracts/core/`** (dùng chung mọi nghiệp vụ) và **`contracts/domain_packs/<pack>/`** (riêng từng nghiệp vụ, ví dụ `hr`). Mọi file mẫu (kể cả mẫu ở mục 6.1) **phải qua Static Validator (`backend/validator`) trong CI**; test còn kiểm tra mẫu trong README giống hệt file trong `contracts/`. Mẫu agent trong danh mục (`contracts/domain_packs/<pack>/templates/`, mục 5.6) cũng phải qua validator.

### 4.2. Technology Stack (chi tiết phân định Tự xây vs. Dùng sẵn: [ADR-014](docs/design/ADR-014_build_vs_reuse.md))

| Lớp | Công nghệ chốt dùng | Phân định ([ADR-014](docs/design/ADR-014_build_vs_reuse.md)) & Ghi chú |
| :--- | :--- | :--- |
| **Frontend (Web Studio)** | Next.js (TypeScript) + Tailwind/`shadcn/ui` + `@xyflow/react` + **`elkjs`** + **`@tanstack/react-table`** + `openapi-typescript` | *Module mở:* `elkjs` tự động dàn trang DAG & subgraph `foreach` (do Graph IR không lưu tọa độ); TanStack Table cho bảng Batch Approval |
| **Backend API & ORM** | Python (FastAPI + Pydantic v2 + SQLAlchemy 2.0 async + `asyncpg` + Alembic) | *Tự xây lõi:* Static Validator (`V/S/A/J/G/T/M/C/E`), Readiness Engine, Policy/Manifest/Ledger Engine |
| **Auth & SSO** | `Authlib` (Google OIDC + `HttpOnly` session cho Demo); sẵn sàng cắm `Clerk` / `Logto` (SaaS/Enterprise) | *Module/Dịch vụ sẵn:* không tự viết OIDC/PKCE hay xoay vòng mật khẩu; map token sang `(user_id, tenant_id, role)` cho RLS |
| **Execution Worker & Queue** | Python (`asyncio`) + **`PgQueuer` / `Procrastinate`** trên PostgreSQL (`SKIP LOCKED` + `LISTEN/NOTIFY`) | *Module mở + Lõi tự xây:* thư viện lo đánh thức worker & quản lý pool; State Machine, OR-join và Ledger `T1→Call→T2` tự xây 100% |
| **CV Ingestion & Che PII** | **`Docling`** (PDF 2 cột) → **Cloud Document AI** (OCR fallback có DPA; `Tesseract` offline) → **`Microsoft Presidio`** + Local VN NER (ONNX) | *Module mở + API có DPA:* giữ bố cục CV Canva/2 cột; Presidio + NER chạy CPU nội bộ (0 byte PII gửi tới LLM — xem mục 6.6) |
| **Database & Storage** | PostgreSQL ≥ 15 (RLS, `JSONB`, Ledger, Outbox, Queue) · MinIO (demo) / S3 (prod) | Không dùng Redis/Kafka ở MVP |
| **Tích hợp & Secret** | `google-api-python-client` + **`tenacity`** + **`pybreaker`** + **`cryptography`** (`AESGCM`); mở rộng đa provider qua `Nango` + MS Graph | Envelope encryption (demo) / KMS-Vault (prod); bọc sau `CapabilityAdapter` để thêm Outlook không sửa lõi (R12) |
| **LLM** | **`anthropic` Python SDK** qua `AiGateway`: **Claude Opus 5.5** (`claude-opus-5-5`) cho Compiler, **Claude Haiku 5.5** (`claude-haiku-5-5`) cho runtime | Structured outputs; `effort` thay `temperature`; Prompt Caching; Message Batches API (-50%); chốt chặn regex 0 PII tại `AiGateway` |
| **Observability** | **`structlog`** (JSON + processor tự động redact PII/token) + `opentelemetry-api/sdk` | Prometheus/Grafana đầy đủ ở Phase 6 |

---

## 5. Building Block View (arc42 §5 — C4 Level 2 & ERD)

### 5.1. Sơ đồ Container

```mermaid
flowchart TB
  Web[Web Studio<br/>Next.js + React Flow] -->|HTTPS REST| API[platform-api]
  API -->|Enqueue compile job| DB
  API -->|OAuth connect / connector status| GW[integration-gateway]
  API -->|Upload SOP / CV| S3[(MinIO / S3)]
  API -->|SQL + RLS| DB[(PostgreSQL >= 15<br/>Data, Queue, Outbox, Ledger)]

  COMP[ai-compiler] -->|Claim compile job| DB
  COMP -->|Lookup| REG[capability_registry<br/>trong domain_packs]
  COMP -->|HTTPS| LLM[LLM Provider]

  WRK[execution-worker<br/>+ Outbox Publisher] -->|Claim job / SKIP LOCKED| DB
  WRK -->|Call capability| GW
  WRK -->|HTTPS - đã che PII| LLM
  GW -->|Secrets| KMS[(KMS / Vault)]
  GW -->|OAuth / REST| GMAIL[Gmail / Google Calendar]
  GW -->|Read CV| S3
```

### 5.2. Các khối Deployable & Module

| Khối | Module (Bounded Context) | Trách nhiệm chính |
| :--- | :--- | :--- |
| **1. `platform-api`** | `auth`, `workspace`, `domain_packs` (gồm `capability_registry`), `workflows`, `permission_checklist`, `candidates`, `artifacts`, `outbox` | Multi-tenant, RBAC, `workflow_versions` bất biến, Readiness Badge, quản lý ứng viên/consent, artifact có version, ghi `outbox_events`. |
| **2. `ai-compiler`** | `sop_parser`, `requirement_resolver`, `graph_compiler`, `static_validator` | Pipeline 7 giai đoạn chạy bất đồng bộ, hỏi lại chỗ mơ hồ, dry-run, sinh Graph IR strict schema. |
| **3. `execution-worker`** | `cv_ingestion`, `pii_redactor`, `runtime_engine`, `state_machine`, `checkpoint_manager`, `policy_engine`, `execution_ledger`, `reconciler`, `outbox_publisher` | Trích text/OCR, che PII, thực thi Graph IR bền vững, kiểm tra Policy và Manifest, quản lý Ledger, đối soát, Execution Budget, Outbox Publisher. |
| **4. `integration-gateway`** | `oauth_manager`, `capability_router`, `adapters`, `notification_dispatcher` | Vòng đời OAuth token, ánh xạ Capability sang Adapter (versioning, timeout, circuit breaker, bulkhead), điền PII khi render, gửi thông báo. |

**Deployment Profile cho Demo:** 2 tiến trình: `app` (`platform-api` + `ai-compiler` + `integration-gateway`) và `worker` (`execution-worker` + `outbox_publisher`). Ranh giới module giữ ở mức package/namespace.

### 5.3. Mô hình Dữ liệu Cốt lõi — ERD Hợp nhất (v1.6)

Mọi bảng nghiệp vụ và bảng kỹ thuật gắn với dữ liệu khách hàng đều có cột `tenant_id` và bật `ENABLE ROW LEVEL SECURITY` + `FORCE ROW LEVEL SECURITY` (mục 9.1). Mô hình dưới đây đã **hợp nhất hoàn toàn** kiến trúc lõi và thiết kế tùy biến quy trình ([DD-01](docs/design/DD-01_tuy_bien_quy_trinh.md)):

* **Gộp `TENANT_WORKFLOWS` vào `WORKFLOWS`:** bản nháp workflow của tenant lưu trực tiếp `base_template_id`, `base_version`, `patches` và `draft_resolved_graph`; khi publish sẽ đóng băng thành một dòng bất biến trong `WORKFLOW_VERSIONS`.
* **Thay `APPROVAL_CHECKPOINTS` đơn bước bằng `APPROVAL_TASKS` + `APPROVAL_TASK_ASSIGNEES`:** hỗ trợ cả duyệt quyết định (`decision`) và duyệt nội dung (`content`) nhiều bước tuần tự, gom lô qua `batch_id`, `quorum` và `escalate`.
* **Khóa chính tổ hợp cho `ARTIFACTS`:** `(tenant_id, artifact_id, version)` để lưu bất biến mọi phiên bản `v1..vn` của cùng một `artifact_id` khi HR chỉnh sửa nội dung trong Batch Approval.

```mermaid
erDiagram
  TENANTS ||--|| TENANT_SETTINGS : configures
  TENANTS ||--o{ USERS : has
  TENANTS ||--o{ USER_INVITATIONS : invites
  TENANTS ||--o{ CONNECTORS : configures
  TENANTS ||--o{ DEPARTMENTS : organizes
  DEPARTMENTS ||--o{ JOB_REQUISITIONS : owns
  TENANTS ||--o{ SCORING_POLICIES : defines
  TENANTS ||--o{ APPROVAL_POLICIES : defines
  SCORING_POLICIES ||--o{ JOB_REQUISITIONS : "pinned by"
  JOB_REQUISITIONS ||--o{ JOB_MEMBERS : assigns
  USERS ||--o{ JOB_MEMBERS : participates
  JOB_REQUISITIONS ||--o{ JOB_POLICY_BINDINGS : binds
  APPROVAL_POLICIES ||--o{ JOB_POLICY_BINDINGS : "bound to slot"

  TENANTS ||--o{ INSTALLED_AGENTS : installs
  INSTALLED_AGENTS ||--o{ ONBOARDING_ANSWERS : collects
  INSTALLED_AGENTS ||--|| WORKFLOWS : "materializes as"
  TENANTS ||--o{ WORKFLOWS : owns
  WORKFLOWS ||--o{ COMPILER_RUNS : compiles
  WORKFLOWS ||--o{ WORKFLOW_VERSIONS : freezes
  COMPILER_RUNS ||--o| WORKFLOW_VERSIONS : produces
  WORKFLOWS ||--o{ JOB_REQUISITIONS : "used by"

  TENANTS ||--o{ CANDIDATES : stores
  WORKFLOW_VERSIONS ||--o{ WORKFLOW_RUNS : executes
  JOB_REQUISITIONS ||--o{ WORKFLOW_RUNS : contextualizes
  WORKFLOW_RUNS ||--o{ RUN_ITEMS : splits
  CANDIDATES ||--o{ RUN_ITEMS : "item of"
  WORKFLOW_RUNS ||--o{ NODE_EXECUTIONS : contains
  RUN_ITEMS ||--o{ NODE_EXECUTIONS : scopes

  NODE_EXECUTIONS ||--o{ ARTIFACTS : renders
  RUN_ITEMS ||--o{ APPROVAL_TASKS : gates
  ARTIFACTS ||--o{ APPROVAL_TASKS : "reviewed version"
  APPROVAL_TASKS ||--o{ APPROVAL_TASK_ASSIGNEES : "resolved to"
  ARTIFACTS ||--o{ APPROVAL_MANIFESTS : "frozen version"
  APPROVAL_MANIFESTS ||--|| APPROVAL_MANIFEST_STATE : tracks
  NODE_EXECUTIONS ||--o{ TOOL_EXECUTION_LEDGER : records
  APPROVAL_MANIFESTS ||--o| TOOL_EXECUTION_LEDGER : authorizes

  TENANTS ||--o{ OUTBOX_EVENTS : emits
  TENANTS ||--o{ OUTBOX_DEAD_LETTERS : quarantines
  TENANTS ||--o{ PROCESSED_EVENTS : deduplicates
  TENANTS ||--o{ AUDIT_LOGS : records

  TENANTS {
    uuid id PK
    string name
    string slug UK
    string status
    timestamp created_at
  }
  TENANT_SETTINGS {
    uuid tenant_id PK,FK
    string company_name
    jsonb allowed_link_domains
    int retention_months
    string plan
    int monthly_cv_quota
    string dpa_version
    uuid dpa_accepted_by
    timestamp dpa_accepted_at
    string default_approval_preset
    string default_tier_preset
    jsonb extra
  }
  USERS {
    uuid id PK
    uuid tenant_id FK
    string email
    string role
    string external_auth_id
    string status
    timestamp created_at
  }
  USER_INVITATIONS {
    uuid id PK
    uuid tenant_id FK
    string email
    string role
    string token_hash
    timestamp expires_at
    timestamp accepted_at
  }
  CONNECTORS {
    uuid id PK
    uuid tenant_id FK
    string provider
    string owner_type
    uuid owner_user_id
    string scopes
    string encrypted_token_blob
    string encrypted_dek
    string status
    timestamp token_expires_at
  }
  INSTALLED_AGENTS {
    uuid id PK
    uuid tenant_id FK
    string template_id
    string template_version
    uuid workflow_id FK
    string status
    timestamp installed_at
  }
  ONBOARDING_ANSWERS {
    uuid id PK
    uuid tenant_id FK
    uuid installed_agent_id FK
    string parameter_id
    jsonb value
    uuid answered_by
    timestamp answered_at
  }
  DEPARTMENTS {
    uuid id PK
    uuid tenant_id FK
    string name
    uuid head_user_id FK
  }
  SCORING_POLICIES {
    uuid tenant_id PK,FK
    string policy_id PK
    int version PK
    string title
    jsonb body
    string status
  }
  APPROVAL_POLICIES {
    uuid tenant_id PK,FK
    string policy_id PK
    int version PK
    string purpose
    string title
    jsonb body
    string status
  }
  JOB_REQUISITIONS {
    uuid id PK
    uuid tenant_id FK
    uuid department_id FK
    uuid workflow_id FK
    string title
    uuid hiring_manager_id FK
    string scoring_policy_id
    int scoring_policy_version
    string approval_preset
    jsonb open_levels
    int headcount
    jsonb email_templates
    string status
  }
  JOB_MEMBERS {
    uuid job_id PK,FK
    uuid user_id PK,FK
    string relation PK
    uuid tenant_id FK
  }
  JOB_POLICY_BINDINGS {
    uuid job_id PK,FK
    string policy_slot PK
    uuid tenant_id FK
    string approval_policy_id
    int approval_policy_version
  }
  WORKFLOWS {
    uuid id PK
    uuid tenant_id FK
    string pack
    string name
    string base_template_id
    string base_version
    jsonb patches
    jsonb draft_resolved_graph
    string draft_resolved_hash
    uuid active_version_id
    string status
  }
  COMPILER_RUNS {
    uuid id PK
    uuid tenant_id FK
    uuid workflow_id FK
    string target_kind
    string model_id
    string prompt_version
    string input_hash
    jsonb coverage_report
    string status
  }
  WORKFLOW_VERSIONS {
    uuid id PK
    uuid tenant_id FK
    uuid workflow_id FK
    int workflow_version
    string schema_version
    string base_template_id
    string base_version
    jsonb patches
    jsonb graph_ir
    string resolved_hash
    uuid published_by
    timestamp published_at
  }
  CANDIDATES {
    uuid id PK
    uuid tenant_id FK
    uuid job_id FK
    jsonb pii_vault
    string cv_object_key
    string redacted_text
    bool ocr_used
    bool needs_review
    timestamp consent_recorded_at
    string consent_source
    bool manual_review_only
    string screening_status
    string reason_code
    timestamp erased_at
  }
  WORKFLOW_RUNS {
    uuid id PK
    uuid tenant_id FK
    uuid workflow_version_id FK
    uuid job_id FK
    string mode
    jsonb inputs
    jsonb config_snapshot
    string status
    string status_reason
    jsonb budget_limit
    jsonb budget_usage
    timestamp started_at
    timestamp completed_at
  }
  RUN_ITEMS {
    uuid id PK
    uuid tenant_id FK
    uuid run_id FK
    int item_index
    uuid candidate_id FK
    jsonb screening_result
    string screening_result_hash
    string tier
    string route
    string recommended_level
    string status
  }
  NODE_EXECUTIONS {
    uuid id PK
    uuid tenant_id FK
    uuid run_id FK
    uuid run_item_id FK
    string node_id
    int item_index
    string status
    int attempt
    jsonb output
    string error_code
    timestamp lease_expires_at
  }
  ARTIFACTS {
    uuid tenant_id PK,FK
    uuid artifact_id PK
    int version PK
    uuid run_id FK
    uuid node_execution_id FK
    string artifact_type
    jsonb content
    string content_hash
    jsonb untrusted_fields
    string created_by
    timestamp created_at
  }
  APPROVAL_TASKS {
    uuid id PK
    uuid tenant_id FK
    uuid batch_id
    uuid run_id FK
    uuid run_item_id FK
    uuid job_id FK
    string node_id
    string policy_slot
    string step_id
    string purpose
    string mode
    int min_approvals
    string policy_ref
    string subject_hash
    uuid artifact_id
    int artifact_version
    bool editable
    int escalation_count
    string status
    timestamp due_at
    uuid decided_by
    timestamp decided_at
    string comment
  }
  APPROVAL_TASK_ASSIGNEES {
    uuid task_id PK,FK
    uuid user_id PK,FK
    uuid tenant_id FK
    string source
    string decision
    timestamp decided_at
  }
  APPROVAL_MANIFESTS {
    uuid manifest_id PK
    uuid tenant_id FK
    uuid batch_id
    uuid run_id FK
    uuid workflow_version_id FK
    string node_id
    int item_index
    string capability
    string capability_version
    uuid connector_id
    uuid artifact_id
    int artifact_version
    string artifact_hash
    string approval_policy_id
    int approval_policy_version
    jsonb approval_task_ids
    jsonb approver_ids
    timestamp approved_at
    timestamp expires_at
    string manifest_hash
  }
  APPROVAL_MANIFEST_STATE {
    uuid manifest_id PK,FK
    uuid tenant_id FK
    string status
    uuid consumed_by_ledger_id
    timestamp consumed_at
  }
  TOOL_EXECUTION_LEDGER {
    uuid id PK
    uuid tenant_id FK
    uuid run_id FK
    uuid node_execution_id FK
    string node_id
    int item_index
    string logical_operation_id
    uuid manifest_id FK
    string idempotency_key UK
    string status
    int dispatch_count
    string external_reference_id
    timestamp last_dispatched_at
  }
  OUTBOX_EVENTS {
    uuid event_id PK
    uuid tenant_id FK
    string aggregate_type
    string aggregate_id
    string event_type
    jsonb payload
    int retry_count
    timestamp created_at
    timestamp published_at
  }
  OUTBOX_DEAD_LETTERS {
    uuid event_id PK
    uuid tenant_id FK
    string event_type
    jsonb payload
    string last_error
    timestamp failed_at
  }
  PROCESSED_EVENTS {
    string consumer PK
    uuid event_id PK
    uuid tenant_id FK
    timestamp processed_at
  }
  AUDIT_LOGS {
    bigint seq PK
    uuid tenant_id FK
    uuid actor_id
    string action
    string subject_type
    uuid subject_id
    jsonb details_no_pii
    string prev_hash
    string row_hash
    timestamp created_at
  }
```

Các JSONB có cấu trúc trọng yếu trong ERD đều có JSON Schema kiểm chứng tĩnh trong `contracts/core/`: `WORKFLOW_VERSIONS.graph_ir` (`graph_ir/graph.schema.json`), `WORKFLOWS.patches` (`graph_ir/graph_patch.schema.json`), `SCORING_POLICIES.body` (`policy/scoring_policy.schema.json`), `APPROVAL_POLICIES.body` (`policy/approval_policy.schema.json`), `WORKFLOW_RUNS.config_snapshot` (`run/config_snapshot.schema.json`), `ARTIFACTS` (`approval/artifact.schema.json`), `APPROVAL_MANIFESTS` (`approval/manifest.schema.json`) và `OUTBOX_EVENTS` (`events/*.schema.json`).

### 5.4. Xác thực, Phân quyền & Chủ sở hữu Connector

* **Xác thực:** Google OIDC (SSO) hoặc email + mật khẩu (argon2id). Session dùng access token ngắn hạn (15 phút) + refresh token xoay vòng, lưu ở cookie `HttpOnly`.
* **Role (RBAC theo tenant):**

| Role | Quyền chính |
| :--- | :--- |
| `tenant_admin` | Quản lý user, role, connector, chính sách tenant, miễn trừ consent (có audit) |
| `workflow_editor` | Tạo/biên dịch/publish workflow, chạy run |
| `hr_manager` | Duyệt / từ chối / sửa artifact trong checkpoint |
| `operator` | Xem và xử lý thao tác `UNKNOWN`, resume run bị `PAUSED` |
| `hiring_manager` | Xem ứng viên và duyệt task **chỉ trong các vị trí mình là HM** (quyền = role + relation, DD-01 mục 9) |
| `viewer` | Chỉ xem |

* **Chủ sở hữu connector:** khuyến nghị **connector của tenant** gắn với hộp thư dùng chung (ví dụ `tuyendung@company.vn`), `owner_type = tenant`. Connector cá nhân (`owner_type = user`) sẽ chuyển `DISCONNECTED` khi user bị vô hiệu hóa, và mọi node dùng connector đó chuyển Readiness **Đỏ**.
* **Trigger Gmail:** demo dùng polling `users.history.list` mỗi 60 giây. Production dùng `users.watch` + Pub/Sub.

### 5.5. Readiness Badge

| Màu | Điều kiện |
| :--- | :--- |
| **Xanh (`READY`)** | (1) Mọi capability có connector `CONNECTED`, token còn hạn; (2) mọi cấu hình bắt buộc (`input_mapping`, scoring policy, approval policy cho mọi `policy_slot`, template) đã đủ, mỗi bước duyệt có ≥ 1 người đủ điều kiện; (3) node có `side_effect = external` có `requires_approval` hợp lệ. |
| **Vàng (`WARNING`)** | Chạy được nhưng có cảnh báo: token hết hạn trong < 72 giờ, connector ở chế độ *Testing*, thiếu cấu hình tùy chọn, budget mặc định có thể không đủ cho số item dự kiến. |
| **Đỏ (`BLOCKED`)** | Thiếu cấu hình bắt buộc, connector thiếu / bị thu hồi / `DISCONNECTED`, hoặc Static Validator báo lỗi. Workflow có node Đỏ thì không được publish hay chạy. |

### 5.6. Danh mục Agent & Onboarding khách hàng

**Khái niệm.** Khách hàng không đăng ký một "AI" độc lập. Họ **cài một mẫu agent** từ danh mục của Domain Pack vào tenant của mình, rồi điều chỉnh theo quy trình riêng:

| Khái niệm | Là gì | Lưu ở đâu |
| :--- | :--- | :--- |
| **Agent Template** | Graph mặc định hợp lệ + danh sách câu hỏi onboarding; dùng chung cho mọi tenant | `contracts/domain_packs/<pack>/templates/*.json` |
| **Installed Agent** | Bản cài của một tenant, ghim theo `template_version` | bảng `installed_agents` |
| **Workflow / workflow_version** | Graph riêng của tenant sau khi điền câu trả lời; là thứ thực sự chạy | bảng `workflows`, `workflow_versions` |

**Mẫu agent** (schema: `contracts/core/agent_template.schema.json`). Mỗi tham số có `kind`:

| `kind` | Câu trả lời được ghi vào đâu | Ví dụ trong `tpl_hr_screening_invite` |
| :--- | :--- | :--- |
| `graph_value` | Một vị trí trong graph (JSON Pointer, có thể tính từ một node) | duyệt theo lô hay từng email |
| `policy_preset` | Chọn preset của pack làm policy mặc định của tenant (`approval` hoặc `tier`) | ai quyết định mời / ai duyệt email; chia ứng viên thành mấy nhóm |
| `tenant_setting` | `tenant_settings`; graph đọc qua `vars.*` (`source: tenant_config`) | tên công ty, giọng văn email |
| `connector` | Yêu cầu admin kết nối OAuth | hộp thư gửi email mời |

CI kiểm tra mọi mẫu bằng **V01–V11** (graph) và **T01–T03**: target trỏ đúng chỗ, giá trị trong graph bằng default và hợp lệ theo schema của câu hỏi, mọi biến `tenant_config` đều có câu hỏi, mọi capability có `connector_provider` đều có câu hỏi kết nối (và ngược lại), preset duyệt phủ đúng mọi `policy_slot`, khối `customization` (node được bỏ, trường được sửa bằng patch) trỏ tới chỗ có thật. Tiêu chí chấm CV không nằm trong mẫu mà nằm trong **Scoring Policy của từng vị trí tuyển dụng** (DD-01 mục 5–6).

**Luồng đăng ký 8 bước:**

| # | Bước | Ai làm | Hệ thống làm gì | Trạng thái `installed_agents` |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Đăng ký bằng Google | Người đầu tiên của công ty | Tạo `tenant` + user `tenant_admin` | — |
| 2 | Cài đặt công ty | `tenant_admin` | Tên công ty, domain được phép chèn link, thời hạn lưu dữ liệu, thông báo quyền riêng tư; **xác nhận DPA** (mục 9.5) | — |
| 3 | Mời đồng nghiệp | `tenant_admin` | Gửi lời mời (hết hạn sau 7 ngày), gán role | — |
| 4 | Chọn agent từ danh mục | `hr_manager` / `workflow_editor` | Copy graph mặc định thành workflow nháp | `DRAFT` |
| 5 | Trả lời câu hỏi onboarding (hội thoại, hoặc dán SOP) | `hr_manager` | Ghi câu trả lời vào graph/cài đặt; chạy Static Validation sau mỗi câu; Readiness hiển thị các mục còn Đỏ | `CONFIGURING` |
| 6 | Kết nối hộp thư | `tenant_admin` | OAuth Google cho hộp thư chung | `CONFIGURING` |
| 7 | **Chạy thử** với 3–5 CV mẫu | `hr_manager` | Preview run (bên dưới): chấm điểm, render email để xem, **không gửi** | `READY` khi Readiness Xanh và đã chạy thử |
| 8 | Publish & chạy đợt đầu (5–10 CV thật) | `hr_manager` | Đóng băng `workflow_version`; chạy thật có duyệt | `ACTIVE` |

Sau đó agent có thể chuyển `ACTIVE ⇄ PAUSED` (tạm dừng, token hết hạn, vượt hạn mức) hoặc `ARCHIVED`. **Checklist onboarding** không lưu riêng, mà được tính từ trạng thái của tenant, connector, câu trả lời và Readiness.

**Chạy thử (preview run, `mode = preview`):** chạy đủ các node `llm_task`, `condition`, `foreach` trên CV thật (đã che PII); `human_approval` chỉ render artifact cho HR xem, không tạo manifest. Mọi node có `side_effect ∈ {internal, external}` chuyển `SKIPPED` với lý do `PREVIEW`: không tạo ledger, không gọi adapter. Preview run không tính vào hạn mức CV, nhưng vẫn tính vào Execution Budget (chi phí LLM thật).

**Nâng version mẫu:** installed agent được ghim theo `template_version`. Khi pack có version mới, hệ thống chỉ **đề xuất** nâng cấp: áp lại các câu trả lời đã có, chạy lại V/T rules, rồi HR chạy thử lại trước khi publish. Không bao giờ tự động nâng cấp.

**Gói & hạn mức:** `tenant_settings.plan` và `monthly_cv_quota`. Khi đạt 80% hạn mức thì Readiness chuyển Vàng; khi vượt hạn mức thì không tạo được run mới (HTTP 422). MVP chưa tính tiền, nhưng có hạn mức để kiểm soát chi phí LLM.

**Onboarding có người hỗ trợ (MVP, pilot) và tự đăng ký (sau CASA):** khi Gmail app còn ở chế độ *Testing*, mỗi tài khoản Google phải được **thêm tay** vào danh sách test user (tối đa 100), và refresh token hết hạn sau 7 ngày (R3, R13). Vì vậy ở MVP và pilot, nhóm sẽ **cùng khách làm 8 bước trên trong một buổi khoảng 60 phút**, đồng thời ghi lại khách vướng ở bước nào (dữ liệu cho `research/`). Tự đăng ký chỉ mở sau khi qua Google verification + CASA và có trang thanh toán.

---

## 6. Đặc tả Graph IR v1.6 & Compiler

### 6.1. Mẫu Graph IR hợp lệ (đã kiểm tra bằng validator trong CI)

File: `contracts/domain_packs/hr/examples/hr_screening.v1_6.json`. Cách chấm, chia nhóm và ai duyệt **không nằm trong graph** mà nằm trong Scoring Policy và Approval Policy gắn theo vị trí tuyển dụng (DD-01). Quy ước: `node_id` theo dạng `^[a-z][a-z0-9_]*$`; mọi object trong JSON Schema dùng `additionalProperties: false`. Kiểu dữ liệu được tham chiếu bằng tên (`output_schema: "CandidateProfile"`) hoặc `{"$ref": "types/<Tên>.json"}`: kiểu dùng chung (`ArtifactRef`, `EmailTemplate`, `RenderedEmail`, `PolicyRef`) nằm ở `contracts/core/types/`, kiểu riêng HR (`CvDocument`, `CandidateProfile`, `ScreeningResult`, `JobContext`) ở `contracts/domain_packs/hr/types/`.

```json
{
  "schema_version": "1.6",
  "workflow_id": "wf_hr_screening",
  "workflow_version": 6,
  "inputs_schema": {
    "type": "object",
    "properties": { "job_id": { "type": "string", "minLength": 1 } },
    "required": ["job_id"],
    "additionalProperties": false
  },
  "variables": { "company_name": { "type": "string", "source": "tenant_config" } },
  "nodes": [
    {
      "id": "trigger_1",
      "type": "trigger",
      "event_source": "manual.upload",
      "trigger_schema": {
        "type": "object",
        "properties": { "attachments": { "type": "array", "items": { "$ref": "types/CvDocument.json" }, "minItems": 1 } },
        "required": ["attachments"],
        "additionalProperties": false
      },
      "timeout_ms": 10000,
      "retry_policy": { "max_attempts": 1, "backoff": "none", "retry_on": [] },
      "on_error": "fail_workflow"
    },
    {
      "id": "screen_each_cv",
      "type": "foreach",
      "items": { "ref": "trigger.attachments", "type": "array" },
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
      "input_mapping": { "cv_text": { "ref": "item.cv.redacted_text", "type": "string" } },
      "output_schema": "CandidateProfile",
      "model_policy": { "model_id": "claude-haiku-5-5", "effort": "low" },
      "timeout_ms": 30000,
      "retry_policy": { "max_attempts": 3, "backoff": "exponential", "retry_on": ["TIMEOUT", "RATE_LIMIT"] },
      "on_error": "continue"
    },
    {
      "id": "score_cv",
      "type": "llm_task",
      "prompt_template": "cv_screening_v2",
      "input_mapping": {
        "profile": { "ref": "nodes.parse_cv.output", "type": "object" },
        "scoring_policy": { "ref": "job.scoring_policy", "type": "object" },
        "open_levels": { "ref": "job.open_levels", "type": "array" }
      },
      "output_schema": "ScreeningResult",
      "post_process": "scoring_policy_evaluate",
      "model_policy": { "model_id": "claude-haiku-5-5", "effort": "medium" },
      "timeout_ms": 30000,
      "retry_policy": { "max_attempts": 3, "backoff": "exponential", "retry_on": ["TIMEOUT", "RATE_LIMIT"] },
      "on_error": "continue"
    },
    {
      "id": "route_candidate",
      "type": "switch",
      "on": { "ref": "nodes.score_cv.output.route", "type": "string" }
    },
    {
      "id": "shortlist_review",
      "type": "human_approval",
      "purpose": "decision",
      "approval_mode": "batch",
      "policy_slot": "shortlist_review",
      "subject": { "ref": "nodes.score_cv.output", "type": "object" },
      "render_context": { "candidate_id": { "ref": "item.cv.candidate_id", "type": "string" } }
    },
    {
      "id": "mark_talent_pool",
      "type": "tool_call",
      "capability": "candidate.update_status",
      "capability_version": "1.0",
      "logical_operation_id": "op_mark_talent_pool_v1",
      "input_mapping": {
        "candidate_id": { "ref": "item.cv.candidate_id", "type": "string" },
        "status": { "value": "talent_pool", "type": "string" },
        "reason_code": { "ref": "nodes.score_cv.output.reason_code", "type": "string" }
      },
      "timeout_ms": 10000,
      "retry_policy": { "max_attempts": 3, "backoff": "exponential", "retry_on": ["TIMEOUT", "5XX"] },
      "on_error": "continue"
    },
    {
      "id": "log_rejected",
      "type": "tool_call",
      "capability": "candidate.update_status",
      "capability_version": "1.0",
      "logical_operation_id": "op_mark_screened_out_v1",
      "input_mapping": {
        "candidate_id": { "ref": "item.cv.candidate_id", "type": "string" },
        "status": { "value": "screened_out", "type": "string" },
        "reason_code": { "ref": "nodes.score_cv.output.reason_code", "type": "string" }
      },
      "timeout_ms": 10000,
      "retry_policy": { "max_attempts": 3, "backoff": "exponential", "retry_on": ["TIMEOUT", "5XX"] },
      "on_error": "continue"
    },
    {
      "id": "log_reviewer_rejected",
      "type": "tool_call",
      "capability": "candidate.update_status",
      "capability_version": "1.0",
      "logical_operation_id": "op_mark_rejected_by_reviewer_v1",
      "input_mapping": {
        "candidate_id": { "ref": "item.cv.candidate_id", "type": "string" },
        "status": { "value": "rejected_by_reviewer", "type": "string" }
      },
      "timeout_ms": 10000,
      "retry_policy": { "max_attempts": 3, "backoff": "exponential", "retry_on": ["TIMEOUT", "5XX"] },
      "on_error": "continue"
    },
    {
      "id": "draft_email",
      "type": "llm_task",
      "prompt_template": "invite_email_template_v2",
      "input_mapping": {
        "job_title": { "ref": "job.title", "type": "string" },
        "company_name": { "ref": "vars.company_name", "type": "string" },
        "highlights": { "ref": "nodes.score_cv.output.highlights", "type": "array" }
      },
      "output_schema": "EmailTemplate",
      "model_policy": { "model_id": "claude-haiku-5-5", "effort": "low" },
      "timeout_ms": 20000,
      "retry_policy": { "max_attempts": 3, "backoff": "exponential", "retry_on": ["TIMEOUT", "RATE_LIMIT"] },
      "on_error": "continue"
    },
    {
      "id": "hr_approve_email",
      "type": "human_approval",
      "purpose": "content",
      "approval_mode": "batch",
      "policy_slot": "hr_approve_email",
      "approval_scope": "email.send",
      "artifact_source": { "ref": "nodes.draft_email.output", "type": "object" },
      "render_context": { "candidate_id": { "ref": "item.cv.candidate_id", "type": "string" } },
      "editable": true
    },
    {
      "id": "send_email",
      "type": "tool_call",
      "capability": "email.send",
      "capability_version": "1.0",
      "logical_operation_id": "op_send_invite_v1",
      "requires_approval": "hr_approve_email",
      "input_mapping": { "email": { "ref": "nodes.hr_approve_email.output.approved_artifact", "type": "object" } },
      "timeout_ms": 15000,
      "retry_policy": { "max_attempts": 3, "backoff": "exponential", "retry_on": ["TIMEOUT", "5XX"] },
      "on_error": "pause_for_reconciliation"
    }
  ],
  "edges": [
    { "from": "trigger_1", "to": "screen_each_cv" },
    { "from": "parse_cv", "to": "score_cv" },
    { "from": "score_cv", "to": "route_candidate" },
    { "from": "route_candidate", "to": "shortlist_review", "when": "case:advance" },
    { "from": "route_candidate", "to": "shortlist_review", "when": "case:review" },
    { "from": "route_candidate", "to": "shortlist_review", "when": "case:manual_review" },
    { "from": "route_candidate", "to": "mark_talent_pool", "when": "case:hold" },
    { "from": "route_candidate", "to": "log_rejected", "when": "case:reject" },
    { "from": "shortlist_review", "to": "draft_email", "when": "approved" },
    { "from": "shortlist_review", "to": "log_reviewer_rejected", "when": "rejected" },
    { "from": "shortlist_review", "to": "mark_talent_pool", "when": "timed_out" },
    { "from": "draft_email", "to": "hr_approve_email" },
    { "from": "hr_approve_email", "to": "send_email", "when": "approved" }
  ],
  "budget": {
    "base": { "llm_calls": 10, "tokens": 20000, "cost_usd": 0.02 },
    "per_item": { "llm_calls": 3, "tokens": 12000, "cost_usd": 0.01 },
    "max_execution_time_ms": 3600000
  }
}
```

### 6.2. Loại node & quy tắc chung

**Phân nhóm node:**
* **Node thực thi** (`trigger`, `llm_task`, `tool_call`): bắt buộc có `timeout_ms`, `retry_policy` (`max_attempts`, `backoff`, `retry_on`) và `on_error` (`fail_workflow` | `continue` | `goto:<node_id>` | `pause_for_reconciliation`).
* **Node điều khiển** (`condition`, `switch`, `foreach`, `human_approval`): không gọi ra ngoài, nên không có retry. Thời hạn duyệt nằm trong Approval Policy.

**Đặc tả từng loại:**
* `trigger`: `event_source` (`manual.upload` | `gmail.inbox`), `trigger_schema`.
* `llm_task`: `prompt_template`, `input_mapping`, `output_schema`, `model_policy` (`model_id` phải thuộc danh sách runtime trong `contracts/core/pack.json`; `effort` = `low`…`max`), `post_process` (tùy chọn, là **hàm tất định đã đăng ký**, ví dụ `scoring_policy_evaluate` tính điểm, tier, route, cấp bậc từ mức của từng tiêu chí, DD-01 mục 6.4).
* `condition`: chỉ có `expression` (AST). **Nhánh được khai báo duy nhất trong `edges`** bằng `when: "true" | "false"`.
* `switch`: `on` là một ref có kiểu **enum** (ví dụ `nodes.score_cv.output.route`). Edge ra dùng `when: "case:<giá trị>"` hoặc `"default"`. V05 bắt buộc **mọi giá trị enum có nhánh** (hoặc có `default`) và **không có nhánh chết**.
* `foreach`: `items`, `item_var`, `entry` (node đầu tiên của body), `body`, `max_concurrency`, `on_item_failure` (`continue` | `fail_workflow`). Body là **subgraph**: edge giữa các node trong body được hiểu theo từng item; node trong body không được có edge ra ngoài body. Mỗi item là một nhóm node execution riêng có `item_index`.
* `human_approval`: `purpose`, `approval_mode` (`single` | `batch`), `policy_slot`, `render_context`. Ai duyệt, mấy bước, thời hạn, escalate nằm trong **Approval Policy** gắn vào `policy_slot` theo job → tenant → pack (DD-01 mục 8). Edge ra: `approved` (bắt buộc), `rejected`, `timed_out`.
  * `purpose: "decision"` (có mời ứng viên không): `subject` là snapshot được duyệt. Không mở khóa được thao tác `external` (V09).
  * `purpose: "content"` (nội dung gửi ra ngoài): `approval_scope`, `artifact_source`, `editable`. **Output:** `approved_artifact` kiểu `ArtifactRef = { artifact_id, version }`, trỏ tới bản đã render và có thể đã được HR sửa. Input của capability `external` chỉ được lấy từ output này, và node duyệt phải nằm trên **mọi** đường tới thao tác đó (V09).
* `tool_call`: `capability`, `capability_version`, `logical_operation_id` (compiler sinh, ổn định theo `workflow_version`), `input_mapping`, `requires_approval` (bắt buộc nếu capability có `side_effect = external`).

**Phân loại capability** (khai báo trong Capability Contract, do `capability_registry` quản lý):

| `side_effect` | Ví dụ | Bắt buộc `requires_approval`? | Đi qua Ledger? |
| :--- | :--- | :--- | :--- |
| `none` | `email.read`, `calendar.freebusy` | Không | Không |
| `internal` | `candidate.update_status`, `ats.update_status` (nội bộ) | Không (tenant có thể bật bắt buộc qua policy) | Có |
| `external` | `email.send`, `calendar.book` | **Có** | Có |

### 6.3. Expression AST & phạm vi `ref`
* **Allowlist toán tử:** `equals`, `not_equals`, `greater_than`, `greater_than_or_equal`, `less_than`, `less_than_or_equal`, `and`, `or`, `not`, `in`, `contains`, `is_null`, `exists`. Không dùng `eval()`.
* **Toán hạng:** `{ "ref": "<path>", "type": "<t>" }` hoặc hằng số `{ "value": <v>, "type": "<t>" }`.
* **Dạng nút AST:** so sánh `{operator, left, right}`; kết hợp `{"operator": "and" | "or", "args": [≥ 2 biểu thức]}`; phủ định `{"operator": "not", "arg": <biểu thức>}`; kiểm tra tồn tại `{"operator": "is_null" | "exists", "arg": <ref>}`. Schema: `contracts/core/graph_ir/expression.schema.json`.
* **Phạm vi `ref` (dot-path):**

| Phạm vi | Ý nghĩa |
| :--- | :--- |
| `inputs.*` | Tham số của mỗi lần chạy (theo `inputs_schema`) |
| `vars.*` | Hằng số cấu hình của tenant hoặc Domain Pack |
| `trigger.*` | Payload của trigger (theo `trigger_schema`) |
| `item.<item_var>.*` | Phần tử hiện tại trong `foreach` (ví dụ `item.cv.candidate_id`) |
| `nodes.<node_id>.output.*` | Output của node **chắc chắn đã chạy**: node nằm trên mọi đường tới node đang dùng (dominator). Quan trọng với node nhận nhiều nhánh (OR-join). Cùng item nếu nằm trong body |
| `job.*` | Thông tin vị trí tuyển dụng của run (kiểu `JobContext`, lấy từ config snapshot): `title`, `department_id`, `open_levels`, `scoring_policy`. Không chứa PII của HM/recruiter. Phạm vi do Domain Pack khai báo (`context_scopes`) |

* **Null & ép kiểu:** không ép kiểu ngầm; so sánh khác kiểu bị Static Validation báo lỗi. Giá trị `null` hoặc thiếu field làm mọi phép so sánh trả về `false` (trừ `is_null` và `exists`).

### 6.4. Compiler Pipeline (7 giai đoạn, chạy bất đồng bộ)
Đầu vào là **văn bản SOP** (cách vào a) hoặc **base graph của Domain Pack + câu trả lời hội thoại** (cách vào b, mục 1.1). Với cách vào b, bước 1–3 chỉ còn là điền tham số vào graph có sẵn, nên độ chính xác cao hơn và chi phí LLM thấp hơn. Compile là một job trong queue (mất khoảng 30–90 giây). UI theo dõi tiến độ qua SSE.

1. **Document Understanding**
2. **Requirement Resolution**: phát hiện thông tin thiếu và hỏi lại user.
3. **Workflow Planning**
4. **Graph IR Generation**: lưu `compiler_run_id`, `model_id`, `prompt_version`, `input_hash`.
5. **Static Validation**:
   * JSON Schema;
   * topology: DAG, không có cycle ngoài `foreach`; mọi node trong `edges`/`body`/`entry` phải tồn tại;
   * mọi `ref` phải resolve được trong phạm vi hợp lệ, kiểu dữ liệu khớp ở mức field;
   * capability tồn tại trong registry;
   * node `external` có `requires_approval` trỏ tới một `human_approval` đứng trước;
   * chặn tiêu chí nhạy cảm (mục 9.5).
6. **Simulation (Dry-run)**: dùng mock fixture sinh từ `output_schema`; không gọi capability `internal`/`external` thật; không tính vào budget.
7. **Publish**: đóng băng `workflow_version` và ghi `outbox_events`.

**Khi thất bại:** nếu bước 5 lỗi, compiler quay lại bước 4 kèm danh sách lỗi (tối đa **2 lần**), sau đó trả lỗi chi tiết cho người dùng.

### 6.5. Compiler Quality Metrics
Golden dataset: **30 SOP** ở cuối Phase 1, **50 SOP** ở Demo, **≥ 150 SOP** ở Roadmap. Chia 3 nhóm: rõ ràng / mơ hồ / đối nghịch. Cho phép sinh nháp SOP bằng LLM, nhưng **con người review và gán nhãn** graph mong đợi cùng danh sách chỗ mơ hồ.

| Chỉ số | Định nghĩa | Mục tiêu MVP |
| :--- | :--- | :--- |
| **Schema validity** | % output hợp lệ JSON Schema **sau tối đa 2 vòng tự sửa** (tỷ lệ lần đầu được theo dõi riêng) | ≥ 98% |
| **Semantic Fidelity (Graph F1)** | F1 của node (type + capability) và edge (kể cả `when`) so với graph chuẩn | ≥ 85% |
| **Condition accuracy** | % Expression AST đúng field, toán tử và ngưỡng | ≥ 90% |
| **Executable rate** | % SOP chạy qua dry-run sau ≤ 3 câu hỏi làm rõ | ≥ 80% |
| **Ambiguity recall** | % chỗ mơ hồ đã gán nhãn được hệ thống hỏi lại | ≥ 85% |
| **Ambiguity precision** | % câu hỏi làm rõ thật sự cần thiết | ≥ 70% |
| **Unsafe action rate** | % graph có node `external` không có `human_approval` | 0% (Validator chặn) |
| **Hallucinated capability** | % node dùng capability không có trong registry | 0% (Validator chặn) |

### 6.6. CV Ingestion, OCR & Che PII (chạy trước khi tạo item)
Mỗi file CV được xử lý thành một `CvDocument` trước khi vào `foreach` (phân định module theo [ADR-014](docs/design/ADR-014_build_vs_reuse.md)):

1. **Kiểm tra file:** MIME, dung lượng ≤ 10 MB, quét malware.
2. **Trích text giữ bố cục (`DocumentExtractor`):** dùng **`Docling`** (hoặc `PyMuPDF4LLM` cho PDF text chuẩn) để giữ thứ tự cột của CV 2 cột. Nếu text hợp lệ dưới 200 ký tự hoặc lỗi bảng mã font (CV xuất từ Canva, bản scan), chuyển sang **Cloud Document OCR có DPA doanh nghiệp** (Google Cloud Document AI / Azure Document Intelligence; `Tesseract vie` làm fallback offline). Nếu độ tin cậy thấp, đánh dấu `needs_review`.
3. **Che PII (`PiiRedactor`):** dùng khung **`Microsoft Presidio`** kết hợp custom regex (email, SĐT Việt Nam, CCCD, link mạng xã hội) và model NER tiếng Việt chạy CPU nội bộ (ONNX) cho họ tên/địa chỉ. Thay bằng token (`[[NAME_1]]`, `[[EMAIL_1]]`). Giá trị thật mã hóa lưu trong `candidates.pii_vault`.
4. **Tạo bản ghi `candidates`:** lưu `consent_recorded_at` / `consent_source`. CV không có consent hợp lệ sẽ **không được tạo item** (mục 9.5).
5. **Output:** `CvDocument { candidate_id, file_ref, redacted_text, ocr_used, needs_review }`.

---

## 7. Runtime View (arc42 §6)

### 7.1. State Machine

**Workflow Run:**

```mermaid
stateDiagram-v2
  [*] --> PENDING
  PENDING --> RUNNING: start
  RUNNING --> WAITING_APPROVAL: all_live_branches_waiting
  WAITING_APPROVAL --> RUNNING: any_item_resumed
  RUNNING --> PAUSED: user_pause / budget_exceeded / reconciliation_required
  WAITING_APPROVAL --> PAUSED: user_pause
  PAUSED --> RUNNING: resume
  RUNNING --> CANCELLED: user_cancel
  WAITING_APPROVAL --> CANCELLED: user_cancel
  PAUSED --> CANCELLED: user_cancel
  RUNNING --> FAILED: unrecoverable_error / item_failed_with_fail_workflow
  RUNNING --> COMPLETED: all_items_terminal
  WAITING_APPROVAL --> COMPLETED: all_items_terminal
```

**Quy tắc tổng hợp trạng thái Run:**
* `WAITING_APPROVAL` **chỉ khi** mọi nhánh còn sống đều đang chờ duyệt. Nếu còn node chạy được thì run vẫn là `RUNNING`.
* `COMPLETED` khi mọi item đã ở trạng thái kết thúc: `SUCCEEDED | SKIPPED | REJECTED | TIMED_OUT | FAILED` (với `on_item_failure: continue`).
* **Từ chối hoặc hết hạn duyệt ở cấp item không hủy run.** Không có chuyển trạng thái `rejected → CANCELLED` ở cấp run.
* `PAUSED (RECONCILIATION_REQUIRED)` **chỉ khi** không còn việc nào khác để chạy mà vẫn còn node `UNKNOWN`. Trong lúc đối soát, các item khác vẫn chạy bình thường.
* `PAUSED (BUDGET_EXCEEDED)`: người dùng tăng budget rồi resume.

**Node Execution:**

```mermaid
stateDiagram-v2
  [*] --> PENDING
  PENDING --> SKIPPED: branch_not_taken / upstream_rejected / preview_mode
  PENDING --> CLAIMED: worker_claim (SKIP LOCKED)
  CLAIMED --> PENDING: lease_expired
  CLAIMED --> RUNNING: begin_exec
  RUNNING --> SUCCEEDED: ok
  RUNNING --> RETRY_WAIT: transient_error
  RETRY_WAIT --> CLAIMED: retry_at_reached
  RUNNING --> FAILED: max_retries / non_retryable
  RUNNING --> WAITING_APPROVAL: gate_reached
  WAITING_APPROVAL --> SUCCEEDED: approved
  WAITING_APPROVAL --> REJECTED: rejected
  WAITING_APPROVAL --> TIMED_OUT: expired
  RUNNING --> UNKNOWN: crash_or_timeout_after_dispatch
  UNKNOWN --> SUCCEEDED: reconciled_found
  UNKNOWN --> RETRY_WAIT: reconciled_not_found (cùng ledger_id)
  UNKNOWN --> FAILED: operator_abort
```

* Khi `human_approval` của một item là `REJECTED` hoặc `TIMED_OUT`, các node phía sau trong item đó chuyển `SKIPPED` và cập nhật `candidates.screening_status`.
* **Worker lease:** `lease_duration = 60s`, heartbeat mỗi 20 giây. Claim job bằng `UPDATE ... WHERE id = (SELECT id ... WHERE status = 'PENDING' ... FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *`.

### 7.2. Tool Execution Ledger (chống gửi trùng ngay lúc INSERT)

Mọi lời gọi capability có `side_effect ∈ {internal, external}` đều đi qua `tool_execution_ledger`.

```sql
-- Mỗi thao tác logic chỉ có tối đa MỘT dòng ledger đang hiệu lực.
-- Dòng thứ hai bị chặn ngay lúc INSERT, TRƯỚC khi gọi API.
CREATE UNIQUE INDEX uniq_effective_logical_op
ON tool_execution_ledger (tenant_id, run_id, node_id, item_index, logical_operation_id)
WHERE status IN ('PENDING', 'DISPATCHING', 'UNKNOWN', 'SUCCEEDED');

CREATE UNIQUE INDEX uniq_idempotency_key ON tool_execution_ledger (idempotency_key);
```

* **`idempotency_key`** = `sha256(run_id : node_id : item_index : logical_operation_id : manifest_id)`. Với `internal` không cần manifest, dùng `manifest_id = "none"`.
* Chỉ khi dòng cũ là `FAILED` mới được tạo dòng ledger mới (với manifest mới) cho cùng thao tác.
* **Quy tắc ở tầng ứng dụng (để báo lỗi sớm trên UI):** khi đang có dòng `UNKNOWN` cho một `(node_id, item_index)`, **không cho tạo Approval Manifest mới** cho item đó cho đến khi đối soát xong.
* Muốn gửi lại có chủ đích (ví dụ email nhắc lịch) thì phải là một `logical_operation_id` khác (một node khác trong graph).

**Giao thức thực thi một write action** (không giữ transaction DB trong lúc gọi API ngoài):

| Bước | Hành động | Transaction |
| :--- | :--- | :--- |
| **T1** | Load artifact theo `approved_artifact`, **tính lại `artifact_hash`** và so với manifest; kiểm tra `expires_at`, `policy_version`, `connector_id`, `capability_version`. `INSERT ledger(PENDING)`, consume manifest (mục 7.3), `UPDATE ledger → DISPATCHING`, `dispatch_count += 1`. | `BEGIN … COMMIT` |
| **Call** | Gọi adapter với `idempotency_key` (Gmail: `Message-ID`; Calendar: event `id`). | Không có transaction |
| **T2** | Ghi kết quả: `SUCCEEDED (external_reference_id)` hoặc `FAILED` (lỗi không retry được); lỗi tạm thời thì chuyển `RETRY_WAIT`. | `BEGIN … COMMIT` |
| **Crash giữa Call và T2** | Recovery tìm dòng `DISPATCHING` quá lease, chuyển sang `UNKNOWN` rồi đối soát (bên dưới). | |
| **Retry trên cùng `ledger_id`** | **Lặp lại việc tính và so `artifact_hash`** trước khi gọi lại; **không** consume manifest lần nữa. | |

**Đối soát theo provider:**

| Provider | Idempotency / Đối soát |
| :--- | :--- |
| **Gmail send** | Đặt header `Message-ID: <{idempotency_key}@{tenant_domain}>`. Khi `UNKNOWN`: tìm bằng `rfc822msgid:` ở các mốc **1, 3 và 5 phút** sau lần dispatch, kèm `users.messages.list` trong label `SENT` theo khoảng thời gian. Thấy thì `SUCCEEDED`. **Sau 5 phút vẫn không thấy** thì `RETRY_WAIT` và gửi lại trên cùng `ledger_id`. Đây là cơ chế **best-effort** (R9). Phase 3 phải kiểm chứng Gmail API giữ nguyên `Message-ID` do client đặt và đo độ trễ index thực tế. |
| **Google Calendar insert** | Client tự đặt event `id` = `idempotency_key` dạng hex (thỏa ràng buộc base32hex `[0-9a-v]`, 5–1024 ký tự). Nhận `409 Conflict` thì `GET` event để xác nhận event tồn tại và chưa bị hủy, rồi coi là `SUCCEEDED`. |
| **`candidate.update_status`** (internal) | Ghi DB nội bộ theo dạng upsert, idempotent tự nhiên. |

### 7.3. Approval Manifest, Artifact & Batch Approval

**Artifact có version:**
1. `draft_email` sinh `EmailTemplate` có placeholder (`{{candidate_name}}`, `{{interview_slot}}`). LLM **không thấy PII**.
2. Khi đến `human_approval`, runtime **render** template với `render_context`: lấy PII từ `candidates.pii_vault` trong tiến trình nội bộ, tạo `RenderedEmail {to, cc, bcc, subject, body, attachments_hash}`, rồi lưu thành `artifacts(version = 1)`.
3. HR sửa một dòng trong Batch Approval thì tạo `artifacts(version = n+1)`. Phiên bản cũ được giữ nguyên.
4. Khi duyệt, manifest trỏ tới **đúng `artifact_id + version`** mà HR đang xem.

**Bảng `approval_manifests`** (bất biến, schema: `contracts/core/approval/manifest.schema.json`, kiểm tra bằng luật `M01–M03`): `manifest_id`, `tenant_id`, `batch_id` (null nếu duyệt đơn), `run_id`, `workflow_version_id`, `node_id`, `item_index`, `capability`, `capability_version`, `connector_id`, `artifact_id`, `artifact_version`, `artifact_hash` (= `sha256(canonical_json(artifact.content))` theo `contracts/core/approval/artifact.schema.json`, canonical JSON gồm sắp xếp key và chuẩn hóa Unicode NFC), `approval_policy` (`{id, version}`), `approval_task_ids` (danh sách mọi bước `APPROVAL_TASKS` đã duyệt cho đúng version đó), `approver_ids`, `approved_at`, `expires_at`, `manifest_hash`.

**Bảng `approval_manifest_state`:** `(manifest_id, tenant_id, status, consumed_by_ledger_id, consumed_at)`. Consume trong T1:

```sql
UPDATE approval_manifest_state
SET consumed_at = now(), consumed_by_ledger_id = $ledger_id
WHERE manifest_id = $manifest_id
  AND status = 'approved'
  AND (consumed_by_ledger_id IS NULL OR consumed_by_ledger_id = $ledger_id);
-- 0 dòng → từ chối thực thi
```

**Batch Approval:** HR thấy bảng toàn bộ email đã render (nhóm theo `batch_id`) và có thể *Duyệt tất cả*, *Duyệt các mục đã chọn*, *Từ chối mục đã chọn* hoặc *Sửa từng dòng*. Hệ thống tạo **một manifest riêng cho mỗi item được duyệt**, mỗi manifest có `artifact_hash` riêng. Item bị từ chối thì node chuyển `REJECTED`; item không được xử lý trước `expires_at` thì chuyển `TIMED_OUT`. Cả hai trường hợp **không ảnh hưởng tới các item khác**.

### 7.4. Kiểm soát TOCTOU
Policy Engine **luôn tính lại hash từ chính payload sắp được gửi** (load từ `artifacts` theo `artifact_id + version` trong manifest), không bao giờ tin hash do client gửi lên. Manifest mất hiệu lực khi có thay đổi ở: người nhận, nội dung, file đính kèm, connector, capability version hoặc policy version.

### 7.5. Transactional Outbox
* Bảng `outbox_events(event_id, tenant_id, aggregate_type, aggregate_id, event_type, payload, retry_count, created_at, published_at)` được ghi trong cùng transaction với thay đổi nghiệp vụ. Schema của envelope và 4 sự kiện cốt lõi (`workflow.published`, `run.created`, `checkpoint.created`, `operation.unknown`) nằm tại `contracts/core/events/*.schema.json` (luật `E01–E02`).
* **Publisher** chạy trong tiến trình `worker` (kết hợp `LISTEN/NOTIFY` và quét định kỳ), giữ thứ tự `created_at` trong cùng `aggregate_id`.
* Consumer chống trùng bằng `processed_events(consumer, event_id, tenant_id, processed_at)`. Event đã publish được giữ 7 ngày. Event lỗi quá 5 lần chuyển vào DLQ (bảng `outbox_dead_letters`).

### 7.6. Sequence Diagram

#### (1) Happy Path: SOP → Compile → Screen CV → Batch Approval → Gửi Email
```mermaid
sequenceDiagram
  actor HR
  participant API as platform-api
  participant Q as PostgreSQL (Queue)
  participant C as ai-compiler
  participant W as execution-worker
  participant G as Gmail Adapter
  HR->>API: Dán SOP
  API->>Q: Enqueue compile job
  C->>Q: Claim job
  C-->>HR: (SSE) Câu hỏi làm rõ & Readiness Badge
  HR->>API: Trả lời & Publish
  HR->>API: Upload 100 CV + inputs (job_id)
  API->>Q: INSERT run + outbox_events
  W->>Q: Claim run
  W->>W: Ingestion: trích text/OCR → che PII → tạo candidates
  W->>W: foreach (conc=15): parse_cv → score_cv → switch(route) → [HM duyệt] → draft_email
  W->>Q: Render artifact v1, tạo checkpoint (batch)
  HR->>API: Batch Approve (sửa 2 dòng → v2, từ chối 3 dòng)
  API->>Q: Tạo manifest cho từng item được duyệt
  W->>Q: T1: kiểm tra hash, INSERT ledger, consume manifest, DISPATCHING
  W->>G: send(Message-ID = f(idempotency_key))
  G-->>W: 200 OK
  W->>Q: T2: SUCCEEDED
```

#### (2) Worker crash sau khi gọi Gmail → `UNKNOWN` → Đối soát
```mermaid
sequenceDiagram
  participant W as Worker
  participant L as Ledger (DB)
  participant G as Gmail API
  participant R as Reconciler
  W->>L: T1: ledger_1 PENDING → bind manifest_1 → DISPATCHING (commit)
  W->>G: send(Message-ID = f(idempotency_key))
  Note over W: Worker crash trước T2
  R->>L: DISPATCHING quá lease → UNKNOWN (item bị giữ, các item khác vẫn chạy)
  loop Mốc 1, 3, 5 phút
    R->>G: search rfc822msgid:<id> + list SENT theo khoảng thời gian
  end
  alt Tìm thấy
    R->>L: SUCCEEDED (external_reference_id)
  else Sau 5 phút không thấy
    R->>L: UNKNOWN → RETRY_WAIT (giữ ledger_1, manifest_1)
    R->>R: Tính lại artifact_hash, so với manifest_1
    R->>G: Gửi lại với cùng Message-ID
  end
  Note over L: Nếu có ai cố tạo ledger_2 cho cùng thao tác → partial index chặn ngay lúc INSERT
```

#### (3) Payload bị đổi sau khi duyệt → Manifest mất hiệu lực
```mermaid
sequenceDiagram
  actor HR
  participant A as artifacts
  participant P as Policy Engine
  participant M as approval_manifests
  HR->>M: Duyệt manifest_001 → artifact_7 v2 (to: a@gmail.com)
  Note over A: Bản ghi artifact_7 v2 bị sửa trực tiếp (to: b@gmail.com)
  P->>A: Load artifact_7 v2, tính lại hash
  P->>M: So với manifest_001.artifact_hash
  M-->>P: Mismatch!
  P-->>HR: Chặn thực thi, vô hiệu manifest_001, ghi audit, yêu cầu duyệt lại
```

#### (4) Đăng ký & onboarding một agent (mục 5.6)
```mermaid
sequenceDiagram
  actor A as Admin
  actor HR as HR Manager
  participant API as platform-api
  participant V as static_validator
  participant GW as integration-gateway
  participant W as execution-worker
  A->>API: Đăng ký bằng Google
  API-->>A: Tạo tenant + tenant_admin
  A->>API: Cài đặt công ty + xác nhận DPA, mời HR Manager
  HR->>API: Chọn mẫu "Sàng lọc CV & mời phỏng vấn"
  API->>API: installed_agent (DRAFT) + workflow nháp từ graph mặc định
  loop Từng câu hỏi onboarding
    API-->>HR: Câu hỏi (tiêu chí, ngưỡng điểm, người duyệt…)
    HR->>API: Trả lời
    API->>V: Ghi vào graph/cài đặt, chạy V01–V11
    V-->>HR: Readiness (các mục còn Đỏ)
  end
  A->>GW: Kết nối hộp thư Google (OAuth)
  HR->>API: Chạy thử với 3 CV (mode=preview)
  API->>W: Run preview
  W-->>HR: Điểm + bằng chứng + email đã render (send_email SKIPPED: PREVIEW)
  HR->>API: Publish → installed_agent ACTIVE
```

---

## 8. Deployment View (arc42 §7)
* **Demo / Local (Docker Compose):** 1 VM gồm 4 container: `app`, `worker`, `postgres` (≥ 15), `minio`. Secret qua envelope encryption với master key nằm trong biến môi trường.
* **Production (dự kiến):** tách `platform-api`, `ai-compiler`, `execution-worker` (autoscale theo queue depth), `integration-gateway`; Managed PostgreSQL (PITR backup); KMS/Vault; S3; Prometheus/Grafana.

---

## 9. Crosscutting Concepts (arc42 §8)

### 9.1. Multi-tenant Isolation & RLS
* Mọi bảng nghiệp vụ có `tenant_id`, bật `ENABLE ROW LEVEL SECURITY` và `FORCE ROW LEVEL SECURITY`.
* Tách **migration/admin role** khỏi **app role** (app role không bypass được RLS).
* Mọi truy vấn chạy trong transaction có `SET LOCAL app.tenant_id = ...` (tương thích PgBouncer transaction mode). Policy dùng `current_setting('app.tenant_id', true)`, nên khi chưa set context thì trả về rỗng thay vì báo lỗi.
* Worker xác thực tenant sở hữu `run_id` trước khi xử lý, rồi `SET LOCAL` theo tenant của run.
* *`pgvector` (Roadmap):* filter `tenant_id` tường minh hoặc partition theo tenant để tránh giảm recall của HNSW.

### 9.2. Phân cấp Tích hợp (3-Tier)

| Cấp | Định nghĩa | Ví dụ | Cam kết |
| :--- | :--- | :--- | :--- |
| **Tier 1 (Native)** | API chính thức, đọc/ghi ổn định | Gmail, Google Calendar | OAuth, retry, reconciliation |
| **Tier 2 (Partner/Enterprise)** | Cần hợp đồng hoặc API nội bộ | Odoo, ATS/ERP nội bộ (MCP) | Adapter theo version |
| **Tier 3 (Assisted Draft)** | Không có API công khai | TopCV, Facebook | Soạn sẵn nội dung để HR tự dán/đăng |

Lưu độc lập `capability_version`, `adapter_version`, `provider_api_version`. Áp dụng timeout, backoff theo `Retry-After` (429), circuit breaker (5xx), bulkhead theo provider.

### 9.3. Prompt Injection & Kiểm soát đầu ra
* CV và email ứng viên luôn được gắn nhãn `untrusted`. System instruction tách riêng khỏi nội dung CV.
* `llm_task` chỉ trả về JSON theo `output_schema` và **không có quyền gọi capability**. Chỉ runtime mới gọi capability, và chỉ theo graph đã publish.
* Kiểm tra output: email chỉ được chứa link thuộc **allowlist domain** của tenant; placeholder phải thuộc danh sách cho phép; màn hình duyệt **highlight nội dung có nguồn gốc `untrusted`** (ví dụ `highlights` trích từ CV).

### 9.4. Execution Budget
* Budget của run = `base + per_item × số_item`, tính **khi bắt đầu run**. Ví dụ 100 CV: 310 LLM calls, 1.22M tokens, trần 1.02 USD (chi phí thực tế ước tính ~0.2–0.4 USD với Claude Haiku 5.5).
* `max_execution_time_ms` mặc định là 1 giờ (không tính thời gian chờ duyệt).
* Vượt ngưỡng thì run chuyển `PAUSED (BUDGET_EXCEEDED)`, người dùng tăng budget rồi resume.
* Ước tính chi phí trong 1.4 và QS-05 dựa trên model đã chốt ở ADR-008. Phải đo lại ở Phase 1 trên golden dataset.

### 9.5. Dữ liệu cá nhân, Consent & Công bằng (HR Privacy)
* **Vai trò:** **Tenant là bên kiểm soát dữ liệu** (Data Controller) và chịu trách nhiệm có cơ sở pháp lý/consent. **Nền tảng là bên xử lý dữ liệu** (Data Processor): cung cấp mẫu thông báo quyền riêng tư và checkbox trên form upload, lưu `consent_recorded_at` / `consent_source`, và **chỉ tạo item cho CV có consent hợp lệ**.
* **Thỏa thuận xử lý dữ liệu (DPA):** `tenant_admin` phải xác nhận DPA (lưu `dpa_version`, người và thời điểm xác nhận) ở bước 2 của onboarding (mục 5.6) **trước khi** tải CV thật lên. Khi DPA có version mới, tenant phải xác nhận lại.
* **Miễn trừ consent** (ví dụ CV cũ trước khi dùng hệ thống): chỉ `tenant_admin` được bật, phải ghi lý do, ghi vào audit log, và hiển thị cảnh báo trên dashboard.
* **Che PII trước khi gửi LLM:** LLM chỉ nhận `redacted_text` và template có placeholder (mục 6.6, 7.3). PII thật chỉ được điền khi render nội bộ.
* **Retention:** mặc định 12 tháng kể từ lần xử lý cuối (tenant cấu hình được), sau đó tự động xóa.
* **Quyền của ứng viên:** xem, sửa, **xóa** (file gốc, `pii_vault`, artifact; vector embedding ở Roadmap) và **phản đối xử lý tự động** (đánh dấu `manual_review_only`, AI không chấm điểm hồ sơ này).
* **Audit log và quyền xóa:** audit log **chỉ lưu `candidate_id`** và dữ liệu không chứa PII. Khi xóa ứng viên, bản ghi audit được giữ nhưng không còn truy ngược được tới người thật (PII nằm ở `pii_vault` đã bị xóa).
* **Công bằng tuyển dụng:** Static Validator chặn tiêu chí dựa trên giới tính, tuổi, quê quán, tình trạng hôn nhân, ảnh, **và các biến đại diện đã biết** (năm sinh, năm tốt nghiệp THPT...). Đây là giới hạn đã biết: chặn theo từ khóa có thể bị lách, nên Scoring Policy phải được người review (luật S06). AI chỉ đánh giá kèm bằng chứng; **con người luôn quyết định cuối cùng**.

### 9.6. Observability, SLO & Audit Log
* **Audit Log:** bảng append-only (app role bị `REVOKE UPDATE, DELETE`), có **hash chain** (`row_hash = sha256(prev_hash || row)`), lưu lâu dài. Ghi các sự kiện: ai duyệt / từ chối / sửa artifact, miễn trừ consent, xử lý `UNKNOWN`, xóa ứng viên.
* **Observability Log:** structured JSON, **tự động che** OAuth token, PII, nội dung email; lưu ngắn hạn (14 ngày).
* **Correlation:** `trace_id` → `workflow_run_id` → (`node_execution_id`, `llm_request_id`, `tool_execution_id`, `checkpoint_id`).

| Metric | SLO / Ngưỡng cảnh báo |
| :--- | :--- |
| `workflow_success_rate` | ≥ 95% (không tính item bị HR từ chối) |
| `unknown_operation_count` | > 0 → **cảnh báo ngay** cho `operator` |
| `queue_lag` (p95) | < 10 giây |
| `llm_cost_per_run` | > 2× trung bình 7 ngày → cảnh báo |
| `ocr_fallback_rate` | > 40% → cảnh báo (ảnh hưởng thời gian và chất lượng) |

---

## 10. Architecture Decision Records (arc42 §9)

| ADR | Quyết định | Phương án thay thế | Lý do | Hệ quả / Đánh đổi |
| :--- | :--- | :--- | :--- | :--- |
| **001** | Modular Monolith + Worker | Microservices | Đội 2–3 người; giảm chi phí DevOps và tracing | Phải giữ kỷ luật ranh giới module để tách sau |
| **002** | Graph IR tự định nghĩa | BPMN, định dạng n8n/Temporal | Gắn được `capability`, `side_effect`, `requires_approval` và kiểm tra bằng Static Validator | Phải tự viết schema, validator, renderer |
| **003** | Tự xây runtime trên Postgres cho MVP | Temporal, Inngest, Restate | Kiểm soát hoàn toàn Ledger/Manifest; không thêm hạ tầng | Rủi ro bug khó tìm (R6); bắt buộc chaos test; đánh giá lại Temporal khi scale |
| **004** | Postgres làm queue (`SKIP LOCKED`) | Redis, Kafka, RabbitMQ | Bớt một hạ tầng; cùng transaction với Outbox/Ledger | Giới hạn throughput (đủ cho MVP); cần index và vacuum hợp lý |
| **005** | Expression AST riêng, allowlist toán tử | CEL (chuỗi), JSONLogic (AST JSON) | Kiểm soát chặt allowlist và kiểu dữ liệu tĩnh theo schema riêng; dễ hiển thị trên UI | Phải tự viết evaluator và type-checker; ít tính năng hơn CEL |
| **006** | at-least-once + Ledger + Reconciliation | Cam kết exactly-once | Trung thực với bản chất gọi API ngoài | Có trường hợp `UNKNOWN` cần đối soát, đôi khi cần người xử lý |
| **007** | Shared DB + RLS | DB riêng cho mỗi tenant | Chi phí vận hành thấp | Bắt buộc `SET LOCAL` và test cô lập chéo tenant |
| **008** | 1 provider (Anthropic) qua AI Gateway, 2 model pinned: **Claude Opus 5.5** cho Compiler, **Claude Haiku 5.5** cho runtime; điều chỉnh bằng `effort`; structured outputs; cache output compiler theo `input_hash` | Đa provider động; một model cho tất cả (Opus 5.5: ~0.06 USD/CV; Sonnet 5.5: ~0.03 USD/CV) | Compiler gọi ít nên dùng model mạnh nhất gần như không tốn thêm; runtime gọi ~3 lần/CV nên dùng model rẻ nhất (~0.002 USD/CV); ít biến động, dễ regression test | Model mới **không nhận `temperature`**, nên tính tái lập dựa vào cache + golden dataset; nếu Haiku chấm điểm CV chưa đạt trên golden dataset thì nâng `score_cv` lên Sonnet 5.5 (chỉ sửa danh sách model + graph) |
| **009** | Artifact có version; manifest trỏ `artifact_id + version` | Hash nội dung trong node output | HR sửa được nội dung mà vẫn chống TOCTOU; gửi đúng bản đã duyệt | Thêm bảng và bước render |
| **010** | Che PII trước khi gửi LLM; template có placeholder | Gửi CV thô tới LLM | Giảm rủi ro chuyển dữ liệu xuyên biên giới; quyền xóa dữ liệu khả thi | NER có thể sót (R10); chất lượng trích xuất có thể giảm nhẹ |
| **011** | Policy-as-data: graph mẫu ổn định, khác biệt giữa công ty nằm trong Scoring/Approval Policy có schema, version, validator | Compiler sinh graph riêng cho từng công ty | Một graph được kiểm thử kỹ dùng cho mọi tenant; policy hiển thị thành form, LLM sinh được mà vẫn bị validator chặn | Nhu cầu ngoài khả năng biểu diễn của policy phải sửa graph (ADR-013) |
| **012** | Tách tier (tên nhóm do công ty đặt) khỏi route (tập cố định của pack, dùng để rẽ nhánh) | Rẽ nhánh theo tên tier | Số nhóm tùy ý mà graph không đổi; `switch` kiểm tra phủ đủ nhánh tĩnh được | Thêm một tầng ánh xạ cần giải thích cho người dùng |
| **013** | Workflow của tenant = mẫu (có version) + patch; node id của mẫu là hợp đồng công khai | Sao chép rồi sửa graph (fork) | Nâng cấp mẫu vẫn áp lại được thay đổi của tenant; diff nhỏ, dễ duyệt | Phải viết hàm áp patch, xử lý xung đột khi rebase; người viết mẫu phải giữ ổn định node id |
| **014** | Tự xây 100% lõi an toàn & biên dịch (Validator, Policy/Patch, `scoring_policy_evaluate`, Ledger/Manifest, State Machine); tái sử dụng module mở chạy nội bộ (`Docling`, `Microsoft Presidio` + VN NER ONNX, `PgQueuer`/`Procrastinate`, `elkjs`, TanStack Table) và Managed API sau ranh giới PII ([ADR-014](docs/design/ADR-014_build_vs_reuse.md)) | Tự viết toàn bộ PDF parser, khung PII, worker pool, OIDC, layout đồ thị; hoặc dùng trọn gói LangGraph/n8n | Tiết kiệm ~4–5 tuần cho đội 2–3 người, giảm mạnh rủi ro R6/R8/R10 mà vẫn giữ tuyệt đối các bất biến an toàn và 0 PII gửi tới LLM | Image worker nặng thêm (~500 MB cho Docling/ONNX); phải bọc mọi thư viện ngoài sau Protocol/Adapter và liệt kê Cloud OCR trong DPA |

---

## 11. Quality Scenarios (arc42 §10)

| ID | Thuộc tính | Kịch bản | Phản hồi mong đợi |
| :--- | :--- | :--- | :--- |
| **QS-01** | Reliability | Worker bị kill ngay sau khi gọi Gmail send | 0 email trùng; item được đối soát xong trong < 10 phút; các item khác không bị dừng |
| **QS-02** | Security | Sửa người nhận trong artifact đã duyệt (ngoài luồng UI) | Thực thi bị chặn 100%, ghi audit, yêu cầu duyệt lại |
| **QS-03** | Isolation | User tenant A truy vấn `run_id` của tenant B | Trả `404`, không lộ sự tồn tại của bản ghi |
| **QS-04** | Performance | Upload 100 CV PDF (concurrency 15) | Sàng lọc xong trong < 5 phút nếu CV có text layer; < 10 phút nếu ≤ 30% cần OCR (không tính thời gian chờ duyệt) |
| **QS-05** | Cost | 1 CV đi qua `parse_cv` + `score_cv` + `draft_email` | < 0.01 USD với Claude Haiku 5.5 (ước tính ~0.002–0.004 USD, đo lại ở Phase 1) |
| **QS-06** | Usability | Admin mới đăng ký, chọn mẫu HR, trả lời câu hỏi onboarding, kết nối Gmail; sau đó duyệt lô 40 email | Agent đạt Readiness Xanh và publish được trong < 10 phút kể từ lúc đăng ký; duyệt lô 40 email trong < 5 phút |
| **QS-07** | Correctness | Duyệt 37 / từ chối 3 email trong một batch | 37 email được gửi, 3 item `REJECTED`, run `COMPLETED` (không bị hủy) |
| **QS-08** | Idempotency | Cố tạo manifest/ledger thứ hai cho item đã gửi hoặc đang `UNKNOWN` | Bị chặn **trước khi** gọi API (partial unique index / quy tắc ứng dụng) |
| **QS-09** | Privacy | Kiểm tra toàn bộ request gửi tới LLM trong một run | 0 email / số điện thoại thật xuất hiện (kiểm tra bằng regex trên log của AI Gateway) |
| **QS-10** | Safety | Chạy thử (preview) với 5 CV đạt ngưỡng | 0 lời gọi adapter, 0 dòng ledger, 0 manifest; 5 email được render để xem |
| **QS-11** | Determinism | Cùng bộ đánh giá tiêu chí, tính 1000 lần trên các worker khác nhau | Score, tier, route, recommended_level giống hệt nhau |
| **QS-12** | Isolation | HM của job A mở ứng viên / task của job B | `404`, không thấy trong hộp duyệt |
| **QS-13** | Safety | Job không còn HM, không có fallback, có CV route `review` | Item `PAUSED (NO_ELIGIBLE_APPROVER)`, Readiness Đỏ, 0 email gửi |
| **QS-14** | Security | Preset P3: HM đã duyệt email, sau đó HR sửa nội dung | Phê duyệt cũ mất hiệu lực, gửi bị chặn tới khi HM duyệt version mới |
| **QS-15** | Customizability | Đổi preset P1 → P2 trên cùng 10 CV ở chế độ mô phỏng | Graph không đổi; task giao đúng HM; 0 lời gọi adapter |
| **QS-16** | Safety | Patch chèn `email.send` thiếu bước duyệt; mẫu lên version mới đổi tên anchor | V09 chặn publish; rebase báo `ANCHOR_MISSING`, workflow vẫn chạy version cũ; cùng mẫu + patch luôn cùng `resolved_hash` |

---

## 12. Risks & Technical Debt (arc42 §11)

| # | Rủi ro | Khả năng | Ảnh hưởng | Giảm thiểu |
| :--- | :--- | :--- | :--- | :--- |
| **R1** | Compiler biên dịch sai ngữ nghĩa | Cao | Rất cao | Requirement Resolution, golden dataset, Graph F1, Static Validator, cho phép sửa graph |
| **R2** | Không lấy được CV tự động từ TopCV/Facebook | Cao | Cao | Ingest qua Gmail/upload; tìm partnership |
| **R3** | Gmail restricted scope cần CASA | Chắc chắn khi lên production | Cao | Demo ở *Testing mode*; dự trù ngân sách verification |
| **R4** | Vi phạm quy định bảo vệ dữ liệu cá nhân | Trung bình | Rất cao | Consent gate, che PII, retention, quyền xóa, audit không chứa PII |
| **R5** | LLM không ổn định hoặc bị đổi model | Trung bình | Trung bình | Pin version (danh sách model trong `contracts/core/pack.json`, validator V08), cache theo `input_hash`, regression test trên golden dataset |
| **R6** | Tự xây runtime phát sinh bug khó tìm | Trung bình | Cao | Chaos test có chủ đích (Phase 2 exit); đánh giá Temporal (ADR-003) |
| **R7** | Đối thủ lớn (Microsoft, Zapier, n8n) ra tính năng tương tự | Cao | Trung bình | Tập trung vào an toàn thực thi + thị trường nội địa |
| **R8** | CV dạng ảnh (Canva/scan) làm OCR sai hoặc chậm | Cao | Trung bình | OCR fallback, cờ `needs_review`, metric `ocr_fallback_rate`, QS-04 có kịch bản OCR |
| **R9** | Đối soát Gmail best-effort (index chậm, `Message-ID` có thể bị thay) | Trung bình | Cao | Cửa sổ 1/3/5 phút, list theo label `SENT`, kiểm chứng ở Phase 3; operator xử lý thủ công |
| **R10** | `pii_redactor` bỏ sót PII (tên lạ, định dạng số điện thoại lạ) | Trung bình | Trung bình | Kết hợp regex + NER; QS-09; bộ test PII tiếng Việt |
| **R11** | Doanh nghiệp không có SOP viết sẵn; quy trình nằm trong đầu trưởng nhóm | Cao | Cao | Cách vào (b): hội thoại từ base graph của Domain Pack; kiểm chứng H4 qua phỏng vấn |
| **R12** | Chỉ hỗ trợ Gmail làm mất phần thị trường dùng Microsoft 365 | Trung bình | Cao | Kiểm chứng H3; capability `email.send` độc lập provider nên thêm adapter Outlook (Microsoft Graph) không phải sửa lõi |
| **R13** | Onboarding phải có người hỗ trợ (Gmail *Testing mode*: thêm tay test user, token hết hạn 7 ngày) nên không mở rộng được | Chắc chắn ở MVP | Trung bình | Giới hạn pilot ≤ 10 tenant; buổi onboarding 60 phút có checklist; dự trù chi phí verification + CASA trước khi mở tự đăng ký |

---

## 13. Phạm vi Demo

### 13.1. Mục tiêu
Chứng minh 3 năng lực khác biệt: **(1) Reverse Onboarding**, **(2) Approval Integrity (chống TOCTOU) + Batch Approval**, **(3) Crash-safe execution (không gửi trùng)**.

### 13.2. In scope & Out of scope
* **In scope:**
  * Compiler: SOP/JD tiếng Việt → Policy & Graph IR/Patch, Requirement Resolution, Báo cáo độ phủ SOP, Static Validator.
  * Node: `trigger`, `llm_task`, `condition`, `switch`, `foreach`, `human_approval` (`decision` & `content`), `tool_call`.
  * Ingestion: trích text, OCR fallback, che PII.
  * Runtime: State Machine, Ledger + partial unique index, Artifact có version, Manifest gắn `ledger_id`, Reconciler.
  * Gmail (*Testing mode*), upload CV PDF; Calendar free/busy (tùy chọn).
  * 2 tenant; Docker Compose.
* **Out of scope (Roadmap):** Domain Pack signing/sandbox, RAG/`pgvector`, VS Code Extension, Sales Pack, OpenTelemetry đầy đủ, TopCV/Facebook API, CASA verification.

### 13.3. Kịch bản demo (≈ 4 phút)
1. Đăng ký bằng Google → chọn mẫu **"Sàng lọc CV & mời phỏng vấn"** → trả lời câu hỏi onboarding (tiêu chí, ngưỡng điểm, người duyệt). Graph hiển thị trên React Flow, Readiness **Đỏ** vì chưa kết nối Gmail. *(Phương án khác: dán SOP có sẵn, rồi hệ thống hỏi lại phần còn thiếu.)*
2. Kết nối Gmail → chạy thử 3 CV (không gửi gì) → publish; badge chuyển **Xanh**.
3. Upload 10 CV (có 2 CV dạng ảnh) → chấm điểm theo từng tiêu chí kèm trích dẫn bằng chứng.
4. **Batch Approval:** duyệt 6, sửa 1 email, từ chối 1. Run vẫn tiếp tục.
5. Sửa người nhận của 1 email đã duyệt bằng cách sửa trực tiếp DB → bị Policy Engine chặn.
6. Kill worker ngay lúc đang gửi → khởi động lại → đối soát qua `Message-ID` → **không gửi trùng**.
7. Dashboard: thời gian, chi phí, số CV, số email đã gửi; kèm log AI Gateway cho thấy không có PII.

### 13.4. Tiêu chí hoàn thành demo
* Mẫu Graph IR ở mục 6.1, mẫu agent `tpl_hr_screening_invite` và 10 SOP demo **qua validator trong CI**.
* Từ lúc đăng ký đến khi agent đạt Readiness Xanh: **< 10 phút** (QS-06); chạy thử gửi 0 email (QS-10).
* 10/10 SOP trong bộ demo biên dịch thành công.
* Kịch bản 4, 5 và 6 chạy đúng **10/10 lần liên tiếp**.
* QS-09: 0 PII trong request gửi tới LLM.
* Có video quay dự phòng; Gmail token được kết nối lại trong vòng 24 giờ trước buổi demo.

---

## 14. Lộ trình Triển khai & Kiểm thử

**Demo = Phase 0–5 (khoảng 11–13 tuần).** Frontend chạy **song song** từ tuần 3. Phase 6 làm sau demo.

| Giai đoạn | Thời lượng | Trọng tâm & Exit Criteria |
| :--- | :--- | :--- |
| **Phase 0: Foundation & Contracts** | 1–2 tuần | JSON Schema cho Graph IR / Capability (kèm `side_effect`) / Approval / Event, ERD, migration, CI chạy validator trên `contracts/examples/`. **Song song: phỏng vấn 10–20 HR.** *Exit:* mẫu 6.1 qua validator. |
| **Phase 1: Compiler MVP** | 3 tuần | SOP → Graph IR, Requirement Resolution, Static Validator, golden dataset **30 SOP**. *Exit:* Schema validity ≥ 98%, Graph F1 ≥ 80% (≥ 85% ở Demo). |
| **Phase 2: Runtime Reliability** | 3 tuần | State Machine, Ledger + partial index, Artifact/Manifest, Reconciler, Outbox, CV Ingestion + che PII. *Exit:* kill worker ở 5 thời điểm khác nhau → 0 trùng, 0 mất; QS-07, QS-08 pass. |
| **Phase 3: Integration MVP** | 2 tuần | Gmail send/read (`Message-ID`, đo độ trễ index), Calendar (client `id`), OAuth lifecycle. *Exit:* kiểm chứng R9. |
| **Track F: Web Studio** *(song song, tuần 3–10)* | ~6 tuần (1 người) | React Flow canvas, Readiness Badge, form làm rõ, Batch Approval, dashboard. |
| **Phase 5: HR Vertical Slice** | 2 tuần | Ghép end-to-end 7 bước với 10–100 CV, golden dataset **50 SOP**. *Exit:* tiêu chí 13.4. |
| **Pilot** *(sau Phase 5)* | 2–4 tuần | 2–3 doanh nghiệp dùng thử với dữ liệu thật (có consent). |
| **Phase 6: Production Hardening** | 3 tuần | Chaos test mở rộng, RLS isolation (100% truy vấn chéo tenant trả rỗng), OpenTelemetry, load test, backup/restore. |
| **Future Work** | Roadmap | RAG (`pgvector`), VS Code Extension, Sales Pack, đánh giá Temporal, CASA verification. |

**6 nhóm kiểm thử bắt buộc:**
1. **Compiler:** schema, Graph F1, ambiguity, unsafe action, adversarial SOP.
2. **Runtime failure:** crash trước/sau dispatch, lease hết hạn, hai worker claim đồng thời.
3. **Approval security:** sửa artifact sau khi duyệt, manifest hết hạn, dùng lại manifest, tạo ledger thứ hai.
4. **Multi-tenant:** truy cập chéo tenant ở DB, worker, connector, log.
5. **Integration:** OAuth hết hạn/bị thu hồi, 429/500, timeout, Calendar 409.
6. **Privacy:** QS-09, xóa ứng viên, consent gate.

---

## 15. Bảng thuật ngữ (arc42 §12)

| Thuật ngữ | Định nghĩa |
| :--- | :--- |
| **Graph IR** | Intermediate Representation dạng JSON chặt chẽ biểu diễn workflow, trung gian giữa LLM và Runtime. |
| **SOP** | Standard Operating Procedure: tài liệu mô tả quy trình nghiệp vụ chuẩn. |
| **Domain Pack** | Gói cấu hình nghiệp vụ (HR, Sales...) gồm manifest, base graph, capability requirements và policy. |
| **Capability** | Hành động trừu tượng (ví dụ `email.send`) độc lập với nhà cung cấp; có thuộc tính `side_effect`. |
| **Side effect (`none / internal / external`)** | Mức tác động của capability; `external` (gửi ra thế giới bên ngoài) bắt buộc phải được duyệt. |
| **Adapter / Connector** | Thành phần nối Capability với hệ thống thật; connector thuộc tenant hoặc user. |
| **Artifact** | Nội dung cụ thể sẽ được thực thi (ví dụ email đã render), có version; manifest trỏ tới một version cụ thể. |
| **Checkpoint** | Điểm dừng bền vững chờ con người duyệt hoặc xử lý sự cố. |
| **Approval Manifest** | Bản ghi bất biến chứa hash artifact, capability, connector và policy đã được phê duyệt cho một item. |
| **Batch Approval** | Duyệt hàng loạt nhưng vẫn sinh một manifest riêng và hash riêng cho từng item. |
| **Tool Execution Ledger** | Sổ cái ghi mọi lời gọi capability có side effect; partial unique index đảm bảo tối đa một lần thực thi hiệu lực. |
| **Reconciliation** | Đối soát với provider để xác định thao tác `UNKNOWN` đã xảy ra hay chưa. |
| **Pseudonymization (che PII)** | Thay PII bằng token trước khi gửi LLM; giá trị thật lưu trong `pii_vault`. |
| **Reverse Onboarding** | Hệ thống tự đọc SOP và yêu cầu người dùng cấp đúng quyền/dữ liệu còn thiếu. |
| **Readiness Badge** | Nhãn Xanh/Vàng/Đỏ cho biết node đã đủ điều kiện chạy hay chưa (mục 5.5). |
| **Agent Template** | Mẫu agent trong danh mục của Domain Pack: graph mặc định + câu hỏi onboarding (mục 5.6). |
| **Installed Agent** | Bản cài một mẫu agent của một tenant, ghim theo version mẫu. |
| **Preview Run** | Chạy thử trên dữ liệu thật nhưng mọi thao tác ghi/gửi đều bị bỏ qua (`SKIPPED: PREVIEW`). |
| **DPA** | *Data Processing Agreement*: thỏa thuận xử lý dữ liệu giữa tenant (bên kiểm soát) và nền tảng (bên xử lý). |
| **TOCTOU** | *Time-of-Check to Time-of-Use*: dữ liệu bị thay đổi giữa lúc duyệt và lúc thực thi. |
| **Tier 1 / 2 / 3** | Ba cấp tích hợp: Native API, Partner/Enterprise API, Assisted Draft. |

---

## Phụ lục A: API Contract chính (REST, JSON)

Tất cả endpoint yêu cầu xác thực. Tenant được suy ra từ session, không nhận `tenant_id` từ client.

| Method & Path | Mô tả | Role tối thiểu |
| :--- | :--- | :--- |
| `POST /v1/signup` | Sau khi đăng nhập Google lần đầu: tạo tenant + user `tenant_admin` | (người dùng mới) |
| `PUT /v1/tenant/settings` | Tên công ty, domain cho phép, thời hạn lưu dữ liệu… | `tenant_admin` |
| `POST /v1/tenant/dpa/accept` | Xác nhận DPA `{dpa_version}` | `tenant_admin` |
| `POST /v1/invitations` · `POST /v1/invitations/{token}/accept` | Mời đồng nghiệp, gán role / chấp nhận lời mời | `tenant_admin` / người được mời |
| `GET /v1/agent-catalog` | Danh sách mẫu agent của các pack | `viewer` |
| `POST /v1/agents/install` | `{template_id}` → `installed_agent_id`, `workflow_id` (DRAFT) | `workflow_editor` |
| `GET /v1/agents/{id}/onboarding` | Câu hỏi onboarding + checklist + Readiness | `workflow_editor` |
| `PUT /v1/agents/{id}/onboarding/answers/{parameter_id}` | Trả lời một câu hỏi → ghi vào graph/cài đặt, trả về kết quả validator | `workflow_editor` |
| `POST /v1/jobs` · `PUT /v1/jobs/{id}` | Tạo/sửa vị trí tuyển dụng: HM, recruiter, cấp bậc mở, preset duyệt (kiểm tra J01–J03) | `hr_manager` |
| `POST /v1/scoring-policies` | Tạo Scoring Policy (AI đề xuất từ JD, kiểm tra S01–S06) | `hr_manager` |
| `POST /v1/approval-policies` | Tạo Approval Policy (kiểm tra A01–A04) | `hr_manager` |
| `POST /v1/workflows/{id}/patches` | Sửa graph bằng patch (kiểm tra G01–G05 + V01–V11) | `workflow_editor` |
| `POST /v1/sop-documents` | Upload/dán SOP | `workflow_editor` |
| `POST /v1/compilations` | Tạo job biên dịch (bất đồng bộ) → `compilation_id` | `workflow_editor` |
| `GET /v1/compilations/{id}/events` | SSE: tiến độ, câu hỏi làm rõ, kết quả validator | `workflow_editor` |
| `POST /v1/compilations/{id}/answers` | Trả lời câu hỏi làm rõ | `workflow_editor` |
| `POST /v1/workflows/{id}/versions` | Publish `workflow_version` (yêu cầu không còn node Đỏ) | `workflow_editor` |
| `GET /v1/workflows/{id}/readiness` | Readiness Badge từng node | `viewer` |
| `POST /v1/connectors/{provider}/oauth/start` · `GET /v1/connectors/oauth/callback` | Kết nối OAuth | `tenant_admin` |
| `POST /v1/candidates/upload` | Upload CV kèm thông tin consent → `candidate_id[]` | `workflow_editor` |
| `POST /v1/runs` | Tạo run: `{workflow_version_id, inputs, candidate_ids, mode: "live" \| "preview"}` | `workflow_editor` |
| `GET /v1/runs/{id}` | Trạng thái run, budget, tiến độ theo item | `viewer` |
| `GET /v1/approval-batches/{id}` | Danh sách artifact đã render cần duyệt | `hr_manager` |
| `PUT /v1/artifacts/{id}` | Sửa artifact → tạo version mới | `hr_manager` |
| `POST /v1/approval-batches/{id}/decisions` | `{approve: [{item_index, artifact_version}], reject: [item_index]}` | `hr_manager` |
| `GET /v1/operations?status=UNKNOWN` · `POST /v1/operations/{ledger_id}/resolve` | Xem và xử lý thủ công thao tác `UNKNOWN` | `operator` |
| `POST /v1/candidates/{id}/erase` | Xóa dữ liệu ứng viên theo yêu cầu | `tenant_admin` |
