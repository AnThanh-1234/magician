# KẾ HOẠCH TRIỂN KHAI MVP (TỐI ƯU VỚI MÃ NGUỒN MỞ)

> Kiến trúc hệ thống: [README.md](README.md) · Hướng dẫn code & Validator: [docs/CODE.md](docs/CODE.md)
> **Mục tiêu:** Đưa hệ thống chạy end-to-end trong **~10–12 tuần** (đội 2–3 người) bằng cách chỉ migrate **16 bảng DB lõi** và tận dụng các dự án GitHub mở (`DBOS`, `Nango`, `Docling`, `Presidio`, `React Flow + elkjs`).

---

## 1. Trạng thái hiện tại (Phase 0)

- [x] **Contracts & Static Validator hoàn chỉnh:** `contracts/core/` + 2 gói đối chứng (`order_inbox` Lite & `hr` Enterprise), **45 luật kiểm chứng tĩnh**, 26 mẫu sai, **188 unit tests**, CI GitHub Actions xanh.
- [x] **Tài liệu & Bộ ảnh tinh gọn:** Rút về đúng 3 file (`README.md`, `docs/CODE.md`, `plan.md`) + 6 cặp ảnh sơ đồ.
- [x] **Hạ tầng DB MVP:** `docker-compose.yml` (PostgreSQL 16, MinIO, Nango) + Alembic migration **16 bảng lõi** (gồm `CONVERSATION_SESSIONS` cho hội thoại nhiều lượt & Human Takeover) kèm `FORCE RLS`, tách schema `dbos`, partial unique index của `TOOL_EXECUTION_LEDGER` và test cô lập chéo tenant trong CI.

---

## 2. Lộ trình Code MVP (Tuần 2–12 — Đã rút gọn nhờ GitHub Open-Source)

| Giai đoạn | Thời lượng | Hạng mục code cốt lõi | Tiêu chí hoàn thành (Exit Criteria) |
| :--- | :---: | :--- | :--- |
| **Phase 1: AI Compiler & Learned Rules** | Tuần 2–4 | • `AiGateway` dùng `anthropic` SDK (Structured Outputs, Prompt Caching, Regex 0-PII).<br>• Biên dịch Prompt/SOP → Policy & Graph Patch + Báo cáo độ phủ (`✅/❓/⚠️`) + vòng tự sửa 2 lần với `backend/validator/`.<br>• Tập `eval/` gồm 20–30 SOP/Prompt mẫu (gồm cả đơn đặt hàng & sàng lọc CV). | Schema validity ≥ 98%, 0% câu SOP bị bỏ sót không nhãn, chi phí < 0.01 USD/lượt. |
| **Phase 2: Durable Runtime & Ledger** | Tuần 3–6 | • Dùng **`dbos-inc/dbos-transact-py`** trên PostgreSQL (chỉ truyền UUID qua `@DBOS.workflow`/`@step`, 0 PII).<br>• Viết lõi nghiệp vụ: Expression AST evaluator, `scoring_policy_evaluate`, `order_guardrail_evaluate` (kiểm `cutoff_time` & `daily_capacity`), `Learned Rules`, `CONVERSATION_SESSIONS` (ghép nhiều lượt + **Human Takeover** `ai_paused_until` + rate-limit 3 lượt/phiên) và `schedule.cron` Digest cuối ngày.<br>• Giao thức ghi 2 pha `T1 → Call → T2`, TOCTOU Manifest, Reconciler `UNKNOWN`, Saga Compensation khi lỗi giữa Sheet & Calendar, Preview Run (`SKIPPED: PREVIEW`) và nút **Undo** gói Lite.<br>• Ingestion CV bằng **`Docling`** + **`Microsoft Presidio`** (VN regex + local NER). | Chaos test kill worker ở 5 thời điểm → **0 trùng, 0 mất**; sửa artifact sau duyệt bị chặn 100% (QS-02); 0 PII gửi tới LLM & bảng `dbos.*` (QS-09). |
| **Phase 3: Tích hợp qua Nango** | Tuần 6–8 | • Dựng **`NangoHQ/nango`** (self-hosted) quản lý OAuth & refresh token cho Gmail, Google Sheets, Google Calendar, Telegram/Zalo.<br>• Adapter `email.send` (`Message-ID` + đo độ trễ index `rfc822msgid:` — R9), `sheet.append/update/void_row` (nhúng cột `idempotency_key` + sanitize công thức `= + - @`), `calendar.schedule/cancel_slot`, `chat.reply/notify_owner` + xác thực HMAC & chống replay ≤ 5 phút cho mọi webhook. | Gửi thật 20 email & ghi/sửa 20 đơn Sheet → 0 trùng, 0 Formula Injection; bấm Undo hoàn tác sạch cả Sheet và Calendar. |
| **Track F: Web Studio** *(song song)* | Tuần 3–10 | • Next.js + `@xyflow/react` + `elkjs` (tự dàn trang DAG + Readiness Xanh/Vàng/Đỏ).<br>• Ô nhập Prompt + luồng câu hỏi làm rõ (SSE) + bảng **Batch Approval** (`@tanstack/react-table`, tô sáng `untrusted`) + hộp duyệt 3 lựa chọn sinh `Learned Rule`. | Đăng ký → kết nối → chạy thử → publish đạt Readiness Xanh trong < 10 phút. |
| **Phase 4: Ghép End-to-End & Demo** | Tuần 10–12 | • Ghép hoàn chỉnh 2 kịch bản demo: *(A) Gói Lite đặt hàng qua Chat + Ca lạ học Rule + Undo* và *(B) Gói Enterprise lọc 10 CV (2 CV ảnh) + Batch Approval + Crash Recovery*.<br>• Diễn tập chạy đúng **10/10 lần liên tiếp** + quay video dự phòng. | Đạt toàn bộ QS-01, QS-02, QS-05, QS-09, QS-10, QS-17, QS-18. |

---

## 3. Phạm vi Để sang Phase Sau (Roadmap — Không code ở MVP)

* Cây tổ chức đa tầng (`ORG_UNITS`, `CUSTOM_ROLES`, `ORG_MEMBERSHIPS`) & Đa Agent phân vùng (`SCOPED_AGENTS`).
* Ủy quyền duyệt tạm thời khi vắng mặt (**Delegation / Out-of-Office**), tra bảng giá & xác nhận cọc QR (B2B), chống trùng khách hàng/ứng viên đa kênh (SĐT `+84` / Email).
* Giao diện gắn khóa AI riêng (**Enterprise BYOK**) & Đóng gói **Self-Hosted On-Premise Docker** + License Key.
* Tích hợp Outlook / Microsoft 365 (đã mở sẵn qua Nango + `CapabilityAdapter`), Chrome Extension Tier 3 cho Zalo Web cá nhân, duyệt nhanh cho Hiring Manager qua Magic Link, Google CASA verification.

---

## 4. Checklist Kiểm chứng Khách hàng (Phỏng vấn 10–15 người trước khi code sâu Phase 2)

Nguyên tắc phỏng vấn: *hỏi việc đã xảy ra ("Lần gần nhất anh/chị..."), hỏi con số cụ thể, nói < 20% thời lượng, không thu thập PII ứng viên/khách hàng.*

| # | Giả định cần kiểm chứng | Điều kiện đạt | Nếu sai thì điều chỉnh gì? |
| :--- | :--- | :--- | :--- |
| **H1** | Việc đọc tin nhắn đặt đơn (Lite) hoặc lọc CV (Enterprise) nằm trong top 2 việc tốn thời gian nhất | ≥ 60% xác nhận | Đổi điểm vào sang bước đau hơn |
| **H2** | Khối lượng đủ lớn (≥ 20 đơn/ngày ở Lite hoặc ≥ 300 CV/tháng ở Enterprise) | ≥ 50% đạt | Thu hẹp phân khúc sang Headhunter / Shop bán sỉ |
| **H3** | Đang dùng Gmail / Google Workspace (hay Outlook/Zalo là chính) | ≥ 50% dùng kênh MVP | Ưu tiên Telegram/Zalo hoặc Outlook sớm qua Nango |
| **H4** | Người dùng muốn nhập Prompt / hội thoại mẫu hơn là tự kéo dây sơ đồ như n8n | ≥ 70% đồng ý | Giữ vững UX hội thoại + Báo cáo độ phủ |
| **H5** | Cơ chế *Undo nhanh (Lite)* / *Duyệt lô (Enterprise)* + *Học quy tắc ca lạ* giải tỏa nỗi lo AI làm sai | Tự nêu nỗi lo & hài lòng | Điều chỉnh thông điệp sang tốc độ thay vì an toàn |
| **H6** | Sẵn sàng dùng thử pilot thật (2–3 cơ sở / doanh nghiệp) | ≥ 2–3 nơi đồng ý | Xem lại phân khúc trước khi mở rộng Phase 3 |
