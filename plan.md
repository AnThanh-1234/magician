# KẾ HOẠCH TRIỂN KHAI

Tài liệu kiến trúc: [README.md](README.md) (SAD v1.6) · Tùy biến quy trình: [DD-01](docs/design/DD-01_tuy_bien_quy_trinh.md) · Phân định Tự xây vs. Dùng sẵn: [ADR-014](docs/design/ADR-014_build_vs_reuse.md). Kế hoạch này chia mục 14 của SAD thành các việc cụ thể, kiểm tra được.

**Mục tiêu:** demo HR Recruitment Agent chạy end-to-end trong **~12 tuần** (Phase 0–5) với đội 2–3 người.
**Quy ước:** `[ ]` chưa làm · `[~]` đang làm · `[x]` xong. Mỗi phase chỉ được coi là xong khi đạt **Exit Criteria**.

---

## 0. Cấu trúc repo dự kiến

```
.
├── README.md                 # SAD v1.6 (ERD hợp nhất ở mục 5.3)
├── plan.md                   # file này
├── docs/design/              # DD-01 (tùy biến quy trình), ADR-014 (Build vs. Reuse Matrix)
├── contracts/                # Nguồn sự thật: JSON Schema (Phase 0)
│   ├── core/                 # Lõi, dùng chung mọi nghiệp vụ
│   │   ├── graph_ir/         # graph.schema.json, expression.schema.json, graph_patch.schema.json
│   │   ├── approval/         # artifact.schema.json, manifest.schema.json
│   │   ├── run/              # config_snapshot.schema.json
│   │   ├── events/           # envelope + workflow.published, run.created, checkpoint.created, operation.unknown
│   │   ├── capability.schema.json
│   │   ├── capabilities.json # email.send, calendar.freebusy, calendar.book
│   │   ├── types/            # ArtifactRef, EmailTemplate, RenderedEmail, PolicyRef
│   │   └── policy/           # sensitive_terms.json, scoring/approval policy, tier/approval preset schema
│   └── domain_packs/
│       └── hr/               # Domain Pack đầu tiên
│           ├── pack.json, capabilities.json   # candidate.update_status
│           ├── types/        # CvDocument, CandidateProfile, ScreeningResult, JobContext
│           ├── scoring_policies/, tier_presets/, approval_policies/, approval_presets/   # policy-as-data (DD-01)
│           ├── job_requisition.schema.json
│           ├── templates/    # tpl_hr_screening_invite.json (mẫu agent cho danh mục, SAD 5.6)
│           └── examples/     # hr_screening.v1_6.json, jobs/, patches/, runtime/, invalid/ (26 mẫu sai + expected.json)
├── backend/                  # Python: FastAPI app + worker
│   ├── app/                  # platform-api, ai-compiler, integration-gateway (module riêng)
│   ├── worker/               # execution-worker, reconciler, outbox_publisher
│   ├── validator/            # Static Validator (dùng chung cho CI và compiler): python -m validator <file>
│   ├── migrations/           # SQL migrations (Alembic)
│   └── tests/
├── web/                      # Next.js + React Flow (Track F)
├── eval/                     # Golden dataset SOP + script tính Graph F1
├── docker-compose.yml        # app, worker, postgres, minio
└── .github/workflows/ci.yml  # lint, test, validate contracts/examples
```

---

## 1. Lịch tổng quan

| Tuần | Backend (người A) | Backend / AI (người B) | Frontend (người C, Track F) |
| :--- | :--- | :--- | :--- |
| 1–2 | **Phase 0:** contracts, validator, ERD, migrations, CI | Phase 0: Expression AST, phỏng vấn HR | — (tham gia phỏng vấn HR) |
| 3–5 | **Phase 2:** state machine, queue, ledger | **Phase 1:** compiler, golden dataset 30 SOP | Khung Next.js, auth, React Flow canvas |
| 6–7 | Phase 2: artifact/manifest, reconciler, outbox | Phase 2: CV ingestion, OCR, che PII | Readiness Badge, form làm rõ yêu cầu |
| 8–9 | **Phase 3:** Gmail, Calendar, OAuth | Phase 1 (tiếp): nâng Graph F1, mở rộng 50 SOP | Batch Approval UI |
| 10–11 | **Phase 5:** ghép end-to-end | Phase 5: chạy eval, đo chi phí | Dashboard, hoàn thiện UI |
| 12 | Diễn tập demo 10/10, quay video dự phòng | | |
| 13+ | Pilot 2–3 doanh nghiệp → Phase 6 | | |

> Đội chỉ có 2 người: gộp cột B vào A và C, rồi cộng thêm khoảng 3–4 tuần.

---

## 2. Phase 0: Foundation & Contracts (tuần 1–2)

**Mục tiêu:** chốt các contract **trước khi** viết logic, để mẫu IR không còn tự vi phạm validator như ở các bản SAD trước.

### 2.1. Contracts (`contracts/`)
- [x] `core/graph_ir/graph.schema.json`: gốc (`schema_version`, `inputs_schema`, `variables`, `nodes`, `edges`, `budget`), `additionalProperties: false` ở mọi object.
- [x] Discriminated union theo `type`: `trigger`, `llm_task`, `condition`, `foreach`, `human_approval`, `tool_call` (SAD 6.2).
- [x] `core/graph_ir/expression.schema.json`: AST với allowlist 13 toán tử, toán hạng `ref` / `value` (SAD 6.3).
- [x] Capability registry: `core/capabilities.json` (`email.send`, `calendar.book` external; `calendar.freebusy` none) + `domain_packs/hr/capabilities.json` (`candidate.update_status` internal).
- [x] Kiểu dữ liệu: core (`ArtifactRef`, `EmailTemplate`, `RenderedEmail`, `PolicyRef`), hr (`CvDocument`, `CandidateProfile`, `ScreeningResult`, `JobContext`).
- [x] `approval/manifest.schema.json`, `approval/artifact.schema.json`, `run/config_snapshot.schema.json` + ví dụ mẫu trong `domain_packs/hr/examples/runtime/`.
- [x] `events/*.schema.json`: `envelope`, `workflow.published`, `run.created`, `checkpoint.created`, `operation.unknown`.
- [x] `domain_packs/hr/examples/hr_screening.v1_6.json`: copy từ SAD 6.1 (test đảm bảo README và file luôn giống nhau).
- [x] `core/agent_template.schema.json` + mẫu agent `domain_packs/hr/templates/tpl_hr_screening_invite.json` (8 câu hỏi onboarding, SAD 5.6); capability có `connector_provider`.
- [x] Policy-as-data (DD-01 Phase 0): Scoring Policy, Tier Preset, Approval Policy, Approval Preset, Job Requisition, Graph Patch (schema + mẫu).
- [x] `examples/invalid/*.json`: **26 mẫu sai** (sinh bằng `backend/tools/gen_invalid_examples.py`, CI kiểm tra không lệch) (phủ đủ V01–V11), mỗi mẫu ứng với một luật validator (node không tồn tại, `ref` sai phạm vi, external thiếu approval, cycle, sai kiểu khi so sánh...).

### 2.2. Static Validator (`backend/validator/`)
Các luật kiểm tra (SAD 6.4, bước 5):
- [x] V01: hợp lệ JSON Schema.
- [x] V02: `node_id` duy nhất và đúng định dạng.
- [x] V03: mọi node được nhắc trong `edges`, `body`, `entry`, `requires_approval` đều tồn tại.
- [x] V04: DAG, không có cycle ngoài `foreach`; node trong body không có edge ra ngoài body.
- [x] V05: `condition` có đúng 2 edge ra (`when: true/false`); `switch` phủ đủ giá trị enum, không có nhánh chết; `human_approval` chỉ dùng `approved`/`rejected`/`timed_out`.
- [x] V06: mọi `ref` resolve được trong phạm vi hợp lệ (`inputs`, `vars`, `trigger`, `item.<item_var>`, `job.*`, `nodes.<id>.output` của node dominator).
- [x] V07: kiểu dữ liệu khớp ở mức field (đối chiếu `output_schema` / `inputs_schema` / `trigger_schema`).
- [x] V08: capability tồn tại trong registry, đúng `capability_version`.
- [x] V09: node có `side_effect = external` phải có `requires_approval` trỏ tới một `human_approval` `purpose: content` nằm trên mọi đường đi tới nó.
- [x] V10: node thực thi có đủ `timeout_ms`, `retry_policy`, `on_error`.
- [x] V11 / S06: chặn tiêu chí nhạy cảm trong Scoring Policy (danh sách từ khóa và biến đại diện, SAD 9.5).
- [x] S01–S06 (Scoring Policy, Tier Preset), A01–A04 (Approval Policy, Preset), J01–J03 (Job), G01–G05 (Graph Patch, `resolved_hash`).
- [x] T01–T03 cho mẫu agent: schema; target trỏ đúng vị trí và default khớp graph; biến `tenant_config` và capability cần kết nối đều có câu hỏi.
- [x] M01–M03 (Artifact & Approval Manifest, gồm kiểm tra canonical SHA-256 Unicode NFC), C01–C02 (Run Config Snapshot), E01–E02 (Outbox Events).
- [x] Output lỗi dạng có cấu trúc `{rule, node_id, path, message}`, để compiler dùng được trong vòng tự sửa.

### 2.2b. Kiến trúc & Mô hình dữ liệu hợp nhất
- [x] Hợp nhất ERD lõi và ERD tùy biến quy trình thành một mô hình duy nhất tại `README.md` mục 5.3.
- [x] Chốt [ADR-014](docs/design/ADR-014_build_vs_reuse.md): phân định ranh giới Tự xây (Core IP) vs. Tái sử dụng Module mở (`Docling`, `Microsoft Presidio`, `PgQueuer`/`Procrastinate`, `elkjs`) và Managed API sau ranh giới PII.

### 2.3. Database & hạ tầng
- [ ] `docker-compose.yml`: postgres 16, minio, app, worker.
- [ ] Migrations cho toàn bộ bảng trong ERD (SAD 5.3), kèm `tenant_id` + RLS + `FORCE RLS` trên mọi bảng nghiệp vụ.
- [ ] Hai role DB: `migrator` (owner) và `app` (không bypass RLS); `REVOKE UPDATE, DELETE` trên `audit_logs` cho `app`.
- [ ] Partial unique index của ledger (SAD 7.2).
- [ ] Helper `with_tenant(tenant_id)` mở transaction và `SET LOCAL app.tenant_id`.

### 2.4. CI
- [x] Lint (ruff) và pytest. *(mypy: thêm sau)*
- [x] Job `validate-contracts`: mẫu hợp lệ **phải pass**, mọi mẫu trong `examples/invalid/` **phải fail đúng luật**.
- [ ] Test RLS cơ bản: tenant A không đọc được dữ liệu của tenant B.

### 2.5. Song song: kiểm chứng người dùng
Kịch bản, mẫu ghi chép và quy tắc ra quyết định: [research/interview_guide.md](research/interview_guide.md). Khách hàng mục tiêu và giả định H1–H6: README mục 1.5.
- [ ] Phỏng vấn 10–20 HR (8–10 doanh nghiệp, 3–5 agency, 2–3 đối chứng), ghi lại: quy trình thật, số CV mỗi đợt, thời gian lọc, công cụ đang dùng, nỗi lo khi để AI gửi email.
- [ ] Thu thập 10 SOP tuyển dụng thật (đã ẩn danh) làm hạt giống cho golden dataset.
- [ ] Tổng hợp vào `research/synthesis.md`; kết luận H1–H6 **trước khi bắt đầu Phase 2**.
- [ ] Nếu H4 cho thấy đa số không có quy trình viết sẵn: thêm base graph HR + luồng hội thoại vào Phase 1 (R11).

**Exit Criteria Phase 0:**
- `hr_screening.v1_6.json` và toàn bộ policy/preset/template/job/patch/runtime contracts qua validator; 26/26 mẫu sai bị bắt đúng luật V01–V11.
- Migrations chạy sạch; test RLS chéo tenant pass.
- CI xanh.

---

## 3. Phase 1: Compiler MVP (tuần 3–5, cải thiện tiếp tới tuần 9)

- [x] Chốt LLM provider và model (ADR-008): Claude Opus 5.5 cho Compiler, Claude Haiku 5.5 cho runtime; danh sách model trong `contracts/core/pack.json`, validator V08 kiểm tra.
- [ ] Viết AI Gateway bằng Anthropic Python SDK: pin model, `effort`, structured outputs, prompt caching (system prompt + scoring policy), Batch API cho sàng lọc, log request đã redact, cache theo `input_hash`, đếm token và chi phí.
- [ ] Đo chi phí thật trên golden dataset (QS-05 < 0.01 USD/CV); nếu Haiku chấm điểm chưa đạt thì thử Sonnet 5.5 cho `score_cv`.
- [ ] Pipeline 7 giai đoạn dạng job bất đồng bộ; stream tiến độ qua SSE.
- [ ] Requirement Resolution: sinh câu hỏi làm rõ kèm loại thông tin thiếu (config / connector / policy).
- [ ] Vòng tự sửa: lỗi validator được đưa lại cho LLM, tối đa 2 lần.
- [ ] Dry-run với mock sinh từ `output_schema`.
- [ ] `eval/`: định dạng golden case (SOP, graph mong đợi, danh sách chỗ mơ hồ), script tính Schema validity, Graph F1, Condition accuracy, Ambiguity recall/precision.
- [ ] Golden dataset **30 SOP** (tuần 5), **50 SOP** (tuần 9).

- [ ] **Onboarding theo mẫu (cách vào b):** áp câu trả lời vào graph/cài đặt theo `target`, chạy validator sau mỗi câu, trả Readiness.
- [ ] Tạo rubric từ mô tả tự do: AI đề xuất tiêu chí + anchor + tier, kiểm tra S01–S06, HR chỉnh; báo cáo độ phủ khi dịch SOP/JD thành policy (DD-01 11.1).

**Exit Criteria:** Schema validity ≥ 98%, Graph F1 ≥ 80% trên 30 SOP (Demo: ≥ 85% trên 50 SOP).

---

## 4. Phase 2: Runtime Reliability (tuần 3–7)

- [ ] Queue trên Postgres: claim bằng `SKIP LOCKED`, lease 60 giây, heartbeat 20 giây, trả job về `PENDING` khi lease hết hạn.
- [ ] State machine cho Run và Node đúng sơ đồ SAD 7.1, kèm quy tắc tổng hợp trạng thái run. Viết dạng bảng transition để test được.
- [ ] Executor cho từng loại node; `foreach` với `max_concurrency`.
- [ ] Evaluator cho Expression AST (dùng chung type-checker với validator).
- [ ] Hàm `post_process` đã đăng ký: `scoring_policy_evaluate` (DD-01 6.4, test với ví dụ 65.0 → B / review / middle).
- [ ] Executor `switch` và OR-join (cạnh không được kích hoạt → `SKIPPED`).
- [ ] Approval task theo Approval Policy: resolve người duyệt (role / relation / users / group), mode any/all/quorum, ttl, escalate, `PAUSED (NO_ELIGIBLE_APPROVER)`.
- [ ] Snapshot policy + resolved graph vào config snapshot của run.
- [ ] Execution Budget: tính `base + per_item × n` lúc bắt đầu run, `PAUSED` khi vượt ngưỡng.
- [ ] Artifact có version, render template với `pii_vault`.
- [ ] Approval Manifest + consume gắn `ledger_id`; giao thức T1 → gọi API → T2 (SAD 7.2).
- [ ] Reconciler: quét dòng `DISPATCHING` quá lease → `UNKNOWN` → đối soát theo provider.
- [ ] Transactional Outbox + publisher + `processed_events` + DLQ.
- [ ] CV Ingestion: PyMuPDF → OCR fallback → `pii_redactor` (regex + NER) → `candidates` (chặn khi thiếu consent).
- [ ] **Preview run** (`mode = preview`): node `internal`/`external` → `SKIPPED: PREVIEW`, không tạo ledger/manifest. *Exit:* QS-10.
- [ ] **Bộ test chaos:** kill worker ở 5 điểm (trước T1, sau T1, trong lúc gọi API, sau khi gọi API, sau T2) với một adapter giả có thể bật/tắt lỗi.

**Exit Criteria:** 5 kịch bản crash → 0 trùng, 0 mất. QS-07 (batch duyệt một phần), QS-08 (ledger thứ hai bị chặn lúc INSERT), QS-02 (sửa artifact sau khi duyệt bị chặn) đều pass.

---

## 5. Phase 3: Integration MVP (tuần 8–9)

- [ ] Google Cloud project ở chế độ *Testing*, thêm test user.
- [ ] OAuth: connect, refresh, xử lý bị thu hồi, lưu token bằng envelope encryption; trạng thái connector được đưa vào Readiness.
- [ ] Adapter `email.send`: đặt `Message-ID` từ `idempotency_key`.
- [ ] **Thí nghiệm R9:** gửi khoảng 50 email, đo (a) Gmail có giữ nguyên `Message-ID` không, (b) độ trễ trước khi `rfc822msgid:` tìm thấy. Cập nhật lại cửa sổ 1/3/5 phút theo số liệu thật.
- [ ] Adapter `calendar.freebusy`, `calendar.book` (client event `id`, xử lý 409).
- [ ] Circuit breaker, backoff theo `Retry-After`, timeout theo provider.

- [ ] **Đăng ký & tenant (SAD 5.6):** `POST /v1/signup`, `tenant_settings` (gồm xác nhận DPA), lời mời đồng nghiệp, danh mục agent, `installed_agents` + trạng thái `DRAFT → CONFIGURING → READY → ACTIVE`, hạn mức CV/tháng.

**Exit Criteria:** kết quả thí nghiệm R9 được ghi vào README (mục 7.2). Gửi thật 20 email qua run → 0 trùng.

---

## 6. Track F: Web Studio (tuần 3–11, song song)

- [ ] Khung Next.js, đăng nhập (Google OIDC), chọn tenant, phân quyền theo role.
- [ ] **Onboarding wizard:** đăng ký → cài đặt công ty + DPA → mời đồng nghiệp → chọn mẫu agent → hỏi đáp từng câu (Readiness cập nhật theo từng câu trả lời) → kết nối hộp thư → chạy thử → publish; kèm checklist tiến độ.
- [ ] Màn hình dán SOP + luồng câu hỏi làm rõ (SSE) (cách vào a).
- [ ] React Flow canvas hiển thị Graph IR, Readiness Badge Xanh/Vàng/Đỏ trên từng node, panel chi tiết node.
- [ ] Trang Connectors (OAuth connect / trạng thái).
- [ ] Upload CV kèm consent; trang chi tiết run (tiến độ từng item, điểm từng tiêu chí kèm trích dẫn bằng chứng).
- [ ] **Batch Approval:** bảng email đã render, duyệt / từ chối / sửa từng dòng, highlight nội dung `untrusted`.
- [ ] Trang Operator: danh sách thao tác `UNKNOWN`, nút xử lý.
- [ ] Dashboard: thời gian, chi phí, số CV, số email đã gửi.

---

## 7. Phase 5: HR Vertical Slice (tuần 10–11) & Demo (tuần 12)

- [ ] Ghép end-to-end 7 bước của kịch bản demo (SAD 13.3).
- [ ] Bộ dữ liệu demo: 10 CV giả lập (trong đó 2 CV dạng ảnh), 10 SOP demo.
- [ ] Đo QS-04 (100 CV), QS-05 (chi phí/CV), QS-06 (đăng ký → agent Xanh < 10 phút), QS-09 (0 PII trong request gửi LLM), QS-10 (chạy thử gửi 0 email).
- [ ] Diễn tập: kịch bản 4, 5 và 6 chạy đúng **10/10 lần liên tiếp**.
- [ ] Quay video dự phòng; kết nối lại Gmail trong vòng 24 giờ trước buổi demo.
- [ ] Chuẩn bị pitch deck (vấn đề, kết quả phỏng vấn HR, demo, chỉ số, roadmap) và slide bảo vệ đồ án (kiến trúc, ADR, Quality Scenarios, kết quả test).

**Exit Criteria:** toàn bộ tiêu chí trong SAD 13.4.

---

## 8. Sau demo

- [ ] Pilot 2–3 doanh nghiệp (có consent), thu thập số liệu thời gian tiết kiệm được và phản hồi.
- [ ] **Onboarding có hỗ trợ cho pilot** (R13): thêm tài khoản Google của khách vào test user; buổi 60 phút đi qua 8 bước; nhắc kết nối lại Gmail mỗi tuần; ghi lại các bước khách bị vướng vào `research/`.
- [ ] Ước tính chi phí và thời gian cho Google verification + CASA (điều kiện để mở tự đăng ký).
- [ ] Phase 6: chaos test mở rộng, test RLS toàn diện, OpenTelemetry, load test, backup/restore.
- [ ] Đánh giá lại ADR-003 (Temporal) dựa trên số bug runtime gặp phải.

---

## 9. Rủi ro cần theo dõi hằng tuần

| Rủi ro | Dấu hiệu cảnh báo sớm | Phản ứng |
| :--- | :--- | :--- |
| R1: Compiler sai | Graph F1 < 70% ở tuần 5 | Thu hẹp phạm vi SOP; dùng base graph của Domain Pack và chỉ để LLM điền tham số |
| R6: Runtime có bug | Test chaos fail sau tuần 7 | Cắt bớt tính năng (Calendar), dồn người vào runtime |
| R8: OCR | `ocr_fallback_rate` > 40% trên CV thật | Dùng LLM đa phương thức trên ảnh đã che vùng PII |
| R9: Đối soát Gmail | `Message-ID` bị Gmail thay | Đối soát bằng header tùy chỉnh và tìm theo subject + thời gian; ghi rõ giới hạn |
| Trễ tiến độ | Phase 2 chưa đạt exit ở tuần 8 | Bỏ Calendar, demo chỉ dùng email |

---

## 10. Việc tiếp theo ngay

1. [x] Contracts Phase 0 hoàn chỉnh (core + HR pack + `approval/` + `run/` + `events/`), Static Validator (`V01–V11`, `S/A/J/G/T`, `M/C/E`), 26 mẫu sai, ERD hợp nhất v1.6, [ADR-014](docs/design/ADR-014_build_vs_reuse.md) (Build vs. Reuse), 162 test, CI.
2. [ ] `docker-compose.yml` (postgres 16, minio) + migrations toàn bộ ERD hợp nhất với RLS (mục 2.3).
3. [ ] Test RLS chéo tenant trong CI (Postgres service container).
4. [ ] Chạy 3 mini-spikes thực nghiệm (Gmail `Message-ID` R9, `Docling` + `Presidio` trên CV tiếng Việt R8/R10, chi phí prompt chấm CV QS-05) và đặc tả `DD-02` / `DD-03` / `DD-04`.
5. [ ] Bắt đầu phỏng vấn HR (mục 2.5 + H7–H10).
