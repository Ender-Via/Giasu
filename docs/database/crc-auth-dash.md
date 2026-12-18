# P3D_01 — CRC phần SV2

Bảng trách nhiệm, lớp cộng tác và phương thức chính của các lớp thuộc thẻ S10-02 (module AUTH, NOTI, CHAT, PROGRESS, VIOLATION, REVIEW, DASH).
Cách ghi giống [CRC phần SV3](crc-profile-tuition.md): cột Ghi chú nêu tên hiện thực FastAPI khi khác tên thiết kế. Mã lớp dùng các số [CRC phần SV3](crc-profile-tuition.md) còn trống, phần còn lại đánh tiếp từ CL-40.

[Quy tắc nghiệp vụ](../business/business-rules.md) · [Yêu cầu chức năng](../requirements/functional-requirements.md) · [Mô hình SQLAlchemy](../../backend/app/db/models.py)

## AUTH — Tài khoản và vai trò

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-01 | `User` | Lưu họ tên, định danh đăng nhập, vai trò, trạng thái hoạt động và liên kết tới tài khoản Supabase Auth. | `Role`, `Tutor`, `Parent`, `AuthRepository` | `AuthService.register`, `get_current_user` | UC-01 / FR-01 | Chuyên gia thông tin, Đóng gói | AUTH. Mật khẩu do Supabase Auth giữ, bảng `users` không lưu mật khẩu. `is_active = false` thì mọi API trả 403. |
| CL-02 | `Tutor` | Lưu số điện thoại, trạng thái xác thực sinh viên và điểm uy tín của người dùng vai trò Gia sư. | `User`, `TutorProfile`, `Application`, `Review`, `ReputationFlag` | `ReputationService.recalculate_for_user`, `StudentVerificationService` | UC-01, UC-09, UC-18 / FR-01, FR-02, FR-28 | Chuyên gia thông tin, Kết dính cao | AUTH. Khóa chính là `user_id`. Điểm uy tín do ReputationService ghi, không tính khi đọc. |
| CL-03 | `Parent` | Lưu số điện thoại và điểm uy tín của người dùng vai trò Phụ huynh. | `User`, `Student`, `TutorRequest`, `Review` | `ReputationService.recalculate_for_user` | UC-01, UC-09 / FR-01, FR-28 | Chuyên gia thông tin, Kết dính cao | AUTH. Khóa chính là `user_id`. |
| CL-16 | `AuthService` | Đăng ký tài khoản Gia sư hoặc Phụ huynh qua Supabase Auth và trả người dùng hiện tại theo token. Chặn email trùng, tự đăng ký Admin và tài khoản bị khóa. | `AuthRepository`, `SupabaseAuthClient`, `User` | `register`, `get_current_user` | UC-01 / FR-01, BR-01 | Bộ điều khiển, Bảo vệ trước thay đổi | AUTH. Đăng nhập, đăng xuất chạy ở Supabase Auth phía frontend. Backend kiểm JWT trong `get_current_user` và phân quyền bằng `require_roles`. |

## NOTI — Thông báo

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-15 | `Notification` | Lưu người nhận, loại, tiêu đề, nội dung, đường dẫn tương đối và trạng thái đã đọc của một thông báo. | `User`, `NotificationRepository`, `NotificationService` | `NotificationService.list_mine`, `get_unread_count`, `mark_read`, `mark_all_read` | UC-11 / FR-32 | Chuyên gia thông tin, Kết dính cao | NOTI. Đường dẫn phải là đường dẫn tương đối trong ứng dụng. |
| CL-40 | `NotificationPreference` | Lưu lựa chọn nhận email theo từng loại thông báo của một người dùng. | `User`, `NotificationRepository`, `NotificationService` | `NotificationService.get_preferences`, `update_preferences` | UC-11 / FR-32 | Chuyên gia thông tin, Đóng gói | NOTI. Khóa chính là cặp `user_id`, `type`. Chưa có bản ghi thì mặc định nhận email. |
| CL-41 | `NotificationService` | Tạo thông báo trong ứng dụng cho một hoặc nhiều người, cho mọi Admin đang hoạt động. Gom email chờ gửi và chỉ gửi sau khi giao dịch nghiệp vụ đã commit. | `NotificationRepository`, `EmailSender`, `Notification`, `NotificationPreference` | `list_mine`, `get_unread_count`, `mark_read`, `mark_all_read`, `get_preferences`, `update_preferences`, `queue_many`, `queue_for_active_admins`, `notify`, `dispatch_emails` | UC-11 / FR-32, NFR-03 | Lớp tạo thuần túy, Liên kết thấp | NOTI. Được hầu hết service nghiệp vụ và worker gọi. Bỏ qua người nhận đã khóa và người đã tắt email loại đó. |

## CHAT — Hội thoại theo phiếu ứng tuyển

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-42 | `Conversation` | Đại diện một hội thoại gắn với đúng một phiếu ứng tuyển, giữa gia sư và phụ huynh của phiếu đó. | `Application`, `Message`, `ConversationRepository` | `ConversationService.open_conversation`, `list_mine`, `get_detail` | UC-05 / FR-14 | Chuyên gia thông tin, Kết dính cao | CHAT. Duy nhất theo `application_id`. |
| CL-43 | `Message` | Lưu người gửi, nội dung và thời điểm của một tin nhắn trong hội thoại. | `Conversation`, `User`, `ConversationRepository` | `ConversationService.list_messages`, `send_message` | UC-05 / FR-14 | Chuyên gia thông tin, Đóng gói | CHAT. Admin đọc tin nhắn khi xử lý báo cáo vi phạm qua ViolationReportService. |
| CL-44 | `ChatService` | Mở hội thoại khi phiếu đã được phụ huynh xem, liệt kê hội thoại, đọc và gửi tin nhắn trong phạm vi hai bên của phiếu. Phiếu kết thúc thì hội thoại chỉ đọc. | `ConversationRepository`, `Conversation`, `Message`, `Application` | `open_conversation`, `list_mine`, `get_detail`, `list_messages`, `send_message` | UC-05 / FR-14 | Bộ điều khiển, Liên kết thấp | CHAT. Hiện thực là ConversationService. Frontend lấy tin mới bằng polling. |

## PROGRESS — Điểm kiểm tra và báo cáo tiến độ

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-45 | `Assessment` | Lưu tên bài, ngày kiểm tra, điểm, điểm mục tiêu và ghi chú của một bài kiểm tra thuộc lộ trình. | `LearningPath`, `AssessmentRepository`, `AssessmentService` | `AssessmentService.list_assessments`, `create_assessment`, `update_assessment` | UC-08 / FR-21 | Chuyên gia thông tin, Kết dính cao | PROGRESS. Điểm thang 10, hai chữ số thập phân. |
| CL-46 | `AssessmentService` | Cho hai bên xem điểm của lộ trình. Cho gia sư nhập và sửa điểm khi lộ trình đang học. | `AssessmentRepository`, `Assessment`, `LearningPath` | `list_assessments`, `create_assessment`, `update_assessment` | UC-08 / FR-21 | Bộ điều khiển, Liên kết thấp | PROGRESS. Danh sách trả kèm tóm tắt (điểm trung bình, bài gần nhất) để vẽ biểu đồ. |
| CL-11 | `ProgressReport` | Lưu kỳ báo cáo, số buổi hoàn thành, phần trăm hoàn thành kế hoạch, điểm trung bình, cờ lệch tiến độ và nhận xét của gia sư. | `LearningPath`, `ProgressReportRepository`, `ProgressService` | `ProgressReportService.list_reports`, `create_manual_report`, `generate_weekly_reports` | UC-08 / FR-22 | Chuyên gia thông tin, Kết dính cao | PROGRESS. `is_auto` phân biệt báo cáo tuần do worker tạo và báo cáo gia sư tạo tay. Mỗi lộ trình một báo cáo tự động mỗi tuần. |
| CL-22 | `ProgressService` | Tính số liệu tiến độ từ buổi học, kế hoạch tuần và điểm. Gia sư tạo báo cáo tay. Worker tạo báo cáo tuần và cảnh báo khi trễ kế hoạch quá 14 ngày. | `ProgressReportRepository`, `ProgressReport`, `LearningPlan`, `ClassSession`, `Assessment`, `NotificationService` | `list_reports`, `create_manual_report`, `generate_weekly_reports`, `alert_behind_roadmaps` | UC-08 / FR-22, FR-23, NFR-03 | Bộ điều khiển, Lớp tạo thuần túy | PROGRESS. Hiện thực là ProgressReportService. Cảnh báo một lần cho mỗi mục tuần nhờ `behind_alerted_at` (D35). |

## VIOLATION — Báo cáo vi phạm và chế tài

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-14 | `ViolationReport` | Lưu người báo cáo, người bị báo cáo, phiếu liên quan, loại vi phạm, mô tả, trạng thái, yêu cầu bổ sung và kết luận của Admin. | `User`, `Application`, `ViolationEvidence`, `AccountSanction`, `ViolationReportRepository` | `ViolationReportService.create`, `supplement`, `request_evidence`, `dismiss`, `resolve` | UC-10 / FR-30, FR-31, BR-20 | Chuyên gia thông tin, Đóng gói | VIOLATION. Mỗi người chỉ có một báo cáo đang xử lý cho cùng một phiếu. |
| CL-47 | `ViolationEvidence` | Lưu khóa tệp và tên tệp minh chứng của báo cáo. | `ViolationReport`, `SupabaseFileStorage` | `ViolationReportService.create`, `supplement` | UC-10 / FR-30 | Chuyên gia thông tin, Đóng gói | VIOLATION. Tệp nằm trong Supabase Storage riêng tư theo D16. |
| CL-48 | `AccountSanction` | Lưu chế tài áp cho người dùng: loại, hạn khóa tính năng, lý do, báo cáo gốc và Admin áp. | `User`, `ViolationReport`, `ViolationReportRepository` | `ViolationReportService.resolve`, `ensure_feature_not_locked` | UC-10 / FR-31, D23 | Chuyên gia thông tin, Kết dính cao | VIOLATION. Một chế tài mỗi báo cáo. Loại Warning, FeatureLock hoặc PermanentBan. |
| CL-25 | `ViolationService` | Nhận báo cáo kèm minh chứng, cho người báo cáo bổ sung. Cho Admin xem lịch sử liên quan, yêu cầu bổ sung, bác hoặc kết luận và áp chế tài đúng bậc. | `ViolationReportRepository`, `SupabaseFileStorage`, `NotificationService`, `AuditLogService`, `ReputationService`, `ReputationFlagService` | `create`, `list_mine`, `get_detail`, `supplement`, `list_for_admin`, `get_admin_detail`, `list_messages_for_admin`, `request_evidence`, `dismiss`, `resolve` | UC-10 / FR-30, FR-31, BR-20, BR-22, D23 | Bộ điều khiển, Đảm bảo giao dịch | VIOLATION. Hiện thực là ViolationReportService. Bậc chế tài đếm vi phạm đã kết luận trong 180 ngày. Báo cáo loại lừa đảo gắn cờ cho gia sư. Kết luận xong tính lại điểm uy tín. |

## REVIEW — Đánh giá, điểm uy tín và cờ cảnh báo

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-12 | `Review` | Lưu số sao, nhận xét, phản hồi và thời điểm phản hồi của một bên đánh giá bên kia trong một lộ trình. | `LearningPath`, `User`, `ReviewRepository` | `ReviewService.create_review`, `reply_review` | UC-09 / FR-27 | Chuyên gia thông tin, Kết dính cao | REVIEW. Duy nhất theo lộ trình và người đánh giá. 1–5 sao. Người được đánh giá phản hồi một lần. |
| CL-50 | `ReviewService` | Cho hai bên xem đánh giá của lộ trình, đánh giá khi đã có buổi hoàn thành và phản hồi đánh giá nhận được. Gọi tính lại điểm uy tín và kiểm tra cờ. | `ReviewRepository`, `ReputationService`, `ReputationFlagService`, `AuditLogService`, `NotificationService` | `get_roadmap_reviews`, `create_review`, `reply_review` | UC-09 / FR-27, D29 | Bộ điều khiển, Đảm bảo giao dịch | REVIEW. Ghi đánh giá, điểm uy tín và cờ trong cùng giao dịch. |
| CL-24 | `ReputationService` | Tính điểm uy tín 0–100 từ sao trung bình, tỉ lệ buổi hoàn thành và số vi phạm đã kết luận. Ghi điểm vào hồ sơ vai trò và tính lại hằng đêm. | `ReputationRepository`, `Tutor`, `Parent`, `Review`, `ClassSession`, `ViolationReport` | `get_summary`, `get_my_reputation`, `recalculate_for_user`, `recalculate_nightly` | UC-09 / FR-28, D30 | Lớp tạo thuần túy, Kết dính cao | REVIEW. Công thức D30: 50 × sao/5 + 30 × tỉ lệ hoàn thành + 20 × (1 − vi phạm/5). Worker chạy 2 giờ sáng giờ Việt Nam. |
| CL-51 | `ReputationFlag` | Lưu cờ cảnh báo của gia sư: loại cờ, lý do, báo cáo gốc nếu có, người xử lý và ghi chú xử lý. | `Tutor`, `ViolationReport`, `User`, `ReputationFlagRepository` | `ReputationFlagService.check_low_rating_after_review`, `create_fraud_flag_for_report`, `handle_flag` | UC-10 / FR-29, D31 | Chuyên gia thông tin, Đóng gói | REVIEW. Loại LowRating hoặc FraudReport. Cờ chỉ để Admin xem xét, không tự khóa tài khoản. |
| CL-52 | `ReputationFlagService` | Gắn cờ khi gia sư có từ 5 đánh giá và trên 30% là 1 sao, hoặc bị báo cáo lừa đảo. Cho Admin xem danh sách cờ, đánh giá của gia sư và đánh dấu đã xử lý. | `ReputationFlagRepository`, `ReputationFlag`, `AuditLogService`, `NotificationService` | `check_low_rating_after_review`, `create_fraud_flag_for_report`, `list_flags`, `list_tutor_reviews`, `handle_flag` | UC-10 / FR-29, D31 | Bộ điều khiển, Liên kết thấp | REVIEW. Mỗi gia sư có tối đa một cờ LowRating đang mở. Gắn cờ thì thông báo cho mọi Admin. |

## DASH — Thống kê quản trị

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-53 | `AdminDashboardService` | Kiểm tra khoảng ngày rồi tổng hợp việc cần xử lý, tin, phễu tuyển chọn, lộ trình, điểm, học phí và vi phạm cho Admin. | `AdminDashboardRepository` | `get_dashboard` | UC-19 / FR-33 | Lớp tạo thuần túy, Kết dính cao | DASH. Chỉ đọc. Mặc định 30 ngày gần nhất, tối đa 366 ngày, không quá hôm nay. |
| CL-54 | `AdminDashboardRepository` | Đếm và cộng số liệu trong SQL theo khoảng ngày giờ Việt Nam, không tải bản ghi lên bộ nhớ. | `TutorRequest`, `Application`, `LearningPath`, `Assessment`, `TuitionInvoice`, `ViolationReport`, `ReputationFlag` | `get_queue_counts`, `get_request_stats`, `get_funnel_stats`, `get_roadmap_stats`, `get_assessment_stats`, `get_tuition_stats`, `get_violation_stats` | UC-19 / FR-33 | Gián tiếp, Kết dính cao | DASH. Số "hiện tại" (hàng chờ, đang học, đúng/lệch tiến độ) không phụ thuộc khoảng ngày. |
