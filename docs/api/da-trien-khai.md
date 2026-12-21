# Phần đã triển khai

Những gì đã có trên `develop` và đã được kiểm chứng, cập nhật theo các PR đã merge tới **PR #49**
(20/12/2026). Tài liệu FR/SCR mô tả thiết kế đích; thứ không có ở đây vẫn coi là chưa triển khai.

Cột "Thẻ / PR" ghi thẻ trong file kế hoạch và PR đưa phần đó vào `develop`. Cột "Đã kiểm chứng" ghi
cách kiểm: **pytest** chạy cả SQLite và PostgreSQL 16 đã migrate trong CI; **Postman** là
`docs/testing/GiaSu.postman_collection.json`; **build** là `npm run lint` + `npm run build`.

## 1. Hạ tầng backend

| Mục | Thành phần | Đã kiểm chứng | Thẻ / PR |
| :-- | :-- | :-- | :-- |
| Khuôn phản hồi, lỗi | `ApiResponse<T>`, lỗi HTTP cùng khuôn, handler `RequestValidationError` giữ câu tiếng Việt trong `errors`, CORS, header `nosniff`/`DENY`, OpenAPI `/docs` | pytest | PR nền FastAPI |
| Xác minh token | JWKS của `${SUPABASE_URL}/auth/v1/.well-known/jwks.json`; kiểm chữ ký, `iss`, `aud`, `exp`, `sub` | pytest với cặp khóa RSA cục bộ | PR nền |
| Phân quyền theo vai trò | dependency `require_roles(...)`: sai vai trò 403 trước khi xét bản ghi | pytest | PR nền |
| Nhật ký | `AuditLogService` dùng chung, ghi mọi chuyển trạng thái do người dùng làm | pytest | S03-02 · #19 |
| Thông báo | `NotificationService` + `LoggingEmailSender` (email chỉ ghi log, chưa gửi thật) | pytest | S02-02 · #9 |
| Lưu tệp | `SupabaseFileStorage`: tải lên, xóa, ký URL hàng loạt qua Storage REST | pytest (Storage giả, không gọi mạng) | S02-05 · #5 |
| Tác vụ định kỳ | `python -m app.worker`, mỗi tác vụ chạy mỗi giờ: `request-expiry-reminder`, `session-upcoming-reminder`, `session-auto-confirm`, `weekly-progress-report`, `progress-behind-alert`, `tuition-monthly-invoice`, `tuition-overdue-reminder`, `reputation-score-recalculation`; `--once` chạy một lượt, `--poll-seconds` đặt chu kỳ quét | pytest (`test_worker_jobs.py`) | S04-01 #19, S08-01 và S08-02 #30, S08-03 #36, S09-01 #38 |
| Schema | Migration `0001` … `0022` (tới `0022_roadmap_end_db_audit`, gồm rà CHECK/index toàn DB ở #41); CI nâng từ `InitialAuth` lên `head` và kiểm trigger đăng ký | CI PostgreSQL 16 | nhiều PR |

## 2. API theo module

| Module | Endpoint | Đã kiểm chứng | Thẻ / PR |
| :-- | :-- | :-- | :-- |
| AUTH | `POST /api/auth/register` (trigger `auth.users` → `users` + `tutors`/`parents`) · `GET /api/auth/me` | AC-AUTH; tài khoản khóa 401, chưa có hồ sơ nghiệp vụ 404 | S01-04 · #8 |
| Danh mục | `GET /api/subjects` (seed 22 môn) | pytest | S01-07 |
| PROFILE | `GET /api/tutor-profiles/mine` · `GET/PUT /api/tutor-profiles/{id}` · `POST /api/tutor-profiles` · `POST .../{id}/set-default` · `PUT .../{id}/availability` · `POST .../{id}/submit` · `POST/DELETE .../{id}/evidences` | AC-PROFILE-01 … 09; tệp kiểm magic bytes, ≤ 5 MB, ≤ 5 tệp/hồ sơ, body > 26 MB → 413 | S02-05 · #5 |
| VERIFY | `POST /api/student-verifications` · `GET .../mine` · `GET /api/student-verifications` · `GET .../{id}` · `POST .../{id}/approve` · `POST .../{id}/reject` | AC-VERIFY | S02-03 · #9 |
| NOTI | `GET /api/notifications` · `GET .../unread-count` · `POST .../{id}/read` · `POST .../read-all` · `GET/PUT /api/notification-preferences` | AC-NOTI | S02-02 · #9 |
| ADMIN-REVIEW | `GET /api/tutor-profiles` · `POST /api/tutor-profiles/{id}/approve` · `POST .../reject` · `GET /api/tutor-requests` · `POST /api/tutor-requests/{id}/approve` · `POST .../reject` | AC-ADMIN-REVIEW; Postman | S03-01 · #25 |
| REQUEST | `GET /api/students/mine` · `POST /api/students` · `PUT /api/students/{id}` · `GET /api/tutor-requests/mine` · `GET/PUT /api/tutor-requests/{id}` · `POST /api/tutor-requests` · `POST .../{id}/close` · `POST .../{id}/extend` (cờ `canExtend`) | AC-REQUEST; hết hạn tin và giờ VN (D33) | S03-03 #10, S04-02 #19 |
| SEARCH, APPLY | `GET /api/tutor-requests/search` (kèm `matchingScore`, D25) · `GET /api/saved-tutor-requests` · `PUT/DELETE /api/saved-tutor-requests/{requestId}` · `POST /api/tutor-applications` · `GET .../mine` · `GET .../{id}` · `POST .../{id}/withdraw` | pytest (thứ tự xếp hạng, ứng tuyển đồng thời) | #15 |
| CANDIDATE | `GET /api/tutor-requests/{id}/applications` · `POST /api/tutor-applications/{id}/reject` · `.../invite-trial` · `.../hire` · `.../not-hire` | pytest | S05-03 · #23 |
| CHAT | `POST /api/conversations` · `GET .../mine` · `GET .../{id}` · `GET/POST .../{id}/messages` (polling) | AC-CHAT | S05-01 · #24 |
| VIOLATION | `POST /api/violation-reports` (kèm minh chứng) · `GET .../mine` · `GET .../{id}` · `POST .../{id}/supplement` · Admin: `GET /api/violation-reports` · `GET .../{id}/messages` · `POST .../{id}/request-evidence` · `.../resolve` (chế tài D23) · `.../dismiss` | AC-VIOLATION | S05-02 #24, S06-01 #25 |
| ROADMAP | `POST /api/learning-roadmaps` · `GET .../mine` · `GET/PUT .../{id}` · `POST .../{id}/submit` · `.../approve` · `.../request-changes` · `PUT .../{id}/plan-items/{itemId}/completion` · `POST .../{id}/end` | pytest, chuyển trạng thái D34 (#34); kết thúc lộ trình hủy buổi `Scheduled` (AC-ROADMAP-09) | S06-02 #26, S09-02 #41 |
| SESSION | `GET/POST /api/learning-roadmaps/{id}/sessions` · `POST .../sessions/generate` · `POST .../sessions/schedule` · `POST /api/class-sessions/{id}/record` · `.../confirm` · `.../dispute` · `.../cancel` · `.../reschedule-requests` · `POST /api/reschedule-requests/{id}/accept` · `.../reject` | AC-SESSION; khóa dòng khi đổi lịch, sinh lịch 4 tuần khi phụ huynh đồng ý lộ trình | S07-03 · #29 |
| PROGRESS | `GET/POST /api/learning-roadmaps/{id}/assessments` · `PUT /api/assessments/{id}` · `GET/POST /api/learning-roadmaps/{id}/progress-reports`; báo cáo tuần và cảnh báo lệch tiến độ chạy bằng worker | AC-PROGRESS; lọc ngưỡng trễ ở SQL | S07-01 #28, S08-01 #30 |
| TUITION | `GET /api/tuition-invoices/mine` · `GET .../{id}` · `POST .../{id}/payments` · `POST .../{id}/confirm-payment`; kỳ học phí tháng và nhắc quá hạn chạy bằng worker | AC-TUITION | S08-03 · #36 |
| REVIEW | `GET/POST /api/learning-roadmaps/{id}/reviews` · `POST /api/reviews/{id}/reply` · `GET /api/reputation/me` · Admin: `GET /api/reputation-flags` · `GET .../{id}/reviews` · `POST .../{id}/handle`; khối `reputation` trong chi tiết lộ trình, phiếu ứng tuyển (Phụ huynh) và báo cáo vi phạm (Admin); tính lại điểm đêm bằng worker `reputation-score-recalculation` | AC-REVIEW (`test_reviews.py`, bổ sung D29–D31 ở #47) | S09-01 · #38 |
| DASH | `GET /api/admin/dashboard?fromDate=&toDate=` (mặc định 30 ngày tới hôm nay, giờ VN) | AC-DASH | S10-01 · #42 |

## 3. Màn hình frontend

| Màn hình | Route | Ghi chú | Thẻ / PR |
| :-- | :-- | :-- | :-- |
| SCR-AUTH-01, SCR-AUTH-02 | `/login`, `/register` | Supabase `signInWithPassword` → Bearer token → `/api/auth/me` | S01-04 · #6 |
| SCR-COM-01, SCR-COM-02 | `/<vai-trò>/notifications`, `.../settings` | Chuông thông báo ở khung trang cho 3 vai trò | S02-02 · #12 |
| SCR-TUT-01, SCR-TUT-02 | `/tutor/profiles`, `/new`, `/[id]` | | S02-05 · #11 |
| SCR-TUT-03 | `/tutor/verification` | | S02-03 · #11 |
| SCR-TUT-04, SCR-TUT-05, SCR-TUT-06 | `/tutor/jobs`, `/tutor/jobs/[id]`, `/tutor/applications` | Tìm tin, tin đã lưu, ứng tuyển | S04-03, S04-04 · #20 |
| SCR-TUT-07, SCR-TUT-08 | `/tutor/roadmaps`, `/tutor/roadmaps/[id]` | Ba tab "Lộ trình & Kế hoạch", "Buổi học & Đổi lịch", "Điểm số & Tiến độ"; chưa có nút kết thúc lộ trình | S07-04 #35, S08-04 #39, S09-04 #43 |
| SCR-TUT-09 | `/tutor/tuition` | Xem kỳ học phí, xác nhận đã nhận tiền | S09-04 · #43 |
| SCR-PAR-01 … SCR-PAR-05 | `/parent/students`, `/parent/jobs`, `/parent/jobs/new`, `/[id]/edit`, `/parent/jobs/[id]`, `/parent/candidates/[applicationId]` | Gồm gia hạn tin (FR-35) và tuyển chọn ứng viên (FR-11 … FR-13) | #32 |
| SCR-PAR-06, SCR-PAR-07 | `/parent/roadmaps`, `/parent/roadmaps/[id]` | Duyệt lộ trình, xác nhận/khiếu nại buổi, đổi lịch (#33); biểu đồ điểm, báo cáo tuần, cảnh báo lệch tiến độ (#46); chưa có nút kết thúc lộ trình | #33, #46 |
| SCR-PAR-08 | `/parent/payments` | Ghi nhận thanh toán | #33 |
| Đánh giá (FR-27, FR-28) | `components/RoadmapReviews.tsx` trong chi tiết lộ trình của Gia sư và Phụ huynh | Đánh giá, phản hồi, điểm uy tín | #44 |
| SCR-COM-03 | `/tutor/chat`, `/parent/chat` | Polling 5 giây | S06-03 · #27 |
| SCR-COM-04 | `/<vai-trò>/reports`, `/reports/new` (Gia sư, Phụ huynh) | | S06-05 · #27 |
| SCR-ADM-02, SCR-ADM-03, SCR-ADM-04 | `/admin/tutor-profiles`, `/admin/student-verifications`, `/admin/jobs` | | #18 |
| SCR-ADM-05 | `/admin/violations` | Xử lý báo cáo vi phạm, chế tài (#37); tab cờ cảnh báo uy tín (#48) | S11-07 · #37, #48 |
| SCR-ADM-01 | `/admin/dashboard` | Thống kê theo khoảng ngày | S11-06 · #48 |

Mọi màn hình trên đều qua build; đã rà responsive 375 px và ba trạng thái cho đăng ký, hồ sơ gia
sư, xác thực, thông báo (S04-05 · #17). Kiểm tay trên trình duyệt ghi ở mục "Đã test thế nào" của
từng PR.

## 4. Kiểm thử dùng chung

- pytest: 30 file `test_*.py` trong `backend/tests`, gồm SESSION/TUITION (#40) và REVIEW (#47), chạy trên SQLite và PostgreSQL 16 đã migrate (#34).
- Postman: collection và environment dùng chung, có fixture, phủ AUTH, PROFILE, VERIFY, NOTI,
  REQUEST, ADMIN-REVIEW (#14, #31).

## 5. Môi trường demo (S11-01 · #49)

| Cách chạy | Lệnh | Ghi chú |
| :-- | :-- | :-- |
| Local, một lệnh | `./scripts/start-demo.sh` hoặc `.\scripts\start-demo.ps1` | Cần `backend/.env` và `frontend/.env.local`. Chạy backend (cổng 5015), đợi `GET /health`, chạy worker (`--poll-seconds 60`), rồi build và chạy frontend (cổng 3000) |
| Tùy chọn | `--dev` (`-Dev`) · `--skip-build` · `--no-worker` (`-SkipWorker`) · `--backend-port`, `--frontend-port` | Đổi cổng thì tập lệnh tự ghi đè `NEXT_PUBLIC_API_BASE_URL` và thêm origin vào `CORS_ALLOWED_ORIGINS` cho phiên chạy |
| Docker | `--docker` (`-Docker`), tức `docker compose --env-file frontend/.env.local up --build` | Ba dịch vụ `backend`, `worker`, `frontend`; cổng cố định 5015 và 3000 |
| Triển khai | `render.yaml` (API trên Render, nhánh `main`), `frontend/vercel.json` (frontend trên Vercel) | Biến bí mật khai trên dashboard, không nằm trong repo |
| Worker trên GitHub Actions | `.github/workflows/worker.yml`, mỗi giờ chạy `python -m app.worker --once` | Chỉ chạy theo lịch khi có Repository Variable `ENABLE_WORKER_CRON=true` và đủ Secrets; chạy tay bằng `workflow_dispatch` |

## 6. Chưa có trên `develop`

Backend:

- Gửi email thật: `get_email_sender()` vẫn trả `LoggingEmailSender` (D13).

Frontend:

- Nút "Kết thúc lộ trình" ở SCR-TUT-08 và SCR-PAR-07: API `POST /api/learning-roadmaps/{id}/end` đã
  có (#41) nhưng chưa màn hình nào gọi.

Môi trường:

- File này không theo dõi trạng thái DB Supabase dùng chung. Trước khi thử một API trên project
  thật, hỏi SV1 (quản trị Supabase) DB đã ở revision nào (D11) và bucket `evidences` đã tạo chưa.
