# P3D_01 — CRC phần SV3

Bảng trách nhiệm, lớp cộng tác và phương thức chính của các lớp thuộc thẻ S09-03.
Mã lớp và tên thiết kế dùng theo biểu mẫu OOAD. Cột Ghi chú nêu tên hiện thực FastAPI khi khác tên thiết kế.

[Quy tắc nghiệp vụ](../business/business-rules.md) · [Yêu cầu chức năng](../requirements/functional-requirements.md) · [Mô hình SQLAlchemy](../../backend/app/db/models.py)

## PROFILE — Hồ sơ gia sư

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-04 | `TutorProfile` | Lưu môn, cấp học, khu vực, học phí, hồ sơ mặc định, trạng thái duyệt và trạng thái nhận dạy. | `Tutor`, `TutorProfileSubject`, `TutorProfileEvidence`, `Application` | `TutorProfileService.create`, `update`, `set_default`, `set_availability`, `submit` | UC-02, UC-13 / FR-03, FR-04, FR-36 | Chuyên gia thông tin, Kết dính cao | PROFILE. Một hồ sơ mặc định mỗi gia sư. Sửa nội dung hồ sơ đã duyệt đưa về PendingReview. |
| CL-17 | `TutorService` | Điều phối tạo, sửa, chọn hồ sơ mặc định, đổi trạng thái nhận dạy và gửi hồ sơ chờ duyệt. | `TutorProfile`, `TutorProfileRepository`, `AuditLogService`, `NotificationService` | `create`, `update`, `set_default`, `set_availability`, `submit` | UC-02, UC-13 / FR-03, FR-04, FR-36 | Bộ điều khiển, Liên kết thấp | PROFILE. Hiện thực là TutorProfileService. Minh chứng do TutorProfileEvidenceService xử lý. |
| CL-27 | `Subject` | Lưu danh mục môn học dùng chung cho hồ sơ, tin và lộ trình. | `TutorProfileSubject`, `TutorRequest`, `LearningPath`, `SubjectRepository` | `SubjectRepository.list_all`, `find_by_ids` | UC-02, UC-03, UC-14, UC-06 / FR-03, FR-05, FR-07, FR-16 | Chuyên gia thông tin, Dùng chung | PROFILE / REQUEST. Môn có mã định danh riêng và danh mục được seed bằng migration. |
| CL-28 | `TutorProfileSubject` | Biểu diễn liên kết nhiều–nhiều giữa hồ sơ gia sư và môn có thể dạy. | `TutorProfile`, `Subject`, `TutorProfileRepository` | `TutorProfileService.create`, `update` | UC-02, UC-03 / FR-03, FR-08 | Chuyên gia thông tin, Kết dính cao | PROFILE. Các môn đã chọn là dữ liệu đầu vào của điểm phù hợp. |
| CL-29 | `TutorProfileEvidence` | Lưu khóa tệp, tên tệp, kiểu MIME và dung lượng của minh chứng thuộc hồ sơ. | `TutorProfile`, `TutorProfileEvidenceService`, `TutorProfileRepository` | `TutorProfileEvidenceService.upload`, `remove` | UC-02 / FR-04 | Chuyên gia thông tin, Đóng gói | PROFILE. Tệp nằm trong Supabase Storage riêng tư theo D16. |
| CL-30 | `TutorProfileEvidenceService` | Kiểm tra tệp, thêm hoặc xóa minh chứng của hồ sơ trong phạm vi gia sư sở hữu. | `TutorProfileEvidence`, `TutorProfileRepository`, `SupabaseFileStorage` | `upload`, `remove` | UC-02 / FR-04 | Bộ điều khiển, Liên kết thấp | PROFILE. Tối đa 5 tệp mỗi hồ sơ và 5 MB mỗi tệp. |

## REQUEST — Học sinh và tin tìm gia sư

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-05 | `TutorRequest` | Lưu học sinh, tiêu chí tuyển, học phí, hạn đăng và trạng thái tin. Đã tuyển thì dừng nhận phiếu. | `Parent`, `Student`, `Subject`, `Application` | `RecruitmentService.create_request`, `update_request`, `close_request`, `extend_request` | UC-14, UC-17, UC-15 / FR-05, FR-06, FR-13, FR-35 | Chuyên gia thông tin, Đóng gói | REQUEST. Duyệt tin do AdminReviewService xử lý. Chốt tuyển do ParentCandidateService xử lý. |
| CL-18 | `TutorRequestService` | Điều phối hồ sơ học sinh và tin của phụ huynh, kiểm tra trạng thái khi sửa, đóng hoặc gia hạn. | `Student`, `TutorRequest`, `RecruitmentRepository`, `AuditLogService`, `NotificationService` | `create_student`, `update_student`, `create_request`, `update_request`, `close_request`, `extend_request` | UC-14, UC-17 / FR-05, FR-35 | Bộ điều khiển, Liên kết thấp | REQUEST. Hiện thực là RecruitmentService. Worker nhắc gia hạn qua RequestExpiryService. |
| CL-26 | `Student` | Lưu thông tin học sinh thuộc phụ huynh để gắn với tin và lộ trình. | `Parent`, `TutorRequest`, `LearningPath`, `RecruitmentRepository` | `RecruitmentService.list_students`, `create_student`, `update_student` | UC-14 / FR-05 | Chuyên gia thông tin, Đóng gói | REQUEST. Phụ huynh quản lý học sinh trong phạm vi tài khoản của mình. |
| CL-39 | `RequestExpiryService` | Tìm tin đang tuyển đã tới mốc 30 ngày, ghi mốc nhắc và gửi thông báo gia hạn. | `TutorRequest`, `RequestExpiryRepository`, `NotificationService` | `remind_expired_requests` | UC-17 / FR-35, NFR-03 | Lớp tạo thuần túy, Kết dính cao | REQUEST. Worker nhắc một lần mỗi chu kỳ. Phụ huynh gia hạn qua RecruitmentService. |

## SEARCH — Tìm, xếp hạng và lưu tin

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-19 | `MatchingService` | Điều phối tìm và lọc tin đang tuyển, xem chi tiết và lưu hoặc bỏ lưu tin của gia sư. | `TutorSearchRepository`, `TutorProfileRepository`, `TutorRequest`, `SavedTutorRequest` | `search`, `get_detail`, `list_saved`, `save`, `unsave` | UC-03, UC-12 / FR-07, FR-08, FR-34 | Bộ điều khiển, Liên kết thấp | SEARCH. Hiện thực là TutorSearchService. Repository tính điểm và sắp xếp trước khi phân trang. |
| CL-31 | `SavedTutorRequest` | Lưu quan hệ gia sư đánh dấu một tin để xem lại. | `Tutor`, `TutorRequest`, `TutorSearchRepository` | `TutorSearchService.list_saved`, `save`, `unsave` | UC-12 / FR-34 | Chuyên gia thông tin, Kết dính cao | SEARCH. Duy nhất theo cặp gia sư và tin. Lưu lại cùng tin không sinh bản ghi trùng. |
| CL-32 | `TutorSearchRepository` | Áp dụng bộ lọc và xếp hạng tin trong SQL trước khi phân trang theo tiêu chí D25. | `TutorRequest`, `TutorProfile`, `SavedTutorRequest`, `Application` | `search` | UC-03, UC-12 / FR-07, FR-08, FR-34 | Lớp tạo thuần túy, Kết dính cao | SEARCH. Điểm tối đa theo nhóm gồm môn 50, khu vực 30 và học phí 20. |

## APPLY — Ứng tuyển và tuyển chọn

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-06 | `Application` | Lưu phiếu ứng tuyển, giới thiệu, trạng thái xử lý, lịch dạy thử và lý do quyết định. | `Tutor`, `TutorProfile`, `TutorRequest`, `TrialLesson`, `Conversation` | `TutorApplicationService.apply`, `withdraw`, `ParentCandidateService.invite`, `hire`, `not_hire` | UC-04, UC-15 / FR-09 đến FR-13 | Chuyên gia thông tin, Kết dính cao | APPLY. Hiện thực là TutorApplication. Pending và Viewed được tính vào giới hạn 5 phiếu chờ. |
| CL-07 | `TrialLesson` | Ghi thời điểm và ghi chú lời mời dạy thử để phụ huynh quyết định nhận hoặc không nhận. | `Application`, `TutorRequest`, `ParentCandidateService` | `ParentCandidateService.invite`, `hire`, `not_hire` | UC-15 / FR-12, FR-13 | Chuyên gia thông tin, Kết dính cao | APPLY. Khái niệm thiết kế. Lịch và ghi chú lưu trong TutorApplication. |
| CL-20 | `ApplicationService` | Tiếp nhận và rút phiếu. Kiểm tra tin còn tuyển, hồ sơ đã duyệt, giới hạn 5 phiếu chờ và phiếu đang mở trùng. | `TutorApplicationRepository`, `RecruitmentRepository`, `TutorProfileRepository`, `NotificationService` | `apply`, `list_mine`, `get_mine`, `withdraw` | UC-04 / FR-09, FR-10, NFR-03 | Bộ điều khiển, Liên kết thấp | APPLY. Hiện thực là TutorApplicationService. Phụ huynh xử lý phiếu qua ParentCandidateService. |
| CL-33 | `ParentCandidateService` | Xem hồ sơ ứng viên, từ chối, mời dạy thử và chốt quyết định tuyển của phụ huynh. | `ParentCandidateRepository`, `RecruitmentRepository`, `Application`, `TutorRequest`, `NotificationService` | `list_candidates`, `get_detail`, `reject`, `invite`, `hire`, `not_hire` | UC-15 / FR-11, FR-12, FR-13 | Bộ điều khiển, Đảm bảo giao dịch | APPLY. Khi nhận một ứng viên, chuyển tin sang Hired và xử lý các phiếu còn mở trong cùng giao dịch. |

## ROADMAP — Lộ trình học

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-08 | `LearningPath` | Lưu mục tiêu, học sinh, lịch tuần, học phí chốt theo buổi và trạng thái lộ trình của phiếu đã tuyển. | `Application`, `Student`, `Tutor`, `Parent`, `LearningPlan`, `ClassSession` | `RoadmapService.create`, `submit`, `approve`, `request_changes`, `end` | UC-06 / FR-15, FR-16, FR-17, NFR-03 | Chuyên gia thông tin, Kết dính cao | ROADMAP. Hiện thực là LearningRoadmap. Kết thúc ghi ended_at và hủy các buổi Scheduled. |
| CL-09 | `LearningPlan` | Lưu từng mục kế hoạch tuần, thời hạn và mức hoàn thành do gia sư cập nhật. | `LearningPath`, `RoadmapService`, `ProgressReport` | `RoadmapService.create`, `update`, `set_completion` | UC-06, UC-08 / FR-17, FR-22 | Chuyên gia thông tin, Kết dính cao | ROADMAP. Hiện thực là RoadmapPlanItem. Các mục kế hoạch phục vụ báo cáo tiến độ. |
| CL-34 | `RoadmapService` | Tạo, sửa, gửi, duyệt, yêu cầu sửa hoặc kết thúc lộ trình. Cập nhật hoàn thành từng mục tuần. | `RoadmapRepository`, `ClassSessionRepository`, `LearningPath`, `LearningPlan`, `NotificationService` | `create`, `update`, `submit`, `approve`, `request_changes`, `set_completion`, `end` | UC-06 / FR-15, FR-16, FR-17, NFR-03 | Bộ điều khiển, Đảm bảo giao dịch | ROADMAP. Duyệt sinh lịch. Kết thúc chỉ hủy Scheduled, giữ PendingConfirm và Disputed. |

## SESSION — Buổi học và đổi lịch

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-10 | `ClassSession` | Lưu lịch, nội dung đã dạy, bài tập, mức tiếp thu, xác nhận hoặc khiếu nại và số lượt đổi lịch. | `LearningPath`, `Tutor`, `Parent`, `RescheduleRequest` | `ClassSessionService.record`, `confirm`, `dispute`, `propose`, `respond` | UC-07 / FR-18, FR-19, FR-20, NFR-03 | Chuyên gia thông tin, Kết dính cao | SESSION. Mỗi bên dùng tối đa một lượt đề nghị đổi lịch cho mỗi buổi theo D22. |
| CL-21 | `LessonService` | Điều phối sinh lịch, ghi nhận, xác nhận hoặc khiếu nại, hủy và xử lý đề nghị đổi lịch. | `ClassSessionRepository`, `RoadmapRepository`, `RescheduleRequest`, `NotificationService` | `generate`, `schedule`, `record_direct`, `record`, `confirm`, `dispute`, `propose`, `respond`, `cancel` | UC-07 / FR-18, FR-19, FR-20, NFR-03 | Bộ điều khiển, Liên kết thấp | SESSION. Hiện thực là ClassSessionService. Buổi Completed được worker học phí tính theo kỳ. |
| CL-35 | `RescheduleRequest` | Lưu người đề nghị, khung giờ mới, lý do và kết quả xử lý đề nghị đổi lịch. | `ClassSession`, `Tutor`, `Parent`, `ClassSessionRepository` | `ClassSessionService.propose`, `respond` | UC-07 / FR-20 | Chuyên gia thông tin, Đóng gói | SESSION. Đề nghị và phản hồi được xử lý theo trạng thái buổi và giới hạn D22. |
| CL-36 | `SessionJobService` | Nhắc hai bên trước buổi học và tự xác nhận buổi chờ quá 48 giờ theo D27. | `ClassSession`, `SessionJobRepository`, `AuditLogService`, `NotificationService` | `remind_upcoming_sessions`, `auto_confirm_sessions` | UC-07 / FR-18, FR-19, NFR-03 | Lớp tạo thuần túy, Kết dính cao | SESSION. Worker thực thi các tác vụ định kỳ và chống gửi nhắc lặp. |

## TUITION — Học phí và thanh toán

| Mã lớp | Tên lớp | Trách nhiệm | Lớp cộng tác | Phương thức chính | UC / yêu cầu | Nguyên lý thiết kế | Ghi chú |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| CL-13 | `Payment` | Lưu giao dịch học phí đã ghi nhận, phương thức, mã giao dịch và thời điểm gia sư xác nhận nhận tiền. | `TuitionInvoice`, `Parent`, `Tutor`, `TuitionService` | `TuitionInvoiceService.record_payment`, `confirm_payment` | UC-16 / FR-25, NFR-03 | Chuyên gia thông tin, Đảm bảo giao dịch | TUITION. Một Payment mỗi kỳ. Phụ huynh ghi nhận thì kỳ chuyển Paid. Gia sư xác nhận riêng. |
| CL-23 | `TuitionService` | Cho hai bên xem kỳ học phí. Ghi nhận đúng số tiền của kỳ và xác nhận đã nhận tiền theo vai trò. | `TuitionInvoice`, `Payment`, `TuitionInvoiceRepository`, `AuditLogService`, `NotificationService` | `list_mine`, `get_detail`, `record_payment`, `confirm_payment` | UC-16 / FR-24, FR-25, NFR-03 | Bộ điều khiển, Đảm bảo giao dịch | TUITION. Hiện thực là TuitionInvoiceService. Khóa kỳ và giới hạn một giao dịch cho mỗi kỳ. |
| CL-37 | `TuitionInvoice` | Lưu tháng, số buổi được tính, mức phí, tổng tiền, hạn trả và trạng thái của một kỳ. | `LearningPath`, `ClassSession`, `Payment`, `TuitionInvoiceRepository` | `TuitionBillingService.generate_monthly_invoices`, `mark_overdue_invoices` | UC-16 / FR-24, FR-25, FR-26, NFR-03 | Chuyên gia thông tin, Đảm bảo giao dịch | TUITION. Duy nhất theo lộ trình và tháng. Trạng thái Unpaid, Overdue hoặc Paid. |
| CL-38 | `TuitionBillingService` | Tổng hợp buổi Completed của tháng trước theo giờ Việt Nam. Chuyển kỳ chưa trả sang Overdue và gửi nhắc. | `TuitionInvoice`, `TuitionInvoiceRepository`, `LearningPath`, `ClassSession`, `NotificationService` | `generate_monthly_invoices`, `mark_overdue_invoices` | UC-16 / FR-24, FR-26, NFR-03 | Lớp tạo thuần túy, Đảm bảo giao dịch | TUITION. Tiền kỳ bằng số buổi × phí mỗi buổi. Hạn thanh toán ngày 7. |
