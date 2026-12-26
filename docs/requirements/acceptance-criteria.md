# Tiêu chí nghiệm thu

## 0. Về tài liệu này

Mỗi tiêu chí là một kịch bản **Cho trước / Khi / Thì** kiểm được bằng một thao tác cụ thể (Postman,
pytest hoặc bấm tay). Dùng cho ba việc:

- Backend viết unit test và request Postman theo AC của thẻ.
- Frontend tự kiểm màn hình theo AC ghi ở dòng "Yêu cầu" của mục SCR.
- Mô tả PR, mục "Đã test thế nào", liệt kê theo mã AC (`testing/testing-strategy.md` §0.2).
  Cuối kỳ, SV4 chép sang sheet P4T_01 thành TC.

Quy ước:

- Mã `AC-<MODULE>-<số>`; số đã cấp không dùng lại.
- Mọi phản hồi, kể cả lỗi, theo khuôn `ApiResponse<T>` (D04) — ngầm hiểu cho mọi tiêu chí.
- Tiêu chí bảo mật viết ở dạng phủ định (sai vai trò, ngoài phạm vi, giá trị client không được
  quyết), vì đó là cách chứng minh kiểm soát có thật.
- Dòng **Truy vết** ghi theo thứ tự `FR | BR/D | UC | NFR`.

AC của một FR được thêm cùng thẻ `[Docs]` viết FR đó.

---

## 1. AUTH — Tài khoản

### AC-AUTH-01 — Đăng ký thành công
- **Cho trước:** Email `sv.moi@example.com` chưa có trong hệ thống.
- **Khi:** Gửi đăng ký vai trò `Tutor` với họ tên, số điện thoại `0912345678`, mật khẩu `MatKhau123`, `acceptTerms = true`.
- **Thì:** 201; có một dòng `users` vai trò Gia sư, đang hoạt động, mật khẩu không lưu dạng thô; có một dòng `tutors` với `verification_status = Unverified`. Đăng nhập bằng email và mật khẩu đó thành công.
- **Truy vết:** FR-01 | BR-01 | UC-01 | NFR-02

### AC-AUTH-02 — Đăng ký sai dữ liệu
- **Cho trước:** Lần lượt: (a) mật khẩu `12345678` không có chữ; (b) số điện thoại `123`; (c) `acceptTerms = false`; (d) vai trò `Admin`; (e) họ tên 1 ký tự.
- **Khi:** Gửi đăng ký với từng trường hợp.
- **Thì:** Cả năm đều 400 với `errors` tiếng Việt chỉ đúng trường sai; không tạo tài khoản nào.
- **Truy vết:** FR-01 | BR-01 | UC-01 | NFR-06

### AC-AUTH-03 — Email đã dùng
- **Cho trước:** Đã có tài khoản `Giasu@Example.com`.
- **Khi:** Đăng ký với `giasu@example.com` (khác hoa thường).
- **Thì:** 409 "Email đã được sử dụng."; không tạo tài khoản.
- **Truy vết:** FR-01 | BR-01 | UC-01

### AC-AUTH-04 — Đăng nhập sai không lộ lý do
- **Cho trước:** (a) email không tồn tại; (b) email đúng, sai mật khẩu; (c) tài khoản đã bị khóa.
- **Khi:** (a), (b) đăng nhập qua Supabase; (c) đăng nhập đúng rồi gọi `/api/auth/me`.
- **Thì:** Giao diện hiển thị cùng câu "Email hoặc mật khẩu không đúng."; tài khoản khóa không
  nhận được hồ sơ nghiệp vụ và không vào cổng vai trò.
- **Truy vết:** FR-01 | D06 | UC-01 | NFR-02

### AC-AUTH-05 — Giới hạn tần suất
- **Cho trước:** Project Supabase đã cấu hình Auth 5 lần/phút/IP và một IP đã thử 5 lần.
- **Khi:** Gọi Supabase Auth lần thứ 6 trong cùng phút; lặp lại với luồng đăng ký S01-04.
- **Thì:** Supabase trả 429; frontend hiển thị thời gian chờ; không tạo hồ sơ nghiệp vụ.
- **Truy vết:** FR-01 | D08 | UC-01 | NFR-02

### AC-AUTH-06 — Sai vai trò bị chặn
- **Cho trước:** Token của một Phụ huynh.
- **Khi:** Gọi một API chỉ dành cho Gia sư (`GET /api/tutor-profiles/mine`) và một API chỉ dành cho Admin (`GET /api/student-verifications`).
- **Thì:** Cả hai 403 "Bạn không có quyền thực hiện hành động này."; không trả dữ liệu.
- **Truy vết:** FR-01 | BR-SCOPE-05 | UC-01 | NFR-02

### AC-AUTH-07 — Không có token hợp lệ
- **Cho trước:** `GET /api/auth/me` hoặc API nghiệp vụ.
- **Khi:** Gọi (a) không có token; (b) token hết hạn; (c) token bị sửa hoặc ký bằng khóa khác.
- **Thì:** Cả ba 401; không thực hiện thao tác.
- **Truy vết:** FR-01 | D06 | UC-01 | NFR-02

### AC-AUTH-08 — Đăng xuất xóa phiên local
- **Cho trước:** Gia sư đã đăng nhập trên frontend.
- **Khi:** Bấm Đăng xuất rồi mở lại trang cần xác thực.
- **Thì:** Supabase session và token trong bộ nhớ bị xóa, frontend về `/login`, Axios không gửi
  Bearer token. Access token đã chép ra ngoài chỉ hết hiệu lực theo `exp` (D06).
- **Truy vết:** FR-01 | D06 | UC-01 | NFR-02

---

## 2. VERIFY — Xác thực sinh viên

### AC-VERIFY-01 — Gửi yêu cầu xác thực
- **Cho trước:** Gia sư `Unverified`.
- **Khi:** Gửi tên trường, mã số sinh viên `22520001`, một ảnh JPG 1 MB.
- **Thì:** 201; yêu cầu ở `Pending`; `GET /api/student-verifications/mine` trả yêu cầu đó; mọi tài khoản Admin có một thông báo mới.
- **Truy vết:** FR-02 | BR-03 | UC-18 | NFR-04

### AC-VERIFY-02 — Không gửi trùng
- **Cho trước:** Gia sư có yêu cầu `Pending` (hoặc đã `Verified`).
- **Khi:** Gửi thêm một yêu cầu.
- **Thì:** 409; không tạo yêu cầu mới.
- **Truy vết:** FR-02 | §2.2 business-rules | UC-18

### AC-VERIFY-03 — Tệp không hợp lệ
- **Cho trước:** (a) tệp 6 MB; (b) tệp `.docx`; (c) không có tệp.
- **Khi:** Gửi yêu cầu xác thực.
- **Thì:** Cả ba 400; không tạo yêu cầu, không có tệp nào lên Storage.
- **Truy vết:** FR-02 | BR-03, D16 | UC-18 | NFR-06

### AC-VERIFY-04 — Admin duyệt
- **Cho trước:** Một yêu cầu `Pending`.
- **Khi:** Admin mở chi tiết rồi duyệt.
- **Thì:** Chi tiết có `evidenceUrl` mở được trong 60 phút; sau khi duyệt yêu cầu là `Verified`, `tutors.verification_status = Verified`, gia sư nhận thông báo loại `ModerationResult`; `audit_logs` có một dòng `Pending → Verified` ghi người duyệt.
- **Truy vết:** FR-02 | D16, BR-22 | UC-18 | NFR-04

### AC-VERIFY-05 — Admin từ chối phải có lý do
- **Cho trước:** Một yêu cầu `Pending`.
- **Khi:** Admin từ chối (a) không có lý do; (b) lý do 501 ký tự; (c) lý do hợp lệ.
- **Thì:** (a), (b) 400 và yêu cầu vẫn `Pending`; (c) 200, yêu cầu `Rejected`, gia sư thấy lý do và gửi lại được.
- **Truy vết:** FR-02 | BR-05 | UC-18

### AC-VERIFY-06 — Phạm vi
- **Cho trước:** Gia sư A, gia sư B, một Phụ huynh.
- **Khi:** Gia sư A gọi `GET /api/student-verifications/{id của B}`; Phụ huynh gọi `POST /api/student-verifications`; Admin duyệt một yêu cầu đã `Verified`.
- **Thì:** Lần lượt 403 (A gọi API của Admin), 403, 409.
- **Truy vết:** FR-02 | BR-SCOPE-02, BR-SCOPE-05 | UC-18 | NFR-02

### AC-VERIFY-07 — Gia sư chỉ thấy yêu cầu của mình
- **Cho trước:** Gia sư A có yêu cầu `Rejected`; gia sư B có yêu cầu `Pending`; gia sư C chưa gửi yêu cầu nào.
- **Khi:** Lần lượt A, B, C gọi `GET /api/student-verifications/mine`.
- **Thì:** A nhận đúng yêu cầu của A kèm lý do từ chối; B nhận đúng yêu cầu của B; C nhận 200 với `data: null`. Không ai nhận được yêu cầu của người khác.
- **Truy vết:** FR-02 | BR-SCOPE-01, BR-SCOPE-02 | UC-18 | NFR-02

---

## 3. PROFILE — Hồ sơ gia sư

### AC-PROFILE-01 — Tạo hồ sơ
- **Cho trước:** Gia sư chưa có hồ sơ.
- **Khi:** Tạo hồ sơ với tiêu đề, 2 môn, cấp THPT, hình thức `Both`, tỉnh và 2 phường, học phí 200.000 đ.
- **Thì:** 201; hồ sơ ở `Draft`, `availability = Accepting`, `isDefault = true` vì là hồ sơ đầu tiên.
- **Truy vết:** FR-03 | BR-02, BR-23 | UC-02

### AC-PROFILE-02 — Giới hạn 5 hồ sơ
- **Cho trước:** Gia sư đã có 5 hồ sơ.
- **Khi:** Tạo hồ sơ thứ 6.
- **Thì:** 409; vẫn 5 hồ sơ.
- **Truy vết:** FR-03 | BR-23 | UC-02

### AC-PROFILE-03 — Đúng một hồ sơ mặc định
- **Cho trước:** Hồ sơ A đang mặc định, hồ sơ B không.
- **Khi:** Đặt B làm mặc định.
- **Thì:** B mặc định, A không; gọi hai lần cùng lúc vẫn chỉ đúng một hồ sơ mặc định.
- **Truy vết:** FR-03 | BR-02 | UC-02 | NFR-03

### AC-PROFILE-04 — Phạm vi hồ sơ
- **Cho trước:** Hồ sơ X của gia sư khác.
- **Khi:** Gia sư đang đăng nhập gọi xem, sửa, đặt mặc định, gửi duyệt hồ sơ X.
- **Thì:** Cả bốn 404 "Không tìm thấy hồ sơ."; hồ sơ X không đổi.
- **Truy vết:** FR-03 | BR-SCOPE-02, BR-SCOPE-05 | UC-02 | NFR-02

### AC-PROFILE-05 — Tải minh chứng
- **Cho trước:** Hồ sơ `Draft` có 4 minh chứng.
- **Khi:** (a) tải thêm 1 tệp PDF 2 MB; (b) tải tiếp 1 tệp nữa.
- **Thì:** (a) 201, hồ sơ có 5 minh chứng; (b) 409, vẫn 5 minh chứng.
- **Truy vết:** FR-04 | BR-03 | UC-02

### AC-PROFILE-06 — Gửi duyệt thiếu điều kiện
- **Cho trước:** Hồ sơ `Draft` đủ mọi trường nhưng chưa có minh chứng.
- **Khi:** Gửi duyệt.
- **Thì:** 400, `errors` có "Hồ sơ cần ít nhất một minh chứng."; hồ sơ vẫn `Draft`.
- **Truy vết:** FR-04 | BR-04 | UC-02

### AC-PROFILE-07 — Gửi duyệt thành công và khóa sửa
- **Cho trước:** Hồ sơ `Draft` đủ điều kiện BR-04.
- **Khi:** Gửi duyệt, rồi thử sửa tiêu đề và thêm minh chứng.
- **Thì:** Gửi duyệt 200, hồ sơ `PendingReview`, Admin có thông báo; sửa và thêm minh chứng sau đó đều 409.
- **Truy vết:** FR-04 | BR-25, BR-26 | UC-02

### AC-PROFILE-08 — Sửa hồ sơ đã duyệt
- **Cho trước:** Hồ sơ `Approved`.
- **Khi:** (a) đổi học phí rồi lưu; (b) với một hồ sơ `Approved` khác, chỉ đổi trạng thái nhận dạy.
- **Thì:** (a) hồ sơ về `PendingReview`; (b) hồ sơ vẫn `Approved`.
- **Truy vết:** FR-04, FR-36 | BR-25 | UC-02, UC-13

### AC-PROFILE-09 — Trạng thái nhận dạy
- **Cho trước:** Hồ sơ của mình.
- **Khi:** Đặt `availability` lần lượt `Full`, `Paused`, `Busy`.
- **Thì:** Hai lần đầu 200; `Busy` 400 "Trạng thái nhận dạy không hợp lệ."
- **Truy vết:** FR-36 | §2.1 business-rules | UC-13

---

## 4. NOTI — Thông báo

### AC-NOTI-01 — Xem thông báo của mình
- **Cho trước:** Gia sư có 25 thông báo, 3 chưa đọc; người khác có thông báo riêng.
- **Khi:** Gọi danh sách trang 1, `pageSize = 20`, rồi `unreadOnly = true`.
- **Thì:** Trang 1 có 20 thông báo mới nhất trước, `totalCount = 25`; lọc chưa đọc trả đúng 3; không có thông báo của người khác.
- **Truy vết:** FR-32 | BR-27, BR-SCOPE-01 | UC-11

### AC-NOTI-02 — Đánh dấu đã đọc
- **Cho trước:** 3 thông báo chưa đọc.
- **Khi:** Đánh dấu một cái, rồi "đã đọc tất cả".
- **Thì:** `unread-count` lần lượt 2 rồi 0.
- **Truy vết:** FR-32 | BR-27 | UC-11

### AC-NOTI-03 — Thông báo của người khác
- **Cho trước:** Thông báo N của tài khoản khác.
- **Khi:** Đánh dấu đã đọc N.
- **Thì:** 404; N vẫn chưa đọc.
- **Truy vết:** FR-32 | BR-SCOPE-05 | UC-11 | NFR-02

### AC-NOTI-04 — Tắt email một loại
- **Cho trước:** Gia sư tắt email loại `ModerationResult`.
- **Khi:** Admin từ chối một hồ sơ của gia sư đó.
- **Thì:** Có thông báo trong ứng dụng; log **không** có dòng gửi email cho thông báo đó. Bật lại thì lần sau có dòng log gửi email.
- **Truy vết:** FR-32 | BR-27, D13 | UC-11

### AC-NOTI-05 — Cấu hình không hợp lệ
- **Cho trước:** Gia sư đang đăng nhập.
- **Khi:** Lưu cấu hình với loại `Abc`.
- **Thì:** 400; cấu hình cũ giữ nguyên.
- **Truy vết:** FR-32 | §4 business-rules | UC-11 | NFR-06

---

## 5. REQUEST — Học sinh và tin tìm gia sư

### AC-REQUEST-01 — Thêm và sửa học sinh
- **Cho trước:** Phụ huynh chưa có học sinh.
- **Khi:** Thêm học sinh `  Nguyễn Minh An  `, lớp 9; rồi sửa lớp thành 10.
- **Thì:** Thêm 201, họ tên lưu đã bỏ khoảng trắng hai đầu; sửa 200; `GET /api/students/mine` trả đúng một học sinh, lớp 10.
- **Truy vết:** FR-05 | D24 | UC-14

### AC-REQUEST-02 — Học sinh sai dữ liệu
- **Cho trước:** Phụ huynh đang đăng nhập.
- **Khi:** Thêm học sinh với (a) họ tên 1 ký tự; (b) lớp 0; (c) lớp 13.
- **Thì:** Cả ba 400 với `errors` chỉ đúng trường sai; không tạo học sinh.
- **Truy vết:** FR-05 | D24 | UC-14 | NFR-06

### AC-REQUEST-03 — Phạm vi học sinh
- **Cho trước:** Phụ huynh A có học sinh S; phụ huynh B; một Gia sư.
- **Khi:** B sửa S; B đăng tin với `studentId` của S; Gia sư gọi `POST /api/students`.
- **Thì:** Lần lượt 404 "Không tìm thấy học sinh.", 404 "Không tìm thấy học sinh." (không tạo tin), 403.
- **Truy vết:** FR-05 | BR-SCOPE-03, BR-SCOPE-05 | UC-14 | NFR-02

### AC-REQUEST-04 — Đăng tin thành công
- **Cho trước:** Phụ huynh có học sinh S lớp 11.
- **Khi:** Đăng tin cho S: môn Toán, `UpperSecondary`, `Offline`, TP. Hồ Chí Minh, Phường Bến Thành, 2 buổi/tuần, 150.000–250.000 đ, yêu cầu "Sinh viên năm 3 trở lên, dạy tối thứ 3, thứ 6.". Body có thêm `status: "Recruiting"`, `expiresAt`.
- **Thì:** 201; tin ở `PendingReview`, `expiresAtUtc = null` (server bỏ qua hai trường client gửi); mọi Admin đang hoạt động có một thông báo `ModerationQueue`; tin **không** có trong `GET /api/tutor-requests/search`.
- **Truy vết:** FR-05 | BR-06, CC-04 | UC-14 | NFR-04

### AC-REQUEST-05 — Tin sai dữ liệu
- **Cho trước:** Phụ huynh có học sinh.
- **Khi:** Đăng tin lần lượt với (a) `minFee = 300000`, `maxFee = 200000`; (b) `minFee = 40000`; (c) `sessionsPerWeek = 8`; (d) hình thức `Offline` không có phường/xã; (e) `province = "Quận 1"`; (f) `subjectId` không có trong danh mục; (g) yêu cầu 2001 ký tự.
- **Thì:** Cả bảy 400 với `errors` chỉ đúng trường sai; không tạo tin.
- **Truy vết:** FR-05 | BR-06, BR-24, D37 | UC-14 | NFR-06

### AC-REQUEST-06 — Tin online không cần khu vực
- **Cho trước:** Phụ huynh có học sinh.
- **Khi:** Đăng tin hình thức `Online`, không có tỉnh, phường; rồi đăng tin `Online` khác có gửi kèm tỉnh, phường, địa chỉ.
- **Thì:** Cả hai 201; cả hai tin có `province`, `ward`, `address` là `null`.
- **Truy vết:** FR-05 | BR-06, D37 | UC-14

### AC-REQUEST-07 — Sửa tin đang tuyển
- **Cho trước:** Tin `Recruiting` có 2 phiếu `Pending`.
- **Khi:** Phụ huynh đổi học phí tối đa rồi lưu.
- **Thì:** 200; tin về `PendingReview`, biến mất khỏi kết quả tìm kiếm của gia sư; 2 phiếu vẫn `Pending`; Admin có thông báo `ModerationQueue`. Admin duyệt lại thì `expiresAtUtc` = thời điểm duyệt lại + 30 ngày.
- **Truy vết:** FR-05, FR-06 | D33, BR-07 | UC-14

### AC-REQUEST-08 — Không sửa tin đã kết thúc
- **Cho trước:** Một tin `Hired`, một tin `Closed`.
- **Khi:** Phụ huynh sửa từng tin.
- **Thì:** Cả hai 409; nội dung tin không đổi.
- **Truy vết:** FR-05 | §2.3 business-rules | UC-14

### AC-REQUEST-09 — Đóng tin
- **Cho trước:** Tin `Recruiting` có phiếu P1 `Pending`, P2 `Viewed`, P3 `TrialInvited`, P4 `Withdrawn`; một tin khác ở `PendingReview`.
- **Khi:** Phụ huynh đóng tin thứ nhất, rồi đóng tin `PendingReview`.
- **Thì:** Lần đầu 200: tin `Closed`, P1 và P2 `Rejected`, P3 `NotHired`, P4 vẫn `Withdrawn`; gia sư của P1, P2, P3 mỗi người một thông báo `ApplicationStatus`; `audit_logs` có dòng cho tin và cho từng phiếu đổi trạng thái. Lần sau 409, tin vẫn `PendingReview`.
- **Truy vết:** FR-05 | §2.3, §2.4 business-rules, BR-22 | UC-14 | NFR-03, NFR-04

### AC-REQUEST-10 — Phạm vi tin
- **Cho trước:** Tin T của phụ huynh A; phụ huynh B.
- **Khi:** B gọi xem, sửa, đóng T; B gọi `GET /api/tutor-requests/mine`.
- **Thì:** Xem, sửa, đóng đều 404 "Không tìm thấy tin."; danh sách của B không có T.
- **Truy vết:** FR-05 | BR-SCOPE-03, BR-SCOPE-05 | UC-14 | NFR-02

### AC-REQUEST-11 — Nhắc tin đến hạn đúng một lần
- **Cho trước:** Tin T1 `Recruiting`, `expires_at` đã qua 1 giờ, chưa nhắc; tin T2 `Recruiting` còn 5 ngày; tin T3 `Hired` đã quá `expires_at`.
- **Khi:** Tác vụ định kỳ chạy hai lần liên tiếp.
- **Thì:** Chỉ phụ huynh của T1 nhận **một** thông báo `RequestExpiry` (link `/parent/jobs?status=Recruiting`); T1 có `expiry_reminded_at`, vẫn `Recruiting` và vẫn có trong tìm kiếm của gia sư; T2, T3 không có thông báo.
- **Truy vết:** FR-35 | D15, D33 | UC-17

### AC-REQUEST-12 — Gia hạn tin
- **Cho trước:** Tin T `Recruiting` đã đến hạn và đã nhắc, có 2 phiếu `Pending`.
- **Khi:** Phụ huynh gia hạn T lúc 10:00 ngày 01/12/2026 (giờ Việt Nam); rồi gia hạn lại ngay.
- **Thì:** Lần đầu 200, `expiresAtUtc` = 10:00 ngày 31/12/2026 giờ Việt Nam, `canExtend = false`, `expiry_reminded_at = null`, T vẫn `Recruiting`, 2 phiếu vẫn `Pending`. Lần sau 409 "Tin chưa đến hạn gia hạn.".
- **Truy vết:** FR-35 | D33, CC-04 | UC-17

### AC-REQUEST-13 — Gia hạn sai trạng thái và ngoài phạm vi
- **Cho trước:** Tin T1 `PendingReview`, T2 `Closed` của phụ huynh A; tin T3 `Recruiting` đã đến hạn của phụ huynh B; một Gia sư.
- **Khi:** A gia hạn T1, T2, T3; Gia sư gia hạn T3.
- **Thì:** T1, T2: 409 "Chỉ gia hạn được tin đang tuyển."; T3 bởi A: 404 "Không tìm thấy tin."; Gia sư: 403. Không tin nào đổi `expires_at`.
- **Truy vết:** FR-35 | §2.3 business-rules, BR-SCOPE-03, BR-SCOPE-05 | UC-17 | NFR-02

---

## 6. ADMIN-REVIEW — Duyệt hồ sơ và tin

### AC-ADMIN-REVIEW-01 — Danh sách hồ sơ chờ duyệt
- **Cho trước:** Hồ sơ H1 gửi duyệt lúc 08:00, H2 lúc 09:00 (cả hai `PendingReview`); H3 `Draft`; H4 `Approved`.
- **Khi:** Admin gọi `GET /api/tutor-profiles` không có `status`, rồi `status=Draft`.
- **Thì:** Lần đầu trả đúng H1 rồi H2 (cũ nhất trước), không có H3, H4; lần sau 400.
- **Truy vết:** FR-04 | §2.1 business-rules | UC-02

### AC-ADMIN-REVIEW-02 — Duyệt hồ sơ
- **Cho trước:** Hồ sơ H `PendingReview` có 2 minh chứng, trước đó từng bị từ chối với lý do "Thiếu bảng điểm.".
- **Khi:** Admin mở chi tiết H rồi duyệt.
- **Thì:** Chi tiết có 2 `evidences[].url` mở được trong 60 phút, khối `tutor` có `verificationStatus`, `rejectReason` là lý do cũ. Sau khi duyệt: H `Approved`, `rejectReason = null`, `reviewedBy` là Admin đó; gia sư nhận `ModerationResult`; `audit_logs` có dòng `PendingReview → Approved`; gia sư dùng được H để ứng tuyển (AC-APPLY-01).
- **Truy vết:** FR-04 | BR-22, D16, D36 | UC-02 | NFR-04

### AC-ADMIN-REVIEW-03 — Từ chối hồ sơ phải có lý do
- **Cho trước:** Hồ sơ H `PendingReview`.
- **Khi:** Admin từ chối với (a) không có lý do; (b) lý do chỉ có khoảng trắng; (c) lý do 501 ký tự; (d) lý do "Minh chứng IELTS mờ.".
- **Thì:** (a), (b), (c) 400 và H vẫn `PendingReview`; (d) 200, H `Rejected` kèm lý do, gia sư nhận `ModerationResult`, sửa và gửi lại được.
- **Truy vết:** FR-04 | BR-05 | UC-02 | NFR-06

### AC-ADMIN-REVIEW-04 — Không duyệt hồ sơ sai trạng thái
- **Cho trước:** Hồ sơ H1 `Approved`; hồ sơ H2 `PendingReview`.
- **Khi:** Admin duyệt H1; hai Admin gửi cùng lúc, một người duyệt H2, người kia từ chối H2.
- **Thì:** H1: 409, không đổi. H2: đúng một request 200, request kia 409; `audit_logs` chỉ có một dòng cho H2.
- **Truy vết:** FR-04 | §2.1 business-rules, BR-22 | UC-02 | NFR-03

### AC-ADMIN-REVIEW-05 — Duyệt tin
- **Cho trước:** Tin T `PendingReview`.
- **Khi:** Admin mở chi tiết T rồi duyệt lúc 10:00 ngày 23/11/2026 (giờ Việt Nam).
- **Thì:** Chi tiết có `address`, khối `parent` (họ tên, email, số điện thoại), họ tên và lớp học sinh. Sau khi duyệt: T `Recruiting`, `expiresAtUtc` = 10:00 ngày 23/12/2026 giờ Việt Nam (tính bằng UTC); phụ huynh nhận `ModerationResult`; T xuất hiện trong tìm kiếm của gia sư.
- **Truy vết:** FR-06 | D33, BR-07, BR-22 | UC-14 | NFR-04

### AC-ADMIN-REVIEW-06 — Từ chối tin
- **Cho trước:** Tin T `PendingReview` có yêu cầu "Chuyển 200k phí nhận lớp qua Zalo.".
- **Khi:** Admin từ chối (a) không có lý do; (b) với lý do "Tin yêu cầu phí nhận lớp, vi phạm quy chế.".
- **Thì:** (a) 400, T vẫn `PendingReview`; (b) 200, T `Rejected` kèm lý do, phụ huynh nhận `ModerationResult`, T không xuất hiện trong tìm kiếm.
- **Truy vết:** FR-06 | BR-05, BR-06 | UC-14

### AC-ADMIN-REVIEW-07 — Chỉ Admin duyệt, Admin không sửa
- **Cho trước:** Hồ sơ H và tin T đều `PendingReview`; một Gia sư; một Phụ huynh; một Admin.
- **Khi:** Gia sư gọi `POST /api/tutor-profiles/{H}/approve` và `GET /api/tutor-profiles?status=PendingReview`; Phụ huynh gọi `POST /api/tutor-requests/{T}/approve`; Admin gọi `PUT /api/tutor-requests/{T}` và `POST /api/tutor-requests/{T}/close`.
- **Thì:** Cả năm 403; H, T không đổi.
- **Truy vết:** FR-04, FR-06 | BR-SCOPE-04, BR-SCOPE-05 | UC-02, UC-14 | NFR-02

---

## 7. SEARCH — Tìm tin, điểm phù hợp, lưu tin

### AC-SEARCH-01 — Chỉ tin đang tuyển
- **Cho trước:** Tin T1 `Recruiting`, T2 `PendingReview`, T3 `Rejected`, T4 `Hired`, T5 `Closed`.
- **Khi:** Gia sư tìm không lọc; rồi mở chi tiết lần lượt T1 … T5.
- **Thì:** Kết quả chỉ có T1; chi tiết T1 200 và không có `address`, thông tin phụ huynh, họ tên học sinh; T2 … T5 đều 404 "Không tìm thấy tin.".
- **Truy vết:** FR-07 | BR-07, BR-SCOPE-02 | UC-03 | NFR-02

### AC-SEARCH-02 — Lọc
- **Cho trước:** Các tin `Recruiting`: A Toán · `Offline` · TP. Hồ Chí Minh · 150.000–250.000; B Toán · `Online` · 100.000–150.000; C Toán · `Offline` · Hà Nội · 200.000–300.000; D Hóa học · `Both` · TP. Hồ Chí Minh · 200.000–220.000.
- **Khi:** Tìm với (a) `subjectId` = Toán, `province` = TP. Hồ Chí Minh; (b) như (a) thêm `teachingMode=Offline`; (c) `feeFrom=230000`, `feeTo=260000`; (d) `feeFrom=300000`, `feeTo=200000`.
- **Thì:** (a) A, B (B là tin chỉ online); (b) chỉ A; (c) A, C; (d) 400.
- **Truy vết:** FR-07 | D37 | UC-03 | NFR-06

### AC-SEARCH-03 — Tính Matching Score
- **Cho trước:** Hồ sơ mặc định `Approved` của gia sư và bốn tin như bảng ví dụ ở FR-08.
- **Khi:** Gia sư tìm với `sort=match`.
- **Thì:** Bốn tin có điểm lần lượt 100, 50, 40, 25 và theo đúng thứ tự đó; chi tiết tin thứ hai có `matchingBreakdown { subject: 50, area: 0, fee: 0 }`. Tin có phường "  ben thanh" vẫn được 30 điểm khu vực như "Phường Bến Thành".
- **Truy vết:** FR-08 | D25 | UC-03

### AC-SEARCH-04 — Không có hồ sơ để tính điểm
- **Cho trước:** Gia sư có hồ sơ mặc định ở `PendingReview` (hồ sơ khác của gia sư thì `Approved`).
- **Khi:** Tìm với `sort=match`.
- **Thì:** 200; mọi tin `matchingScore = null`, `scoringProfileId = null`; tin xếp duyệt mới nhất trước.
- **Truy vết:** FR-08 | D25 | UC-03

### AC-SEARCH-05 — Không có kết quả
- **Cho trước:** Không có tin `Recruiting` nào môn Tiếng Nhật.
- **Khi:** Tìm với `subjectId` = Tiếng Nhật.
- **Thì:** 200, `items` rỗng, `totalCount = 0`.
- **Truy vết:** FR-07 | BR-07 | UC-03

### AC-SEARCH-06 — Lưu và bỏ lưu tin
- **Cho trước:** Tin T `Recruiting`, gia sư chưa lưu.
- **Khi:** Lưu T hai lần; xem danh sách đã lưu; tin T được tuyển (`Hired`); xem lại danh sách; bỏ lưu T hai lần.
- **Thì:** Hai lần lưu đều 200, danh sách có đúng một dòng T, `isAvailable = true`, kết quả tìm kiếm có `isSaved = true`; sau khi T `Hired` danh sách vẫn có T với `isAvailable = false`; hai lần bỏ lưu đều 200 và danh sách rỗng.
- **Truy vết:** FR-34 | BR-07 | UC-12

### AC-SEARCH-07 — Không lưu được tin không còn hiển thị
- **Cho trước:** Tin T `Closed`; tin U không tồn tại.
- **Khi:** Gia sư lưu T, lưu U.
- **Thì:** Cả hai 404 "Không tìm thấy tin."; không có dòng nào trong danh sách đã lưu.
- **Truy vết:** FR-34 | BR-07 | UC-12

### AC-SEARCH-08 — Phân quyền tìm kiếm và tin đã lưu
- **Cho trước:** Gia sư A đã lưu tin T; gia sư B; một Phụ huynh.
- **Khi:** Phụ huynh gọi `GET /api/tutor-requests/search` và `PUT /api/saved-tutor-requests/{T}`; B gọi `GET /api/saved-tutor-requests`.
- **Thì:** Hai request của Phụ huynh 403; danh sách của B rỗng, không có T.
- **Truy vết:** FR-07, FR-34 | BR-SCOPE-02, BR-SCOPE-05 | UC-03, UC-12 | NFR-02

---

## 8. APPLY — Ứng tuyển và rút phiếu

### AC-APPLY-01 — Ứng tuyển thành công
- **Cho trước:** Tin T `Recruiting`; gia sư có hồ sơ H `Approved`, chưa xác thực sinh viên, 0 phiếu đang chờ.
- **Khi:** Ứng tuyển T bằng H với lời giới thiệu 50 ký tự; body có thêm `status: "Hired"`.
- **Thì:** 201; phiếu ở `Pending` (server bỏ qua `status` client gửi); phụ huynh chủ T nhận `NewApplication`; `GET /api/tutor-applications/mine` có phiếu, `openCount = 1`; tìm kiếm trả T với `hasOpenApplication = true`.
- **Truy vết:** FR-09 | BR-08, CC-04, D36 | UC-04 | NFR-04

### AC-APPLY-02 — Tối đa 5 phiếu đang chờ
- **Cho trước:** Gia sư có 3 phiếu `Pending`, 2 phiếu `Viewed`, 4 phiếu `TrialInvited`.
- **Khi:** Ứng tuyển tin thứ 10; rồi rút một phiếu `Pending` và ứng tuyển lại tin thứ 10.
- **Thì:** Lần đầu 409 "Bạn đã có 5 phiếu đang chờ xử lý. …", không tạo phiếu; sau khi rút, lần sau 201 (phiếu `TrialInvited` không tính vào hạn mức).
- **Truy vết:** FR-09, FR-10 | BR-08, D21 | UC-04

### AC-APPLY-03 — Hai request đồng thời không vượt hạn mức
- **Cho trước:** Gia sư có 4 phiếu `Pending`; hai tin `Recruiting` X, Y.
- **Khi:** Gửi cùng lúc hai request ứng tuyển X và Y.
- **Thì:** Đúng một request 201, request kia 409; gia sư có đúng 5 phiếu `Pending`.
- **Truy vết:** FR-09 | D21 | UC-04 | NFR-03

### AC-APPLY-04 — Không ứng tuyển trùng
- **Cho trước:** Gia sư có phiếu `TrialInvited` vào tin T; phiếu `Withdrawn` vào tin U (U vẫn `Recruiting`).
- **Khi:** Ứng tuyển T; ứng tuyển U.
- **Thì:** T: 409 "Bạn đã ứng tuyển tin này."; U: 201, phiếu mới `Pending`.
- **Truy vết:** FR-09 | BR-08 | UC-04

### AC-APPLY-05 — Hồ sơ không hợp lệ
- **Cho trước:** Tin T `Recruiting`; gia sư có hồ sơ H1 `Draft`; hồ sơ H2 `Approved` của gia sư khác.
- **Khi:** Ứng tuyển T bằng H1; bằng H2.
- **Thì:** H1: 409 "Chỉ ứng tuyển được bằng hồ sơ đã duyệt."; H2: 404 "Không tìm thấy hồ sơ.". Không tạo phiếu.
- **Truy vết:** FR-09 | BR-08, BR-SCOPE-02 | UC-04 | NFR-02

### AC-APPLY-06 — Tin không nhận ứng tuyển và lời giới thiệu sai
- **Cho trước:** Tin T1 `Hired`, T2 `PendingReview`, T3 `Recruiting`; gia sư có hồ sơ `Approved`.
- **Khi:** Ứng tuyển T1, T2; ứng tuyển T3 với lời giới thiệu 19 ký tự, rồi 1001 ký tự.
- **Thì:** T1: 409 "Tin không còn nhận ứng tuyển."; T2: 404 "Không tìm thấy tin."; T3: cả hai 400. Không tạo phiếu.
- **Truy vết:** FR-09 | BR-07 | UC-04 | NFR-06

### AC-APPLY-07 — Rút phiếu
- **Cho trước:** Phiếu P1 `Pending`, P2 `Viewed` của gia sư.
- **Khi:** Rút P1, rút P2, rồi rút lại P1.
- **Thì:** Hai lần đầu 200, phiếu `Withdrawn`, `openCount` giảm 2; `audit_logs` có hai dòng; lần thứ ba 409. Phụ huynh không nhận thông báo.
- **Truy vết:** FR-10 | BR-09, D21, BR-22 | UC-04

### AC-APPLY-08 — Không rút phiếu đã qua bước mời dạy thử
- **Cho trước:** Phiếu P3 `TrialInvited`, P4 `Hired`, P5 `Rejected` của gia sư.
- **Khi:** Rút từng phiếu.
- **Thì:** Cả ba 409 "Chỉ rút được phiếu đang chờ xử lý hoặc đã xem."; trạng thái không đổi.
- **Truy vết:** FR-10 | BR-09 | UC-04

### AC-APPLY-09 — Phạm vi phiếu
- **Cho trước:** Phiếu P của gia sư A; gia sư B; một Phụ huynh có tin `Recruiting`.
- **Khi:** B xem P và rút P; Phụ huynh gọi `POST /api/tutor-applications`.
- **Thì:** B nhận 404 "Không tìm thấy phiếu ứng tuyển." cho cả hai, P không đổi; Phụ huynh nhận 403.
- **Truy vết:** FR-09, FR-10 | BR-SCOPE-02, BR-SCOPE-05 | UC-04 | NFR-02

### AC-APPLY-10 — Phụ huynh xem danh sách ứng viên
- **Cho trước:** Tin T của phụ huynh có phiếu P1 `Pending` (gửi 08:00), P2 `TrialInvited` (gửi 09:00), P3 `Withdrawn`; gia sư của P1 đã xác thực sinh viên.
- **Khi:** Phụ huynh gọi `GET /api/tutor-requests/{T}/applications`.
- **Thì:** 200, thứ tự P1, P2, P3 (phiếu mở trước, gửi sớm trước); P1 có `tutor.verificationStatus = Verified` và khối `profile` đủ trường; không dòng nào có email, số điện thoại hay URL minh chứng.
- **Truy vết:** FR-11 | D36, BR-SCOPE-03 | UC-15

### AC-APPLY-11 — Mở chi tiết thì phiếu sang Đã xem
- **Cho trước:** Phiếu P `Pending` vào tin của phụ huynh; phiếu Q `Withdrawn` vào cùng tin.
- **Khi:** Phụ huynh mở chi tiết P hai lần, rồi mở Q.
- **Thì:** Lần đầu 200, P `Viewed`, `audit_logs` có dòng `Pending → Viewed`, gia sư **không** nhận thông báo; lần hai P vẫn `Viewed`, không có dòng audit mới; Q vẫn `Withdrawn`. Chi tiết P không có `tutor.phone`.
- **Truy vết:** FR-11 | §2.4 business-rules, BR-22 | UC-15 | NFR-04

### AC-APPLY-12 — Phụ huynh từ chối ứng viên
- **Cho trước:** Phiếu P1 `Viewed`, P2 `Pending`, P3 `TrialInvited` vào tin của phụ huynh.
- **Khi:** Từ chối P1 với lý do "Lịch dạy không phù hợp."; từ chối P2 không có lý do; từ chối P3; từ chối P1 với lý do 501 ký tự (trước khi từ chối lần đầu).
- **Thì:** Lý do 501 ký tự: 400, P1 không đổi. P1, P2: 200, `Rejected`, gia sư nhận `ApplicationStatus`; gia sư của P1 thấy `decisionReason`. P3: 409 "Chỉ từ chối được phiếu đang chờ xử lý hoặc đã xem.".
- **Truy vết:** FR-11 | §2.4 business-rules, BR-22 | UC-15 | NFR-06

### AC-APPLY-13 — Mời dạy thử
- **Cho trước:** Tin T `Recruiting` có phiếu P `Viewed`; hôm nay là 01/12/2026.
- **Khi:** Mời dạy thử P với (a) `trialScheduledAtUtc` đã qua; (b) ngày 05/01/2027 (quá 30 ngày); (c) 19:00 ngày 03/12/2026, ghi chú "Buổi thử tại nhà, mang theo đề lớp 11.".
- **Thì:** (a), (b) 400, P vẫn `Viewed`. (c) 200, P `TrialInvited` với đúng thời điểm và ghi chú; gia sư nhận `ApplicationStatus`, `GET /api/tutor-applications/{P}` của gia sư có `trialScheduledAtUtc`, `trialNote`; gia sư không rút được P (AC-APPLY-08).
- **Truy vết:** FR-12 | §2.4 business-rules | UC-15 | NFR-06

### AC-APPLY-14 — Không nhận sau dạy thử
- **Cho trước:** Phiếu P1 `TrialInvited`; phiếu P2 `Viewed`.
- **Khi:** Không nhận P1 với lý do "Cách giảng chưa phù hợp với học sinh."; không nhận P2; nhận chính thức P2.
- **Thì:** P1: 200, `NotHired`, gia sư nhận `ApplicationStatus`, tin vẫn `Recruiting`. P2: cả hai 409 "Chỉ quyết định được phiếu đã mời dạy thử.".
- **Truy vết:** FR-12 | §2.4 business-rules | UC-15

### AC-APPLY-15 — Nhận chính thức, tin chuyển Đã tuyển
- **Cho trước:** Tin T `Recruiting` có P1 `TrialInvited` (gia sư A), P2 `TrialInvited` (gia sư B), P3 `Pending`, P4 `Viewed`, P5 `Withdrawn`; gia sư C đã lưu T.
- **Khi:** Phụ huynh nhận chính thức P1.
- **Thì:** 200; T `Hired`; P1 `Hired`; P2 `NotHired`; P3, P4 `Rejected`; P5 vẫn `Withdrawn`. Gia sư của P1–P4 mỗi người một `ApplicationStatus`. `audit_logs` có một dòng cho T và bốn dòng cho P1–P4. T không còn trong tìm kiếm; danh sách đã lưu của C có T với `isAvailable = false`. Phụ huynh mở chi tiết P1 thấy `tutor.phone`.
- **Truy vết:** FR-12, FR-13 | BR-07, BR-11, BR-22, §2.4 business-rules | UC-15 | NFR-03, NFR-04

### AC-APPLY-16 — Hai lệnh nhận cùng lúc
- **Cho trước:** Tin T `Recruiting` có P1, P2 đều `TrialInvited` và P3 `Pending`.
- **Khi:** Gửi cùng lúc lệnh nhận P1 và nhận P2; rồi mời dạy thử P3.
- **Thì:** Đúng một lệnh 200, lệnh kia 409 "Tin không còn nhận ứng tuyển." hoặc "Chỉ quyết định được phiếu đã mời dạy thử."; T có đúng một phiếu `Hired`. Mời dạy thử P3 (đã bị chuyển `Rejected`): 409 "Tin không còn nhận ứng tuyển.".
- **Truy vết:** FR-13 | BR-11, §2.3 business-rules | UC-15 | NFR-03

### AC-APPLY-17 — Phạm vi phía phụ huynh
- **Cho trước:** Tin T, phiếu P của phụ huynh A; phụ huynh B; gia sư G là chủ phiếu P.
- **Khi:** B gọi danh sách ứng viên của T, xem P, từ chối, mời dạy thử, nhận P; G gọi `POST /api/tutor-applications/{P}/hire` và `GET /api/tutor-requests/{T}/applications`.
- **Thì:** B: danh sách 404 "Không tìm thấy tin.", bốn lệnh còn lại 404 "Không tìm thấy phiếu ứng tuyển."; G: cả hai 403. P không đổi.
- **Truy vết:** FR-11, FR-12 | BR-SCOPE-03, BR-SCOPE-05 | UC-15 | NFR-02

---

## 9. CHAT — Hội thoại

### AC-CHAT-01 — Mở hội thoại theo trạng thái phiếu
- **Cho trước:** Gia sư G có phiếu P1 `Pending`, P2 `Viewed`, P3 `Rejected` chưa có hội thoại.
- **Khi:** G mở hội thoại cho P1, P2 hai lần, P3; phụ huynh chủ tin của P2 mở hội thoại cho P2.
- **Thì:** P1: 409 "Phụ huynh chưa xem phiếu này, chưa nhắn tin được."; P2 lần đầu 201, lần hai 200 cùng `id`; phụ huynh nhận 200 cùng `id`; P3: 409 "Phiếu đã kết thúc, không mở được hội thoại.".
- **Truy vết:** FR-14 | D26 | UC-05

### AC-CHAT-02 — Gửi và nhận tin nhắn
- **Cho trước:** Hội thoại H của phiếu `Viewed`.
- **Khi:** Gia sư gửi "  Chào chị, em dạy thử tối thứ 3 được không?  "; phụ huynh gọi `GET .../messages`, rồi gọi `GET .../messages?after=<sentAtUtc của tin đó>`.
- **Thì:** 201, nội dung lưu đã bỏ khoảng trắng hai đầu; phụ huynh thấy tin đó với `isMine = false`, gia sư thấy `isMine = true`; lệnh `after` trả `items` rỗng. Danh sách hội thoại của hai bên có H lên đầu với `lastMessage` là tin đó. Không có thông báo mới.
- **Truy vết:** FR-14 | D12 | UC-05

### AC-CHAT-03 — Nội dung sai
- **Cho trước:** Hội thoại H mở được.
- **Khi:** Gửi (a) chỉ khoảng trắng; (b) 2001 ký tự; (c) `senderId` của người khác trong body cùng nội dung hợp lệ.
- **Thì:** (a), (b) 400, không lưu; (c) 201, `sender_id` là người gọi (server bỏ qua `senderId`).
- **Truy vết:** FR-14 | CC-04 | UC-05 | NFR-06

### AC-CHAT-04 — Hội thoại chỉ đọc khi phiếu kết thúc
- **Cho trước:** Hội thoại H có 3 tin nhắn; phiếu của H vừa chuyển `NotHired`.
- **Khi:** Hai bên xem tin nhắn, rồi gia sư gửi thêm.
- **Thì:** Xem 200 đủ 3 tin, `canSend = false`; gửi 409 "Hội thoại đã đóng vì phiếu ứng tuyển đã kết thúc.".
- **Truy vết:** FR-14 | D26 | UC-05

### AC-CHAT-05 — Phân trang tin cũ
- **Cho trước:** Hội thoại H có 120 tin nhắn.
- **Khi:** Gọi `GET .../messages` không tham số, rồi `before=<sentAtUtc tin cũ nhất vừa nhận>`, rồi `limit=101`.
- **Thì:** Lần đầu 50 tin mới nhất, cũ trước mới sau, `hasMore = true`; lần hai 50 tin liền trước; `limit=101` → 400.
- **Truy vết:** FR-14 | D12 | UC-05 | NFR-01

### AC-CHAT-06 — Chỉ hai bên của phiếu
- **Cho trước:** Hội thoại H giữa gia sư A và phụ huynh P; gia sư B; một Admin.
- **Khi:** B xem tin nhắn và gửi tin vào H; B mở hội thoại cho phiếu của A; Admin gọi `GET /api/conversations/mine`.
- **Thì:** B: hai lệnh đầu 404 "Không tìm thấy hội thoại.", lệnh mở 404 "Không tìm thấy phiếu ứng tuyển."; Admin 403. Danh sách hội thoại của B không có H.
- **Truy vết:** FR-14 | BR-SCOPE-06, BR-SCOPE-05 | UC-05 | NFR-02

---

## 10. ROADMAP — Lộ trình học

### AC-ROADMAP-01 — Tạo lộ trình nháp
- **Cho trước:** Gia sư có phiếu P `Hired` chưa có lộ trình; tin của P môn Toán, học sinh Nguyễn Minh An lớp 11.
- **Khi:** Tạo lộ trình cho P: mục tiêu "Đạt 8 điểm Toán cuối học kỳ 1.", lịch Thứ Ba và Thứ Sáu 19:00–20:30, 200.000 đ/buổi, bắt đầu 08/12/2026, 4 tuần kế hoạch; body có thêm `status: "Active"`, `parentId` của người khác.
- **Thì:** 201; lộ trình `Draft`; `tutor_id`, `parent_id`, `student_id`, `subject_id` lấy từ P (server bỏ qua hai trường client gửi); chi tiết có 4 `planItems` và khối `relation` với địa chỉ, số điện thoại phụ huynh; `GET /api/tutor-applications/mine` trả P với `roadmapId`.
- **Truy vết:** FR-15, FR-16, FR-17 | BR-11, BR-12, CC-04 | UC-06

### AC-ROADMAP-02 — Chỉ tạo cho phiếu đã nhận, mỗi phiếu một lộ trình
- **Cho trước:** Gia sư có phiếu P1 `TrialInvited`; phiếu P2 `Hired` đã có lộ trình; phiếu P3 `Hired` của gia sư khác.
- **Khi:** Tạo lộ trình cho P1, P2, P3.
- **Thì:** P1: 409 "Chỉ tạo lộ trình cho phiếu đã nhận dạy chính thức."; P2: 409 "Phiếu này đã có lộ trình."; P3: 404 "Không tìm thấy phiếu ứng tuyển.". Không tạo lộ trình nào.
- **Truy vết:** FR-15 | BR-11, D24, BR-SCOPE-02 | UC-06 | NFR-02

### AC-ROADMAP-03 — Gửi và phụ huynh đồng ý
- **Cho trước:** Lộ trình L `Draft`, `startDate` từ hôm nay trở đi.
- **Khi:** Gia sư gửi L; gia sư sửa L; phụ huynh đồng ý L; phụ huynh đồng ý L lần nữa.
- **Thì:** Gửi 200, L `PendingParent`, phụ huynh nhận `Roadmap` (link `/parent/roadmaps/{L}`); sửa 409 "Chỉ sửa được lộ trình ở trạng thái Nháp."; đồng ý 200, L `Active`, gia sư nhận `Roadmap`, `audit_logs` có `Draft → PendingParent` và `PendingParent → Active`; lần đồng ý thứ hai 409.
- **Truy vết:** FR-15 | D34, BR-22, §2.5 business-rules | UC-06 | NFR-04

### AC-ROADMAP-04 — Phụ huynh yêu cầu sửa
- **Cho trước:** Lộ trình L `PendingParent`.
- **Khi:** Phụ huynh yêu cầu sửa (a) không có góp ý; (b) góp ý "Xin đổi lịch sang thứ Bảy."; gia sư sửa lịch và gửi lại; phụ huynh đồng ý.
- **Thì:** (a) 400, L vẫn `PendingParent`; (b) 200, L `Draft`, gia sư nhận `Roadmap` và thấy `parentFeedback`; gửi lại 200 `PendingParent`; đồng ý 200 `Active`, `parentFeedback = null`.
- **Truy vết:** FR-15 | D34 | UC-06

### AC-ROADMAP-05 — Phạm vi và vai trò
- **Cho trước:** Lộ trình L của gia sư A và phụ huynh P, ở `PendingParent`; gia sư B; phụ huynh Q; một Admin.
- **Khi:** B xem L; Q xem và đồng ý L; A đồng ý L; P sửa L; Admin gọi `GET /api/learning-roadmaps/{L}`.
- **Thì:** B, Q: 404 "Không tìm thấy lộ trình."; A đồng ý: 403; P sửa: 403; Admin: 403. L không đổi.
- **Truy vết:** FR-15 | BR-SCOPE-02, BR-SCOPE-03, BR-SCOPE-04, BR-SCOPE-05 | UC-06 | NFR-02

### AC-ROADMAP-06 — Nội dung sai
- **Cho trước:** Gia sư có phiếu `Hired` chưa có lộ trình.
- **Khi:** Tạo lộ trình lần lượt với (a) mục tiêu 5 ký tự; (b) không có khung lịch; (c) khung Thứ Hai 20:00–19:00; (d) hai khung Thứ Hai 19:00–20:30 và 20:00–21:00; (e) học phí 150.500; (f) `endDate` trước `startDate`; (g) không có `planItems`; (h) hai mục cùng `weekNumber` 1; (i) `plannedSessions` 8.
- **Thì:** Cả chín 400 với `errors` chỉ đúng trường sai; không tạo lộ trình.
- **Truy vết:** FR-16, FR-17 | BR-12 | UC-06 | NFR-06

### AC-ROADMAP-07 — Đánh dấu kế hoạch tuần
- **Cho trước:** Lộ trình L1 `Active` có mục tuần 1; lộ trình L2 `Draft` có mục tuần 1.
- **Khi:** Gia sư đánh dấu tuần 1 của L1 hoàn thành hai lần, bỏ đánh dấu; đánh dấu tuần 1 của L2; phụ huynh của L1 đánh dấu tuần 1 của L1.
- **Thì:** L1: ba lệnh 200, `isDone` lần lượt `true`, `true`, `false`. L2: 409 "Chỉ đánh dấu được kế hoạch của lộ trình đang học.". Phụ huynh: 403.
- **Truy vết:** FR-17 | D35 | UC-06

### AC-ROADMAP-08 — Không gửi lộ trình bắt đầu trong quá khứ
- **Cho trước:** Lộ trình L `Draft` có `startDate` = hôm qua (bị yêu cầu sửa sau nhiều ngày).
- **Khi:** Gia sư gửi L; sửa `startDate` = ngày mai rồi gửi.
- **Thì:** Lần đầu 400, L vẫn `Draft`; lần sau 200, `PendingParent`.
- **Truy vết:** FR-15 | BR-12 | UC-06 | NFR-06

### AC-ROADMAP-09 — Kết thúc lộ trình
- **Cho trước:** Lộ trình L1 `Active` có 2 buổi `Scheduled` và 1 buổi `PendingConfirm`; lộ trình L2 `Draft`; người ngoài R.
- **Khi:** Phụ huynh của L1 kết thúc L1; gia sư thử ghi nhận buổi học mới vào L1 và đánh dấu tuần; phụ huynh gọi kết thúc L1 lần nữa; gia sư kết thúc L2; R kết thúc L1.
- **Thì:** Lần đầu 200, L1 `Ended` có `endedAtUtc`, 2 buổi `Scheduled` chuyển `Cancelled`, buổi `PendingConfirm` giữ nguyên; gia sư nhận thông báo `Roadmap`; `audit_logs` có dòng `Active → Ended`. Ghi nhận buổi, đánh dấu tuần và kết thúc lần hai đều 409; L2 409 "Chỉ kết thúc được lộ trình đang học."; R 404 "Không tìm thấy lộ trình.".
- **Truy vết:** FR-15 | §2.5 business-rules, BR-13, BR-22, BR-SCOPE-05 | UC-06 | NFR-02, NFR-03

---

## 11. VIOLATION — Báo cáo vi phạm và chế tài

### AC-VIOLATION-01 — Gửi báo cáo
- **Cho trước:** Phụ huynh P có tin T; phiếu A của gia sư G vào T đang `TrialInvited`.
- **Khi:** P gửi báo cáo theo phiếu A: loại `NoShow`, mô tả "Gia sư không đến buổi dạy thử, không báo trước.", 2 ảnh JPG; body có thêm `reportedUserId` của người khác và `status: "Resolved"`.
- **Thì:** 201; báo cáo `Submitted`, `reported_user_id` = G (server bỏ qua hai trường client gửi), có 2 minh chứng; mọi Admin đang hoạt động nhận `Violation`; G **không** nhận thông báo; `GET /api/violation-reports/mine` của P có báo cáo đó.
- **Truy vết:** FR-30 | BR-20, CC-04 | UC-10 | NFR-04

### AC-VIOLATION-02 — Báo cáo sai dữ liệu
- **Cho trước:** Gia sư có phiếu ứng tuyển A.
- **Khi:** Gửi báo cáo theo A với (a) loại `Spam`; (b) mô tả 19 ký tự; (c) 6 tệp; (d) một tệp `.docx`; (e) một tệp 6 MB.
- **Thì:** Cả năm 400; không tạo báo cáo, không tệp nào ở lại Storage.
- **Truy vết:** FR-30 | BR-20, BR-03, D16 | UC-10 | NFR-06

### AC-VIOLATION-03 — Chỉ báo cáo theo phiếu của mình, không trùng
- **Cho trước:** Gia sư G có phiếu A (`Rejected`) và đã có báo cáo `Submitted` theo phiếu B; phiếu C của gia sư khác; một Admin.
- **Khi:** G báo cáo theo A; G báo cáo lần nữa theo B; G báo cáo theo C; Admin gửi báo cáo.
- **Thì:** A: 201 (phiếu đã đóng vẫn báo cáo được); B: 409 "Bạn đã có báo cáo đang xử lý cho phiếu này."; C: 404 "Không tìm thấy phiếu ứng tuyển."; Admin: 403.
- **Truy vết:** FR-30 | BR-SCOPE-02, BR-SCOPE-05 | UC-10 | NFR-02

### AC-VIOLATION-04 — Bổ sung minh chứng
- **Cho trước:** Báo cáo R của người dùng U ở `NeedMoreEvidence`, đã có 4 tệp; báo cáo S của U ở `Submitted`.
- **Khi:** U bổ sung R với 2 tệp; U bổ sung R với ghi chú "Đính kèm ảnh chụp tin nhắn hẹn giờ." và 1 tệp; U bổ sung S.
- **Thì:** Lần đầu 409, R không đổi; lần hai 200, R `Submitted`, có 5 tệp và `supplement_note`, Admin nhận `Violation`; S: 409 "Báo cáo không ở trạng thái cần bổ sung.".
- **Truy vết:** FR-30 | BR-20, §2.8 business-rules | UC-10

### AC-VIOLATION-05 — Người báo cáo chỉ thấy báo cáo của mình
- **Cho trước:** Báo cáo R của U nhắm vào V, đã `Resolved` với chế tài `Warning`.
- **Khi:** U xem R; V xem R; V gọi `GET /api/violation-reports/mine`.
- **Thì:** U: 200, có kết luận, minh chứng là URL ký, không có loại chế tài; V: 404, danh sách của V không có R.
- **Truy vết:** FR-30 | BR-SCOPE-01, D16 | UC-10 | NFR-02

### AC-VIOLATION-06 — Admin tra cứu báo cáo
- **Cho trước:** Báo cáo R1 (gửi 08:00) và R2 (09:00) đều `Submitted`, R2 nhắm vào gia sư G; G có 1 báo cáo `Resolved` cách đây 2 tháng; phiếu của R2 có hội thoại 3 tin nhắn.
- **Khi:** Admin gọi danh sách mặc định, mở R2, gọi tin nhắn của R2.
- **Thì:** Danh sách R1 rồi R2; chi tiết R2 có hai bên kèm email, số điện thoại, minh chứng URL ký 60 phút, `history.resolvedCountLast6Months = 1`, `suggestedSanction = Warning`; tin nhắn trả đủ 3 tin kèm `senderName`.
- **Truy vết:** FR-31 | BR-21, BR-SCOPE-06, D16 | UC-10

### AC-VIOLATION-07 — Yêu cầu bổ sung, bác bỏ
- **Cho trước:** Báo cáo R1, R2 `Submitted`.
- **Khi:** Admin yêu cầu bổ sung R1 (a) không có lời nhắn; (b) với "Cần ảnh chụp tin nhắn hẹn buổi học."; bác bỏ R2 với "Không đủ căn cứ."; bác bỏ R1.
- **Thì:** (a) 400; (b) 200, R1 `NeedMoreEvidence`, người báo cáo nhận `Violation` và thấy lời nhắn. R2 `Dismissed`, chỉ người báo cáo nhận `Violation`. Bác bỏ R1: 409. `audit_logs` có dòng cho mỗi lần đổi trạng thái.
- **Truy vết:** FR-31 | §2.8 business-rules, BR-22 | UC-10 | NFR-04

### AC-VIOLATION-08 — Chế tài đúng bậc
- **Cho trước:** Ba báo cáo `Submitted` nhắm vào gia sư G: R1, R2, R3; G chưa có vi phạm nào.
- **Khi:** Admin kết luận R1 với `Warning`, rồi R1 với `None`; kết luận R2 với `None`, rồi với `Warning`; kết luận R3 với `FeatureLock` không có `lockDays`, rồi với `lockDays = 30`.
- **Thì:** R1 `Warning`: 400 "Chế tài không đúng bậc theo số vi phạm.", `None`: 200 không tạo chế tài. R2 `None`: 400, `Warning`: 200 tạo `Warning`. R3 thiếu `lockDays`: 400; `lockDays = 30`: 200, `FeatureLock` với `locked_until` = 30 ngày sau. Mỗi lần kết luận, G và người báo cáo nhận `Violation`.
- **Truy vết:** FR-31 | D23, BR-21 | UC-10

### AC-VIOLATION-09 — Hiệu lực của khóa
- **Cho trước:** Gia sư G bị `FeatureLock` đến 31/12/2026; phụ huynh P bị `FeatureLock` đến 15/01/2027; phụ huynh Q bị `PermanentBan`.
- **Khi:** G ứng tuyển một tin `Recruiting`, G gửi tin nhắn trong hội thoại đang mở; P đăng tin mới, P sửa tin đang có; Q gọi `GET /api/auth/me`.
- **Thì:** G ứng tuyển: 403 "Tài khoản bị khóa tính năng đến 31/12/2026."; G nhắn tin: 201. P đăng tin: 403 kèm ngày; P sửa tin: 200. Q: 401.
- **Truy vết:** FR-31, FR-09, FR-05 | BR-10, D23, D06 | UC-10 | NFR-02

### AC-VIOLATION-10 — Chỉ Admin, xử lý một lần
- **Cho trước:** Báo cáo R `Submitted`; một Gia sư, một Phụ huynh.
- **Khi:** Gia sư gọi `GET /api/violation-reports`; Phụ huynh gọi `POST .../{R}/dismiss`; hai Admin cùng lúc, một người bác bỏ R, người kia kết luận R.
- **Thì:** Gia sư, Phụ huynh: 403. Hai Admin: đúng một request 200, request kia 409; `audit_logs` chỉ một dòng chuyển trạng thái cho R.
- **Truy vết:** FR-31 | BR-SCOPE-04, BR-SCOPE-05, BR-22 | UC-10 | NFR-02, NFR-03

---

## 12. SESSION — Buổi học, xác nhận và đổi lịch

### AC-SESSION-01 — Sinh lịch tự động và lên lịch buổi học
- **Cho trước:** Lộ trình L `PendingParent` có lịch Thứ Ba và Thứ Sáu 19:00–20:30, `startDate` = ngày mai; buổi bù ngày Chủ nhật 15:00–16:30 chưa trùng.
- **Khi:** Phụ huynh đồng ý L; gia sư gọi `POST .../sessions/generate` ngay sau đó; gia sư lên lịch buổi bù qua `POST .../sessions/schedule`; rồi lên lịch lại đúng khung Thứ Ba 19:00–20:30 đã có.
- **Thì:** Khi đồng ý L, hệ thống tạo sẵn các buổi `Scheduled` cho 4 tuần đầu theo giờ Việt Nam quy đổi UTC; `generate` không tạo trùng khung giờ đã có; buổi bù trả 201 `Scheduled`; khung trùng trả 409 "Khung giờ này trùng với một buổi học khác của lộ trình.".
- **Truy vết:** FR-18 | BR-13 | UC-07 | NFR-03

### AC-SESSION-02 — Gia sư ghi nhận buổi học
- **Cho trước:** Lộ trình L `Active` có buổi S1 `Scheduled` đã kết thúc cách đây 1 giờ; một buổi ngoài lịch S2 đã dạy hôm qua 19:00–20:30.
- **Khi:** Gia sư ghi nhận S1 (`POST /api/class-sessions/{S1}/record`) và ghi nhận trực tiếp S2 (`POST /api/learning-roadmaps/{L}/sessions`) với nội dung dạy, bài tập, mức tiếp thu 4, nhận xét; body có thêm `status: "Completed"`.
- **Thì:** S1 trả 200, S2 trả 201; cả hai ở `PendingConfirm` (server bỏ qua `status` client gửi), có `recordedAtUtc`, `confirmedAtUtc = null`; `audit_logs` ghi cho S1 và S2; phụ huynh nhận thông báo `Session`.
- **Truy vết:** FR-18 | BR-13, BR-14, CC-04, §2.6 business-rules | UC-07 | NFR-04

### AC-SESSION-03 — Chặn ghi nhận buổi ở tương lai hoặc dữ liệu sai
- **Cho trước:** Lộ trình L1 `Active` có buổi S1 `Scheduled` diễn ra vào ngày mai; lộ trình L2 `Draft`.
- **Khi:** Gia sư gọi (a) `POST /api/class-sessions/{S1}/record`; (b) `POST .../sessions` với giờ học ngày mai; (c) `POST .../sessions` với `scheduledEndAtUtc <= scheduledStartAtUtc`; (d) mức tiếp thu `6`; (e) `taughtContent` 4 ký tự; (f) ghi nhận buổi vào L2.
- **Thì:** (a) 409 "Buổi học chưa kết thúc, chưa thể ghi nhận."; (b), (c), (d), (e) 400 với `errors` chỉ đúng trường sai; (f) 409 "Chỉ thao tác buổi học cho lộ trình đang học.". Không tạo hay đổi buổi nào.
- **Truy vết:** FR-18 | BR-13, BR-14 | UC-07 | NFR-06

### AC-SESSION-04 — Phụ huynh xác nhận buổi học
- **Cho trước:** Buổi S `PendingConfirm`.
- **Khi:** Phụ huynh gọi `POST /api/class-sessions/{S}/confirm`; rồi gọi xác nhận S lần nữa.
- **Thì:** Lần đầu 200, S `Completed` có `confirmedAtUtc`, `audit_logs` có dòng `PendingConfirm → Completed`, gia sư nhận thông báo `Session`. Lần hai 409 "Chỉ xác nhận được buổi học đang chờ xác nhận hoặc đang khiếu nại.".
- **Truy vết:** FR-19 | D27, §2.6 business-rules | UC-07 | NFR-03, NFR-04

### AC-SESSION-05 — Tự xác nhận buổi học sau 48 giờ
- **Cho trước:** Buổi S1 `PendingConfirm` có `scheduled_end_at` và `recorded_at` cách đây 49 giờ; buổi S2 `PendingConfirm` mới ghi nhận cách đây 47 giờ (dù `scheduled_end_at` đã qua 5 ngày); buổi S3 `Disputed` cách đây 60 giờ.
- **Khi:** Tác vụ định kỳ chạy hai lần liên tiếp.
- **Thì:** Chỉ S1 chuyển `Completed` (có `confirmedAtUtc`), hai bên nhận **một** thông báo `Session`; S2 vẫn `PendingConfirm` (còn trong 48 giờ kể từ lúc ghi nhận); S3 vẫn `Disputed`. Chạy lần hai không đổi gì và không gửi thêm thông báo.
- **Truy vết:** FR-19 | D15, D27 | UC-07 | NFR-03

### AC-SESSION-06 — Phụ huynh khiếu nại và hai bên giải quyết
- **Cho trước:** Hai buổi S1, S2 đều `PendingConfirm`.
- **Khi:** Phụ huynh khiếu nại S1 (a) không có lý do; (b) với lý do "Buổi học chỉ diễn ra 45 phút thay vì 90 phút."; sau đó (c) phụ huynh xác nhận lại S1; (d) phụ huynh khiếu nại S2 rồi gia sư hủy S2.
- **Thì:** (a) 400; (b) 200, S1 `Disputed` kèm `disputeReason`, gia sư nhận `Session`; (c) 200, S1 `Completed`, xóa `disputeReason`; (d) S2 lần lượt `Disputed` rồi `Cancelled` (phụ huynh nhận `Session`, S2 không tính học phí).
- **Truy vết:** FR-19 | §2.6 business-rules, D27 | UC-07 | NFR-06

### AC-SESSION-07 — Đề nghị đổi lịch và phản hồi
- **Cho trước:** Buổi S `Scheduled` diễn ra sau 26 giờ nữa (chưa gửi nhắc lịch 24h), hoặc đã được gửi nhắc lịch (`reminder_sent_at` không rỗng).
- **Khi:** Gia sư gửi đề nghị đổi S sang ngày hôm sau 19:00–20:30 với lý do "Trùng lịch thi ở trường."; phụ huynh mở danh sách thấy `canRespond = true` rồi chấp nhận; sau đó phụ huynh thử phản hồi lần nữa.
- **Thì:** Gửi đề nghị 201 `Pending`, phụ huynh nhận `Session`; chấp nhận 200 `Accepted`, giờ học của S đổi sang giờ mới, `reminder_sent_at` được xóa về `null`, `audit_logs` có dòng ghi nhận, gia sư nhận `Session`; phản hồi lần hai 409 "Đề nghị đổi lịch đã được xử lý trước đó.".
- **Truy vết:** FR-20 | BR-15, D22 | UC-07 | NFR-04

### AC-SESSION-08 — Giới hạn mỗi bên 1 lần, mốc trước 2 giờ và hủy buổi lần thứ hai
- **Cho trước:** Buổi S1 `Scheduled` còn 3 giờ tới giờ học, gia sư đã từng gửi 1 đề nghị và bị phụ huynh từ chối; buổi S2 `Scheduled` còn 1 giờ 59 phút tới giờ học; buổi S3 `Scheduled` còn 5 giờ và đang có 1 đề nghị `Pending` của gia sư.
- **Khi:** (a) Phụ huynh gửi đề nghị đổi lịch cho S1 (lượt đầu của phụ huynh); (b) gia sư gửi đề nghị đổi lịch lần thứ hai cho S1; (c) phụ huynh gửi đề nghị cho S2; (d) phụ huynh gửi đề nghị cho S3 khi đề nghị của gia sư đang `Pending`; (e) gia sư tự chấp nhận đề nghị đang `Pending` của chính mình ở S3.
- **Thì:** (a) 201 `Pending`; sau khi đề nghị đó được xử lý xong, (b) trả 200 `sessionStatus = Cancelled`, không tạo thêm `reschedule_requests`, phụ huynh nhận thông báo `Session`; (c) 409 "Chỉ đề nghị đổi lịch trước giờ học ít nhất 2 giờ."; (d) 409 "Buổi học đang có đề nghị đổi lịch chờ phản hồi."; (e) 403.
- **Truy vết:** FR-20 | BR-15, D22, §2.6 business-rules | UC-07 | NFR-03

### AC-SESSION-09 — Nhắc lịch học trước 24 giờ đúng một lần
- **Cho trước:** Lộ trình `Active` có S1 `Scheduled` bắt đầu sau 10 giờ nữa (`reminder_sent_at = null`); S2 `Scheduled` bắt đầu sau 30 giờ nữa; S3 `Cancelled` bắt đầu sau 5 giờ nữa.
- **Khi:** Tác vụ định kỳ chạy hai lần liên tiếp.
- **Thì:** Chỉ gia sư và phụ huynh của S1 mỗi người nhận **một** thông báo `Session`; S1 có `reminder_sent_at`; S2, S3 không có thông báo. Chạy lần hai không gửi thêm thông báo.
- **Truy vết:** FR-18 | D15, §4 business-rules | UC-07 | NFR-03

### AC-SESSION-10 — Phân quyền và phạm vi buổi học
- **Cho trước:** Lộ trình L và buổi S thuộc gia sư A và phụ huynh P; gia sư B; phụ huynh Q; một Admin.
- **Khi:** B ghi nhận S, hủy S; Q xác nhận S, khiếu nại S; P gọi `POST .../sessions`; A gọi `POST .../confirm`; Admin gọi `GET /api/learning-roadmaps/{L}/sessions`.
- **Thì:** B và Q đều nhận 404; P gọi tạo buổi và A gọi xác nhận đều 403; Admin nhận 403. Không bản ghi nào đổi.
- **Truy vết:** FR-18, FR-19, FR-20 | BR-SCOPE-02, BR-SCOPE-03, BR-SCOPE-04, BR-SCOPE-05 | UC-07 | NFR-02

---

## 13. PROGRESS — Kiểm tra, báo cáo tiến độ và cảnh báo

### AC-PROGRESS-01 — Nhập và sửa điểm bài kiểm tra
- **Cho trước:** Lộ trình L `Active` có `startDate` = `01/12/2026`, hôm nay là `05/12/2026`.
- **Khi:** Gia sư tạo bài kiểm tra "Kiểm tra 45 phút Đại số", `testDate = 2026-12-04`, `score = 7.75`, `targetScore = 8.5`; sau đó sửa `score = 8.25`.
- **Thì:** Tạo 201, sửa 200; lưu đúng 2 chữ số thập phân; `GET /api/learning-roadmaps/{L}/assessments` trả bài đó với `summary.averageScore = 8.25`.
- **Truy vết:** FR-21 | BR-16 | UC-08

### AC-PROGRESS-02 — Điểm hoặc ngày kiểm tra sai dữ liệu
- **Cho trước:** Lộ trình L1 `Active` (`startDate = 2026-12-01`), hôm nay `2026-12-05`; lộ trình L2 `PendingParent`.
- **Khi:** Gia sư tạo bài kiểm tra trên L1 với (a) `score = -0.1`; (b) `score = 10.1`; (c) `score = 8.125` (3 chữ số thập phân); (d) `testDate = 2026-12-06` (tương lai); (e) `testDate = 2026-11-30` (trước `startDate`); (f) `title` 1 ký tự; và (g) tạo trên L2.
- **Thì:** (a)–(f) đều 400 với `errors` chỉ đúng trường sai; (g) 409 "Chỉ nhập điểm kiểm tra cho lộ trình đang học.". Không tạo bản ghi nào.
- **Truy vết:** FR-21 | BR-16 | UC-08 | NFR-06

### AC-PROGRESS-03 — Xem danh sách điểm và phân quyền bài kiểm tra
- **Cho trước:** Lộ trình L của gia sư A và phụ huynh P có 2 bài kiểm tra ngày `01/12` và `05/12`; gia sư B; một Admin.
- **Khi:** P xem danh sách điểm của L; P gọi `POST .../assessments`; B xem và sửa bài kiểm tra của L; Admin xem danh sách điểm của L.
- **Thì:** P xem được 200 đủ 2 bài theo thứ tự `01/12` trước `05/12`; P tạo mới: 403; B: 404; Admin: 403.
- **Truy vết:** FR-21 | BR-SCOPE-02, BR-SCOPE-03, BR-SCOPE-04, BR-SCOPE-05 | UC-08 | NFR-02

### AC-PROGRESS-04 — Gia sư tạo báo cáo tiến độ theo khoảng ngày
- **Cho trước:** Lộ trình L `Active` (`startDate = 2026-11-16`, hôm nay `2026-12-05`) có 4 mục kế hoạch tuần (3 mục `isDone = true`), 3 buổi `Completed` và 1 buổi `Disputed` trong khoảng `2026-11-23..2026-12-05`, cùng 2 bài kiểm tra điểm `7.5` và `8.5` trong khoảng đó; một khoảng khác `2026-11-16..2026-11-22` không có bài kiểm tra.
- **Khi:** Gia sư tạo báo cáo cho `2026-11-23..2026-12-05` kèm `sessionsCompleted: 99`, `averageScore: 10`; rồi tạo thêm báo cáo cho `2026-11-16..2026-11-22`.
- **Thì:** Lần đầu 201: server tự tính `sessionsCompleted = 3` (không tính `Disputed`, bỏ qua số client gửi), `planCompletionPercent = 75.0`, `averageScore = 8.0`, `isAuto = false`; phụ huynh nhận `Progress` (link `/parent/roadmaps/{L}?tab=progress`). Lần sau 201 với `averageScore = null`.
- **Truy vết:** FR-22 | D35, CC-04 | UC-08

### AC-PROGRESS-05 — Báo cáo tiến độ sai dữ liệu hoặc sai quyền
- **Cho trước:** Lộ trình L1 `Active` (`startDate = 2026-12-01`), hôm nay `2026-12-05`; lộ trình L2 `Ended`; phụ huynh P của L1; gia sư B ngoài lộ trình.
- **Khi:** Gia sư của L1 tạo báo cáo với (a) `periodStart > periodEnd`; (b) `periodEnd = 2026-12-06` (tương lai); (c) `periodStart = 2026-11-30`; (d) trên L2; P tạo báo cáo trên L1; B xem báo cáo của L1.
- **Thì:** (a)–(c) 400; (d) 409 "Chỉ tạo báo cáo tiến độ cho lộ trình đang học."; P: 403; B: 404.
- **Truy vết:** FR-22 | D35, BR-SCOPE-02, BR-SCOPE-05 | UC-08 | NFR-02, NFR-06

### AC-PROGRESS-06 — Tự động tổng hợp báo cáo tiến độ Chủ nhật hằng tuần
- **Cho trước:** Lộ trình L1 `Active` (`startDate = 2026-11-23`), lộ trình L2 `Draft`; thời điểm chạy là Chủ nhật `06/12/2026 20:30` giờ Việt Nam.
- **Khi:** Tác vụ định kỳ chạy hai lần liên tiếp.
- **Thì:** Tạo đúng **một** báo cáo `isAuto = true` cho L1 kỳ `2026-11-30..2026-12-06`, phụ huynh L1 nhận **một** thông báo `Progress`; L2 không có báo cáo. Chạy lần hai không tạo bản ghi thứ hai.
- **Truy vết:** FR-22 | D15, D35 | UC-08 | NFR-03

### AC-PROGRESS-07 — Cảnh báo lệch tiến độ ≥ 2 tuần đúng một lần
- **Cho trước:** Lộ trình L `Active` (`startDate = 2026-11-02`, hôm nay `2026-12-05`): Tuần 1 (`02/11..08/11`, đã kết thúc 27 ngày) có `isDone = false`; Tuần 2 (`09/11..15/11`, đã kết thúc 20 ngày) có `isDone = true`; Tuần 3 (`16/11..22/11`, mới kết thúc 13 ngày) có `isDone = false`.
- **Khi:** Tác vụ định kỳ chạy hai lần liên tiếp; sau đó kiểm tra `scheduleStatus` trong `GET .../progress-reports`.
- **Thì:** Chỉ Tuần 1 bị đánh dấu quá ≥ 2 tuần (`overdueWeeks = [1]`, `lagWeeks = 3`), Tuần 1 được đặt `behind_alerted_at`; Gia sư và Phụ huynh mỗi người nhận **một** thông báo `Progress` cho lộ trình L. Tuần 3 chưa đủ 14 ngày sau khi kết thúc nên chưa cảnh báo. Chạy lần hai không gửi thêm thông báo.
- **Truy vết:** FR-23 | D15, D35 | UC-08 | NFR-03

---

## 14. TUITION — Học phí và thanh toán

### AC-TUITION-01 — Tự động tổng hợp kỳ học phí ngày 1 hằng tháng
- **Cho trước:** Ngày hiện tại là `01/12/2026` (giờ Việt Nam). Lộ trình L1 (`Active`, `feePerSession = 200000`) trong tháng `11/2026` có 5 buổi `Completed`, 1 buổi `PendingConfirm`, 1 buổi `Cancelled`, và 1 buổi `Completed` lúc `2026-12-01 19:00` giờ VN; lộ trình L2 (`Ended`) có 2 buổi `Completed` trong tháng `11/2026`; lộ trình L3 (`Active`) có 0 buổi `Completed` trong tháng `11/2026`.
- **Khi:** Tác vụ định kỳ tổng hợp kỳ học phí chạy.
- **Thì:** Tạo 1 kỳ cho L1 (`periodMonth = 2026-11-01`, `sessionCount = 5`, `amount = 1000000`, `dueDate = 2026-12-07`, `status = Unpaid`) và 1 kỳ cho L2 (`sessionCount = 2`); không tạo kỳ cho L3. Phụ huynh và Gia sư của L1, L2 mỗi người nhận một thông báo `Tuition`.
- **Truy vết:** FR-24 | BR-17, D15, D27, D28 | UC-16

### AC-TUITION-02 — Không tạo trùng kỳ học phí và xem chi tiết kỳ
- **Cho trước:** Kỳ học phí I của lộ trình L tháng `11/2026` đã tồn tại.
- **Khi:** Tác vụ định kỳ chạy lại một lần nữa trong tháng `12/2026`; phụ huynh và gia sư của L xem `GET /api/tuition-invoices/mine` và `GET /api/tuition-invoices/{I}`.
- **Thì:** Không tạo thêm kỳ học phí nào cho L tháng `11/2026`; cả hai bên xem được kỳ I kèm đúng 5 buổi `Completed` trong `completedSessions`.
- **Truy vết:** FR-24 | BR-17, BR-SCOPE-02, BR-SCOPE-03 | UC-16 | NFR-03

### AC-TUITION-03 — Phụ huynh ghi nhận thanh toán thành công
- **Cho trước:** Hai kỳ học phí của phụ huynh: I1 (`Unpaid`, `amount = 1000000`) và I2 (`Overdue`, `amount = 600000`).
- **Khi:** Phụ huynh ghi nhận thanh toán I1 bằng `BankTransfer`, `transactionCode = "VCB123456"`, body có thêm `amount: 1000`; ghi nhận I2 bằng `Cash` không có `transactionCode`.
- **Thì:** Cả hai 201; `payments.amount` lấy đúng từ kỳ (bỏ qua `1000` client gửi), `confirmedByTutorAtUtc = null`; I1 và I2 đều chuyển `Paid`; `audit_logs` ghi cho cả hai kỳ; gia sư của mỗi kỳ nhận thông báo `Tuition`.
- **Truy vết:** FR-25 | D14, BR-22, CC-04, §2.7 business-rules | UC-16 | NFR-04

### AC-TUITION-04 — Dữ liệu thanh toán sai và ghi nhận lặp / đồng thời
- **Cho trước:** Kỳ I1 `Unpaid`; kỳ I2 `Paid` đã có giao dịch.
- **Khi:** Phụ huynh gửi thanh toán cho I1 với (a) `method = "CreditCard"`; (b) `method = "BankTransfer"` thiếu `transactionCode`; (c) gửi ghi nhận thanh toán cho I2; (d) gửi đồng thời hai request thanh toán hợp lệ cho I1.
- **Thì:** (a), (b) 400; (c) 409 "Kỳ học phí này đã được ghi nhận thanh toán."; (d) đúng một request 201, request kia 409, chỉ có **một** bản ghi `payments` cho I1.
- **Truy vết:** FR-25 | BR-18, D14 | UC-16 | NFR-03, NFR-06

### AC-TUITION-05 — Gia sư xác nhận đã nhận tiền thanh toán
- **Cho trước:** Kỳ I1 `Paid` đã có bản ghi `payments` với `confirmedByTutorAtUtc = null`; kỳ I2 `Unpaid` chưa có `payments`.
- **Khi:** Gia sư gọi `POST /api/tuition-invoices/{I1}/confirm-payment` hai lần; gọi trên I2.
- **Thì:** Lần đầu I1 200 có `confirmedByTutorAtUtc`, phụ huynh nhận `Tuition`, `audit_logs` ghi nhận; lần hai I1 409 "Giao dịch này đã được xác nhận nhận tiền trước đó."; I2 409 "Kỳ học phí chưa có ghi nhận thanh toán từ phụ huynh.".
- **Truy vết:** FR-25 | D14, BR-22 | UC-16 | NFR-03, NFR-04

### AC-TUITION-06 — Nhắc học phí quá hạn đúng một lần
- **Cho trước:** Hôm nay là `08/12/2026` (giờ Việt Nam); kỳ I1 `Unpaid` (`due_date = 2026-12-07`); kỳ I2 `Paid` (`due_date = 2026-12-07`); kỳ I3 `Unpaid` (`due_date = 2027-01-07`).
- **Khi:** Tác vụ định kỳ chạy hai lần liên tiếp.
- **Thì:** Chỉ I1 chuyển `Overdue`; Phụ huynh và Gia sư của I1 mỗi người nhận **một** thông báo `Tuition`; I2, I3 không đổi và không có thông báo. Chạy lần hai không gửi thêm thông báo.
- **Truy vết:** FR-26 | D15, D28, §2.7 business-rules | UC-16 | NFR-03

### AC-TUITION-07 — Phân quyền và phạm vi học phí
- **Cho trước:** Kỳ học phí I thuộc gia sư A và phụ huynh P; gia sư B; phụ huynh Q; một Admin.
- **Khi:** P gọi `confirm-payment` I; A gọi `payments` I; Admin gọi `GET /api/tuition-invoices/mine` và `GET /api/tuition-invoices/{I}`; B và Q gọi `GET /api/tuition-invoices/{I}`.
- **Thì:** P, A, Admin đều 403; B và Q đều 404 "Không tìm thấy kỳ học phí.". Không có bản ghi nào đổi.
- **Truy vết:** FR-24, FR-25 | BR-SCOPE-02, BR-SCOPE-03, BR-SCOPE-04, BR-SCOPE-05 | UC-16 | NFR-02

---

## 15. WORKER — Tác vụ định kỳ (D15)

### AC-WORKER-01 — Cô lập lỗi và thực thi theo chu kỳ trong worker
- **Cho trước:** Danh sách `PeriodicJob` gồm một tác vụ ném exception và các tác vụ còn lại hợp lệ; lệnh chạy `python -m app.worker --once`.
- **Khi:** `run_due_jobs` hoặc CLI `--once` chạy qua danh sách tác vụ.
- **Thì:** Tác vụ lỗi được rollback session riêng và ghi log lỗi (`succeeded = false`); các tác vụ đứng sau vẫn chạy hết và commit kết quả độc lập; tiến trình thoát mã khác 0 khi có tác vụ lỗi và mã 0 khi mọi tác vụ thành công.
- **Truy vết:** FR-35, FR-18, FR-19, FR-22, FR-23, FR-24, FR-26 | D15 | UC-07, UC-08, UC-16, UC-17 | NFR-03

### AC-WORKER-02 — Chạy lặp `--once` không tạo trùng dữ liệu hay thông báo
- **Cho trước:** Hệ thống đang có đủ bản ghi đến hạn cho các tác vụ: tin quá 30 ngày, buổi `Scheduled` trước 24 giờ, buổi `PendingConfirm` quá 48 giờ, mục kế hoạch chậm ≥ 2 tuần, báo cáo Chủ nhật, kỳ học phí ngày 1 và học phí quá hạn ngày 8.
- **Khi:** Chạy toàn bộ worker `--once` hai lần liên tiếp trong cùng thời điểm.
- **Thì:** Lần đầu xử lý đúng tập bản ghi đến hạn và gửi mỗi người dùng đúng một thông báo cho mỗi sự kiện; lần hai số bản ghi mới tạo và số thông báo gửi thêm đều bằng 0.
- **Truy vết:** FR-35, FR-18, FR-19, FR-22, FR-23, FR-24, FR-26 | D15, D27, D28, D33, D35 | UC-07, UC-08, UC-16, UC-17 | NFR-03

---

## 16. REVIEW — Đánh giá, điểm uy tín, gắn cờ

### AC-REVIEW-01 — Hai bên đánh giá lẫn nhau
- **Cho trước:** Lộ trình L (`Active`) của gia sư G và phụ huynh P có 1 buổi `Completed`; chưa ai đánh giá.
- **Khi:** P gửi `POST /api/learning-roadmaps/{L}/reviews` `{ stars: 4, comment: "  Dạy dễ hiểu  ", reviewerId: <id của G> }`; sau đó G gửi `{ stars: 5 }` không có `comment`.
- **Thì:** Cả hai 201. Đánh giá của P có `reviewer_id = P`, `reviewee_id = G` (bỏ qua `reviewerId` client gửi), `comment = "Dạy dễ hiểu"`; đánh giá của G có `comment = null`. `GET .../reviews` của P trả `canReview = false`, `myReview` là đánh giá 4 sao, `receivedReview` là đánh giá 5 sao của G. Mỗi bên nhận một thông báo `Roadmap`; `audit_logs` có hai dòng.
- **Truy vết:** FR-27 | BR-19, D29, CC-04 | UC-09 | NFR-04

### AC-REVIEW-02 — Chưa đủ điều kiện hoặc đánh giá lần hai
- **Cho trước:** Lộ trình L1 `Active` chưa có buổi `Completed` (có 1 buổi `PendingConfirm`); lộ trình L2 `PendingParent`; lộ trình L3 mà P đã đánh giá.
- **Khi:** P gửi đánh giá hợp lệ cho L1, L2, L3; rồi gửi đồng thời hai đánh giá cho lộ trình L4 đủ điều kiện.
- **Thì:** L1, L2 → 409 "Lộ trình chưa có buổi học hoàn thành nên chưa đánh giá được."; L3 → 409 "Bạn đã đánh giá lộ trình này."; L4 đúng một request 201, request kia 409. `GET .../reviews` của L1 trả `canReview = false`. Không có dòng `reviews` nào ngoài một dòng của L4.
- **Truy vết:** FR-27 | BR-19, D29 | UC-09 | NFR-03

### AC-REVIEW-03 — Dữ liệu đánh giá sai và phạm vi
- **Cho trước:** Lộ trình L của G và P đủ điều kiện; gia sư G2 không thuộc L; một Admin.
- **Khi:** P gửi (a) `stars: 0`; (b) `stars: 4.5`; (c) `comment` 1001 ký tự; G2 gửi đánh giá hợp lệ cho L; Admin gọi `GET .../reviews` của L.
- **Thì:** (a), (b), (c) → 400 với `errors` tiếng Việt chỉ đúng trường; G2 → 404 "Không tìm thấy lộ trình."; Admin → 403. Không có đánh giá nào được lưu.
- **Truy vết:** FR-27 | BR-SCOPE-02, BR-SCOPE-03, CC-01 | UC-09 | NFR-02

### AC-REVIEW-04 — Phản hồi đúng một lần
- **Cho trước:** Đánh giá R do P viết cho G trên lộ trình L.
- **Khi:** (a) P phản hồi R; (b) G gửi `reply` rỗng; (c) G gửi `reply` hợp lệ; (d) G gửi phản hồi lần hai; (e) phụ huynh P2 ngoài L phản hồi R.
- **Thì:** (a) 403 "Bạn không thể phản hồi đánh giá của chính mình."; (b) 400; (c) 200, `reply` và `repliedAtUtc` được đặt, P nhận thông báo `Roadmap`; (d) 409 "Đánh giá này đã được phản hồi." và `reply` giữ nguyên; (e) 404 "Không tìm thấy đánh giá.". Không có API sửa hay xóa đánh giá.
- **Truy vết:** FR-27 | BR-19, D29, CC-05 | UC-09

### AC-REVIEW-05 — Công thức điểm uy tín
- **Cho trước:** Gia sư G có đánh giá nhận được 5, 4, 3 sao; trên các lộ trình của G có 8 buổi `Completed`, 2 buổi `Cancelled`, 1 buổi `Disputed`; 1 báo cáo `Resolved` và 1 báo cáo `Dismissed` nhắm vào G. Ngoài ra G có 2 buổi `Cancelled` tự hủy do kết thúc lộ trình. Gia sư G3 mới đăng ký, chưa có đánh giá.
- **Khi:** G nhận thêm một đánh giá 4 sao (tính lại ngay); G gọi `GET /api/reputation/me`; tác vụ đêm chạy; G3 gọi `GET /api/reputation/me`.
- **Thì:** `averageStars = 4`, `S = 0,8`, `C = 8 / 10 = 0,8`, `V = 1` → `score = 40 + 24 + 16 = 80` (buổi `Disputed`, buổi tự hủy do kết thúc lộ trình và báo cáo `Dismissed` không tính). `tutors.reputation_score = 80.00`. G3 có `score = null`, `reviewCount = 0`, giao diện hiện "Chưa có đánh giá". Phụ huynh gọi `GET /api/parent-candidates/{applicationId}` của G thấy `reputation.score = 80`; Admin gọi `GET /api/reputation/me` → 403.
- **Truy vết:** FR-28 | D30, CC-04, BR-SCOPE-03 | UC-09

### AC-REVIEW-06 — Tính lại khi có vi phạm và theo tác vụ đêm
- **Cho trước:** Gia sư G có `reputation_score = 80`, `V = 1`. Phụ huynh P có một đánh giá, `reputation_score = null` và một buổi học vừa chuyển `Completed` hôm nay. Phụ huynh P2 có lộ trình nhưng chưa có đánh giá.
- **Khi:** Admin kết luận một báo cáo vi phạm mới nhắm vào G (`Resolved`); tác vụ `reputation-score-recalculation` chạy hai lần sau 02:00 giờ VN cùng ngày.
- **Thì:** Ngay sau khi kết luận, điểm của G giảm 4 (thành phần vi phạm `20 × (1 − 2/5) = 12`). Sau lượt chạy đầu, P có điểm khác `null`, P2 vẫn `null`; lượt thứ hai không đổi giá trị nào và không gửi thông báo.
- **Truy vết:** FR-28, FR-31 | D15, D30 | UC-09 | NFR-03

### AC-REVIEW-07 — Gắn cờ tự động
- **Cho trước:** Gia sư G có 4 đánh giá, 2 trong đó 1 sao, chưa có cờ. Gia sư G2 có cờ `LowRating` đã xử lý, hiện có 10 đánh giá với 4 đánh giá 1 sao.
- **Khi:** (a) G nhận đánh giá thứ năm 5 sao (2/5 = 40%); (b) G nhận đánh giá thứ sáu 1 sao; (c) G2 nhận đánh giá 3 sao; (d) G2 nhận đánh giá 1 sao; (e) phụ huynh gửi báo cáo vi phạm loại `Fraud` nhắm vào G; (f) gửi báo cáo loại `NoShow` nhắm vào G.
- **Thì:** (a) tạo 1 cờ `LowRating` cho G, mọi Admin đang hoạt động nhận thông báo `Violation`; (b) không tạo thêm vì cờ của G chưa xử lý; (c) không tạo cờ cho G2; (d) tạo cờ `LowRating` mới cho G2; (e) tạo 1 cờ `FraudReport` có `report_id` của báo cáo; (f) không tạo cờ. Không tài khoản nào bị khóa.
- **Truy vết:** FR-29, FR-30 | D31 | UC-09

### AC-REVIEW-08 — Admin xử lý cờ
- **Cho trước:** Cờ F chưa xử lý của gia sư G; hai Admin A1, A2.
- **Khi:** Gia sư G gọi `GET /api/reputation-flags`; A1 gửi `POST /api/reputation-flags/{F}/handle` với `note` rỗng; A1 và A2 cùng gửi `note` hợp lệ.
- **Thì:** G → 403; `note` rỗng → 400; đúng một Admin nhận 200, người kia 409 "Cờ cảnh báo này đã được xử lý.". F có `handled_at`, `handled_by`, `handling_note`; `audit_logs` có một dòng; F nằm ở `status=Handled` và không còn ở `status=Open`.
- **Truy vết:** FR-29 | D31, BR-22, BR-SCOPE-04 | UC-09 | NFR-04

---

## 17. DASH — Thống kê quản trị

### AC-DASH-01 — Số liệu đúng theo khoảng ngày
- **Cho trước:** Hôm nay `07/12/2026`. Trong `01/11/2026`–`30/11/2026` có 6 tin được tạo (2 được duyệt, 1 sang `Hired`), 10 phiếu ứng tuyển được tạo (hiện tại: 3 `Pending`, 3 `Viewed`, 1 `Rejected`, 1 `NotHired`, 2 `Hired`), 3 bài kiểm tra điểm 6, 7, 8,5; kỳ học phí `2026-11-01` gồm 2 kỳ `Paid` 800.000 ₫ và 1.000.000 ₫, 1 kỳ `Overdue` 600.000 ₫. Một tin được tạo lúc `2026-11-30 23:30` giờ VN (`2026-11-30T16:30Z`) và một tin lúc `2026-12-01 00:10` giờ VN.
- **Khi:** Admin gọi `GET /api/admin/dashboard?fromDate=2026-11-01&toDate=2026-11-30`.
- **Thì:** 200; `requests.created = 6` (tính tin 23:30 ngày 30/11, không tính tin 00:10 ngày 01/12), `requests.approved = 2`, `requests.hired = 1`; `funnel = { applications: 10, viewed: 6, trialInvited: 3, hired: 2 }`; `assessments = { count: 3, averageScore: 7.17 }`; `tuition = { invoiceCount: 3, invoicedAmount: 2400000, paidAmount: 1800000, overdueCount: 1, overdueAmount: 600000 }`. Số liệu `queue` khớp số bản ghi đang chờ lúc gọi.
- **Truy vết:** FR-33 | BR-SCOPE-04 | UC-19

### AC-DASH-02 — Mặc định, không có dữ liệu và bộ lọc sai
- **Cho trước:** Hôm nay `07/12/2026`; không có dữ liệu nào trong năm 2020.
- **Khi:** Admin gọi (a) không có tham số; (b) `fromDate=2020-01-01&toDate=2020-12-31`; (c) chỉ `fromDate`; (d) `fromDate=2026-12-05&toDate=2026-12-01`; (e) `fromDate=2025-01-01&toDate=2026-12-07`; (f) `toDate=2026-12-08`; (g) `fromDate=2026-13-01`.
- **Thì:** (a) 200 với `fromDate = 2026-11-08`, `toDate = 2026-12-07`; (b) 200, mọi số đếm và tổng tiền bằng 0, `averageScore = null`; (c)–(g) 400 với câu tiếng Việt tương ứng ở FR-33.
- **Truy vết:** FR-33 | — | UC-19 | NFR-06

### AC-DASH-03 — Chỉ Admin, không lộ dữ liệu cá nhân
- **Cho trước:** Một Gia sư, một Phụ huynh, một Admin.
- **Khi:** Mỗi người gọi `GET /api/admin/dashboard`.
- **Thì:** Gia sư, Phụ huynh → 403; Admin → 200, phản hồi chỉ chứa số đếm và tổng tiền, không có họ tên, email, số điện thoại hay id người dùng. Gọi API không ghi dòng nào vào database.
- **Truy vết:** FR-33 | BR-SCOPE-04, CC-01, D11 | UC-19 | NFR-02
