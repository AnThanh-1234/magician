# DD-01. Thiết kế chi tiết: Tùy biến quy trình theo doanh nghiệp

| Mục | Nội dung |
| :--- | :--- |
| **Trạng thái** | Đã duyệt. Phase 0 (contracts, validator, test) đã triển khai 2026-12-21 |
| **Áp dụng cho** | SAD (README.md) v1.5.3, Domain Pack HR |
| **Phạm vi** | Chấm điểm nhiều tầng/nhóm/cấp bậc, rẽ nhánh nhiều hướng, chính sách duyệt (ai được quyết định, ai được gửi), vị trí tuyển dụng (Job Requisition) là đơn vị cấu hình |
| **Không thuộc phạm vi** | Lên lịch phỏng vấn, chấm điểm sau phỏng vấn, người duyệt ngoài tổ chức (khách hàng của agency) |

---

## 1. Vấn đề: thiết kế hiện tại cứng ở đâu

| Khía cạnh | Thiết kế v1.5.3 | Thực tế doanh nghiệp | Hệ quả |
| :--- | :--- | :--- | :--- |
| Thang đánh giá tiêu chí | `met: true/false` | "Có 3 năm Python" khác "có 6 tháng Python"; nhiều công ty dùng thang 0–3 hoặc 1–5 | Mất thông tin, hai CV rất khác nhau có cùng điểm |
| Nhóm tiêu chí | Danh sách phẳng, một tầng weight | Chuyên môn / Kinh nghiệm / Kỹ năng mềm, mỗi nhóm có trọng số riêng | HR không nhận ra cách họ vẫn chấm |
| Kết quả sàng lọc | 1 ngưỡng `min_score` → đậu/rớt | 3–5 nhóm: mời ngay / HM xem / lưu pool / loại | Không mô tả được quy trình thật |
| Cấp bậc | Không có | Một tin tuyển cho Junior **và** Middle; cần biết ứng viên hợp cấp nào | HR phải tự đọc lại CV |
| Rẽ nhánh | `condition` chỉ `true`/`false` | Mỗi nhóm kết quả đi một đường khác | Phải lồng nhiều condition, khó đọc, dễ sai |
| Người quyết định | `approver_policy.roles` cố định; **HM không phải user** | Có nơi HR tự quyết, có nơi HM chọn rồi HR gửi, có nơi trưởng phòng duyệt thêm cho vị trí senior | Không bán được cho doanh nghiệp có HM tham gia (phần lớn ICP) |
| Phạm vi người duyệt | Bất kỳ ai có role | Chỉ **HM của đúng vị trí đó** | Rò dữ liệu ứng viên sang phòng ban khác |
| Kết quả duyệt | Chỉ nhánh `approved` | Từ chối, hết hạn, chuyển người khác | Ứng viên bị từ chối "biến mất" khỏi quy trình |
| Đơn vị cấu hình | Tenant (+ `inputs` của run) | **Từng vị trí tuyển dụng** có HM, tiêu chí, cấp bậc riêng | Mỗi job phải sửa graph hoặc truyền tay tham số |

Kết luận: **khung an toàn (approval, ledger, validator) đã đúng, nhưng phần nghiệp vụ chưa có chỗ để khác nhau giữa các công ty**.

---

## 2. Mục tiêu & phi mục tiêu

**Mục tiêu**
1. Mỗi công ty, và mỗi vị trí trong công ty, cấu hình được cách chấm điểm, số nhóm kết quả, cấp bậc và người quyết định **mà không cần sửa graph**.
2. Mọi cấu hình đều **kiểm tra được trước khi chạy** (validator + readiness), giống như Graph IR hiện nay.
3. Giữ nguyên mọi bất biến an toàn: không gửi ra ngoài khi chưa duyệt, chống TOCTOU, điểm do code tính, không dùng tiêu chí nhạy cảm.
4. Khách hàng **không phải tự viết cấu hình**: có preset, câu hỏi onboarding, và compiler sinh cấu hình từ JD/SOP.

**Phi mục tiêu**
* Không cho chạy code hay luật tùy ý (không có ngôn ngữ kịch bản, không vòng lặp).
* Không cho tắt các bất biến an toàn ở mục 3.3, kể cả với `tenant_admin`.

---

## 3. Nguyên tắc thiết kế

### 3.1. Graph ổn định, khác biệt nằm trong Policy (policy-as-data)
Graph mô tả **các bước** (đọc CV → chấm → phân loại → duyệt → gửi). Các bước này gần như giống nhau ở mọi công ty. Thứ khác nhau là **luật bên trong từng bước**: chấm thế nào, chia mấy nhóm, ai duyệt. Những luật đó được tách thành các **Policy**: tài liệu JSON có schema, có version, do tenant sở hữu, được graph tham chiếu.

Lý do:
* Một graph mẫu dùng được cho mọi khách hàng, nên validator, test và chaos test chỉ cần làm một lần.
* Policy là dữ liệu có schema, nên kiểm tra tĩnh được, hiển thị thành form được, và LLM sinh ra được mà vẫn bị validator chặn nếu sai.
* Sửa policy không làm thay đổi cấu trúc graph, nên không phải chạy lại toàn bộ kiểm tra topology.

### 3.2. LLM nhận định, code tính toán
LLM chỉ làm một việc: **xếp mức từng tiêu chí kèm trích dẫn bằng chứng từ CV**. Điểm tổng, nhóm kết quả, cấp bậc phù hợp, hướng đi tiếp đều do hàm tất định (`post_process`) tính. Nhờ đó:
* Cùng một bộ đánh giá luôn ra cùng một kết quả, giải thích được cho ứng viên và cho kiểm toán.
* Đổi ngưỡng hay đổi nhóm không cần gọi lại LLM. Có thể tính lại toàn bộ CV cũ ngay lập tức.

### 3.3. Tùy biến trong vùng an toàn
| Bất biến (không tùy biến được) | Được kiểm tra bởi |
| :--- | :--- |
| Thao tác `external` phải qua ít nhất một bước duyệt **nội dung**, bước này không thể bị điều kiện bỏ qua | V09, A02 |
| Chỉ gửi đúng phiên bản artifact đã được duyệt cuối cùng | Manifest + ledger (SAD 7.x) |
| Điểm do code tính, không lấy từ LLM | Schema `ScreeningResult` + `post_process` |
| Không dùng thuộc tính nhạy cảm làm tiêu chí hay điều kiện | V11, S06 |
| Người duyệt phải được xác định lại quyền **tại thời điểm bấm duyệt** | Runtime (mục 8.6) |
| PII được che trước khi gửi LLM | AI Gateway, QS-09 |

### 3.4. Mọi thứ có version và được ghim vào run
Policy là bản ghi bất biến `(policy_id, version)`. Khi run bắt đầu, hệ thống chụp lại **config snapshot**: version của graph, scoring policy, approval policy, email template. Sửa policy chỉ ảnh hưởng run mới. Run đang chạy giữ nguyên luật cũ, nên kết quả luôn tái lập được.

### 3.5. Kiểm tra ba lớp trước khi chạy thật
1. **Tĩnh** (validator, CI và lúc lưu): schema, tính nhất quán bên trong từng policy, khớp giữa graph, job và policy.
2. **Readiness** (theo dữ liệu tenant): mỗi bước duyệt có ít nhất một người đủ điều kiện, HM của job đang hoạt động, connector còn hạn.
3. **Mô phỏng** (preview run, mở rộng QS-10): chạy trên CV mẫu, hiển thị phân bố nhóm kết quả và **ai sẽ nhận việc duyệt**, không gửi gì ra ngoài.

---

## 4. Mô hình tùy biến ba tầng

| Tầng | Ai sửa | Ví dụ | Tần suất |
| :--- | :--- | :--- | :--- |
| **L1. Tham số** | Admin, qua câu hỏi onboarding | Tên công ty, giọng văn email, thời hạn duyệt | Một lần khi cài |
| **L2. Policy** | HR Manager, qua form / preset / compiler | Thang điểm, nhóm kết quả, cấp bậc, ai duyệt | Theo từng vị trí, vài lần mỗi tháng |
| **L3. Cấu trúc graph** | `workflow_editor`, qua compiler/editor, lưu dạng **patch** trên graph mẫu (mục 12) | Gửi thư cảm ơn cho ứng viên bị loại, bỏ một bước | Hiếm |

Thiết kế này tập trung vào **L2**: đây là nơi các công ty khác nhau nhiều nhất, và cũng là nơi trước đây thiếu. L3 được thiết kế ở mục 12 để sửa graph mà không mất khả năng nâng cấp mẫu.

### 4.1. Thứ tự ưu tiên cấu hình

```mermaid
flowchart LR
  P[Domain Pack<br/>preset mặc định] --> T[Tenant<br/>policy mặc định của công ty]
  T --> J[Job Requisition<br/>override cho từng vị trí]
  J --> S[Config snapshot<br/>ghim vào run]
```

Khi run bắt đầu, mỗi policy được lấy theo thứ tự **Job → Tenant → Pack**: tầng nào có thì dùng tầng đó. Kết quả được ghi vào `runs.config_snapshot` (mục 14).

---

## 5. Job Requisition: đơn vị tùy biến

Trong tuyển dụng, đơn vị tự nhiên là **vị trí tuyển dụng**, không phải workflow. Mỗi vị trí có HM, recruiter, tiêu chí, cấp bậc riêng. Thêm thực thể `JOB_REQUISITIONS`:

```json
{
  "job_id": "job_2026_014",
  "title": "Backend Developer (Python)",
  "department_id": "dep_engineering",
  "hiring_manager_id": "usr_8f2a",
  "recruiter_ids": ["usr_11c0"],
  "open_levels": ["junior", "middle"],
  "headcount": 2,
  "scoring_policy": { "id": "sp_backend_developer", "version": 3 },
  "approval_policies": {
    "shortlist_review": { "id": "ap_hm_decides", "version": 1 },
    "hr_approve_email": { "id": "ap_recruiter_sends", "version": 1 }
  },
  "email_templates": { "invite": "et_invite_tech_v2", "reject": "et_reject_polite_v1" },
  "status": "OPEN"
}
```

* Graph đổi `inputs` từ `job_title`, `rubric_id`, `min_score` thành **một** input `job_id`. Mọi thứ khác lấy từ job.
* Thêm phạm vi ref **`job.*`** (chỉ đọc, lấy từ config snapshot của run): `job.title`, `job.department_id`, `job.open_levels`. V06 kiểm tra tên trường theo schema của Job Requisition. Không có trường PII nào của HM hay recruiter trong phạm vi này.
* `approval_policies` là map từ **id node `human_approval` trong graph** sang policy. Thiếu key nào thì dùng mặc định của tenant, rồi của pack.
* Trạng thái job: `DRAFT → OPEN → ON_HOLD → CLOSED`. Chỉ job `OPEN` mới nhận CV mới.

---

## 6. Scoring Policy: chấm điểm nhiều nhóm, nhiều mức, nhiều tầng

Scoring Policy thay cho Rubric v1. Rubric v1 trở thành **trường hợp đặc biệt** của nó (mục 6.8), nên không mất tương thích.

### 6.1. Các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
| :--- | :--- | :--- |
| **Thang (scale)** | Các mức đánh giá một tiêu chí, từ 0 đến *n*−1 (2 ≤ *n* ≤ 5) | 0 Không có · 1 Cơ bản · 2 Đạt · 3 Vượt |
| **Mô tả mức (anchor)** | Mô tả cụ thể từng mức cho **từng tiêu chí**, để LLM và người chấm hiểu giống nhau | Python mức 2: "1–3 năm trong dự án thực tế" |
| **Nhóm (group)** | Gom tiêu chí, mỗi nhóm có trọng số | Chuyên môn 50, Kinh nghiệm 35, Khác 15 |
| **Tiêu chí (criterion)** | Một yêu cầu đánh giá được **từ CV** | "Kinh nghiệm SQL" |
| **Knockout** | Tiêu chí bắt buộc đạt mức tối thiểu | Python ≥ mức 1 |
| **Cấp bậc (job level)** | Yêu cầu mức tối thiểu theo từng cấp | Middle: Python ≥ 2, SQL ≥ 2 |
| **Tầng kết quả (tier)** | Nhóm ứng viên theo điểm, **tên và số lượng do công ty đặt** | A "Mời ngay" ≥ 80, B "HM xem" ≥ 65 … |
| **Hướng đi (route)** | Tập **cố định do Domain Pack định nghĩa**. Mỗi tier được gắn vào đúng một route | `advance`, `review`, `hold`, `reject` |

### 6.2. Tách tier khỏi route: số nhóm tùy ý mà graph không đổi

Vấn đề: nếu graph rẽ nhánh theo tên tier (A, B, C…), mỗi công ty hoặc mỗi job có số tier khác nhau, nên graph phải khác nhau. Như vậy là vi phạm nguyên tắc 3.1.

Giải pháp: **tier dành cho con người, route dành cho máy**.
* Công ty tự đặt 2–6 tier với tên, ngưỡng và màu tùy ý.
* Mỗi tier gắn với một route trong tập cố định của pack HR:

| Route | Ý nghĩa | Ai tạo ra |
| :--- | :--- | :--- |
| `advance` | Đủ tốt để đi tiếp (vẫn có thể cần người quyết định, tùy approval policy) | Tier |
| `review` | Cần người xem xét | Tier |
| `hold` | Chưa phù hợp lúc này, đưa vào talent pool | Tier hoặc knockout |
| `reject` | Không phù hợp | Tier hoặc knockout |
| `manual_review` | **Hệ thống không đủ chắc chắn**, bắt buộc người xem | Chỉ hệ thống (mục 6.4) |

Graph chỉ rẽ nhánh theo `route`, là enum cố định, nên validator kiểm tra được **đã xử lý đủ mọi trường hợp** (mục 7). UI, báo cáo và email hiển thị theo `tier`.

### 6.3. Ví dụ Scoring Policy

```json
{
  "policy_id": "sp_backend_developer",
  "version": 3,
  "title": "Backend Developer (Python)",
  "scale": [
    { "value": 0, "label": "Không có" },
    { "value": 1, "label": "Cơ bản" },
    { "value": 2, "label": "Đạt" },
    { "value": 3, "label": "Vượt" }
  ],
  "groups": [
    { "id": "technical", "label": "Chuyên môn", "weight": 50 },
    { "id": "experience", "label": "Kinh nghiệm", "weight": 35 },
    { "id": "other", "label": "Khác", "weight": 15 }
  ],
  "criteria": [
    {
      "id": "python_experience", "group": "experience", "weight": 100,
      "description": "Kinh nghiệm lập trình Python trong dự án thực tế",
      "anchors": {
        "0": "Không nhắc tới Python",
        "1": "Dưới 1 năm, hoặc chỉ có dự án cá nhân / đồ án",
        "2": "1–3 năm trong dự án thực tế",
        "3": "Trên 3 năm, có vai trò dẫn dắt kỹ thuật"
      }
    },
    {
      "id": "web_framework", "group": "technical", "weight": 35,
      "description": "Làm việc với FastAPI, Django hoặc Flask",
      "anchors": { "0": "Không có", "1": "Có học / dự án nhỏ", "2": "Dùng trong dự án thực tế", "3": "Thiết kế kiến trúc hoặc tối ưu hiệu năng" }
    },
    {
      "id": "sql_database", "group": "technical", "weight": 35,
      "description": "Thiết kế và truy vấn cơ sở dữ liệu quan hệ",
      "anchors": { "0": "Không có", "1": "Truy vấn cơ bản", "2": "Thiết kế schema, viết truy vấn phức tạp", "3": "Tối ưu index, xử lý dữ liệu lớn" }
    },
    {
      "id": "testing", "group": "technical", "weight": 15,
      "description": "Viết unit test hoặc integration test",
      "anchors": { "0": "Không có", "1": "Có nhắc tới", "2": "Viết test thường xuyên", "3": "Xây dựng chiến lược test / CI" }
    },
    {
      "id": "cloud_devops", "group": "technical", "weight": 15,
      "description": "Docker, CI/CD hoặc triển khai lên cloud",
      "anchors": { "0": "Không có", "1": "Có dùng Docker", "2": "Tự dựng CI/CD hoặc deploy", "3": "Vận hành hệ thống production" }
    },
    {
      "id": "english_reading", "group": "other", "weight": 100,
      "description": "Đọc hiểu tài liệu kỹ thuật tiếng Anh",
      "anchors": { "0": "Không có thông tin", "1": "Có chứng chỉ / tự đánh giá cơ bản", "2": "Làm việc với tài liệu tiếng Anh", "3": "Làm việc trong môi trường tiếng Anh" }
    }
  ],
  "knockouts": [
    { "criterion": "python_experience", "min_level": 1, "on_fail": "D" }
  ],
  "job_levels": [
    { "id": "junior", "label": "Junior", "requirements": { "python_experience": 1, "sql_database": 1 } },
    { "id": "middle", "label": "Middle", "requirements": { "python_experience": 2, "web_framework": 2, "sql_database": 2 } },
    { "id": "senior", "label": "Senior", "requirements": { "python_experience": 3, "web_framework": 3, "sql_database": 2, "testing": 2 } }
  ],
  "on_level_mismatch": "hold",
  "tiers": [
    { "id": "A", "label": "Mời phỏng vấn ngay", "min_score": 80, "route": "advance" },
    { "id": "B", "label": "HM xem xét", "min_score": 65, "route": "review" },
    { "id": "C", "label": "Lưu talent pool", "min_score": 50, "route": "hold" },
    { "id": "D", "label": "Không phù hợp", "min_score": 0, "route": "reject" }
  ]
}
```

### 6.4. Thuật toán tính kết quả (tất định)

Đầu vào: Scoring Policy (đã ghim version), `open_levels` của job, và đánh giá của LLM cho từng tiêu chí: `{criterion_id, level, evidence_quote, insufficient_evidence}`.

**Bước 1. Kiểm tra bằng chứng (chống bịa).**
Với mỗi tiêu chí có `level > 0`, `evidence_quote` phải khác rỗng **và là chuỗi con của `redacted_text`** (so khớp sau khi chuẩn hóa khoảng trắng). Nếu không khớp, hạ `level` về 0, đánh dấu `evidence_rejected`, rồi ghi metric.

**Bước 2. Điểm.**
```
norm(c)        = level(c) / (n − 1)
group_score(g) = Σ_{c∈g} weight(c) · norm(c)  /  Σ_{c∈g} weight(c)
score          = round_half_up( Σ_g weight(g) · group_score(g) , 1 )     # 0.0 – 100.0
```
Tính bằng số hữu tỉ hoặc `Decimal`, không dùng float, để mọi máy ra cùng một kết quả.

**Bước 3. Cấp bậc.**
`fits` = các level (theo thứ tự trong policy, từ thấp tới cao) mà mọi `requirements` đều đạt. `recommended_level` = level **cao nhất** thuộc `fits ∩ open_levels`. Nếu giao rỗng thì `level_mismatch = true`.

**Bước 4. Chọn tier và route theo thứ tự ưu tiên** (dừng ở dòng đầu tiên khớp):

| Ưu tiên | Điều kiện | Kết quả |
| :--- | :--- | :--- |
| 1 | LLM lỗi / output sai schema sau retry, **hoặc** tiêu chí knockout có `insufficient_evidence` | `route = manual_review`, `tier = null`. Không loại ứng viên chỉ vì CV thiếu thông tin |
| 2 | Tiêu chí knockout có `level < min_level` | `tier = on_fail`, `route` theo tier đó |
| 3 | `level_mismatch` và job có `open_levels` | `route = on_level_mismatch`, `tier` = tier đầu tiên có route đó (nếu có) |
| 4 | Còn lại | `tier` = tier đầu tiên (theo `min_score` giảm dần) có `score ≥ min_score`. `route` theo tier |

**Ví dụ tính tay** với policy ở 6.3. LLM xếp mức: Python 2, web 3, SQL 2, testing 1, cloud 0, tiếng Anh 2.
* technical = (35·3/3 + 35·2/3 + 15·1/3 + 15·0) / 100 = 19/30
* experience = 2/3, other = 2/3
* score = 50·19/30 + 35·2/3 + 15·2/3 = 95/3 + 70/3 + 30/3 = **65.0**
* Cấp bậc: junior ✓, middle ✓ (Python 2, web 3, SQL 2), senior ✗ (Python 2 < 3), nên **recommended_level = middle** (đang mở).
* Knockout Python ≥ 1 ✓. Score 65.0 ≥ 65, nên **tier B, route `review`**. Đây là ca biên, minh họa so sánh `≥` trên giá trị đã làm tròn.

### 6.5. Output `ScreeningResult` v2

```json
{
  "scoring_policy": { "id": "sp_backend_developer", "version": 3 },
  "criteria": [
    { "criterion_id": "python_experience", "level": 2, "evidence_quote": "3 năm phát triển API bằng Python tại ...", "insufficient_evidence": false, "evidence_rejected": false }
  ],
  "group_scores": { "technical": 63.3, "experience": 66.7, "other": 66.7 },
  "score": 65.0,
  "tier": "B",
  "route": "review",
  "recommended_level": "middle",
  "level_fit": { "junior": true, "middle": true, "senior": false },
  "knockout_failed": [],
  "reason_code": "tier_by_score",
  "highlights": ["..."]
}
```
`reason_code` ∈ `manual_review_llm_error | manual_review_missing_evidence | knockout_failed | level_mismatch | tier_by_score`, tương ứng một-một với bảng ưu tiên. Màn hình duyệt hiển thị bảng tiêu chí kèm trích dẫn, nên HM thấy **tại sao** ứng viên ở tier đó.

### 6.6. Tách hai lời gọi LLM
`score_cv` chỉ trả về `criteria[]` (mức + bằng chứng). Mọi trường còn lại do `post_process: scoring_policy_evaluate` tính. Hệ quả:
* Sửa ngưỡng tier, trọng số hay cấp bậc thì có thể **tính lại toàn bộ CV cũ mà không gọi LLM** (nút "Áp dụng lại policy mới cho ứng viên đang chờ").
* Prompt chứa phần policy (tiêu chí + anchors) cố định theo job, nên được **prompt caching** theo job, gần như không tăng chi phí dù prompt dài hơn.

### 6.7. Luật kiểm tra Scoring Policy

| Mã | Nội dung |
| :--- | :--- |
| **S01** | Đúng JSON Schema |
| **S02** | Thang 2–5 mức, giá trị liên tục từ 0. Mỗi tiêu chí có anchor cho **đủ mọi mức** |
| **S03** | Tổng weight các nhóm = 100. Trong mỗi nhóm, tổng weight tiêu chí = 100. Không có nhóm rỗng. Id không trùng |
| **S04** | Tier: 2–6 tier, id không trùng, `min_score` giảm dần nghiêm ngặt, tier cuối có `min_score = 0` (phủ kín 0–100). `route` thuộc tập route của pack và **khác** `manual_review` |
| **S05** | Knockout trỏ tới tiêu chí có thật, `min_level` nằm trong thang, `on_fail` là tier có route `hold` hoặc `reject`. `on_level_mismatch` ∈ {`review`, `hold`, `reject`}. Job level: id không trùng, requirements trỏ tới tiêu chí có thật, mức nằm trong thang. **Cảnh báo** nếu cấp cao hơn có yêu cầu thấp hơn cấp dưới |
| **S06** | Áp V11 (từ nhạy cảm) cho `description`, `anchors`, `label` |

### 6.8. Tương thích với Rubric v1
Rubric v1 tương đương một Scoring Policy với:
* thang `{0, 1}`, một nhóm `weight = 100`;
* `must_have` → knockout `min_level = 1`;
* hai tier: `pass` (`min_score = min_score` cũ, `advance`) và `fail` (0, `reject`).

Viết script chuyển đổi một lần. `rb_backend_developer.json` hiện có sẽ là test case cho script.

---

## 7. Rẽ nhánh nhiều hướng: node `switch`

```json
{
  "id": "route_candidate",
  "type": "switch",
  "on": { "ref": "nodes.score_cv.output.route", "type": "string" }
}
```
Edge ra dùng `when: "case:<giá trị>"` hoặc `when: "default"`. Nhiều case được đi tới cùng một node.

```json
{ "from": "route_candidate", "to": "shortlist_review", "when": "case:advance" },
{ "from": "route_candidate", "to": "shortlist_review", "when": "case:review" },
{ "from": "route_candidate", "to": "shortlist_review", "when": "case:manual_review" },
{ "from": "route_candidate", "to": "mark_talent_pool", "when": "case:hold" },
{ "from": "route_candidate", "to": "log_rejected", "when": "case:reject" }
```

**Luật bổ sung:**
* **V05 (mở rộng).** `on` phải có kiểu enum. Mọi giá trị enum phải có case **hoặc** có `default` (đủ mọi trường hợp). Không có case nào ngoài enum (không có nhánh chết). Mỗi giá trị chỉ một case.
* **V06 (làm rõ cho node nhiều cạnh vào).** Một node có thể nhận cạnh từ nhiều nhánh loại trừ nhau (ví dụ trong graph mẫu, `mark_talent_pool` nhận từ `case:hold` của `switch` và từ `timed_out` của `shortlist_review`; HM từ chối đi sang node riêng `log_reviewer_rejected`). Runtime dùng ngữ nghĩa **OR-join**: node chạy khi ít nhất một cạnh vào được kích hoạt và các cạnh còn lại đã kết thúc (`SKIPPED`). Vì không biết trước nhánh nào chạy, `ref` trong node như vậy chỉ được trỏ tới node **dominator** (node nằm trên mọi đường đi tới nó).
* `condition` giữ nguyên cho trường hợp đúng/sai đơn giản.

---

## 8. Approval Policy: ai quyết định, ai được gửi

### 8.1. Tách hai loại quyết định
Câu hỏi "HR hay HM chốt?" thực ra gồm **hai quyết định khác nhau**, và nhiều công ty giao chúng cho hai người khác nhau:

| Loại | Câu hỏi | Đối tượng được duyệt | Thường do |
| :--- | :--- | :--- | :--- |
| **Quyết định (`decision`)** | Có mời ứng viên này không? | Ứng viên + kết quả chấm (snapshot) | HM, có khi kèm trưởng phòng |
| **Nội dung (`content`)** | Email này đúng chưa, gửi được chưa? | Artifact email (có version) | Recruiter / HR |

Graph mẫu vì vậy có **hai** điểm duyệt: `shortlist_review` (decision, nằm **trước** khi soạn email, nên không tốn LLM cho ứng viên bị loại) và `hr_approve_email` (content, ngay trước khi gửi). Công ty nào không cần HM thì policy của `shortlist_review` **không có bước nào**, và node tự đi tiếp theo luật của route (mục 8.4). Graph vẫn giữ nguyên.

### 8.2. Thay đổi node `human_approval`

```json
{
  "id": "shortlist_review",
  "type": "human_approval",
  "purpose": "decision",
  "subject": { "ref": "nodes.score_cv.output", "type": "object" },
  "approval_mode": "batch",
  "policy_slot": "shortlist_review"
}
```
```json
{
  "id": "hr_approve_email",
  "type": "human_approval",
  "purpose": "content",
  "approval_scope": "email.send",
  "artifact_source": { "ref": "nodes.draft_email.output", "type": "EmailTemplate" },
  "editable": true,
  "approval_mode": "batch",
  "policy_slot": "hr_approve_email"
}
```
* `approver_policy` và `approval_expiry_policy` cố định trong node **bị thay** bằng `policy_slot`. Policy thật được lấy từ job → tenant → pack lúc run bắt đầu.
* Nhánh ra: `approved` (bắt buộc), `rejected` và `timed_out` (tùy chọn). Không khai báo nhánh `rejected`/`timed_out` thì item kết thúc ở trạng thái tương ứng, giống hành vi hiện nay.
* `purpose: content` bắt buộc có `approval_scope` + `artifact_source`. `purpose: decision` bắt buộc có `subject` và **không được** là điểm duyệt duy nhất trước một node `external` (V09).

### 8.3. Cấu trúc Approval Policy

```json
{
  "policy_id": "ap_hm_decides",
  "version": 1,
  "purpose": "decision",
  "title": "HM chọn ứng viên, HR dự phòng",
  "steps": [
    {
      "id": "hm_pick",
      "title": "Hiring Manager chọn ứng viên",
      "when": { "operator": "in", "left": { "ref": "item.screening.route", "type": "string" }, "right": { "value": ["advance", "review", "manual_review"], "type": "array" } },
      "assignees": { "relation": "job.hiring_manager" },
      "fallback": { "role": "hr_manager" },
      "mode": "any",
      "ttl_hours": 48,
      "on_timeout": { "action": "escalate", "to": { "role": "hr_manager" }, "ttl_hours": 24 }
    }
  ],
  "if_no_step_applies": "approve"
}
```

| Trường | Ý nghĩa |
| :--- | :--- |
| `steps[]` | Chạy **tuần tự**. Bước sau chỉ bắt đầu khi bước trước `approved` |
| `when` | Expression AST hiện có (không thêm toán tử mới). Phạm vi ref mới `item.*` giới hạn ở: `item.screening.route`, `item.screening.tier`, `item.screening.score`, `item.screening.recommended_level`, và `job.department_id` (phạm vi `job.*`, mục 5). Không thỏa thì bước bị bỏ qua (ghi audit) |
| `assignees` | Một trong bốn dạng: `{"role": ...}`, `{"relation": ...}` (`job.hiring_manager`, `job.recruiters`, `department.head`), `{"users": [...]}`, `{"group": ...}` |
| `fallback` | Dùng khi `assignees` không có ai đủ điều kiện (HM nghỉ việc, chưa gán HM) |
| `mode` | `any` (một người duyệt là đủ), `all` (mọi người), `quorum` + `min_approvals` |
| `ttl_hours`, `on_timeout` | `expire` (item `TIMED_OUT`) hoặc `escalate` (chuyển cho người khác, tối đa **1 lần**, để tránh vòng lặp vô hạn) |
| `editable` | Chỉ có ở policy `content`: người duyệt được sửa artifact |
| `if_no_step_applies` | Chỉ có ở policy `decision`: `approve` (đi tiếp theo route) hoặc `reject`. Policy `content` **không có trường này**: luôn phải có ít nhất một bước áp dụng (A02) |

### 8.4. Các preset trong Domain Pack HR
Khách hàng chọn preset trong onboarding, chỉ chỉnh khi cần. Đây chính là câu trả lời cho câu hỏi "HR hay HM chốt?":

| Preset | Mô tả | `shortlist_review` (decision) | `hr_approve_email` (content) |
| :--- | :--- | :--- | :--- |
| **P1. HR tự quyết** | Công ty nhỏ, HR làm hết | Không có bước nào. `advance` đi tiếp, `review`/`manual_review` → bước `job.recruiters` | 1 bước: `job.recruiters`, `editable` |
| **P2. HM chọn, HR gửi** *(mặc định)* | Phổ biến nhất ở ICP | 1 bước: `job.hiring_manager`, fallback `hr_manager`, escalate sau 48 giờ | 1 bước: `job.recruiters`, `editable` |
| **P3. HM chọn và duyệt email** | HM muốn kiểm soát lời mời | 1 bước: `job.hiring_manager` | 2 bước: `job.recruiters` (`editable`) → `job.hiring_manager` (không sửa) |
| **P4. Thêm cấp cho vị trí senior** | Doanh nghiệp lớn | 2 bước: `job.hiring_manager` → `department.head` khi `recommended_level = senior` | 1 bước: `job.recruiters` |

### 8.5. Bảo đảm an toàn khi có nhiều bước duyệt nội dung
* Mỗi lần sửa artifact tạo **version mới**. Mọi phê duyệt đã có cho version cũ **mất hiệu lực**, và quy trình content chạy lại từ bước đầu với version mới. Trường hợp P3: HM không sửa được, nhưng nếu HR sửa sau khi HM đã duyệt thì HM phải duyệt lại.
* Manifest (SAD 7.x) trỏ tới `artifact_id + version` **và** danh sách approval task của **mọi** bước content đã hoàn tất cho đúng version đó. Executor từ chối nếu thiếu bất kỳ bước nào.
* Bước `decision` duyệt một **snapshot** của kết quả chấm (`screening_result_hash`). Nếu kết quả bị tính lại (policy mới) trong lúc đang chờ, task cũ bị hủy và tạo task mới.

### 8.6. Runtime: approval task
Khi item tới node `human_approval`, runtime:
1. Lấy policy từ config snapshot, tính `when` cho từng bước, tạo **APPROVAL_TASK** cho bước đầu tiên được áp dụng.
2. **Xác định người duyệt** tại thời điểm tạo task (relation → user id), lưu snapshot danh sách này. Rỗng thì dùng `fallback`. Vẫn rỗng thì item chuyển `PAUSED (NO_ELIGIBLE_APPROVER)` và cảnh báo `tenant_admin`. **Không bao giờ tự duyệt thay.**
3. Khi người dùng bấm duyệt: **kiểm tra quyền lại** (còn active, còn trong danh sách hoặc còn relation, có quyền với job). Ghi `decided_by`, `decided_at`, `comment`, version artifact.
4. Hoàn tất bước thì tạo task cho bước kế tiếp. Hoàn tất mọi bước thì node ra nhánh `approved`.
5. **Batch approval:** task được gom vào hộp duyệt theo `(người duyệt, node, bước, job)`. HM thấy một lô "8 ứng viên Backend chờ bạn chọn".
6. HM của job thay đổi khi task đang chờ: task được **xác định lại người duyệt** (ghi audit). Quyết định đã có vẫn giữ nguyên.

```mermaid
stateDiagram-v2
  [*] --> PENDING
  PENDING --> APPROVED: đủ số người duyệt theo mode
  PENDING --> REJECTED: một người từ chối (mode any/all)
  PENDING --> ESCALATED: hết TTL, on_timeout = escalate
  ESCALATED --> APPROVED
  ESCALATED --> REJECTED
  ESCALATED --> EXPIRED: hết TTL lần 2
  PENDING --> EXPIRED: hết TTL, on_timeout = expire
  PENDING --> SUPERSEDED: artifact có version mới / kết quả chấm bị tính lại
  APPROVED --> [*]
  REJECTED --> [*]
  EXPIRED --> [*]
  SUPERSEDED --> [*]
```

### 8.7. Luật kiểm tra Approval Policy

| Mã | Nội dung |
| :--- | :--- |
| **A01** | Đúng JSON Schema. Id bước không trùng. `quorum` có `min_approvals ≥ 1` |
| **A02** | Policy `content` có **ít nhất một bước không có `when`** (luôn áp dụng). Đây là bất biến "không thể bỏ qua bước duyệt nội dung bằng điều kiện" |
| **A03** | `relation` thuộc danh sách hệ thống hỗ trợ. `escalate.to` không phải chính `assignees` của bước đó. Chỉ policy `content` mới có `editable` |
| **A04** | `when` chỉ dùng ref trong phạm vi `item.*` cho phép, đúng kiểu (tái dùng V06/V07 cho expression) |

**Luật kiểm tra chéo khi gắn policy vào job (J-rules):**
| Mã | Nội dung |
| :--- | :--- |
| **J01** | Mỗi `policy_slot` trong graph có policy (job / tenant / pack) **cùng `purpose`** với node |
| **J02** | Giá trị literal trong `when` (tier, level) phải tồn tại trong Scoring Policy của job. Ví dụ `tier = "S"` mà policy không có tier S là lỗi |
| **J03** | Job có relation được dùng trong policy (dùng `job.hiring_manager` thì job phải có `hiring_manager_id`) |

**Readiness (theo dữ liệu thật, không phải tĩnh):** mỗi bước của mọi policy đang dùng có ≥ 1 user active đủ điều kiện, nếu không thì **Đỏ**. Chỉ có đúng 1 người và không có fallback thì **Vàng** ("điểm nghẽn: nếu anh X nghỉ phép, ứng viên sẽ bị treo").

---

## 9. Phân quyền: thêm Hiring Manager và quyền theo phạm vi

* Thêm role hệ thống **`hiring_manager`**: xem ứng viên và duyệt task **chỉ trong các job mà mình có relation**. Không xem được job khác (tối thiểu hóa dữ liệu, Nghị định 13).
* Quyền = **role + relation** (ABAC nhẹ). Ví dụ `hr_manager` xem mọi job, `hiring_manager` chỉ job có `hiring_manager_id = mình`, recruiter chỉ job có mình trong `recruiter_ids`.
* Truy vấn ứng viên của HM vẫn chạy dưới RLS tenant, thêm điều kiện job ở tầng ứng dụng. QS-12 kiểm tra trường hợp HM job A xem ứng viên job B.
* Sửa SAD 5.4: HM chuyển từ "tác nhân ngoài, giao tiếp qua email/form" thành **user của hệ thống**. Kênh duyệt qua email (link có ký, bắt buộc đăng nhập SSO khi bấm) để **sau MVP**.

---

## 10. Các điểm tùy biến khác (cùng khung policy, triển khai sau)

| Điểm | Thiết kế | Giai đoạn |
| :--- | :--- | :--- |
| **Pipeline trạng thái ứng viên** | Tenant đặt tên giai đoạn tùy ý nhưng **ánh xạ vào trạng thái chuẩn** (`new`, `screened`, `shortlisted`, `invited`, `talent_pool`, `rejected`, `withdrawn`). Capability `candidate.update_status` dùng trạng thái chuẩn, nên báo cáo giữa các tenant vẫn so sánh được | Sau demo |
| **Email theo kết quả** | `email_templates` theo job: mời, từ chối, talent pool. Email từ chối cũng là `external`, nên cũng qua duyệt nội dung (V09) | Demo: chỉ mời. Từ chối sau |
| **Thông báo** | Ai nhận thông báo khi có task mới, nhắc khi còn 12 giờ | Demo: thông báo trong app |

---

## 11. Khách hàng cấu hình thế nào (không phải viết JSON)

### 11.1. Kênh chính: SOP / chat / JD, compiler dịch thành policy
Người dùng **không cấu hình policy trực tiếp**. Họ mô tả quy trình bằng cách quen thuộc: dán SOP, trả lời bằng chat, dán JD. Compiler (Claude Opus 5.5) **dịch** những mô tả đó thành policy. Đây là thay đổi vai trò quan trọng của compiler:

| | Trước (SAD 6.4) | Sau (DD-01) |
| :--- | :--- | :--- |
| Compiler sinh ra | Toàn bộ Graph IR | Policy để điền vào khung của graph mẫu (L2). Chỉ sửa graph (L3) khi SOP có bước mà mẫu không có |
| Bản chất bài toán | Sinh cấu trúc tự do | Trích xuất có cấu trúc vào schema có sẵn |
| Kiểm tra | Validator trên graph | Validator S/A/J trên policy + đọc lại bằng lời cho người dùng xác nhận |

**Luồng xử lý** (là các giai đoạn 1–5 của Compiler Pipeline, áp dụng cho policy):

```mermaid
flowchart LR
  I[SOP / chat / JD] --> X[Trích xuất<br/>từng câu → policy]
  X --> Q{Thiếu thông tin?}
  Q -->|có| C[Hỏi lại người dùng]
  C --> X
  Q -->|không| V[Validator S/A/J]
  V --> R[Đọc lại bằng tiếng Việt<br/>+ báo cáo độ phủ]
  R --> S[Mô phỏng trên CV mẫu]
  S --> OK[Người dùng xác nhận → policy ACTIVE]
```

**Ví dụ.** SOP của công ty B có đoạn:
> "CV được HR lọc sơ bộ. CV tốt chuyển trưởng nhóm kỹ thuật xem, trong 2 ngày không phản hồi thì HR tự quyết. HR soạn thư mời và gửi. CV quá yếu thì lưu lại, không trả lời."

Compiler sinh ra:
* Approval policy `decision`: bước `job.hiring_manager`, `ttl_hours: 48`, `on_timeout: escalate → hr_manager`. Khớp preset P2.
* Approval policy `content`: bước `job.recruiters`, `editable`.
* Tier preset 3 nhóm: tốt (`advance`) / trung bình (`review`) / yếu (`hold`, **không** phải `reject`, vì SOP nói "lưu lại").
* **Câu hỏi làm rõ:** "SOP chưa nói thế nào là CV *tốt*. Anh/chị muốn đặt ngưỡng điểm hay để hệ thống gợi ý từ JD?"

**Báo cáo độ phủ (bắt buộc).** Mỗi câu trong SOP được gắn một trong ba nhãn, hiển thị cạnh văn bản gốc:

| Nhãn | Ý nghĩa |
| :--- | :--- |
| ✅ Đã áp dụng | Đã thành một phần của policy (có link tới trường cụ thể) |
| ❓ Cần làm rõ | Có ý nghĩa nghiệp vụ nhưng còn mơ hồ, nên tạo câu hỏi |
| ⚠️ Chưa hỗ trợ | Hệ thống không biểu diễn được (ví dụ "gửi bài test trước phỏng vấn"). Ghi rõ là **sẽ không được thực hiện**, đề xuất sửa graph (L3) hoặc làm thủ công |

Không được có câu nào **bị bỏ qua mà không có nhãn**. Đây là cách chống lỗi nguy hiểm nhất của compiler: người dùng tưởng hệ thống làm theo SOP, nhưng thực ra một phần bị bỏ đi âm thầm. Chỉ số mới cho golden dataset: **tỷ lệ câu nghiệp vụ bị bỏ sót không nhãn = 0**.

### 11.2. Các kênh phụ

1. **Onboarding (L1):** với người dùng không có SOP (R11), dùng câu hỏi trong mẫu agent, kiểu tham số mới `policy_preset`. Người dùng có thể chọn đáp án hoặc trả lời tự do (câu trả lời tự do cũng đi qua luồng 11.1):
   * "Ai quyết định mời ứng viên?" → P1 / P2 / P3 / P4.
   * "Bạn chia ứng viên thành mấy nhóm?" → preset tier: 2 nhóm (đạt / không đạt), 3 nhóm (mời / xem xét / loại), 4 nhóm (như 6.3).
2. **Tạo job:** dán JD vào ô nhập. **Compiler** (Claude Opus 5.5) sinh bản nháp Scoring Policy: tiêu chí, anchors, nhóm, cấp bậc. Validator S01–S06 chạy ngay. HR sửa trên **form** (kéo thả trọng số, sửa anchor), không thấy JSON.
3. **Mô phỏng trước khi mở job:** chọn 5–10 CV mẫu, xem bảng: điểm, tier, cấp bậc phù hợp, **ai sẽ nhận task duyệt**. Không gửi gì (mở rộng preview run, QS-10).
4. **Thư viện policy:** policy của job cũ được lưu lại để dùng lại ("Tạo job Backend mới từ policy job_2026_014").

---

## 12. Chỉnh sửa graph (L3) và cơ chế patch

### 12.1. Khi nào cần sửa graph
Phần lớn khác biệt giữa các công ty nằm ở policy (L2): ba công ty ở mục 13 đều không cần sửa graph. L3 dành cho trường hợp công ty muốn **thêm hoặc bỏ một bước** mà graph mẫu không có. Ví dụ:
* gửi thư cảm ơn cho ứng viên bị loại;
* bỏ bước cập nhật trạng thái cho CV bị loại;
* tăng số CV xử lý song song.

| Được phép | Không được phép |
| :--- | :--- |
| Thêm bước dùng capability có trong registry | Gọi hệ thống chưa có capability (ví dụ đăng tin lên TopCV) |
| Bỏ bước mà mẫu cho phép bỏ | Bỏ bước duyệt trước thao tác `external` (V09 chặn) |
| Chèn bước vào giữa hai bước, vào một nhánh | Tạo vòng lặp ngoài `foreach` (V04 chặn) |
| Sửa trường mà mẫu cho phép sửa (`timeout_ms`, `max_concurrency`…) | Sửa logic của node mẫu (prompt, output schema, capability) |

**Validator là trọng tài cuối cùng.** Mọi graph sau khi sửa phải qua đủ V01–V11 và J01–J03 như graph mẫu. Các giới hạn ở mục 12.4 chỉ là lớp bảo vệ sớm, để báo lỗi dễ hiểu cho người dùng.

### 12.2. Vấn đề của cách "sửa thẳng lên bản sao" (fork)
Nếu công ty chép graph mẫu rồi sửa, khi mẫu ra version mới (sửa lỗi prompt, thêm tính năng, vá lỗ hổng), họ **không nhận được bản cập nhật**. Họ phải tự so sánh và chép lại bằng tay. Với 100 tenant, mỗi tenant một bản sao khác nhau, nhà cung cấp mất khả năng nâng cấp sản phẩm.

### 12.3. Giải pháp: graph patch (học cơ chế kế thừa của Odoo)
Odoo cho module **kế thừa** màn hình gốc: module chỉ khai báo phần thay đổi ("chèn trường X sau trường Y"), không chép lại màn hình. Khi bản gốc nâng cấp, phần thay đổi được áp lại lên bản mới. Odoo cũng quy ước trường do người dùng tạo có tiền tố `x_`.

Áp dụng tương tự, **workflow của tenant = graph mẫu (có version) + danh sách patch**:

```json
{
  "workflow_id": "wf_tenant_b_screening",
  "base": { "template_id": "tpl_hr_screening_invite", "version": "1.2.0" },
  "patches": [
    {
      "op": "insert_between",
      "from": "route_candidate", "when": "case:reject", "to": "log_rejected",
      "nodes": [
        {
          "id": "x_draft_reject_email", "type": "llm_task",
          "prompt_template": "reject_email_template_v1",
          "input_mapping": {
            "job_title": { "ref": "job.title", "type": "string" },
            "company_name": { "ref": "vars.company_name", "type": "string" }
          },
          "output_schema": "EmailTemplate",
          "model_policy": { "model_id": "claude-haiku-5-5", "effort": "low" },
          "timeout_ms": 20000,
          "retry_policy": { "max_attempts": 3, "backoff": "exponential", "retry_on": ["TIMEOUT", "RATE_LIMIT"] },
          "on_error": "continue"
        },
        {
          "id": "x_approve_reject_email", "type": "human_approval", "purpose": "content",
          "approval_scope": "email.send",
          "artifact_source": { "ref": "nodes.x_draft_reject_email.output", "type": "EmailTemplate" },
          "editable": true, "approval_mode": "batch", "policy_slot": "x_approve_reject_email"
        },
        {
          "id": "x_send_reject_email", "type": "tool_call",
          "capability": "email.send", "capability_version": "1.0",
          "logical_operation_id": "op_send_reject_v1",
          "input_mapping": {
            "email": { "ref": "nodes.x_approve_reject_email.output.approved_artifact", "type": "ArtifactRef" }
          },
          "requires_approval": "x_approve_reject_email",
          "timeout_ms": 15000,
          "retry_policy": { "max_attempts": 3, "backoff": "exponential", "retry_on": ["TIMEOUT", "5XX"] },
          "on_error": "continue"
        }
      ]
    },
    { "op": "set", "node": "screen_each_cv", "field": "max_concurrency", "value": 10 }
  ]
}
```

Patch đầu tiên thay cạnh `route_candidate --(case:reject)--> log_rejected` bằng chuỗi `route_candidate → x_draft_reject_email → x_approve_reject_email → x_send_reject_email → log_rejected`. Vì gửi email là `external`, validator **buộc** phải có bước duyệt. Người dùng không thể chèn bước gửi mail mà bỏ qua duyệt, kể cả khi AI sinh patch.

### 12.4. Tập phép sửa và quyền do mẫu khai báo

| Phép | Tham số | Điều kiện |
| :--- | :--- | :--- |
| `insert_between` | `from`, `to`, `when?`, `nodes[]` | Cạnh `from → to` (đúng `when`) phải tồn tại. Các node mới nối thành chuỗi. `when` giữ ở cạnh đầu tiên. Cạnh đi ra từ một node `human_approval` trong chuỗi tự động mang `when: "approved"` (nếu không, bị từ chối vẫn chạy tiếp). Nếu `from`/`to` nằm trong `body` của `foreach` thì node mới cũng được thêm vào `body` |
| `insert_after` | `anchor`, `nodes[]` | Cách viết gọn của `insert_between` khi `anchor` có đúng một cạnh ra (hoặc không có cạnh ra: nối vào cuối) |
| `remove` | `node` | Node phải nằm trong `removable_nodes` của mẫu, có tối đa một cạnh vào và một cạnh ra. Hai cạnh được nối lại |
| `set` | `node`, `field`, `value` | `field` phải nằm trong `editable_fields[node]` của mẫu. Giá trị vẫn phải đúng schema |

Mẫu agent khai báo những gì được phép sửa (thêm vào `agent_template.schema.json`):

```json
"customization": {
  "removable_nodes": ["log_rejected", "mark_talent_pool"],
  "editable_fields": {
    "screen_each_cv": ["max_concurrency"],
    "parse_cv": ["timeout_ms"],
    "score_cv": ["timeout_ms"]
  }
}
```

* **Id node do tenant thêm phải bắt đầu bằng `x_`**, để không bao giờ trùng với node mà mẫu thêm ở version sau.
* Node mới là `human_approval` thì `policy_slot` = id node, và phải được gắn policy (J01) trước khi publish.

**Luật kiểm tra patch:**
| Mã | Nội dung |
| :--- | :--- |
| **G01** | Patch đúng JSON Schema |
| **G02** | Mọi `anchor` / `from` / `to` / `node` tồn tại trong graph mẫu đúng version (hoặc trong node `x_` do patch trước thêm) |
| **G03** | Tôn trọng `removable_nodes`, `editable_fields`, tiền tố `x_`. Không sửa trường của node mẫu ngoài danh sách cho phép |
| **G04** | Graph kết quả qua đủ V01–V11 và J01–J03 |
| **G05** | Tất định: cùng mẫu + cùng patch luôn ra cùng graph (so bằng hash). Patch áp dụng theo đúng thứ tự khai báo |

### 12.5. Nâng cấp mẫu khi tenant đã có patch (rebase)
Khi mẫu lên version mới, hệ thống **đề xuất**, không tự áp dụng:
1. Áp lần lượt từng patch lên mẫu mới, kiểm tra G02–G04.
2. Phân loại kết quả:

| Kết quả | Ví dụ | Xử lý |
| :--- | :--- | :--- |
| Áp sạch | Mẫu chỉ sửa prompt của `parse_cv` | Hiển thị diff + mô phỏng trên CV mẫu (mục 11.2), người dùng bấm nâng cấp |
| `ANCHOR_MISSING` | Mẫu mới đổi tên hoặc bỏ `log_rejected` | Compiler đề xuất anchor thay thế, người dùng xác nhận |
| `NOT_PERMITTED` | Mẫu mới bỏ `max_concurrency` khỏi `editable_fields` | Bỏ patch đó, báo rõ cho người dùng |
| `VALIDATION_FAILED` | Patch hợp lệ từng phần nhưng graph tổng thể vi phạm V-rules | Không cho nâng cấp tới khi sửa |

3. Có xung đột thì workflow **giữ nguyên version cũ và vẫn chạy bình thường**. Run đang chạy luôn dùng graph đã ghim trong snapshot (mục 14).

**Cam kết của người viết mẫu (semver):** trong cùng major version, **không đổi tên hoặc xóa node id** và không thu hẹp `removable_nodes` / `editable_fields`. Đổi những thứ đó là lên major version, changelog phải liệt kê. Node id của mẫu vì vậy là **hợp đồng công khai** với tenant, giống id của view trong Odoo.

### 12.6. Người dùng sửa graph bằng cách nào
1. **Chat với compiler (kênh chính):** "Gửi thư cảm ơn cho ứng viên bị loại". Compiler sinh **patch**, không sinh lại cả graph, nên diff nhỏ, dễ duyệt và dễ kiểm tra. Báo cáo độ phủ (mục 11.1) gắn nhãn ⚠️ cho câu SOP cần sửa graph và gợi ý patch.
2. **Editor trực quan (Track F, sau demo):** kéo thả, nhưng bên dưới vẫn lưu thành patch.
3. **Màn hình duyệt thay đổi:** graph trước/sau, node mới tô màu, danh sách luật validator đã qua. Chỉ `workflow_editor` được publish.

### 12.7. Lưu trữ (đã hợp nhất vào ERD chính ở SAD mục 5.3)
* Trong ERD hợp nhất ([README.md mục 5.3](../../README.md#53-mô-hình-dữ-liệu-cốt-lõi--erd-hợp-nhất-v16)), khái niệm `TENANT_WORKFLOWS` được gộp trực tiếp vào bảng `WORKFLOWS`: lưu `base_template_id`, `base_version`, `patches JSONB`, `draft_resolved_graph JSONB` (cache), `draft_resolved_hash`, `status`.
* Khi publish, graph đã resolve cùng `base_template_id`, `base_version`, `patches` và `resolved_hash` được đóng băng vào `WORKFLOW_VERSIONS`. Runtime chỉ đọc graph đã resolve, không cần biết patch.

### 12.8. Phạm vi demo
| Làm cho demo | Để sau demo |
| :--- | :--- |
| Lưu workflow dạng mẫu + patch **ngay từ đầu** (rẻ, tránh phải chuyển dữ liệu sau này) | Rebase tự động khi mẫu lên version, gợi ý anchor thay thế |
| Phép `insert_between`, `insert_after`, `remove`, `set` + G01–G05 | Editor kéo thả |
| Compiler sinh patch từ chat, màn hình diff đơn giản | |

**Vấn đề mở:** thư gửi hàng loạt theo mẫu cố định (thư cảm ơn, xác nhận đã nhận hồ sơ) theo V09 vẫn phải duyệt **từng item**, nên HR sẽ thấy phiền. Hướng xem xét: cho phép **duyệt mẫu thư một lần** nếu nội dung được render tất định, không qua LLM, và chỉ điền placeholder đã khai báo. Cần ADR riêng vì đây là nới lỏng một bất biến an toàn.

---

## 13. Kiểm chứng thiết kế bằng ba công ty mẫu

| | **Công ty A** (startup 80 người) | **Công ty B** (doanh nghiệp 600 người) | **Công ty C** (outsourcing 400 người) |
| :--- | :--- | :--- | :--- |
| Đặc điểm | 1 HR làm hết, không có HM tham gia | HM mỗi phòng tự chọn, HR gửi email | Tuyển nhiều cấp cùng lúc, senior cần trưởng phòng |
| Tier | 2: Đạt ≥ 60 (`advance`), Loại (`reject`) | 3: Mời ≥ 80 (`advance`), Xem xét ≥ 60 (`review`), Loại (`reject`) | 4 như mục 6.3 |
| Cấp bậc | Không dùng | Không dùng | Junior / Middle / Senior, mở cả 3 |
| Approval | P1 | P2 | P4 |
| **Đường đi CV điểm 72** | Tier Đạt, `advance` → P1 không có bước decision, đi thẳng tới soạn email → task cho recruiter → gửi | `review` → task cho **HM của job** → HM duyệt → soạn email → task cho recruiter → gửi | Tier B `review`, `recommended_level = middle` → task HM (không cần trưởng phòng vì không phải senior) → recruiter → gửi |
| **Graph** | **Giống hệt nhau**, chỉ khác policy | | |

Cùng một graph mẫu xử lý được cả ba công ty, nên mục tiêu 1 (mục 2) đạt. Đây cũng là kịch bản demo tốt cho hội đồng và nhà đầu tư: **đổi preset, chạy lại 10 CV, thấy luồng đi khác ngay**.

---

## 14. Version và snapshot

* `SCORING_POLICIES`, `APPROVAL_POLICIES`: khóa chính `(tenant_id, policy_id, version)`, nội dung `JSONB` bất biến, trạng thái `DRAFT | ACTIVE | ARCHIVED`.
* Job gắn **version cụ thể**. Khi có version mới, UI đề xuất nâng cấp (giống nâng version template ở SAD 5.6) và cho xem **diff ảnh hưởng**: "12 ứng viên đang chờ sẽ đổi tier".
* `runs.config_snapshot` (JSONB): `{graph_version, job_id, scoring_policy, approval_policies{slot: id@version}, email_templates}`. Mọi bước của run chỉ đọc từ snapshot.
* Áp policy mới cho ứng viên **đang chờ duyệt**: chỉ khi người dùng chủ động bấm. Hệ thống tính lại (không gọi LLM, mục 6.6), task cũ chuyển `SUPERSEDED`, có audit.

---

## 15. Thay đổi mô hình dữ liệu (đã hợp nhất vào SAD mục 5.3)

> **Nguồn sự thật duy nhất:** Toàn bộ các bảng dưới đây đã được hợp nhất vào sơ đồ ERD tổng thể tại [README.md mục 5.3](../../README.md#53-mô-hình-dữ-liệu-cốt-lõi--erd-hợp-nhất-v16) (trong đó `TENANT_WORKFLOWS` được gộp vào `WORKFLOWS`, `APPROVAL_TASKS` thay thế hoàn toàn `APPROVAL_CHECKPOINTS` cũ của v1.5, và `ARTIFACTS` dùng khóa chính tổ hợp `(tenant_id, artifact_id, version)`). Sơ đồ dưới đây giữ lại góc nhìn tập trung riêng vào cụm bảng Policy & Job Requisition:

```mermaid
erDiagram
  TENANTS ||--o{ DEPARTMENTS : has
  TENANTS ||--o{ JOB_REQUISITIONS : has
  DEPARTMENTS ||--o{ JOB_REQUISITIONS : owns
  JOB_REQUISITIONS ||--o{ JOB_MEMBERS : has
  USERS ||--o{ JOB_MEMBERS : is
  SCORING_POLICIES ||--o{ JOB_REQUISITIONS : "pinned by"
  APPROVAL_POLICIES ||--o{ JOB_POLICY_BINDINGS : "bound in"
  JOB_REQUISITIONS ||--o{ JOB_POLICY_BINDINGS : has
  WORKFLOW_RUNS ||--o{ RUN_ITEMS : has
  RUN_ITEMS ||--o{ APPROVAL_TASKS : creates
  APPROVAL_TASKS ||--o{ APPROVAL_TASK_ASSIGNEES : "resolved to"

  DEPARTMENTS {
    uuid id PK
    uuid tenant_id
    string name
    uuid head_user_id
  }
  JOB_REQUISITIONS {
    uuid id PK
    uuid tenant_id
    uuid department_id FK
    string title
    uuid hiring_manager_id
    string scoring_policy_id
    int scoring_policy_version
    jsonb open_levels
    string status
  }
  JOB_MEMBERS {
    uuid job_id FK
    uuid user_id FK
    string relation
  }
  JOB_POLICY_BINDINGS {
    uuid job_id FK
    string policy_slot
    string approval_policy_id
    int approval_policy_version
  }
  SCORING_POLICIES {
    uuid tenant_id
    string policy_id
    int version
    jsonb body
    string status
  }
  APPROVAL_POLICIES {
    uuid tenant_id
    string policy_id
    int version
    string purpose
    jsonb body
    string status
  }
  APPROVAL_TASKS {
    uuid id PK
    uuid tenant_id
    uuid run_item_id FK
    string node_id
    string step_id
    string policy_ref
    string subject_hash
    uuid artifact_id
    int artifact_version
    string status
    timestamp due_at
    uuid decided_by
    timestamp decided_at
  }
  APPROVAL_TASK_ASSIGNEES {
    uuid task_id FK
    uuid user_id
    string source
  }
```
* `WORKFLOW_RUNS` thêm `job_id` và `config_snapshot JSONB`.
* `APPROVAL_TASK_ASSIGNEES.source` ∈ `assignee | fallback | escalation | reassigned`, để audit biết vì sao người này được giao.
* Manifest (SAD 7.x) thêm `approval_task_ids[]`. Partial unique index hiện có giữ nguyên.
* Thêm `TENANT_WORKFLOWS` (mẫu + patch, mục 12.7). `WORKFLOW_VERSIONS` vẫn lưu graph đã resolve.
* Mọi bảng mới có `tenant_id` và RLS như các bảng hiện tại.

---

## 16. Tổng hợp luật validator mới / thay đổi

| Mã | Phạm vi | Thay đổi |
| :--- | :--- | :--- |
| S01–S06 | Scoring Policy | **Mới**, thay R01–R02 |
| A01–A04 | Approval Policy | **Mới** |
| J01–J03 | Gắn policy vào job | **Mới**, chạy khi lưu job và khi publish |
| V05 | Graph | Thêm `switch` (đủ mọi trường hợp, không có nhánh chết). `human_approval` có thêm `rejected`/`timed_out` |
| V06 | Graph | Node nhiều cạnh vào (OR-join) chỉ ref tới dominator. Thêm scope `item.*` cho expression trong policy |
| V07 | Graph | Kiểu `ScreeningResult.route` là enum lấy từ pack |
| V09 | Graph | Node `external` phải có node `human_approval` **`purpose: content`** đứng trước, cùng `approval_scope`. `decision` không thay thế được |
| T02/T03 | Mẫu agent | Hỗ trợ tham số `policy_preset`; preset được tham chiếu phải tồn tại trong pack. Khối `customization` chỉ trỏ tới node / trường có thật |
| G01–G05 | Graph patch | **Mới** (mục 12.4) |

---

## 17. Kiểm thử và đánh giá

**Quality scenarios mới:**
| ID | Kịch bản | Kỳ vọng |
| :--- | :--- | :--- |
| **QS-11** | Cùng bộ đánh giá tiêu chí, tính 1000 lần trên các worker khác nhau | Score, tier, route, recommended_level giống hệt nhau |
| **QS-12** | HM của job A mở ứng viên / task của job B | `404`. Không thấy trong hộp duyệt |
| **QS-13** | Job không còn HM, không có fallback, có CV route `review` | Item `PAUSED (NO_ELIGIBLE_APPROVER)`, readiness **Đỏ**, 0 email gửi |
| **QS-14** | P3: HM đã duyệt email, sau đó HR sửa nội dung | Phê duyệt cũ mất hiệu lực, gửi bị chặn tới khi HM duyệt version mới |
| **QS-15** | Đổi preset P1 → P2 trên cùng 10 CV ở chế độ mô phỏng | Graph không đổi. Task được giao đúng HM. 0 lời gọi adapter |
| **QS-16** | Compiler sinh patch chèn `email.send` vào nhánh `reject` nhưng thiếu bước duyệt; sau đó mẫu lên version mới đổi tên `log_rejected` | Patch đầu bị V09 chặn, không publish được. Bản sửa hợp lệ: rebase báo `ANCHOR_MISSING`, workflow vẫn chạy version cũ. Cùng mẫu + patch luôn cho cùng `resolved_hash` |

**Đánh giá LLM xếp mức (golden dataset, Phase 1):** 50–100 CV, mỗi CV được 2 người chấm theo cùng anchors.
| Chỉ số | Ngưỡng đề xuất |
| :--- | :--- |
| Khớp đúng mức từng tiêu chí | ≥ 70% |
| Lệch không quá 1 mức | ≥ 95% |
| Đúng route so với người chấm | ≥ 85% |
| Trích dẫn bằng chứng kiểm chứng được (bước 1 mục 6.4) | ≥ 98%, phần còn lại bị hạ về 0 |
| Độ đồng thuận giữa 2 người chấm (weighted kappa) | Đo để biết trần, vì máy không thể tốt hơn mức người đồng ý với nhau |

Nếu Claude Haiku 5.5 không đạt, nâng riêng `score_cv` lên Sonnet 5.5 (phương án dự phòng trong ADR-008).

---

## 18. Rủi ro và đánh đổi

| Rủi ro | Giảm thiểu |
| :--- | :--- |
| **Quá nhiều lựa chọn**, HR bị ngợp | Preset + mặc định P2 / 4 tier. Tùy chỉnh nâng cao ẩn sau nút "Nâng cao". Compiler sinh sẵn từ JD |
| **LLM xếp mức dao động** với thang nhiều mức | Anchors bắt buộc (S02), bằng chứng kiểm chứng được, golden dataset, prompt caching theo job |
| **HM không đăng nhập** nên ứng viên bị treo | TTL + escalate về HR, nhắc việc, readiness cảnh báo điểm nghẽn. Sau MVP: duyệt qua email có SSO |
| **Độ phức tạp runtime** tăng (task nhiều bước, OR-join) | Thêm vào chaos test Phase 2. Giới hạn escalate 1 lần. Không có vòng lặp |
| **Tiêu chí gián tiếp phân biệt đối xử** (ví dụ "trên 10 năm kinh nghiệm" có thể phân biệt theo tuổi) | S06 + cảnh báo mềm cho yêu cầu số năm quá cao ở cấp thấp. Báo cáo phân bố tier để HR tự rà soát |
| **Phạm vi đồ án phình to** | Cắt MVP ở mục 19.2 |

---

## 19. Tác động và lộ trình

### 19.1. Những gì phải sửa nếu duyệt thiết kế này
* **SAD (README):**
  * 1.3: HM thành người dùng;
  * 5.4: thêm role `hiring_manager` + quyền theo relation;
  * ERD: thêm các bảng ở mục 15;
  * 6.1: graph mẫu mới;
  * 6.2: `switch`, `human_approval` v2;
  * 6.x: Scoring Policy;
  * 7.x: approval task + manifest;
  * QS-11–16;
  * ADR-011 "Policy-as-data: graph ổn định, khác biệt nằm ở policy";
  * ADR-012 "Tách tier (hiển thị) khỏi route (rẽ nhánh)".
* **Contracts:**
  * `core/policy/scoring_policy.schema.json`, `core/policy/approval_policy.schema.json`;
  * `graph.schema.json`: `switch`, `human_approval` v2, edge `when` mới;
  * `ScreeningResult` v2;
  * pack HR: `routes`, `approval_presets/`, `tier_presets/`;
  * chuyển `rb_backend_developer` thành Scoring Policy;
  * viết lại graph ví dụ và mẫu agent; cập nhật bộ ví dụ invalid;
  * `core/graph_ir/graph_patch.schema.json`; khối `customization` trong `agent_template.schema.json`.
* **Validator:** S01–S06, A01–A04, J01–J03, G01–G05 (hàm áp patch tất định), mở rộng V05/V06/V07/V09, kiểu tham số `policy_preset`.

### 19.2. Cắt phạm vi cho demo / đồ án
| Làm cho demo | Để sau demo |
| :--- | :--- |
| Scoring Policy đầy đủ (thang, nhóm, knockout, cấp bậc, tier → route) | Tính lại hàng loạt khi đổi policy |
| Node `switch`, OR-join | Pipeline trạng thái tùy biến |
| `human_approval` decision + content, nhánh `rejected` | `quorum`, escalate nhiều tầng, ủy quyền khi nghỉ phép |
| Preset P1, P2 (P3, P4 chỉ trong tài liệu + test validator) | Duyệt qua email, `department.head` |
| Role `hiring_manager` + relation `job.hiring_manager`, `job.recruiters` | Thư viện policy, diff ảnh hưởng |
| Job Requisition tối thiểu | Email từ chối tự động |
| Mô phỏng hiển thị tier + người nhận task (QS-15) | |
| Workflow lưu dạng mẫu + patch; 4 phép sửa; compiler sinh patch (mục 12.8) | Rebase khi nâng mẫu, editor kéo thả |

### 19.3. Gắn vào plan.md
* **Phase 0:** schema + validator S/A/J/G, `switch`, `human_approval` v2, graph mẫu mới, hàm áp patch, test. Phần này làm được ngay, không cần Docker.
* **Phase 1:** compiler sinh Scoring Policy từ JD, golden dataset xếp mức.
* **Phase 2:** runtime: `scoring_policy_evaluate`, switch, OR-join, approval task, xác định người duyệt, batch theo người duyệt.
* **Phase 3:** job requisition, role HM, form policy, mô phỏng.

---

## 20. Câu hỏi cần kiểm chứng qua phỏng vấn khách hàng

Bổ sung vào [research/interview_guide.md](../../research/interview_guide.md):

| Giả thuyết | Câu hỏi | Ngưỡng |
| :--- | :--- | :--- |
| **H7.** Phần lớn ICP có HM tham gia quyết định shortlist | "Khi có CV phù hợp, ai là người quyết định mời phỏng vấn? Có ai duyệt nội dung email không?" | ≥ 60% công ty theo kiểu P2–P4 thì giữ P2 làm mặc định |
| **H8.** HR chia ứng viên thành ≥ 3 nhóm, không chỉ đạt / không đạt | "Sau khi lọc, anh/chị chia CV thành những nhóm nào? Mỗi nhóm xử lý thế nào?" | ≥ 50% có ≥ 3 nhóm thì giữ preset 4 tier làm mặc định |
| **H9.** Một tin tuyển thường mở nhiều cấp bậc | "Một tin tuyển có nhận nhiều cấp (junior/middle) không? Làm sao quyết định cấp cho ứng viên?" | ≥ 40% thì cấp bậc là tính năng demo chính |
| **H10.** HM sẵn sàng đăng nhập hệ thống để duyệt | "HM của anh/chị có chịu vào một hệ thống mới để chọn CV không, hay chỉ đọc email?" | < 50% thì ưu tiên duyệt qua email sớm hơn |
