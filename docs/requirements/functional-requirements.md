# Yêu cầu chức năng

## 0. Về tài liệu này

Yêu cầu chức năng theo module. Mã `FR-01`–`FR-36` **giữ nguyên** như biểu mẫu OOAD (sheet P2_05)
để file kế hoạch và biểu mẫu truy vết được. Biểu mẫu chỉ có một dòng cho mỗi FR; file này là bản
đủ để code.

**Viết dần theo sprint.** Mỗi module được viết chi tiết trước sprint backend của nó một sprint
(thẻ `[Docs]` trong file kế hoạch). Từ S07-08 mọi module đã có bản chi tiết; FR nào ghi "viết ở
Sxx" thì phần đó **chưa được code** cho tới khi có bản chi tiết.

Khuôn mỗi FR:

- **Tác nhân** · **Ưu tiên** (Cao / Trung bình / Thấp, theo biểu mẫu).
- **Mô tả** — một câu.
- **Luồng chính** — các bước.
- **Quy tắc** — mã BR, D áp dụng; trạng thái hợp lệ ở `business/business-rules.md` §2.
- **Phân quyền & phạm vi** — ai gọi được, ngoài phạm vi trả gì, giá trị nào server tự đặt.
- **API dự kiến** — route theo `api/api-conventions.md`; tên có thể đổi khi backend làm xong,
  bản đã có ghi ở `api/da-trien-khai.md`.
- **Nghiệm thu** — mã AC ở `acceptance-criteria.md`. **Màn hình** — mã SCR ở
  `frontend/ui-screens.md`.

---

## 1. Quy tắc xuyên suốt

- **CC-01 — Theo vai trò:** chức năng chỉ dành cho tác nhân được liệt kê; vai trò khác → 403.
  Ma trận đầy đủ: `business/user-roles.md` §3.
- **CC-02 — Không tự mở rộng:** chức năng không có trong tài liệu này thì không làm (D17).
- **CC-03 — Backend là nơi quyết định:** vai trò, phạm vi, dữ liệu vào đều kiểm lại ở mỗi request
  (BR-SCOPE-01). Giao diện ẩn nút không phải là chặn.
- **CC-04 — Giá trị server tự đặt, không nhận từ client:** người thao tác, chủ sở hữu bản ghi,
  thời điểm tạo/duyệt/gửi, trạng thái, `expires_at`, số tiền học phí, người nhận thông báo.
- **CC-05 — Không xóa cứng dữ liệu nghiệp vụ.** "Quản lý" = Tạo + Sửa + Xem. Chỉ có hai thao tác
  gỡ: minh chứng của hồ sơ chưa duyệt (BR-26) và tin đã lưu (FR-34).

---

## 2. Module AUTH — Tài khoản

### FR-01 — Đăng ký, đăng nhập, đăng xuất theo vai trò
- **Tác nhân:** Khách (đăng ký), mọi vai trò (đăng nhập, đăng xuất) · **Ưu tiên:** Cao
- **Mô tả:** Sinh viên và phụ huynh tự tạo tài khoản; mọi người đăng nhập bằng email và mật khẩu
  và chỉ dùng được chức năng của vai trò mình.
- **Luồng chính — đăng ký:** khách chọn vai trò Gia sư hoặc Phụ huynh → nhập họ tên, số điện
  thoại, email, mật khẩu, đồng ý quy chế → hệ thống tạo tài khoản đang hoạt động cùng hồ sơ vai
  trò (`tutors` hoặc `parents`) và ánh xạ `users.auth_user_id` → giao diện tự đăng nhập. Phần này
  thuộc thẻ S01-04, chưa triển khai trong nền FastAPI.
- **Luồng chính — đăng nhập:** Next.js gửi email + mật khẩu tới Supabase Auth, nhận access token,
  gọi `GET /api/auth/me`; backend xác minh token và trả vai trò nghiệp vụ → giao diện chuyển cổng.
- **Luồng chính — đăng xuất:** frontend kết thúc phiên Supabase local và xóa access token khỏi
  bộ nhớ; access token đã phát hết hiệu lực theo `exp` (D06).
- **Quy tắc:** BR-01; D05, D06, D08.
- **Phân quyền & phạm vi:**
  - Đăng ký và đăng nhập là hai luồng **duy nhất** không cần Bearer token; Supabase Auth giới hạn
    5 lần/phút/IP theo cấu hình project (D08).
  - Vai trò ngoài `Tutor`, `Parent` khi đăng ký → 400. Email đã có → **409** "Email đã được sử
    dụng.".
  - Sai email, sai mật khẩu, tài khoản bị khóa: **cùng** 401 "Email hoặc mật khẩu không đúng.".
  - Không có "quên mật khẩu" trong MVP (D17).
- **API dự kiến:** Supabase Auth `signInWithPassword`/`signOut` · `GET /api/auth/me` (đã có) ·
  đăng ký và tạo hồ sơ nghiệp vụ ở S01-04 (chưa triển khai).
- **Nghiệm thu:** AC-AUTH-01 … AC-AUTH-08 · **Màn hình:** SCR-AUTH-01, SCR-AUTH-02.

---

## 3. Module VERIFY — Xác thực sinh viên

### FR-02 — Xác thực sinh viên
- **Tác nhân:** Gia sư (gửi), Admin (duyệt) · **Ưu tiên:** Cao
- **Mô tả:** Gia sư nộp minh chứng là sinh viên; Admin đối chiếu và cấp huy hiệu "Đã xác thực".
- **Luồng chính:**
  1. Gia sư nhập tên trường, mã số sinh viên, tải lên đúng 1 tệp minh chứng (ảnh thẻ sinh viên
     hoặc giấy xác nhận sinh viên) → yêu cầu ở `Pending`.
  2. Admin xem danh sách yêu cầu `Pending` (cũ nhất trước), mở một yêu cầu, xem tệp qua URL ký.
  3. Admin duyệt → `Verified`, hoặc từ chối kèm lý do → `Rejected`. Gia sư nhận thông báo.
- **Quy tắc:** BR-03, BR-05; §2.2 của business-rules; D16, D36.
- **Phân quyền & phạm vi:**
  - Gia sư chỉ xem yêu cầu của mình: `mine` lấy theo `sub`, không nhận id; API theo id chỉ dành
    cho Admin. Đang có yêu cầu `Pending` hoặc đã `Verified` mà gửi tiếp → 409.
  - Tên trường 2–150 ký tự; mã số sinh viên 3–20 ký tự, chỉ chữ và số. Tệp ≤ 5 MB, JPG/PNG/PDF.
  - Admin duyệt hoặc từ chối yêu cầu không ở `Pending` → 409. Từ chối thiếu lý do hoặc lý do quá
    500 ký tự → 400 (BR-05).
  - Người duyệt và thời điểm duyệt do server đặt.
- **API dự kiến:**
  - Gia sư: `GET /api/student-verifications/mine` (yêu cầu gần nhất, hoặc `data: null`) ·
    `POST /api/student-verifications` (multipart: `university`, `studentCode`, `file`) → 201.
  - Admin: `GET /api/student-verifications?status=&page=&pageSize=` ·
    `GET /api/student-verifications/{id}` (kèm `evidenceUrl` ký 60 phút) ·
    `POST /api/student-verifications/{id}/approve` · `POST /api/student-verifications/{id}/reject`
    `{ reason }`.
- **Nghiệm thu:** AC-VERIFY-01 … AC-VERIFY-07 · **Màn hình:** SCR-TUT-03, SCR-ADM-03.

---

## 4. Module PROFILE — Hồ sơ gia sư

### FR-03 — Nhiều hồ sơ gia sư, một hồ sơ mặc định
- **Tác nhân:** Gia sư · **Ưu tiên:** Cao
- **Mô tả:** Gia sư tạo tối đa 5 hồ sơ theo nhóm môn/cấp học và chọn một hồ sơ làm mặc định.
- **Luồng chính:** tạo hồ sơ (lưu ở `Draft`) → sửa → đặt một hồ sơ làm mặc định.
- **Quy tắc:** BR-02, BR-04, BR-23, BR-24, BR-25.
- **Phân quyền & phạm vi:** Chỉ hồ sơ của mình; hồ sơ người khác → 404. Hồ sơ thứ 6 → 409. Sửa hồ
  sơ `PendingReview` → 409. Hồ sơ đầu tiên tự là mặc định; đặt mặc định hồ sơ khác thì bỏ mặc
  định hồ sơ cũ trong cùng transaction. Các API ở đây chỉ dành cho Gia sư; Admin xem hồ sơ qua
  API của module ADMIN-REVIEW (§7), Phụ huynh qua API của APPLY (FR-11).
- **API dự kiến:** `GET /api/tutor-profiles/mine` · `GET /api/tutor-profiles/{id}` ·
  `POST /api/tutor-profiles` → 201 · `PUT /api/tutor-profiles/{id}` ·
  `POST /api/tutor-profiles/{id}/set-default` · `GET /api/subjects` (danh mục môn, mọi vai trò).
- **Nghiệm thu:** AC-PROFILE-01 … AC-PROFILE-04 · **Màn hình:** SCR-TUT-01, SCR-TUT-02.

### FR-04 — Minh chứng và gửi duyệt hồ sơ
- **Tác nhân:** Gia sư (gửi), Admin (duyệt — FR-04 phần Admin ở §7)
  · **Ưu tiên:** Cao
- **Mô tả:** Gia sư đính kèm minh chứng năng lực rồi gửi hồ sơ cho Admin duyệt.
- **Luồng chính:** tải lên minh chứng (bảng điểm, chứng chỉ, giấy khen) → gửi duyệt → hồ sơ
  `PendingReview` → Admin nhận thông báo.
- **Quy tắc:** BR-03, BR-04, BR-26; D16.
- **Phân quyền & phạm vi:** Thêm/gỡ minh chứng khi hồ sơ không ở `Draft`/`Rejected` → 409. Quá
  5 tệp → 409; tệp sai định dạng hay quá 5 MB → 400. Gửi duyệt khi thiếu điều kiện BR-04 → 400 kèm
  danh sách điều còn thiếu trong `errors`. Gửi duyệt hồ sơ không ở `Draft`/`Rejected` → 409.
  Gia sư chỉ nhận lại URL ký của tệp thuộc hồ sơ của mình.
- **API dự kiến:** `POST /api/tutor-profiles/{id}/evidences` (multipart, trường `files`, 1–5 tệp)
  → 201 · `DELETE /api/tutor-profiles/{id}/evidences/{evidenceId}` ·
  `POST /api/tutor-profiles/{id}/submit`.
- **Nghiệm thu:** AC-PROFILE-05 … AC-PROFILE-08 · **Màn hình:** SCR-TUT-02.

### FR-36 — Trạng thái sẵn sàng nhận dạy
- **Tác nhân:** Gia sư · **Ưu tiên:** Cao
- **Mô tả:** Gia sư đặt mỗi hồ sơ ở `Accepting`, `Full` hoặc `Paused`.
- **Quy tắc:** §2.1 business-rules; BR-25 (không phải duyệt lại).
- **Phân quyền & phạm vi:** Chỉ hồ sơ của mình; giá trị khác ba giá trị trên → 400. Đổi được ở mọi
  trạng thái duyệt; chỉ có tác dụng hiển thị khi hồ sơ `Approved`.
- **API dự kiến:** `PUT /api/tutor-profiles/{id}/availability` `{ availability }`.
- **Nghiệm thu:** AC-PROFILE-09 · **Màn hình:** SCR-TUT-01.

---

## 5. Module NOTI — Thông báo

### FR-32 — Thông báo trong ứng dụng và cấu hình email
- **Tác nhân:** Mọi vai trò · **Ưu tiên:** Cao
- **Mô tả:** Hệ thống tạo thông báo khi có sự kiện ở `business-rules.md` §4; người dùng xem, đánh
  dấu đã đọc, và bật/tắt email từng loại.
- **Luồng chính:** module nghiệp vụ gọi `INotificationService.NotifyAsync(recipientId, type,
  title, message, link)` → service ghi `notifications` → nếu người nhận bật email loại đó thì gọi
  `IEmailSender` (MVP chỉ ghi log — D13).
- **Quy tắc:** BR-27; D13.
- **Phân quyền & phạm vi:**
  - Chỉ xem và đánh dấu thông báo của chính mình; thông báo người khác → 404.
  - Không có API cho client **tạo** thông báo.
  - Mặc định mọi loại email **bật**; chưa có dòng `notification_preferences` coi như bật.
  - `link` là đường dẫn tương đối trong frontend (ví dụ `/tutor/profiles`), không phải URL ngoài.
- **API dự kiến:** `GET /api/notifications?unreadOnly=&page=&pageSize=` →
  `{ items, page, pageSize, totalCount }` · `GET /api/notifications/unread-count` → `{ count }` ·
  `POST /api/notifications/{id}/read` · `POST /api/notifications/read-all` ·
  `GET /api/notification-preferences` · `PUT /api/notification-preferences`
  `{ items: [{ type, emailEnabled }] }`.
- **Nghiệm thu:** AC-NOTI-01 … AC-NOTI-05 · **Màn hình:** SCR-COM-01, SCR-COM-02.

---

## 6. Module REQUEST — Học sinh và tin tìm gia sư

### FR-05 — Học sinh và tin tìm gia sư
- **Tác nhân:** Phụ huynh (Admin xem qua FR-06) · **Ưu tiên:** Cao
- **Mô tả:** Phụ huynh khai báo học sinh rồi đăng tin tìm gia sư cho từng học sinh; tin chỉ hiện
  với gia sư sau khi Admin duyệt.
- **Luồng chính — học sinh:** thêm học sinh (họ tên, lớp đang học) → sửa khi cần. Không có xóa
  (CC-05).
- **Luồng chính — đăng tin:**
  1. Phụ huynh chọn học sinh, môn, cấp học, hình thức dạy, khu vực, số buổi/tuần, khoảng học
     phí/buổi, nhập yêu cầu với gia sư → gửi.
  2. Hệ thống kiểm BR-06, lưu tin ở `PendingReview` (tin không có bản nháp, US-05), báo
     `ModerationQueue` cho mọi Admin đang hoạt động.
  3. Admin duyệt hoặc từ chối (FR-06).
- **Luồng chính — sửa tin:** theo trạng thái hiện tại:

  | Trạng thái | Sửa được | Sau khi lưu |
  | :-- | :-- | :-- |
  | `PendingReview` | ✓ | Giữ `PendingReview` |
  | `Rejected` | ✓ | `PendingReview`, báo `ModerationQueue` cho Admin; lý do từ chối cũ giữ lại để Admin đối chiếu |
  | `Recruiting` | ✓ | `PendingReview`, báo `ModerationQueue` cho Admin, ẩn khỏi tìm kiếm tới khi duyệt lại; `expires_at` đặt lại khi duyệt (D33); phiếu ứng tuyển đã có giữ nguyên |
  | `Hired`, `Closed` | — → 409 | — |

- **Luồng chính — đóng tin:** chỉ `Recruiting → Closed`. Trong cùng transaction, phiếu ứng tuyển
  còn mở của tin chuyển theo §2.4 business-rules: `Pending`, `Viewed` → `Rejected`;
  `TrialInvited` → `NotHired`. Mỗi gia sư bị ảnh hưởng nhận thông báo `ApplicationStatus`. Tin đã
  đóng không mở lại.
- **Quy tắc:** BR-06, BR-22, BR-24; §2.3, §2.4 business-rules; D24, D33, D37.
- **Phân quyền & phạm vi:**
  - Chỉ Phụ huynh tạo, sửa, đóng; chỉ trên học sinh và tin của mình. `parent_id` lấy từ tài
    khoản đang đăng nhập (CC-04). Học sinh, tin của người khác → 404 "Không tìm thấy học sinh." /
    "Không tìm thấy tin.". `studentId` trong body không thuộc mình → 404 "Không tìm thấy học sinh.".
  - Học sinh: `fullName` 2–100 ký tự sau khi bỏ khoảng trắng hai đầu; `gradeLevel` số nguyên
    1–12 (lớp đang học).
  - Tin:
    - `subjectId` phải có trong danh mục `subjects` (BR-24); `educationLevel`, `teachingMode` đúng
      giá trị liệt kê §2.9.
    - Hình thức `Offline` hoặc `Both`: `province` thuộc danh mục D37, `ward` 1–100 ký tự.
      Hình thức `Online`: server bỏ qua `province`, `ward`, `address` client gửi và lưu `null`.
    - `address` (số nhà, đường) không bắt buộc, ≤ 200 ký tự; chỉ phụ huynh chủ tin và Admin xem
      được, không trả cho gia sư ở FR-07.
    - `sessionsPerWeek` 1–7; `minFee`, `maxFee` số nguyên 50.000–2.000.000, `minFee ≤ maxFee`.
    - `requirements` bắt buộc, ≤ 2000 ký tự sau khi bỏ khoảng trắng hai đầu.
    - Sai một trong các điều trên → 400, `errors` liệt kê từng trường.
  - `status`, `expires_at`, `reject_reason`, `submitted_at`, `reviewed_by`, `reviewed_at` do
    server đặt. Không có kiểm từ khóa tự động; tin đòi đặt cọc, phí giữ chỗ do Admin phát hiện và
    từ chối (BR-06, FR-06).
  - Không giới hạn số học sinh và số tin trong MVP.
  - Phụ huynh đang bị khóa tính năng đăng tin (FR-31, D23) → `POST /api/tutor-requests` 403 kèm
    ngày hết khóa; sửa, đóng tin đã có và quản lý học sinh vẫn được.
- **API dự kiến:**
  - Học sinh: `GET /api/students/mine` (thêm trước lên trước) · `POST /api/students` → 201 ·
    `PUT /api/students/{id}`.
  - Tin: `GET /api/tutor-requests/mine?status=&studentId=&page=&pageSize=` (mới cập nhật trước;
    mỗi tin kèm `studentName`, `studentGradeLevel`, `subjectName`, `openApplicationCount`,
    `rejectReason`, `expiresAtUtc`) · `GET /api/tutor-requests/{id}` · `POST /api/tutor-requests`
    → 201 · `PUT /api/tutor-requests/{id}` · `POST /api/tutor-requests/{id}/close`.
  - `GET /api/tutor-requests/{id}` dùng chung ba vai trò, phạm vi khác nhau: Phụ huynh chỉ tin của
    mình; Admin mọi tin (FR-06); Gia sư chỉ tin `Recruiting` và không có `address`, thông tin phụ
    huynh (FR-07).
  - `openApplicationCount` = số phiếu `Pending` + `Viewed` + `TrialInvited` của tin.
- **Nghiệm thu:** AC-REQUEST-01 … AC-REQUEST-10 · **Màn hình:** SCR-PAR-01, SCR-PAR-02, SCR-PAR-03.

### FR-35 — Nhắc và gia hạn tin sau 30 ngày
- **Tác nhân:** Hệ thống (nhắc), Phụ huynh (gia hạn hoặc sửa) · **Ưu tiên:** Cao
- **Mô tả:** Tin đang tuyển đủ 30 ngày mà chưa tuyển được thì hệ thống nhắc phụ huynh; phụ huynh
  gia hạn thêm 30 ngày hoặc sửa tiêu chí rồi gửi duyệt lại.
- **Luồng chính:**
  1. Tác vụ định kỳ mỗi giờ (D15) tìm tin `Recruiting` có `expires_at ≤ now` và
     `expiry_reminded_at` rỗng → gửi `RequestExpiry` cho phụ huynh chủ tin, link
     `/parent/jobs?status=Recruiting`, rồi đặt `expiry_reminded_at = now`. Mỗi chu kỳ 30 ngày chỉ
     nhắc một lần.
  2. Phụ huynh chọn một trong hai:
     - **Gia hạn:** `expires_at = now + 30 ngày`, `expiry_reminded_at = null`; tin giữ
       `Recruiting`, phiếu ứng tuyển giữ nguyên.
     - **Điều chỉnh:** sửa tin theo FR-05 (tin `Recruiting` → `PendingReview`); Admin duyệt lại thì
       `expires_at` tính lại từ lúc duyệt (D33).
  3. Phụ huynh không làm gì: tin **giữ** `Recruiting` và vẫn hiện trong tìm kiếm (UC-17 "không thao
     tác → giữ trạng thái hiện tại"); hệ thống không nhắc lại cho tới lần gia hạn sau.
- **Quy tắc:** D15, D33; §2.3 business-rules. Không thêm trạng thái "Hết hạn" (D32).
- **Phân quyền & phạm vi:**
  - Gia hạn chỉ Phụ huynh, chỉ tin của mình; tin người khác → 404 "Không tìm thấy tin.".
  - Tin không ở `Recruiting` → 409 "Chỉ gia hạn được tin đang tuyển.". Tin chưa đến hạn
    (`expires_at > now`) → 409 "Tin chưa đến hạn gia hạn.".
  - `expires_at`, `expiry_reminded_at` do server đặt (CC-04). Gia hạn không ghi `audit_logs` vì
    không đổi trạng thái (BR-22).
  - Tin rời `Recruiting` (tuyển xong, đóng, sửa) thì tác vụ bỏ qua; tin `PendingReview` được duyệt
    lại thì `expiry_reminded_at = null`.
- **API dự kiến:** `POST /api/tutor-requests/{id}/extend` → 200 `{ id, status, expiresAtUtc }`.
  `GET /api/tutor-requests/mine` thêm `canExtend` (`Recruiting` và `expires_at ≤ now`). Tác vụ
  nhắc nằm trong worker định kỳ (thẻ S04-01), không có API.
- **Nghiệm thu:** AC-REQUEST-11 … AC-REQUEST-13 · **Màn hình:** SCR-PAR-02 (vùng [4]).

---

## 7. Module ADMIN-REVIEW — Duyệt hồ sơ và tin

Hai FR dưới đây cùng một khuôn: danh sách chờ duyệt cũ nhất trước → mở chi tiết → duyệt hoặc từ
chối kèm lý do. Admin chỉ duyệt, không sửa nội dung (BR-SCOPE-04).

### FR-04 (phần Admin) — Duyệt hồ sơ gia sư
- **Tác nhân:** Admin · **Ưu tiên:** Cao
- **Mô tả:** Admin đối chiếu nội dung và minh chứng của hồ sơ chờ duyệt, rồi duyệt để gia sư dùng
  hồ sơ ứng tuyển, hoặc từ chối kèm lý do để gia sư sửa và gửi lại. Phần gia sư gửi duyệt ở §4.
- **Luồng chính:**
  1. Admin xem danh sách hồ sơ `PendingReview`, gửi duyệt sớm nhất trước.
  2. Mở một hồ sơ: nội dung hồ sơ, minh chứng (URL ký 60 phút, D16), thông tin gia sư (họ tên,
     email, số điện thoại, trạng thái xác thực sinh viên — D36), lý do từ chối lần trước nếu có.
  3. Duyệt → `Approved`; hoặc từ chối kèm lý do → `Rejected`.
  4. Gia sư nhận thông báo `ModerationResult`; `audit_logs` ghi một dòng (BR-22).
- **Quy tắc:** BR-05, BR-22, BR-25; §2.1 business-rules; D16, D36.
- **Phân quyền & phạm vi:**
  - Chỉ Admin; vai trò khác → 403.
  - Duyệt hoặc từ chối hồ sơ không ở `PendingReview` → 409. Chuyển trạng thái là cập nhật có điều
    kiện (`api-conventions.md` §2.1): hai Admin xử lý cùng lúc thì chỉ một người thành công, người
    kia nhận 409.
  - Từ chối: `reason` bắt buộc, 1–500 ký tự sau khi bỏ khoảng trắng hai đầu → sai thì 400 (BR-05).
    Duyệt không nhận lý do và xóa `reject_reason` cũ.
  - `reviewed_by`, `reviewed_at` do server đặt.
  - Lọc `status` chỉ nhận `PendingReview`, `Approved`, `Rejected` (mặc định `PendingReview`);
    hồ sơ `Draft` không hiện với Admin → 400 khi lọc `Draft`.
- **API dự kiến:** `GET /api/tutor-profiles?status=&page=&pageSize=` (tab `PendingReview` sắp
  `submittedAtUtc` tăng dần; hai tab còn lại `reviewedAtUtc` giảm dần) ·
  `GET /api/tutor-profiles/{id}` (Admin xem mọi hồ sơ; Gia sư chỉ hồ sơ của mình — FR-03; kèm
  `evidences[].url` ký 60 phút và khối `tutor` gồm `fullName`, `email`, `phone`,
  `verificationStatus`) · `POST /api/tutor-profiles/{id}/approve` ·
  `POST /api/tutor-profiles/{id}/reject` `{ reason }`.
- **Nghiệm thu:** AC-ADMIN-REVIEW-01 … AC-ADMIN-REVIEW-04, AC-ADMIN-REVIEW-07 · **Màn hình:**
  SCR-ADM-02.

### FR-06 — Duyệt tin tìm gia sư
- **Tác nhân:** Admin · **Ưu tiên:** Cao
- **Mô tả:** Admin kiểm nội dung tin trước khi tin hiện với gia sư, từ chối tin ảo hoặc đòi đặt
  cọc, phí giữ chỗ.
- **Luồng chính:**
  1. Admin xem danh sách tin `PendingReview`, gửi duyệt sớm nhất trước.
  2. Mở một tin: toàn bộ nội dung kể cả `address`, học sinh (họ tên, lớp), phụ huynh (họ tên,
     email, số điện thoại), lý do từ chối lần trước nếu có.
  3. Duyệt → `Recruiting`, `expires_at = thời điểm duyệt + 30 ngày` (D33); hoặc từ chối kèm lý do
     → `Rejected`. Tin có yêu cầu đặt cọc, phí giữ chỗ, phí nhận lớp phải bị từ chối (BR-06).
  4. Phụ huynh nhận thông báo `ModerationResult`; `audit_logs` ghi một dòng.
- **Quy tắc:** BR-05, BR-06, BR-22; §2.3 business-rules; D33.
- **Phân quyền & phạm vi:** Như FR-04 phần Admin: chỉ Admin (403); tin không ở `PendingReview` →
  409, hai Admin cùng lúc chỉ một người thành công; lý do từ chối 1–500 ký tự (400); duyệt xóa
  `reject_reason` cũ; `reviewed_by`, `reviewed_at`, `expires_at` do server đặt. Lọc `status` nhận
  mọi giá trị §2.3 (mặc định `PendingReview`). Admin không có API sửa hay đóng tin.
- **API dự kiến:** `GET /api/tutor-requests?status=&page=&pageSize=` (tab `PendingReview` sắp
  `submittedAtUtc` tăng dần; tab khác `reviewedAtUtc` giảm dần) · `GET /api/tutor-requests/{id}`
  (Admin xem mọi tin, kèm khối `parent`) · `POST /api/tutor-requests/{id}/approve` ·
  `POST /api/tutor-requests/{id}/reject` `{ reason }`.
- **Nghiệm thu:** AC-ADMIN-REVIEW-05 … AC-ADMIN-REVIEW-07 · **Màn hình:** SCR-ADM-04.

---

## 8. Module SEARCH — Tìm tin, điểm phù hợp, lưu tin

### FR-07 — Tìm và lọc tin tìm gia sư
- **Tác nhân:** Gia sư · **Ưu tiên:** Cao
- **Mô tả:** Gia sư xem các tin đang tuyển, lọc theo môn, cấp học, khu vực, hình thức, học phí;
  mặc định tin phù hợp nhất lên đầu.
- **Luồng chính:** mở danh sách → chọn bộ lọc → hệ thống trả tin `Recruiting` khớp bộ lọc, mỗi tin
  kèm Matching Score (FR-08) → mở chi tiết một tin để ứng tuyển (FR-09) hoặc lưu (FR-34).
- **Bộ lọc** (đều không bắt buộc, kết hợp bằng AND):

  | Tham số | Ý nghĩa |
  | :-- | :-- |
  | `subjectId` | Đúng môn của tin |
  | `educationLevel` | Đúng cấp học của tin |
  | `teachingMode` | Chỉ nhận `Offline` (tin `Offline` hoặc `Both`) hoặc `Online` (tin `Online` hoặc `Both`) |
  | `province` | Tin có tỉnh/thành đó, **cộng** tin chỉ dạy `Online` (không gắn khu vực). Muốn bỏ tin online thì lọc thêm `teachingMode=Offline` |
  | `ward` | Chỉ dùng cùng `province`; khớp khi phường/xã của tin trùng sau khi chuẩn hóa như FR-08 |
  | `feeFrom`, `feeTo` | Khoảng `[minFee, maxFee]` của tin giao với khoảng lọc |
  | `sort` | `match` (mặc định): điểm giảm dần, cùng điểm thì duyệt mới nhất trước; `newest`: duyệt mới nhất trước |

- **Dữ liệu mỗi tin:** `id`, `subjectName`, `educationLevel`, `studentGradeLevel`, `teachingMode`,
  `province`, `ward`, `sessionsPerWeek`, `minFee`, `maxFee`, `requirements`, `approvedAtUtc`,
  `matchingScore` (số hoặc `null`), `isSaved`, `hasOpenApplication` (gia sư đang có phiếu
  `Pending`/`Viewed`/`TrialInvited` vào tin). **Không** trả họ tên học sinh, `address`, thông tin
  phụ huynh.
- **Quy tắc:** BR-07; D25, D37.
- **Phân quyền & phạm vi:**
  - Chỉ Gia sư; vai trò khác → 403. Chỉ tin `Recruiting` (BR-07).
  - Chi tiết `GET /api/tutor-requests/{id}` với Gia sư: tin không tồn tại hoặc không `Recruiting`
    → 404 "Không tìm thấy tin.". Chi tiết có thêm `matchingBreakdown { subject, area, fee }`.
  - Bộ lọc sai (`subjectId` không có trong danh mục, `province` ngoài D37, `teachingMode = Both`,
    `ward` khi thiếu `province`, `feeFrom > feeTo`, `sort` lạ, `pageSize` > 100) → 400.
  - Không có kết quả → 200, `items` rỗng (SSD-04).
- **API dự kiến:** `GET /api/tutor-requests/search?subjectId=&educationLevel=&teachingMode=&province=&ward=&feeFrom=&feeTo=&sort=&page=&pageSize=`
  → `{ items, page, pageSize, totalCount, scoringProfileId }` · `GET /api/tutor-requests/{id}`.
  `scoringProfileId` là hồ sơ dùng để tính điểm (FR-08), `null` khi không tính được.
- **Nghiệm thu:** AC-SEARCH-01, AC-SEARCH-02, AC-SEARCH-05, AC-SEARCH-08 · **Màn hình:**
  SCR-TUT-04, SCR-TUT-05.

### FR-08 — Matching Score
- **Tác nhân:** Hệ thống tính, Gia sư xem · **Ưu tiên:** Cao
- **Mô tả:** Điểm 0–100 giữa hồ sơ mặc định của gia sư và từng tin, để gia sư ưu tiên tin hợp với
  mình. Cách tính theo D25; mục này chốt các chi tiết D25 chưa nói.
- **Hồ sơ dùng để tính:** hồ sơ mặc định của gia sư, **chỉ khi** hồ sơ đó `Approved`. Không thỏa
  → `matchingScore = null` cho mọi tin và `sort=match` sắp như `newest`.
- **Cách tính** (cộng ba phần):

  | Phần | Điểm | Điều kiện |
  | :-- | :-- | :-- |
  | Môn | 50 | Môn của tin nằm trong các môn của hồ sơ; không thì 0 |
  | Khu vực | 30 | Hình thức của tin và của hồ sơ đều thuộc {`Online`, `Both`} |
  | | 30 | Không thỏa dòng trên, nhưng cùng `province` và `ward` của tin trùng một giá trị `teaching_wards` của hồ sơ sau khi chuẩn hóa |
  | | 15 | Chỉ cùng `province` |
  | | 0 | Còn lại |
  | Học phí | 20 | `minFee ≤ expected_fee_per_session ≤ maxFee` |
  | | 10 | Ngoài khoảng, nhưng lệch so với mốc gần nhất (`minFee` hoặc `maxFee`) không quá 20% của mốc đó |
  | | 0 | Còn lại |

  **Chuẩn hóa phường/xã:** bỏ khoảng trắng hai đầu, gộp khoảng trắng liên tiếp, chữ thường, bỏ dấu
  (`đ` → `d`), bỏ tiền tố `phường `, `xã `, `p. `, `p.` ở đầu. Ví dụ "Phường Bến Thành" và
  "  ben thanh" trùng nhau.

  **Ví dụ** — hồ sơ: Toán, Vật lý · `Both` · TP. Hồ Chí Minh · Phường Bến Thành · 200.000 ₫/buổi.

  | Tin | Môn | Khu vực | Học phí | Tổng |
  | :-- | :-- | :-- | :-- | :-- |
  | Toán · `Offline` · TP. Hồ Chí Minh, Phường Bến Thành · 150.000–250.000 | 50 | 30 | 20 | **100** |
  | Hóa học · `Offline` · TP. Hồ Chí Minh, Phường Sài Gòn · 100.000–180.000 | 0 | 15 | 10 (lệch 20.000 = 11% của 180.000) | **25** |
  | Tiếng Anh · `Online` · 220.000–300.000 | 0 | 30 | 10 (lệch 20.000 = 9% của 220.000) | **40** |
  | Toán · `Offline` · Hà Nội, Phường Cửa Nam · 300.000–400.000 | 50 | 0 | 0 (lệch 100.000 = 33%) | **50** |

- **Quy tắc:** D25, D37.
- **Phân quyền & phạm vi:** Điểm chỉ trả trong kết quả FR-07 cho gia sư đang gọi, tính trên hồ sơ
  của chính gia sư đó. Không lưu điểm, tính khi gọi API (bỏ tác vụ nền SSD-58). Không có API tính
  điểm cho hồ sơ khác hồ sơ mặc định, hay cho hồ sơ của người khác.
- **API dự kiến:** trong FR-07 (`matchingScore`, `matchingBreakdown`, `scoringProfileId`).
- **Nghiệm thu:** AC-SEARCH-03, AC-SEARCH-04 · **Màn hình:** SCR-TUT-04.

### FR-34 — Lưu tin để xem sau
- **Tác nhân:** Gia sư · **Ưu tiên:** Cao
- **Mô tả:** Gia sư lưu tin đang tuyển vào danh sách riêng và bỏ lưu khi không cần.
- **Luồng chính:** mở tin → Lưu → tin vào danh sách đã lưu; mở danh sách đã lưu → mở lại tin hoặc
  bỏ lưu.
- **Quy tắc:** BR-07; CC-05 (tin đã lưu là một trong hai thứ được xóa cứng).
- **Phân quyền & phạm vi:**
  - Chỉ Gia sư (403); chỉ danh sách của mình (`tutor_id` lấy từ tài khoản).
  - Lưu tin không tồn tại hoặc không `Recruiting` → 404 "Không tìm thấy tin." (SSD-50).
  - Lưu tin đã lưu → 200, không tạo dòng thứ hai. Bỏ lưu tin chưa lưu → 200.
  - Tin đã lưu rồi rời `Recruiting` vẫn nằm trong danh sách, với `isAvailable = false`; không trả
    trạng thái cụ thể của tin cho gia sư. Gia sư tự bỏ lưu, hệ thống không tự xóa.
- **API dự kiến:** `GET /api/saved-tutor-requests?page=&pageSize=` (lưu mới nhất trước; mỗi dòng
  có `savedAtUtc`, `isAvailable` và các trường tóm tắt của FR-07 trừ `matchingScore`) ·
  `PUT /api/saved-tutor-requests/{requestId}` · `DELETE /api/saved-tutor-requests/{requestId}`.
- **Nghiệm thu:** AC-SEARCH-06, AC-SEARCH-07, AC-SEARCH-08 · **Màn hình:** SCR-TUT-04, SCR-TUT-05.

---

## 9. Module APPLY — Ứng tuyển và tuyển chọn

FR-09, FR-10 là phía gia sư; FR-11 – FR-13 là phía phụ huynh trên cùng bảng `tutor_applications`.
Mọi chuyển trạng thái phiếu là cập nhật có điều kiện (`api-conventions.md` §2.1) và ghi
`audit_logs` (BR-22).

### FR-09 — Ứng tuyển
- **Tác nhân:** Gia sư · **Ưu tiên:** Cao
- **Mô tả:** Gia sư gửi phiếu ứng tuyển vào một tin đang tuyển, dùng một hồ sơ đã duyệt của mình.
- **Luồng chính:**
  1. Từ chi tiết tin, gia sư chọn một hồ sơ `Approved` của mình và viết lời giới thiệu → gửi.
  2. Hệ thống kiểm theo thứ tự dưới đây, tạo phiếu `Pending`, báo `NewApplication` cho phụ huynh
     chủ tin, ghi `audit_logs`.
  3. Gia sư theo dõi phiếu ở danh sách ứng tuyển của mình.
- **Quy tắc:** BR-07, BR-08, BR-10, BR-22; D21, D36.
- **Phân quyền & phạm vi:** kiểm theo thứ tự, gặp lỗi đầu tiên thì dừng:
  1. Không phải Gia sư → 403.
  2. `introduction` bắt buộc, 20–1000 ký tự sau khi bỏ khoảng trắng hai đầu → sai thì 400.
  3. Gia sư đang bị khóa tính năng ứng tuyển (BR-10, có hiệu lực khi FR-31 xong) → 403 kèm ngày
     hết khóa.
  4. Tin không tồn tại hoặc ở `PendingReview`/`Rejected` → 404 "Không tìm thấy tin.". Hồ sơ không
     tồn tại hoặc không thuộc mình → 404 "Không tìm thấy hồ sơ.".
  5. Tin ở `Hired`/`Closed` → 409 "Tin không còn nhận ứng tuyển.". Hồ sơ không `Approved` → 409
     "Chỉ ứng tuyển được bằng hồ sơ đã duyệt.".
  6. Gia sư đã có phiếu mở (`Pending`, `Viewed`, `TrialInvited`) vào tin này → 409 "Bạn đã ứng
     tuyển tin này.".
  7. Gia sư đã có 5 phiếu `Pending` + `Viewed` → 409 "Bạn đã có 5 phiếu đang chờ xử lý. Rút bớt
     phiếu hoặc chờ phụ huynh phản hồi.". Bước 6–7 và lệnh tạo phiếu chạy trong cùng transaction,
     khóa dòng `tutors` của gia sư (`SELECT … FOR UPDATE`) để hai request đồng thời không vượt hạn
     mức (D21).
  - `tutor_id`, `status`, thời điểm tạo do server đặt. Trạng thái xác thực sinh viên không chặn
    ứng tuyển (D36). Trạng thái nhận dạy của hồ sơ không chặn ứng tuyển.
  - Sau khi phiếu đóng (`Withdrawn`, `Rejected`, `NotHired`) gia sư ứng tuyển lại cùng tin được,
    vẫn qua đủ các bước trên (BR-08 chỉ cấm trùng phiếu mở).
- **API dự kiến:** `POST /api/tutor-applications` `{ requestId, profileId, introduction }` → 201
  `{ id, status }` · `GET /api/tutor-applications/mine?status=&page=&pageSize=` → `{ items, page,
  pageSize, totalCount, openCount }` (mới cập nhật trước; mỗi phiếu kèm `profileTitle`, tóm tắt
  tin như FR-07 và `requestAvailable`; `openCount` = số phiếu `Pending` + `Viewed`) ·
  `GET /api/tutor-applications/{id}` (Gia sư chỉ phiếu của mình, ngoài phạm vi → 404; phía Phụ
  huynh ở FR-11). Phiếu `TrialInvited` kèm `trialScheduledAtUtc`, `trialNote`; phiếu `Rejected`,
  `NotHired` kèm `decisionReason` (FR-11, FR-12).
- **Nghiệm thu:** AC-APPLY-01 … AC-APPLY-06, AC-APPLY-09 · **Màn hình:** SCR-TUT-05, SCR-TUT-06.

### FR-10 — Rút phiếu ứng tuyển
- **Tác nhân:** Gia sư · **Ưu tiên:** Cao
- **Mô tả:** Gia sư rút phiếu khi phụ huynh chưa mời dạy thử.
- **Luồng chính:** mở danh sách ứng tuyển → chọn phiếu → xác nhận rút → phiếu `Withdrawn`, hạn
  mức 5 phiếu đang chờ được giải phóng (D21).
- **Quy tắc:** BR-09, BR-22; §2.4 business-rules; D21.
- **Phân quyền & phạm vi:**
  - Chỉ Gia sư (403); phiếu của gia sư khác → 404 "Không tìm thấy phiếu ứng tuyển.".
  - Phiếu không ở `Pending`/`Viewed` → 409 "Chỉ rút được phiếu đang chờ xử lý hoặc đã xem." Phiếu
    `TrialInvited` thì hai bên trao đổi qua chat (SSD-34).
  - Cập nhật có điều kiện: phụ huynh mời dạy thử cùng lúc gia sư rút thì chỉ một bên thành công.
  - Không gửi thông báo cho phụ huynh (`business-rules.md` §4 không có sự kiện này); danh sách ứng
    viên của phụ huynh hiện phiếu đã rút.
- **API dự kiến:** `POST /api/tutor-applications/{id}/withdraw`.
- **Nghiệm thu:** AC-APPLY-07 … AC-APPLY-09 · **Màn hình:** SCR-TUT-06.

### FR-11 — Phụ huynh xem ứng viên, cập nhật phiếu
- **Tác nhân:** Phụ huynh · **Ưu tiên:** Cao
- **Mô tả:** Phụ huynh xem danh sách ứng viên của từng tin, mở hồ sơ một ứng viên (phiếu tự sang
  `Viewed`) và từ chối ứng viên không phù hợp.
- **Luồng chính:**
  1. Từ tin của mình, phụ huynh mở danh sách phiếu ứng tuyển, so sánh các ứng viên.
  2. Mở chi tiết một phiếu: nếu phiếu đang `Pending` thì server chuyển `Pending → Viewed` trong
     cùng request (không gửi thông báo — §4 business-rules không có sự kiện này). Từ đây hai bên
     chat được (FR-14, D26).
  3. Phụ huynh mời dạy thử (FR-12) hoặc từ chối: `Pending | Viewed → Rejected`, lý do không bắt
     buộc; gia sư nhận `ApplicationStatus`.
- **Quy tắc:** §2.4 business-rules; BR-22, BR-SCOPE-03; D26, D36.
- **Phân quyền & phạm vi:**
  - Chỉ Phụ huynh (403); chỉ phiếu vào tin của mình. Tin của người khác → 404 "Không tìm thấy
    tin."; phiếu vào tin người khác → 404 "Không tìm thấy phiếu ứng tuyển.".
  - Phụ huynh thấy phiếu ở **mọi** trạng thái, kể cả `Withdrawn` (FR-10).
  - Dữ liệu ứng viên phụ huynh nhận: họ tên gia sư, `verificationStatus` (huy hiệu D36), toàn bộ
    nội dung hồ sơ đã dùng để ứng tuyển (tiêu đề, môn, cấp học, hình thức, tỉnh + phường, học phí
    mong muốn, giới thiệu), số minh chứng, lời giới thiệu của phiếu. **Không** trả tệp minh chứng
    (hồ sơ đã được Admin duyệt — FR-04), email. Số điện thoại gia sư chỉ trả khi phiếu `Hired`.
    Điểm uy tín (FR-28) thêm vào khi module REVIEW xong.
  - Từ chối: `reason` không bắt buộc, ≤ 500 ký tự sau khi bỏ khoảng trắng hai đầu (400 nếu dài
    hơn). Phiếu không ở `Pending`/`Viewed` → 409 "Chỉ từ chối được phiếu đang chờ xử lý hoặc đã
    xem.". Gia sư rút phiếu cùng lúc thì chỉ một bên thành công.
  - Mở chi tiết phiếu `Withdrawn` hay phiếu đã đóng không đổi trạng thái.
  - Thông báo cho gia sư: link `/tutor/applications`.
- **API dự kiến:**
  - `GET /api/tutor-requests/{id}/applications?status=&page=&pageSize=` → `{ items, page,
    pageSize, totalCount }`; phiếu mở (`Pending`, `Viewed`, `TrialInvited`) trước, rồi gửi sớm nhất
    trước. Mỗi dòng: `id`, `status`, `createdAtUtc`, `updatedAtUtc`, `tutor { fullName,
    verificationStatus }`, `profile { id, title, subjectNames, educationLevel, teachingMode,
    province, teachingWards, expectedFeePerSession, evidenceCount }`, `trialScheduledAtUtc`.
  - `GET /api/tutor-applications/{id}` dùng chung hai vai trò: Gia sư chỉ phiếu của mình (FR-09);
    Phụ huynh chỉ phiếu vào tin của mình, có thêm khối `tutor`, `profile` như trên kèm
    `profile.description`, `introduction`, `decisionReason`, `tutor.phone` (khi `Hired`), và tự
    chuyển `Pending → Viewed`.
  - `POST /api/tutor-applications/{id}/reject` `{ reason? }`.
- **Nghiệm thu:** AC-APPLY-10 … AC-APPLY-12, AC-APPLY-17 · **Màn hình:** SCR-PAR-04, SCR-PAR-05.

### FR-12 — Mời dạy thử, quyết định nhận
- **Tác nhân:** Phụ huynh · **Ưu tiên:** Cao
- **Mô tả:** Phụ huynh mời ứng viên dạy thử một buổi, sau buổi thử quyết định nhận chính thức hoặc
  không nhận.
- **Luồng chính:**
  1. Mời dạy thử: chọn thời điểm dạy thử và ghi chú (địa điểm, nội dung) → `Pending | Viewed →
     TrialInvited`, lưu `trial_scheduled_at`, `trial_note`; gia sư nhận `ApplicationStatus`. Một tin
     mời dạy thử được nhiều ứng viên.
  2. Sau buổi thử: **Nhận chính thức** → `TrialInvited → Hired` (kéo theo FR-13), hoặc **Không
     nhận** kèm lý do không bắt buộc → `TrialInvited → NotHired`. Gia sư nhận `ApplicationStatus`.
  3. Hai bên hẹn giờ, đổi giờ dạy thử qua chat (FR-14); hệ thống không có trạng thái "đã dạy thử".
- **Quy tắc:** §2.4 business-rules; BR-07, BR-22; D26.
- **Phân quyền & phạm vi:**
  - Chỉ Phụ huynh (403); phạm vi như FR-11 (404).
  - Mời dạy thử: tin phải `Recruiting` → khác thì 409 "Tin không còn nhận ứng tuyển."; phiếu phải
    `Pending`/`Viewed` → khác thì 409 "Chỉ mời dạy thử phiếu đang chờ xử lý hoặc đã xem.".
    `trialScheduledAtUtc` bắt buộc, sau thời điểm gửi và không quá 30 ngày sau đó; `trialNote` không
    bắt buộc, ≤ 500 ký tự → sai thì 400.
  - Nhận chính thức, không nhận: phiếu phải `TrialInvited` → khác thì 409 "Chỉ quyết định được
    phiếu đã mời dạy thử.". Nhận chính thức không yêu cầu đã qua giờ dạy thử. `reason` của không
    nhận ≤ 500 ký tự.
  - Gia sư rút phiếu cùng lúc phụ huynh mời dạy thử: chỉ một bên thành công (FR-10).
  - Thông báo cho gia sư: link `/tutor/applications`.
- **API dự kiến:** `POST /api/tutor-applications/{id}/invite-trial` `{ trialScheduledAtUtc,
  trialNote? }` · `POST /api/tutor-applications/{id}/hire` · `POST
  /api/tutor-applications/{id}/not-hire` `{ reason? }`. Mỗi API trả `{ id, status }`.
- **Nghiệm thu:** AC-APPLY-13 … AC-APPLY-15, AC-APPLY-17 · **Màn hình:** SCR-PAR-05.

### FR-13 — Tin chuyển Đã tuyển
- **Tác nhân:** Hệ thống (khi phụ huynh nhận chính thức) · **Ưu tiên:** Cao
- **Mô tả:** Nhận một gia sư chính thức thì tin kết thúc tuyển, ẩn khỏi tìm kiếm, các ứng viên còn
  lại được báo không được nhận; phiếu `Hired` là quan hệ dạy-học (BR-11).
- **Luồng chính:** trong **một** transaction của `POST .../hire`, khóa dòng `tutor_requests` của
  tin (`SELECT … FOR UPDATE`):
  1. Tin phải `Recruiting` → `Hired`.
  2. Phiếu được nhận `TrialInvited → Hired`.
  3. Các phiếu mở khác của tin: `Pending`, `Viewed` → `Rejected`; `TrialInvited` → `NotHired`
     (§2.4 business-rules). Phiếu đã đóng giữ nguyên.
  4. `audit_logs` một dòng cho tin và một dòng cho mỗi phiếu đổi trạng thái; mỗi gia sư bị ảnh
     hưởng nhận `ApplicationStatus` (gửi sau khi transaction thành công).
- **Quy tắc:** BR-07, BR-11, BR-22; §2.3, §2.4 business-rules; FR-13 của biểu mẫu.
- **Phân quyền & phạm vi:**
  - Tin không còn `Recruiting` (đã có người được nhận, đã đóng, đang chờ duyệt lại) → 409 "Tin
    không còn nhận ứng tuyển.", không đổi phiếu nào. Hai lệnh nhận cùng lúc trên một tin: đúng một
    thành công.
  - Tin `Hired` không sửa, không đóng (FR-05), không hiện trong tìm kiếm (FR-07); gia sư đã lưu tin
    thấy `isAvailable = false` (FR-34).
  - Sau khi `Hired`, gia sư tạo lộ trình cho phiếu đó (FR-15). Mỗi tin đúng một phiếu `Hired`.
- **API dự kiến:** không có API riêng, nằm trong `POST /api/tutor-applications/{id}/hire`.
- **Nghiệm thu:** AC-APPLY-15, AC-APPLY-16 · **Màn hình:** SCR-PAR-04, SCR-PAR-05.

---

## 10. Module CHAT — Hội thoại

### FR-14 — Chat theo phiếu ứng tuyển
- **Tác nhân:** Gia sư, Phụ huynh (Admin đọc khi xử lý vi phạm — FR-31) · **Ưu tiên:** Cao
- **Mô tả:** Gia sư và phụ huynh nhắn tin với nhau trong một hội thoại gắn với một phiếu ứng tuyển,
  để hẹn dạy thử và thương lượng điều kiện dạy.
- **Luồng chính:**
  1. Từ phiếu ứng tuyển (SCR-TUT-06, SCR-PAR-05), một bên bấm "Nhắn tin" → `POST
     /api/conversations` `{ applicationId }`: chưa có hội thoại thì tạo (201), đã có thì trả hội
     thoại đó (200). Mỗi phiếu đúng một hội thoại (D26).
  2. Gửi tin nhắn văn bản → server lưu `sender_id`, `sent_at`.
  3. Bên đang mở hội thoại tải tin mới bằng polling 5 giây (D12); danh sách hội thoại sắp theo tin
     nhắn mới nhất.
- **Quy tắc:** D12, D17 (không quét nội dung), D26; BR-SCOPE-06.
- **Phân quyền & phạm vi:**
  - Chỉ Gia sư, Phụ huynh (Admin → 403). Chỉ hai bên của phiếu: gia sư của phiếu và phụ huynh chủ
    tin. Phiếu, hội thoại của người khác → 404 "Không tìm thấy hội thoại." (phiếu không thuộc mình
    khi mở hội thoại → 404 "Không tìm thấy phiếu ứng tuyển.").
  - **Mở hội thoại** khi phiếu ở `Viewed`, `TrialInvited` hoặc `Hired` (D26). Phiếu `Pending` →
    409 "Phụ huynh chưa xem phiếu này, chưa nhắn tin được.". Phiếu đã đóng (`Rejected`,
    `NotHired`, `Withdrawn`) mà chưa có hội thoại → 409 "Phiếu đã kết thúc, không mở được hội
    thoại.".
  - **Gửi tin nhắn** khi phiếu ở `Viewed`, `TrialInvited`, `Hired`. Phiếu đã đóng thì hội thoại
    **chỉ đọc**: gửi → 409 "Hội thoại đã đóng vì phiếu ứng tuyển đã kết thúc.".
  - Nội dung 1–2000 ký tự sau khi bỏ khoảng trắng hai đầu → sai thì 400. Văn bản thuần, không gửi
    tệp. Không sửa, không xóa tin nhắn đã gửi (CC-05).
  - `sender_id`, `sent_at` do server đặt. Không có trạng thái đã đọc, không tạo thông báo cho tin
    nhắn mới (`business-rules.md` §4 không có sự kiện này).
- **API dự kiến:**
  - `POST /api/conversations` `{ applicationId }` → 201 / 200 `{ id, applicationId }`.
  - `GET /api/conversations/mine?page=&pageSize=` → `{ items, page, pageSize, totalCount }`, tin
    nhắn mới nhất trước (hội thoại chưa có tin nhắn xếp theo lúc tạo). Mỗi dòng: `id`,
    `applicationId`, `applicationStatus`, `canSend`, `counterpart { fullName, role }`, `request {
    subjectName, educationLevel, studentGradeLevel }`, `lastMessage { content, sentAtUtc, isMine }`
    (hoặc `null`).
  - `GET /api/conversations/{id}` → như một dòng ở trên.
  - `GET /api/conversations/{id}/messages?after=&before=&limit=` → `{ items, hasMore }`, `items`
    luôn cũ trước mới sau. Không tham số: 50 tin mới nhất. `after` (thời điểm UTC): tin gửi sau mốc
    đó, dùng khi polling. `before`: tin gửi trước mốc đó, dùng khi xem tin cũ. `limit` 1–100, mặc
    định 50. Mỗi tin: `id`, `content`, `sentAtUtc`, `isMine`.
  - `POST /api/conversations/{id}/messages` `{ content }` → 201, trả tin nhắn vừa tạo.
  - Các API phiếu ứng tuyển (`GET /api/tutor-applications/mine`, `GET /api/tutor-applications/{id}`,
    `GET /api/tutor-requests/{id}/applications`) trả thêm `conversationId` (hoặc `null`) để giao
    diện mở thẳng hội thoại.
- **Nghiệm thu:** AC-CHAT-01 … AC-CHAT-06 · **Màn hình:** SCR-COM-03.

---

## 11. Module ROADMAP — Lộ trình học

Một **quan hệ dạy-học** là một phiếu `Hired` (BR-11). Mỗi quan hệ có đúng một lộ trình (D24);
`learning_roadmaps.application_id` duy nhất. Gia sư soạn, phụ huynh đồng ý (D34).

### FR-15 — Tạo lộ trình cho quan hệ dạy-học
- **Tác nhân:** Gia sư (tạo, sửa, gửi), Phụ huynh (đồng ý, yêu cầu sửa) · **Ưu tiên:** Cao
- **Mô tả:** Gia sư lập lộ trình học cho học sinh vừa nhận dạy, gửi phụ huynh; phụ huynh đồng ý thì
  lộ trình bắt đầu.
- **Luồng chính:**
  1. Gia sư chọn một phiếu `Hired` của mình chưa có lộ trình → nhập nội dung (FR-16) và kế hoạch
     tuần (FR-17) → lưu ở `Draft`.
  2. Gia sư sửa tùy ý khi `Draft`, rồi gửi → `PendingParent`; phụ huynh nhận `Roadmap`.
  3. Phụ huynh đồng ý → `Active`; hoặc yêu cầu sửa kèm góp ý → `Draft`. Gia sư nhận `Roadmap`.
  4. Gia sư sửa theo góp ý, gửi lại; lặp tới khi `Active`.
- **Quy tắc:** BR-11, BR-12, BR-22; §2.5 business-rules; D24, D34.
- **Phân quyền & phạm vi:**
  - Tạo: chỉ Gia sư (403). Phiếu không tồn tại, không phải của mình → 404 "Không tìm thấy phiếu ứng
    tuyển."; phiếu không `Hired` → 409 "Chỉ tạo lộ trình cho phiếu đã nhận dạy chính thức."; phiếu
    đã có lộ trình → 409 "Phiếu này đã có lộ trình.".
  - `tutor_id`, `parent_id`, `student_id`, `subject_id` server lấy từ phiếu và tin (CC-04).
  - Sửa, gửi: chỉ Gia sư của lộ trình, chỉ khi `Draft` → khác thì 409 "Chỉ sửa được lộ trình ở
    trạng thái Nháp.". Gửi kiểm `start_date ≥ hôm nay` (giờ Việt Nam) → sai thì 400.
  - Đồng ý, yêu cầu sửa: chỉ Phụ huynh của lộ trình, chỉ khi `PendingParent` → khác thì 409 "Lộ
    trình không ở trạng thái chờ phụ huynh duyệt.". Góp ý bắt buộc 1–1000 ký tự (400); đồng ý xóa
    góp ý cũ.
  - Xem: Gia sư và Phụ huynh của quan hệ; người khác → 404 "Không tìm thấy lộ trình.". Admin không
    có API lộ trình (BR-SCOPE-04).
  - Lộ trình `Active` không sửa nội dung (FR-16) trong MVP; chỉ đánh dấu kế hoạch tuần (FR-17).
  - **Kết thúc lộ trình (`Active → Ended`):** Gia sư hoặc Phụ huynh của quan hệ gọi
    `POST /api/learning-roadmaps/{id}/end`. Chỉ thực hiện khi lộ trình ở `Active` → khác thì 409
    "Chỉ kết thúc được lộ trình đang học.". Trong cùng transaction: cập nhật có điều kiện
    `Active → Ended`, đặt `ended_at = now`, `updated_at = now`; các buổi học của lộ trình còn ở
    `Scheduled` tự chuyển sang `Cancelled` (các buổi `PendingConfirm`, `Disputed` giữ nguyên để
    xử lý dứt điểm và tính học phí tháng cuối); ghi `audit_logs` cho lộ trình (và từng buổi tự
    hủy nếu có); gửi thông báo `Roadmap` cho bên còn lại. Lộ trình `Ended` chỉ đọc (không ghi nhận
    buổi học, đổi lịch, đánh dấu tuần, nhập điểm hay tạo báo cáo tiến độ mới; kỳ học phí của các
    buổi `Completed` và đánh giá FR-27 vẫn thực hiện bình thường).
  - Thông báo: gửi → phụ huynh, link `/parent/roadmaps/{id}`; đồng ý, yêu cầu sửa → gia sư, link
    `/tutor/roadmaps/{id}`; kết thúc → bên còn lại, link `/<vai-trò-bên-kia>/roadmaps/{id}`.
- **API dự kiến:**
  - `GET /api/learning-roadmaps/mine?status=&page=&pageSize=` (Gia sư, Phụ huynh; mới cập nhật
    trước; mỗi dòng `id`, `status`, `applicationId`, `studentName`, `studentGradeLevel`,
    `subjectName`, `counterpart { fullName }`, `startDate`, `feePerSession`, `updatedAtUtc`).
  - `GET /api/learning-roadmaps/{id}` (đủ trường FR-16, `planItems`, `parentFeedback`, `endedAtUtc`,
    khối `relation` ở FR-16).
  - `POST /api/learning-roadmaps` `{ applicationId, …trường FR-16, planItems }` → 201 ·
    `PUT /api/learning-roadmaps/{id}` · `POST .../{id}/submit` · `POST .../{id}/approve` ·
    `POST .../{id}/request-changes` `{ feedback }` · `POST .../{id}/end` (S09-02) →
    `{ id, status, endedAtUtc }`.
  - `GET /api/tutor-applications/mine` thêm `roadmapId` (hoặc `null`) cho phiếu `Hired`.
- **Nghiệm thu:** AC-ROADMAP-01 … AC-ROADMAP-05, AC-ROADMAP-08, AC-ROADMAP-09 · **Màn hình:**
  SCR-TUT-07, SCR-TUT-08, SCR-PAR-06, SCR-PAR-07.

### FR-16 — Nội dung lộ trình
- **Tác nhân:** Gia sư (nhập), Phụ huynh (xem) · **Ưu tiên:** Cao
- **Mô tả:** Lộ trình lưu đủ điều hai bên đã thống nhất: môn, cấp lớp, khu vực, lịch học, học phí,
  yêu cầu và mục tiêu.
- **Trường gia sư nhập** (đều kiểm khi tạo và khi sửa — BR-12; sai → 400, `errors` từng trường):

  | Trường | Ràng buộc |
  | :-- | :-- |
  | `goal` | Mục tiêu, bắt buộc, 10–1000 ký tự sau khi bỏ khoảng trắng hai đầu |
  | `scheduleSlots` | Lịch học, 1–7 khung `{ dayOfWeek, startTime, endTime }`; `dayOfWeek` 1–7 (1 = Thứ Hai, 7 = Chủ nhật); giờ `HH:mm`, `endTime > startTime`; hai khung cùng ngày không chồng nhau |
  | `scheduleNote` | Ghi chú lịch, không bắt buộc, ≤ 500 ký tự |
  | `feePerSession` | Học phí/buổi đã chốt, số nguyên 50.000–2.000.000, bội số 1.000 (dùng tính học phí — BR-17) |
  | `startDate` | Ngày bắt đầu `yyyy-MM-dd`, bắt buộc |
  | `endDate` | Không bắt buộc; có thì ≥ `startDate` |

- **Trường server lấy từ quan hệ** (khối `relation`, chỉ đọc): môn và cấp học, số buổi/tuần,
  hình thức dạy, tỉnh + phường, `address`, yêu cầu của tin; họ tên, lớp học sinh; họ tên và số điện
  thoại của bên còn lại. Gia sư của quan hệ được xem `address` và số điện thoại phụ huynh (khác
  FR-07, vì đã nhận dạy chính thức).
- **Quy tắc:** BR-12; D24.
- **Phân quyền & phạm vi:** như FR-15.
- **API dự kiến:** trong FR-15.
- **Nghiệm thu:** AC-ROADMAP-01, AC-ROADMAP-06 · **Màn hình:** SCR-TUT-08, SCR-PAR-07.

### FR-17 — Kế hoạch theo tuần
- **Tác nhân:** Gia sư · **Ưu tiên:** Cao
- **Mô tả:** Lộ trình có kế hoạch nội dung dự kiến và số buổi cho từng tuần; khi đang học, gia sư
  đánh dấu tuần nào đã dạy xong để theo dõi tiến độ (FR-23).
- **Luồng chính:** khi tạo hoặc sửa lộ trình `Draft`, gia sư gửi **toàn bộ** danh sách kế hoạch
  (thay danh sách cũ). Khi lộ trình `Active`, gia sư đánh dấu/bỏ đánh dấu hoàn thành từng tuần.
- **Quy tắc:** BR-12; D35.
- **Phân quyền & phạm vi:**
  - `planItems` 1–52 dòng; mỗi dòng `weekNumber` 1–52, không trùng trong lộ trình;
    `plannedContent` 1–1000 ký tự; `plannedSessions` 1–7. Sai → 400.
  - Đánh dấu hoàn thành: chỉ Gia sư của lộ trình, chỉ khi `Active` → khác thì 409 "Chỉ đánh dấu
    được kế hoạch của lộ trình đang học."; mục không thuộc lộ trình → 404 "Không tìm thấy mục kế
    hoạch.". Bấm lại cùng giá trị → 200, không đổi gì. Không ghi `audit_logs` (không phải chuyển
    trạng thái).
- **API dự kiến:** `planItems` trong `POST`/`PUT` của FR-15 ·
  `PUT /api/learning-roadmaps/{id}/plan-items/{itemId}/completion` `{ isDone }`.
- **Nghiệm thu:** AC-ROADMAP-01, AC-ROADMAP-06, AC-ROADMAP-07 · **Màn hình:** SCR-TUT-08,
  SCR-PAR-07.

---

## 12. Module VIOLATION — Báo cáo vi phạm và chế tài

### FR-30 — Gửi báo cáo vi phạm
- **Tác nhân:** Gia sư, Phụ huynh (gửi), Admin (xem — FR-31) · **Ưu tiên:** Cao
- **Mô tả:** Người dùng báo cáo bên còn lại của một phiếu ứng tuyển khi bị lừa, bỏ buổi, quấy rối,
  tranh chấp tiền, kèm minh chứng; bổ sung minh chứng khi Admin yêu cầu.
- **Luồng chính:**
  1. Từ phiếu ứng tuyển, hồ sơ ứng viên hoặc hội thoại, người dùng bấm "Báo cáo vi phạm" → chọn
     loại, viết mô tả, đính kèm tối đa 5 tệp → gửi.
  2. Server xác định người bị báo cáo là **bên còn lại** của phiếu, lưu báo cáo `Submitted`, báo
     `Violation` cho mọi Admin đang hoạt động (link `/admin/violations`), ghi `audit_logs`.
     Báo cáo loại `Fraud` nhắm vào gia sư tạo thêm cờ cảnh báo `FraudReport` (FR-29).
  3. Người báo cáo theo dõi báo cáo của mình. Admin yêu cầu bổ sung (FR-31) → báo cáo
     `NeedMoreEvidence`; người báo cáo gửi ghi chú bổ sung và tệp thêm → `Submitted`, Admin nhận
     `Violation`.
- **Quy tắc:** BR-03, BR-20, BR-22; §2.8 business-rules; D16, D17.
- **Phân quyền & phạm vi:**
  - Gửi: chỉ Gia sư, Phụ huynh (Admin → 403). `applicationId` phải là phiếu mà người gửi là một
    bên (gia sư của phiếu hoặc phụ huynh chủ tin), phiếu ở bất kỳ trạng thái nào; khác → 404
    "Không tìm thấy phiếu ứng tuyển.". `reporter_id`, `reported_user_id`, `status` do server đặt.
  - `category` thuộc `Fraud`, `NoShow`, `Harassment`, `Payment`, `Other`; `description` 20–2000
    ký tự sau khi bỏ khoảng trắng hai đầu; tệp 0–5, mỗi tệp ≤ 5 MB, JPG/PNG/PDF (BR-03) → sai thì
    400, không lưu báo cáo, không có tệp nào ở lại Storage.
  - Đã có báo cáo `Submitted`/`NeedMoreEvidence` của mình cho cùng phiếu → 409 "Bạn đã có báo cáo
    đang xử lý cho phiếu này.".
  - Không sửa, không xóa báo cáo đã gửi (`user-roles.md` §3). Người bị báo cáo không được thông báo
    khi có báo cáo mới; chỉ nhận kết quả khi `Resolved` (FR-31).
  - Bổ sung: chỉ người báo cáo, chỉ khi `NeedMoreEvidence` → khác thì 409 "Báo cáo không ở trạng
    thái cần bổ sung.". `note` bắt buộc 1–1000 ký tự; tệp thêm vào không làm tổng vượt 5 → vượt
    thì 409.
  - Xem: người báo cáo chỉ báo cáo của mình (404 nếu không); thấy loại, mô tả, tệp (URL ký 60 phút),
    trạng thái, lời yêu cầu bổ sung, ghi chú bổ sung, kết luận khi `Resolved`/`Dismissed`. Không
    thấy chế tài cụ thể áp cho bên kia.
- **API dự kiến:**
  - `POST /api/violation-reports` (multipart: `applicationId`, `category`, `description`, `files`
    0–5) → 201 `{ id, status }`.
  - `GET /api/violation-reports/mine?page=&pageSize=` (mới gửi trước; mỗi dòng `id`, `category`,
    `status`, `reportedUserName`, `createdAtUtc`, `updatedAtUtc`).
  - `GET /api/violation-reports/{id}` (người báo cáo: báo cáo của mình; Admin: mọi báo cáo — FR-31).
  - `POST /api/violation-reports/{id}/supplement` (multipart: `note`, `files` 0–5).
- **Nghiệm thu:** AC-VIOLATION-01 … AC-VIOLATION-05 · **Màn hình:** SCR-COM-04.

### FR-31 — Admin xử lý vi phạm, chế tài
- **Tác nhân:** Admin · **Ưu tiên:** Cao
- **Mô tả:** Admin tra cứu báo cáo cùng lịch sử liên quan, yêu cầu bổ sung, bác bỏ, hoặc kết luận
  vi phạm và áp chế tài theo bậc D23.
- **Luồng chính:**
  1. Admin xem danh sách báo cáo `Submitted` (gửi sớm nhất trước), mở một báo cáo: nội dung, minh
     chứng, hai bên (họ tên, vai trò, email, số điện thoại), tóm tắt phiếu và tin, tin nhắn của hội
     thoại gắn với phiếu (BR-SCOPE-06), lịch sử của người bị báo cáo: các báo cáo khác nhắm vào họ,
     số vi phạm `Resolved` trong 6 tháng, các chế tài đã áp.
  2. Admin chọn một trong ba:
     - **Yêu cầu bổ sung** kèm lời nhắn → `NeedMoreEvidence`; người báo cáo nhận `Violation`.
     - **Bác bỏ** kèm lý do → `Dismissed`; chỉ người báo cáo nhận `Violation`.
     - **Kết luận vi phạm** kèm kết luận và chế tài → `Resolved`; hai bên nhận `Violation`.
  3. Chế tài có hiệu lực ngay ở request kế tiếp của người bị xử lý.
  4. Kết luận `Resolved` tính lại điểm uy tín của người bị xử lý trong cùng transaction (FR-28).
- **Bậc chế tài** (D23, BR-21). `n` = số báo cáo `Resolved` nhắm vào người bị báo cáo trong 180
  ngày gần nhất, **tính cả báo cáo đang kết luận**:

  | `n` | Chế tài theo bậc | `account_sanctions` |
  | :-- | :-- | :-- |
  | 1 | Không chế tài, chỉ ghi nhận | không tạo dòng |
  | 2 | Cảnh cáo | `Warning` |
  | ≥ 3 | Khóa tính năng 30–90 ngày, Admin chọn số ngày | `FeatureLock`, `locked_until = now + số ngày` |
  | bất kỳ | Vi phạm nghiêm trọng: Admin chọn khóa vĩnh viễn thay cho bậc trên | `PermanentBan`; `users.is_active = false` |

  Khóa tính năng: Gia sư không tạo được phiếu ứng tuyển (FR-09 bước 3, BR-10); Phụ huynh không tạo
  được tin (FR-05). Cả hai → 403 "Tài khoản bị khóa tính năng đến dd/MM/yyyy.". Các chức năng khác
  vẫn dùng được. Khóa vĩnh viễn: mọi request sau đó 401 (D06).
- **Quy tắc:** BR-10, BR-21, BR-22; §2.8 business-rules; D23, D30; BR-SCOPE-04, BR-SCOPE-06.
- **Phân quyền & phạm vi:**
  - Chỉ Admin (403). Ba thao tác chỉ khi báo cáo `Submitted` → khác thì 409; hai Admin cùng lúc
    thì một người thành công.
  - Lời nhắn bổ sung, lý do bác bỏ, kết luận: bắt buộc 1–500 ký tự (400).
  - Kết luận: `sanctionType` phải đúng bậc ở bảng trên hoặc `PermanentBan`; sai → 400 "Chế tài
    không đúng bậc theo số vi phạm.". `FeatureLock` cần `lockDays` 30–90 (400); bậc khác không nhận
    `lockDays`. API chi tiết trả sẵn `suggestedSanction` để giao diện chọn đúng bậc.
  - Không xử lý báo cáo mà người bị báo cáo là Admin (không xảy ra vì Admin không là bên của phiếu).
  - Admin đọc tin nhắn chỉ qua báo cáo; hội thoại của phiếu chưa có thì danh sách rỗng.
  - Không có API gỡ chế tài trong MVP.
  - Link thông báo `Violation`: người báo cáo → `/<vai-trò>/reports`; người bị xử lý →
    `/<vai-trò>/notifications` (không có trang xem chế tài riêng).
  - `handled_by`, `resolved_at`, `created_by` của chế tài do server đặt; `audit_logs` ghi chuyển
    trạng thái báo cáo và việc tạo chế tài.
- **API dự kiến:**
  - `GET /api/violation-reports?status=&category=&page=&pageSize=` (mặc định `Submitted`, gửi sớm
    nhất trước; tab khác mới cập nhật trước).
  - `GET /api/violation-reports/{id}` (Admin: thêm `reporter`, `reportedUser`, `application`,
    `history { resolvedCountLast6Months, otherReports, sanctions }`, `suggestedSanction`).
  - `GET /api/violation-reports/{id}/messages?before=&beforeId=&limit=` (tin nhắn của hội thoại gắn
    với phiếu, cùng khuôn FR-14, có thêm `senderName`).
  - `POST /api/violation-reports/{id}/request-evidence` `{ message }` ·
    `POST .../{id}/dismiss` `{ reason }` ·
    `POST .../{id}/resolve` `{ resolution, sanctionType, lockDays? }` (`sanctionType`: `None`,
    `Warning`, `FeatureLock`, `PermanentBan`).
- **Nghiệm thu:** AC-VIOLATION-06 … AC-VIOLATION-10 · **Màn hình:** SCR-ADM-05.

---

## 13. Module SESSION — Buổi học, xác nhận và đổi lịch

Mọi buổi học gắn với một lộ trình `LearningRoadmap` (D18: `ClassSession` / `class_sessions`,
`RescheduleRequest` / `reschedule_requests`). Mọi chuyển trạng thái buổi học và phản hồi đổi lịch
là cập nhật có điều kiện (`api-conventions.md` §2.1) và ghi `audit_logs` khi có người dùng thao tác.

### FR-18 — Ghi nhận buổi học
- **Tác nhân:** Gia sư · **Ưu tiên:** Cao
- **Mô tả:** Hệ thống lên lịch các buổi học theo lộ trình `Active`, nhắc trước 24 giờ, và gia sư
  ghi nhận nội dung đã dạy, bài tập về nhà, mức độ tiếp thu và nhận xét sau mỗi buổi học.
- **Luồng chính:**
  1. **Lên lịch buổi học (`Scheduled`):**
     - Khi phụ huynh đồng ý lộ trình (`PendingParent → Active` ở FR-15, bổ sung ở S07-03), hệ
       thống tự sinh các buổi `Scheduled` cho **4 tuần đầu tiên** (28 ngày từ `max(startDate, hôm nay)`
       theo giờ Việt Nam, không vượt `endDate` nếu có) dựa theo `scheduleSlots` của lộ trình; có
       thể gọi thêm `POST /api/learning-roadmaps/{id}/sessions/generate` để sinh nối 4 tuần tiếp
       theo mà không tạo trùng khung giờ đã có.
     - Ngoài ra, gia sư có thể chủ động lên lịch một buổi sắp tới (buổi bù / lịch bổ sung) qua
       `POST /api/learning-roadmaps/{id}/sessions/schedule`.
     - Trước giờ học **24 giờ**, tác vụ định kỳ nhắc lịch học gửi thông báo `Session` cho cả hai
       bên (§16).
  2. **Ghi nhận buổi học (`Scheduled → PendingConfirm`, hoặc ghi nhận trực tiếp):**
     - Sau khi buổi `Scheduled` đã kết thúc (`scheduledEndAtUtc ≤ now`), gia sư ghi nhận nội dung
       đã dạy, bài tập về nhà, mức tiếp thu (1–5) và nhận xét → `Scheduled → PendingConfirm`, đặt
       `recorded_at = now`.
     - Với buổi học đã dạy nhưng chưa được lên lịch trước, gia sư ghi nhận trực tiếp qua
       `POST /api/learning-roadmaps/{id}/sessions` → tạo buổi mới ở `PendingConfirm`, `recorded_at
       = now`.
  3. Phụ huynh nhận thông báo `Session` (link `/parent/roadmaps/{roadmapId}?tab=sessions`) để xác
     nhận buổi học (FR-19).
- **Quy tắc:** BR-13, BR-14; §2.6 business-rules; D15, D18.
- **Phân quyền & phạm vi:**
  - Xem danh sách buổi học (`GET /api/learning-roadmaps/{id}/sessions`): Gia sư và Phụ huynh của
    lộ trình (Admin → 403; người ngoài → 404 "Không tìm thấy lộ trình.").
  - Lên lịch / sinh lịch / ghi nhận buổi học: chỉ Gia sư của lộ trình (Phụ huynh, Admin → 403;
    ngoài phạm vi → 404 "Không tìm thấy lộ trình." / "Không tìm thấy buổi học.").
  - Lộ trình không ở `Active` → 409 "Chỉ thao tác buổi học cho lộ trình đang học." (BR-13).
  - Lên lịch buổi sắp tới (`POST .../sessions/schedule`): `scheduledStartAtUtc > now`,
    `scheduledEndAtUtc > scheduledStartAtUtc`, ngày theo giờ Việt Nam `≥ roadmap.startDate` (và
    `≤ roadmap.endDate` nếu có) → sai thì 400. Trùng khung giờ với một buổi không `Cancelled` đã
    có của lộ trình → 409 "Khung giờ này trùng với một buổi học khác của lộ trình.".
  - Ghi nhận trực tiếp (`POST .../sessions`): `scheduledEndAtUtc > scheduledStartAtUtc`, ngày bắt
    đầu theo giờ Việt Nam `≥ roadmap.startDate`, `scheduledEndAtUtc ≤ now` (sai → 400 "Không thể
    ghi nhận buổi học ở tương lai.", BR-14). Trùng khung giờ với buổi không `Cancelled` → 409.
  - Ghi nhận buổi đã lên lịch (`POST /api/class-sessions/{id}/record`): buổi phải ở `Scheduled` →
    khác thì 409 "Chỉ ghi nhận được buổi học ở trạng thái Đã lên lịch."; nếu buổi chưa kết thúc
    (`scheduledEndAtUtc > now`) → 409 "Buổi học chưa kết thúc, chưa thể ghi nhận.".
  - Dữ liệu nội dung buổi học (sai → 400, `errors` từng trường):
    - `taughtContent`: bắt buộc, 5–2000 ký tự sau khi bỏ khoảng trắng hai đầu.
    - `homework`: không bắt buộc, ≤ 1000 ký tự sau khi bỏ khoảng trắng hai đầu.
    - `understandingLevel`: bắt buộc, số nguyên 1–5 (1 = Rất yếu … 5 = Rất tốt; BR-14).
    - `tutorNote`: không bắt buộc, ≤ 1000 ký tự sau khi bỏ khoảng trắng hai đầu.
  - `status`, `recorded_at`, `confirmed_at`, `reminder_sent_at` do server đặt (CC-04). Không có xóa
    buổi học (CC-05).
- **API dự kiến:**
  - `GET /api/learning-roadmaps/{id}/sessions?status=&page=&pageSize=` → `{ items, page, pageSize,
    totalCount }` (sắp `scheduledStartAtUtc` giảm dần; mỗi dòng `id`, `roadmapId`,
    `scheduledStartAtUtc`, `scheduledEndAtUtc`, `status`, `taughtContent`, `homework`,
    `understandingLevel`, `tutorNote`, `recordedAtUtc`, `confirmedAtUtc`, `disputeReason`,
    `canRecord`, `canConfirm`, `canDispute`, `canCancel`, `myRescheduleCount`,
    `rescheduleRequests[]`).
  - `POST /api/learning-roadmaps/{id}/sessions/generate` → 200 `{ createdCount }` ·
    `POST /api/learning-roadmaps/{id}/sessions/schedule` `{ scheduledStartAtUtc,
    scheduledEndAtUtc }` → 201 · `POST /api/learning-roadmaps/{id}/sessions` `{
    scheduledStartAtUtc, scheduledEndAtUtc, taughtContent, homework?, understandingLevel, tutorNote? }`
    → 201 · `POST /api/class-sessions/{id}/record` `{ taughtContent, homework?, understandingLevel,
    tutorNote? }` → 200.
- **Nghiệm thu:** AC-SESSION-01 … AC-SESSION-03, AC-SESSION-09, AC-SESSION-10 · **Màn hình:**
  SCR-TUT-07, SCR-TUT-08, SCR-PAR-06, SCR-PAR-07.

### FR-19 — Xác nhận và khiếu nại buổi học
- **Tác nhân:** Phụ huynh (xác nhận, khiếu nại), Hệ thống (tự xác nhận sau 48 giờ), Gia sư (hủy buổi
  đang khiếu nại) · **Ưu tiên:** Cao
- **Mô tả:** Phụ huynh xác nhận buổi học đã diễn ra để làm căn cứ tính học phí hoặc khiếu nại khi
  chưa khớp thực tế; quá 48 giờ hệ thống tự xác nhận.
- **Luồng chính:**
  1. Buổi học ở `PendingConfirm`: phụ huynh chọn **Xác nhận hoàn thành** → `PendingConfirm →
     Completed`, đặt `confirmed_at = now`, gửi `Session` cho gia sư. Chỉ buổi `Completed` mới
     được tính vào kỳ học phí (D27, NFR-03).
  2. Hoặc phụ huynh chọn **Khiếu nại** kèm lý do → `PendingConfirm → Disputed`, gửi `Session` cho
     gia sư để hai bên trao đổi qua chat (FR-14).
  3. Giải quyết buổi `Disputed`: hai bên thống nhất được thì phụ huynh xác nhận lại
     (`Disputed → Completed`); nếu buổi đó không hợp lệ / không diễn ra, gia sư hủy buổi
     (`Disputed → Cancelled`), hai bên có thể gửi báo cáo vi phạm (FR-30) nếu còn tranh chấp.
  4. Nếu sau **48 giờ** kể từ lúc ghi nhận (và không sớm hơn 48 giờ sau `scheduledEndAtUtc`, D27)
     mà buổi vẫn ở `PendingConfirm`, tác vụ định kỳ tự chuyển `PendingConfirm → Completed` (§16).
- **Quy tắc:** §2.6 business-rules; BR-SCOPE-02, BR-SCOPE-03; D15, D27; NFR-03.
- **Phân quyền & phạm vi:**
  - Xác nhận (`confirm`), khiếu nại (`dispute`): chỉ Phụ huynh của lộ trình (Gia sư, Admin → 403;
    người ngoài → 404 "Không tìm thấy buổi học.").
  - Xác nhận: buổi phải ở `PendingConfirm` hoặc `Disputed` → khác thì 409 "Chỉ xác nhận được buổi
    học đang chờ xác nhận hoặc đang khiếu nại.". Khi xác nhận lại từ `Disputed`, xóa
    `dispute_reason`.
  - Khiếu nại: buổi phải ở `PendingConfirm` → khác thì 409 "Chỉ khiếu nại được buổi học đang chờ
    xác nhận.". `reason` bắt buộc, 1–500 ký tự sau khi bỏ khoảng trắng hai đầu (sai → 400).
  - Hủy buổi khiếu nại (`cancel`): chỉ Gia sư của lộ trình, chỉ khi buổi ở `Disputed` → khác thì
    409 "Chỉ hủy được buổi học đang khiếu nại.". Không hủy được buổi đã `Completed`.
  - `confirmed_at` do server đặt (CC-04); ghi `audit_logs` cho mọi chuyển trạng thái do người dùng
    thực hiện.
  - Thông báo `Session`: xác nhận, khiếu nại → gửi Gia sư (link `/tutor/roadmaps/{roadmapId}?tab=sessions`);
    hủy buổi khiếu nại → gửi Phụ huynh (link `/parent/roadmaps/{roadmapId}?tab=sessions`).
- **API dự kiến:**
  - `POST /api/class-sessions/{id}/confirm` → 200 `{ id, status, confirmedAtUtc }` ·
    `POST /api/class-sessions/{id}/dispute` `{ reason }` → 200 `{ id, status, disputeReason }` ·
    `POST /api/class-sessions/{id}/cancel` → 200 `{ id, status }`.
- **Nghiệm thu:** AC-SESSION-04 … AC-SESSION-06, AC-SESSION-10 · **Màn hình:** SCR-TUT-08,
  SCR-PAR-06, SCR-PAR-07.

### FR-20 — Đổi lịch buổi học
- **Tác nhân:** Gia sư, Phụ huynh · **Ưu tiên:** Cao
- **Mô tả:** Trước giờ học ít nhất 2 giờ, mỗi bên được đề nghị đổi lịch tối đa 1 lần cho một buổi;
  bên còn lại chấp nhận hoặc từ chối; nếu một bên cần đổi lần thứ hai thì buổi học bị hủy.
- **Luồng chính:**
  1. Trên buổi `Scheduled` của lộ trình `Active`, một bên gửi đề nghị đổi lịch gồm giờ bắt đầu mới,
     giờ kết thúc mới và lý do → tạo `RescheduleRequest` ở `Pending`, gửi `Session` cho bên còn lại.
  2. Bên còn lại phản hồi:
     - **Chấp nhận:** đề nghị `Pending → Accepted`, cập nhật `scheduled_start_at`,
       `scheduled_end_at` của buổi theo giờ mới, xóa `reminder_sent_at = null` để nhắc lại trước
       24 giờ theo lịch mới; gửi `Session` cho người đề nghị.
     - **Từ chối:** đề nghị `Pending → Rejected`, giữ nguyên giờ học cũ; gửi `Session` cho người
       đề nghị.
  3. **Đổi lần thứ hai (D22):** bên đã từng gửi 1 đề nghị (đã `Accepted` hoặc `Rejected`) nếu tiếp
     tục gửi đề nghị đổi lịch cho chính buổi đó (khi vẫn còn ≥ 2 giờ trước giờ học), hệ thống không
     tạo `RescheduleRequest` thứ hai mà chuyển thẳng buổi học `Scheduled → Cancelled` và báo cho bên
     còn lại để hai bên tự sắp xếp lại.
- **Quy tắc:** BR-15; §2.6 business-rules; D22; NFR-03.
- **Phân quyền & phạm vi:**
  - Gửi đề nghị và phản hồi: chỉ Gia sư hoặc Phụ huynh của lộ trình (Admin → 403; ngoài phạm vi →
    404 "Không tìm thấy buổi học." / "Không tìm thấy đề nghị đổi lịch.").
  - Kiểm tra khi gửi đề nghị (`POST /api/class-sessions/{id}/reschedule-requests`), theo thứ tự:
    1. Validation body (400): `proposedStartAtUtc > now`, `proposedEndAtUtc > proposedStartAtUtc`,
       ngày đề xuất theo giờ Việt Nam `≥ roadmap.startDate` (và `≤ roadmap.endDate` nếu có),
       `reason` bắt buộc 1–500 ký tự sau khi bỏ khoảng trắng hai đầu.
    2. Lộ trình phải `Active` và buổi phải `Scheduled` → khác thì 409 "Chỉ đổi lịch được buổi học
       Đã lên lịch của lộ trình đang học.".
    3. Buổi không được đang có đề nghị `Pending` nào → có thì 409 "Buổi học đang có đề nghị đổi
       lịch chờ phản hồi.".
    4. Phải gửi trước `scheduledStartAtUtc` ít nhất 2 giờ (`scheduledStartAtUtc - now < 2 giờ` →
       409 "Chỉ đề nghị đổi lịch trước giờ học ít nhất 2 giờ.", BR-15).
    5. Khung giờ đề xuất không trùng buổi không `Cancelled` khác của lộ trình (trừ chính buổi này)
       → trùng thì 409 "Khung giờ đề xuất trùng với một buổi học khác của lộ trình.".
    6. Trong transaction khóa dòng `class_sessions` (`SELECT … FOR UPDATE`): chưa có đề nghị của
       người gọi → tạo `RescheduleRequest` `Pending` (201); đã có 1 đề nghị trước đó → chuyển buổi
       `Scheduled → Cancelled`, ghi `audit_logs`, gửi thông báo `Session` cho bên còn lại (200).
  - Phản hồi đề nghị (`accept` / `reject`):
    - Người tự gửi đề nghị **không** được tự phản hồi → 403 "Chỉ bên còn lại mới có quyền phản hồi
      đề nghị đổi lịch.".
    - Đề nghị phải `Pending` và buổi vẫn `Scheduled` → khác thì 409 "Đề nghị đổi lịch đã được xử
      lý trước đó.". Khi `accept`, kiểm tra lại khung giờ đề xuất còn ở tương lai và không trùng
      buổi khác → trùng thì 409.
    - Cập nhật có điều kiện + ghi `audit_logs`; thông báo `Session` cho người đề nghị.
- **API dự kiến:**
  - `POST /api/class-sessions/{id}/reschedule-requests` `{ proposedStartAtUtc, proposedEndAtUtc,
    reason }` → 201 `{ outcome: "Pending", sessionStatus: "Scheduled", request }` hoặc 200 `{
    outcome: "SessionCancelled", sessionStatus: "Cancelled", request: null }`.
  - `POST /api/reschedule-requests/{id}/accept` → 200 `{ id, status: "Accepted", sessionStatus,
    scheduledStartAtUtc, scheduledEndAtUtc }` ·
    `POST /api/reschedule-requests/{id}/reject` → 200 `{ id, status: "Rejected", sessionStatus }`.
- **Nghiệm thu:** AC-SESSION-07, AC-SESSION-08, AC-SESSION-10 · **Màn hình:** SCR-TUT-08,
  SCR-PAR-07.

---

## 14. Module PROGRESS — Kiểm tra, báo cáo tiến độ và cảnh báo

### FR-21 — Bài kiểm tra và nhập điểm
- **Tác nhân:** Gia sư (tạo, sửa, xem), Phụ huynh (xem) · **Ưu tiên:** Cao
- **Mô tả:** Gia sư tạo bản ghi bài kiểm tra ngắn và nhập điểm theo thang 0–10 để hai bên theo dõi
  tiến bộ điểm số của học sinh so với mục tiêu.
- **Luồng chính:**
  1. Trên chi tiết lộ trình `Active`, gia sư nhập tên bài kiểm tra, ngày kiểm tra, điểm đạt được,
     điểm mục tiêu (tùy chọn) và nhận xét → hệ thống lưu `Assessment`.
  2. Gia sư có thể chỉnh sửa bài kiểm tra đã nhập khi lộ trình còn `Active`.
  3. Gia sư và phụ huynh xem danh sách bài kiểm tra sắp theo ngày kiểm tra tăng dần kèm biểu đồ
     so sánh điểm thực tế với điểm mục tiêu trên màn hình chi tiết lộ trình.
- **Quy tắc:** BR-16; D18; CC-05.
- **Phân quyền & phạm vi:**
  - Xem danh sách (`GET /api/learning-roadmaps/{id}/assessments`): Gia sư và Phụ huynh của lộ
    trình (Admin → 403; ngoài phạm vi → 404 "Không tìm thấy lộ trình.").
  - Tạo (`POST`), sửa (`PUT`): chỉ Gia sư của lộ trình (Phụ huynh, Admin → 403; ngoài phạm vi →
    404 "Không tìm thấy lộ trình." / "Không tìm thấy bài kiểm tra.").
  - Lộ trình phải `Active` khi tạo hoặc sửa → khác thì 409 "Chỉ nhập điểm kiểm tra cho lộ trình
    đang học.".
  - Validation (sai → 400, `errors` từng trường):
    - `title`: bắt buộc, 2–150 ký tự sau khi bỏ khoảng trắng hai đầu.
    - `testDate`: bắt buộc `yyyy-MM-dd`, từ `roadmap.startDate` đến `hôm nay` theo giờ Việt Nam
      (không nhập bài kiểm tra ở tương lai hoặc trước ngày bắt đầu lộ trình).
    - `score`: bắt buộc, số `0 ≤ score ≤ 10`, tối đa **2 chữ số thập phân** (BR-16).
    - `targetScore`: không bắt buộc; có thì `0 ≤ targetScore ≤ 10`, tối đa 2 chữ số thập phân.
    - `note`: không bắt buộc, ≤ 500 ký tự sau khi bỏ khoảng trắng hai đầu.
  - Không có thao tác xóa bài kiểm tra (CC-05).
- **API dự kiến:**
  - `GET /api/learning-roadmaps/{id}/assessments` → `{ items: [{ id, roadmapId, title, testDate,
    score, targetScore, note, createdAtUtc, updatedAtUtc }], summary: { count, averageScore,
    latestScore, latestTargetScore } }` (sắp `testDate` tăng dần, rồi `createdAtUtc` tăng dần).
  - `POST /api/learning-roadmaps/{id}/assessments` `{ title, testDate, score, targetScore?, note? }`
    → 201 · `PUT /api/assessments/{id}` `{ title, testDate, score, targetScore?, note? }` → 200.
- **Nghiệm thu:** AC-PROGRESS-01 … AC-PROGRESS-03 · **Màn hình:** SCR-TUT-08, SCR-PAR-07.

### FR-22 — Tổng hợp báo cáo tiến độ
- **Tác nhân:** Hệ thống (tự động hằng tuần), Gia sư (tạo thêm theo khoảng ngày), Phụ huynh (xem)
  · **Ưu tiên:** Trung bình
- **Mô tả:** Hệ thống tự tổng hợp báo cáo tiến độ vào Chủ nhật hằng tuần cho mỗi lộ trình đang học;
  gia sư có thể tạo thêm báo cáo theo khoảng ngày tùy chọn và kèm nhận xét gửi phụ huynh.
- **Luồng chính:**
  1. **Tự động hằng tuần (D15, D35):** vào Chủ nhật hằng tuần, worker tổng hợp báo cáo cho tuần
     từ Thứ Hai (`period_start`) đến Chủ nhật (`period_end`) của mọi lộ trình `Active` có
     `start_date ≤ period_end`, lưu `ProgressReport` (`is_auto = true`) và gửi thông báo
     `Progress` cho phụ huynh.
  2. **Gia sư tạo theo khoảng ngày tùy chọn:** gia sư chọn `periodStart`, `periodEnd` và nhập nhận
     xét (tùy chọn) → server tự tính toàn bộ số liệu, lưu `ProgressReport` (`is_auto = false`) và
     gửi thông báo `Progress` cho phụ huynh.
  3. Gia sư và phụ huynh xem lịch sử báo cáo tiến độ của lộ trình. Không có xuất PDF trong MVP
     (D17).
- **Quy tắc:** D15, D17 (bỏ xuất PDF SSD-43), D18, D35; CC-04; NFR-03.
- **Công thức server tự tính cho `[periodStart, periodEnd]` (CC-04, không nhận từ client):**
  - `sessionsCompleted`: số buổi `ClassSession` của lộ trình ở trạng thái `Completed` có ngày bắt
    đầu (`scheduled_start_at` theo giờ Việt Nam) thuộc `[periodStart, periodEnd]`.
  - `planCompletionPercent`: `(số mục RoadmapPlanItem có is_done = true / tổng số mục
    RoadmapPlanItem của lộ trình) × 100`, làm tròn 1 chữ số thập phân.
  - `averageScore`: trung bình `score` của các `Assessment` thuộc lộ trình có `test_date` thuộc
    `[periodStart, periodEnd]` (làm tròn 2 chữ số thập phân); không có bài kiểm tra nào trong
    khoảng ngày thì `null`.
  - `isBehindSchedule`: `true` nếu lộ trình đang bị lệch tiến độ theo điều kiện FR-23 tại thời
    điểm tổng hợp, ngược lại `false`.
- **Phân quyền & phạm vi:**
  - Xem (`GET /api/learning-roadmaps/{id}/progress-reports`): Gia sư và Phụ huynh của lộ trình
    (Admin → 403; ngoài phạm vi → 404 "Không tìm thấy lộ trình.").
  - Tạo tay (`POST`): chỉ Gia sư của lộ trình (Phụ huynh, Admin → 403); lộ trình phải `Active` →
    khác thì 409 "Chỉ tạo báo cáo tiến độ cho lộ trình đang học.".
  - Validation (400): `periodStart` và `periodEnd` dạng `yyyy-MM-dd`, `roadmap.startDate ≤
    periodStart ≤ periodEnd ≤ hôm nay` (giờ Việt Nam); `tutorComment` không bắt buộc, ≤ 1000 ký
    tự sau khi bỏ khoảng trắng hai đầu.
  - Báo cáo tuần tự động: chống tạo trùng bằng unique index `(roadmap_id, period_start,
    period_end) WHERE is_auto` (NFR-03).
  - Thông báo `Progress`: gửi cho Phụ huynh với link `/parent/roadmaps/{roadmapId}?tab=progress`.
- **API dự kiến:**
  - `GET /api/learning-roadmaps/{id}/progress-reports?page=&pageSize=` → `{ items: [{ id,
    roadmapId, periodStart, periodEnd, sessionsCompleted, planCompletionPercent, averageScore,
    isBehindSchedule, tutorComment, isAuto, generatedAtUtc }], page, pageSize, totalCount,
    scheduleStatus: { isBehindSchedule, overdueWeeks, lagWeeks } }` (sắp `periodEnd` giảm dần,
    rồi `generatedAtUtc` giảm dần).
  - `POST /api/learning-roadmaps/{id}/progress-reports` `{ periodStart, periodEnd, tutorComment? }`
    → 201.
- **Nghiệm thu:** AC-PROGRESS-04 … AC-PROGRESS-06 · **Màn hình:** SCR-TUT-08, SCR-PAR-07.

### FR-23 — Cảnh báo lệch tiến độ
- **Tác nhân:** Hệ thống (worker định kỳ) · **Ưu tiên:** Trung bình
- **Mô tả:** Hệ thống phát hiện các mục kế hoạch tuần đã quá hạn từ 2 tuần trở lên nhưng chưa được
  đánh dấu hoàn thành và gửi cảnh báo cho cả gia sư và phụ huynh.
- **Điều kiện lệch tiến độ (D35):**
  - Với lộ trình `Active`, tuần thứ `k` (`week_number`) kết thúc vào ngày `start_date + k × 7 − 1`.
  - Mục `RoadmapPlanItem` có `is_done = false` được coi là **lệch ≥ 2 tuần** khi ngày hiện tại
    theo giờ Việt Nam `today_vn ≥ start_date + (k × 7 + 14)` (tức đã trôi qua trọn 14 ngày sau
    khi tuần thứ `k` kết thúc).
  - `lagWeeks`: số tuần chậm lớn nhất trong các mục chưa hoàn thành (`floor((today_vn −
    week_end) / 7)`), `0` nếu chưa mục nào quá ≥ 2 tuần.
- **Luồng chính:**
  1. Tác vụ định kỳ (§16) quét các lộ trình `Active` có mục `RoadmapPlanItem` thỏa `is_done = false`,
     `behind_alerted_at IS NULL` và điều kiện quá ≥ 2 tuần ở trên.
  2. Với mỗi lộ trình có ít nhất một mục mới vượt ngưỡng: đặt `behind_alerted_at = now` cho các mục
     quá hạn đó và gửi **một** thông báo `Progress` cho Gia sư (link
     `/tutor/roadmaps/{roadmapId}?tab=progress`) và **một** thông báo `Progress` cho Phụ huynh
     (link `/parent/roadmaps/{roadmapId}?tab=progress`), nêu rõ các tuần đang chậm.
  3. Trên giao diện chi tiết lộ trình, trường `scheduleStatus` trong API báo cáo tiến độ tính trực
     tiếp từ `planItems` để hiển thị dải cảnh báo ngay cả trước khi tác vụ tuần chạy.
- **Quy tắc:** D15, D35; §4 business-rules.
- **Phân quyền & phạm vi:** Chỉ do hệ thống quét và tính (không có API kích hoạt cảnh báo riêng từ
  client); mỗi mục kế hoạch quá hạn chỉ kích hoạt cảnh báo một lần (`behind_alerted_at`).
- **API dự kiến:** Trường `scheduleStatus { isBehindSchedule, overdueWeeks, lagWeeks }` trong
  `GET /api/learning-roadmaps/{id}/progress-reports` và `isBehindSchedule` trên từng báo cáo.
- **Nghiệm thu:** AC-PROGRESS-07 · **Màn hình:** SCR-TUT-08, SCR-PAR-07.

---

## 15. Module TUITION — Học phí và thanh toán

Học phí áp dụng mô hình **trả sau theo tháng** (D28). Không có cổng thanh toán trực tuyến trong MVP
(D14) và phần hoàn học phí trả trước không áp dụng (CR D28).

### FR-24 — Tổng hợp kỳ học phí theo tháng
- **Tác nhân:** Hệ thống (tự động ngày 1 hằng tháng), Phụ huynh & Gia sư (xem) · **Ưu tiên:** Cao
- **Mô tả:** Vào ngày 1 hằng tháng, hệ thống tổng hợp các buổi học đã hoàn thành của tháng trước
  cho từng lộ trình để tạo một kỳ học phí với hạn thanh toán là ngày 7.
- **Luồng chính:**
  1. Từ ngày 1 của tháng mới (theo giờ Việt Nam), tác vụ định kỳ tổng hợp cho tháng liền trước
     (`period_month` = ngày 1 của tháng trước, ví dụ ngày 01/12/2026 tổng hợp kỳ `2026-11-01`).
  2. Với mỗi lộ trình (`Active` hoặc `Ended`) chưa có kỳ học phí cho `period_month`: đếm
     `session_count` = số buổi `ClassSession` thuộc lộ trình có `status = 'Completed'` và
     `scheduled_start_at` (theo giờ Việt Nam) nằm trong tháng đó.
  3. Nếu `session_count ≥ 1`: tạo `TuitionInvoice` với `amount = session_count ×
     roadmap.fee_per_session`, `due_date` = ngày 7 của tháng hiện tại (`2026-12-07`), `status =
     'Unpaid'`; gửi thông báo `Tuition` cho Phụ huynh (`/parent/payments`) và Gia sư
     (`/tutor/tuition`). Nếu `session_count = 0` thì không tạo kỳ.
  4. Phụ huynh và gia sư xem danh sách và chi tiết từng kỳ học phí kèm danh sách buổi `Completed`
     được tính công trong kỳ.
- **Quy tắc:** BR-17; §2.7 business-rules; D15, D27, D28; NFR-03.
- **Phân quyền & phạm vi:**
  - Xem danh sách (`GET /api/tuition-invoices/mine`), chi tiết (`GET /api/tuition-invoices/{id}`):
    chỉ Phụ huynh và Gia sư của lộ trình (Admin → 403, Admin chỉ xem số liệu tổng hợp ở FR-33;
    kỳ của người khác → 404 "Không tìm thấy kỳ học phí.").
  - Không có API client tự tạo hay sửa số tiền kỳ học phí (CC-04).
  - Ràng buộc `unique (roadmap_id, period_month)` bảo đảm chạy lại tác vụ không tạo kỳ trùng
    (NFR-03).
- **API dự kiến:**
  - `GET /api/tuition-invoices/mine?status=&roadmapId=&page=&pageSize=` → `{ items: [{ id,
    roadmapId, periodMonth, sessionCount, feePerSession, amount, dueDate, status, studentName,
    subjectName, counterpart: { fullName }, payment: { id, amount, method, transactionCode,
    paidAtUtc, confirmedByTutorAtUtc } | null, createdAtUtc }], page, pageSize, totalCount }` (sắp
    `periodMonth` giảm dần, `createdAtUtc` giảm dần; lọc `status` thuộc `Unpaid`, `Overdue`, `Paid`,
    sai → 400).
  - `GET /api/tuition-invoices/{id}` → trả thông tin như trên kèm `completedSessions: [{ id,
    scheduledStartAtUtc, scheduledEndAtUtc, taughtContent, confirmedAtUtc }]`.
- **Nghiệm thu:** AC-TUITION-01, AC-TUITION-02, AC-TUITION-07 · **Màn hình:** SCR-TUT-09,
  SCR-PAR-08.

### FR-25 — Ghi nhận và xác nhận thanh toán học phí
- **Tác nhân:** Phụ huynh (ghi nhận thanh toán), Gia sư (xác nhận đã nhận tiền) · **Ưu tiên:** Cao
- **Mô tả:** Phụ huynh ghi nhận đã thanh toán kỳ học phí bằng tiền mặt hoặc chuyển khoản kèm mã
  giao dịch; gia sư đối chiếu và xác nhận đã nhận tiền.
- **Luồng chính:**
  1. Phụ huynh chọn một kỳ học phí `Unpaid` hoặc `Overdue`, chọn phương thức thanh toán (`Cash`
     hoặc `BankTransfer` kèm mã giao dịch) rồi gửi → server kiểm khóa dòng kỳ học phí, tạo bản ghi
     `Payment` (`amount = invoice.amount`, `paid_at = now`), chuyển kỳ sang `Paid`, ghi
     `audit_logs`, gửi thông báo `Tuition` cho gia sư (`/tutor/tuition`).
  2. Gia sư kiểm tra thực tế và bấm **Xác nhận đã nhận tiền** → đặt `confirmed_by_tutor_at =
     now`, ghi `audit_logs`, gửi thông báo `Tuition` cho phụ huynh (`/parent/payments`).
  3. Nếu phụ huynh ghi nhận sai hoặc chưa chuyển tiền thật, gia sư không xác nhận và trao đổi qua
     chat (FR-14) hoặc gửi báo cáo vi phạm loại `Payment` (FR-30).
- **Quy tắc:** BR-18, BR-22; §2.7 business-rules; D14; CC-04, CC-05; NFR-03.
- **Phân quyền & phạm vi:**
  - Ghi nhận thanh toán (`POST /api/tuition-invoices/{id}/payments`): chỉ Phụ huynh của lộ trình
    (Gia sư, Admin → 403; ngoài phạm vi → 404 "Không tìm thấy kỳ học phí.").
    - Validation (400): `method` phải là `Cash` hoặc `BankTransfer`; nếu `BankTransfer` thì
      `transactionCode` bắt buộc 1–100 ký tự sau khi bỏ khoảng trắng hai đầu; nếu `Cash` thì
      `transactionCode` không bắt buộc (≤ 100 ký tự). Server bỏ qua mọi `amount` hoặc `paidAt`
      client gửi (CC-04).
    - Kỳ đã `Paid` (hoặc đã có `Payment`) → 409 "Kỳ học phí này đã được ghi nhận thanh toán."
      (BR-18). Khóa dòng `tuition_invoices` (`SELECT … FOR UPDATE`) + `unique (invoice_id)` để hai
      request đồng thời chỉ một request thành công 201, request kia 409 (NFR-03).
  - Xác nhận đã nhận (`POST /api/tuition-invoices/{id}/confirm-payment`): chỉ Gia sư của lộ trình
    (Phụ huynh, Admin → 403; ngoài phạm vi → 404 "Không tìm thấy kỳ học phí.").
    - Kỳ chưa có giao dịch thanh toán → 409 "Kỳ học phí chưa có ghi nhận thanh toán từ phụ huynh.".
    - Giao dịch đã xác nhận trước đó (`confirmed_by_tutor_at` không rỗng) → 409 "Giao dịch này đã
      được xác nhận nhận tiền trước đó.".
  - Không ai được sửa hay xóa bản ghi `Payment` đã tạo (`user-roles.md` §3, CC-05).
- **API dự kiến:**
  - `POST /api/tuition-invoices/{id}/payments` `{ method, transactionCode? }` → 201 `{ id,
    invoiceId, amount, method, transactionCode, paidAtUtc, confirmedByTutorAtUtc: null }`.
  - `POST /api/tuition-invoices/{id}/confirm-payment` → 200 `{ id, invoiceId,
    confirmedByTutorAtUtc }`.
- **Nghiệm thu:** AC-TUITION-03 … AC-TUITION-05, AC-TUITION-07 · **Màn hình:** SCR-TUT-09,
  SCR-PAR-08.

### FR-26 — Nhắc học phí quá hạn (CR bỏ hoàn học phí trả trước)
- **Tác nhân:** Hệ thống (worker định kỳ) · **Ưu tiên:** Cao
- **Mô tả:** Quá ngày hạn thanh toán (ngày 7 tháng sau) mà kỳ học phí vẫn chưa thanh toán thì hệ
  thống chuyển kỳ sang `Overdue` và gửi thông báo nhắc cho hai bên; không có hoàn học phí trả
  trước vì nền tảng dùng mô hình trả sau (D28).
- **Luồng chính:**
  1. Tác vụ định kỳ (§16) kiểm tra các kỳ học phí ở trạng thái `Unpaid` có `due_date < today_vn`
     (tức từ 00:00 ngày 8 tháng sau trở đi theo giờ Việt Nam).
  2. Cập nhật có điều kiện `Unpaid → Overdue` và gửi thông báo `Tuition` cho cả Phụ huynh
     (`/parent/payments`) và Gia sư (`/tutor/tuition`).
  3. Phụ huynh vẫn ghi nhận thanh toán được cho kỳ `Overdue` (`Overdue → Paid`, FR-25).
- **Quy tắc:** §2.7 business-rules; D15, D28 (CR không hoàn học phí).
- **Phân quyền & phạm vi:** Chỉ hệ thống chuyển `Unpaid → Overdue`; mỗi kỳ quá hạn chỉ chuyển
  trạng thái và gửi nhắc một lần.
- **API dự kiến:** Không có API riêng; nằm trong worker định kỳ (§16) và hiển thị qua trường
  `status = "Overdue"` của FR-24.
- **Nghiệm thu:** AC-TUITION-06 · **Màn hình:** SCR-TUT-09, SCR-PAR-08.

---

## 16. Tác vụ định kỳ (D15)

Các tác vụ nền chạy trong tiến trình worker Python riêng (`backend/app/worker/`), tách khỏi các
worker HTTP của FastAPI để không chạy lặp trên nhiều web worker (D15).

### 16.1 Cơ chế thực thi và chống lặp
- **Chế độ chạy:** `python -m app.worker` (vòng lặp kiểm tra mỗi 60 giây các `PeriodicJob` đến
  chu kỳ) hoặc `python -m app.worker --once` (chạy một lượt toàn bộ các job đã đăng ký rồi thoát,
  phù hợp scheduler ngoài gọi mỗi giờ).
- **Cô lập lỗi:** mỗi job mở một database session riêng; một job gặp lỗi sẽ `rollback` và ghi log,
  không làm gián đoạn các job còn lại trong cùng lượt chạy.
- **Chống chạy trùng và idempotency (NFR-03):** vì scheduler hoặc `--once` có thể gọi lại bất kỳ
  lúc nào, mọi job **không** dựa vào bộ đếm thời gian trong bộ nhớ để tránh gửi lặp mà phải dùng
  khóa dòng (`SELECT … FOR UPDATE SKIP LOCKED`), cập nhật có điều kiện, dấu mốc thời gian hoặc
  ràng buộc `UNIQUE` trong database. Mọi mốc ngày (Chủ nhật, ngày 1, ngày 8) tính theo múi giờ
  `Asia/Ho_Chi_Minh`.
- **Thông báo và nhật ký:** tác vụ nền hệ thống không có `users.id` người thao tác nên không ghi
  `audit_logs` (vốn bắt buộc `actor_id` FK `users.id`), mà ghi dấu vết trực tiếp qua cột mốc thời
  gian/trạng thái trên bảng nghiệp vụ và gọi `NotificationService` (kèm `IEmailSender` theo D13).

### 16.2 Danh mục tác vụ định kỳ

| Mã tác vụ (`PeriodicJob.name`) | Nguồn | Chu kỳ kiểm | Điều kiện chọn bản ghi | Hành động & chống lặp | Trạng thái |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `request-expiry-reminder` | FR-35, D33 | Mỗi giờ (3600s) | `tutor_requests.status = 'Recruiting'`, `expires_at ≤ now`, `expiry_reminded_at IS NULL` | Đặt `expiry_reminded_at = now`; gửi `RequestExpiry` cho phụ huynh (`/parent/jobs?status=Recruiting`) | Đã có (S04-01/02) |
| `session-upcoming-reminder` | FR-18, D15 | Mỗi giờ (3600s) | `class_sessions.status = 'Scheduled'`, lộ trình `Active`, `now < scheduled_start_at ≤ now + 24h`, `reminder_sent_at IS NULL` | Đặt `reminder_sent_at = now`; gửi `Session` cho Gia sư và Phụ huynh. Chấp nhận đổi lịch (FR-20) xóa `reminder_sent_at = null` để nhắc lại theo giờ mới | S08-02 |
| `session-auto-confirm` | FR-19, D27 | Mỗi giờ (3600s) | `class_sessions.status = 'PendingConfirm'`, `GREATEST(scheduled_end_at, recorded_at) + 48h ≤ now` | Cập nhật có điều kiện `PendingConfirm → Completed`, đặt `confirmed_at = now`; gửi `Session` cho hai bên | S08-02 |
| `weekly-progress-report` | FR-22, D35 | Mỗi giờ (3600s) | Lộ trình `Active`, `start_date ≤ period_end` với tuần `[Thứ Hai, Chủ nhật]` gần nhất đã đóng (từ 20:00 Chủ nhật giờ VN trở đi), chưa có báo cáo `is_auto = true` cho `(roadmap_id, period_start, period_end)` | Tổng hợp và chèn `progress_reports` (`is_auto = true`), gửi `Progress` cho phụ huynh. Chống trùng bằng `ux_progress_reports_auto_period` | S08-01 |
| `progress-behind-alert` | FR-23, D35 | Mỗi giờ (3600s) | Lộ trình `Active`, có `RoadmapPlanItem` với `is_done = false`, `behind_alerted_at IS NULL` và `today_vn ≥ start_date + (week_number × 7 + 14) ngày` | Đặt `behind_alerted_at = now` cho các mục quá hạn của lộ trình; gửi một thông báo `Progress` cho Gia sư và một cho Phụ huynh | S08-01 |
| `tuition-monthly-invoice` | FR-24, BR-17 | Mỗi giờ (3600s) | Từ ngày 1 hằng tháng (giờ VN): lộ trình có `session_count ≥ 1` buổi `Completed` với `scheduled_start_at` (giờ VN) thuộc tháng liền trước và chưa có dòng `tuition_invoices` cho `(roadmap_id, period_month)` | Tạo `tuition_invoices` (`Unpaid`, `due_date` = ngày 7 tháng hiện tại, `amount = session_count × fee_per_session`); gửi `Tuition` cho hai bên. Chống trùng bằng `unique (roadmap_id, period_month)` | S08-03 |
| `tuition-overdue-reminder` | FR-26, D28 | Mỗi giờ (3600s) | `tuition_invoices.status = 'Unpaid'` và `due_date < today_vn` (từ ngày 8 tháng sau giờ VN) | Cập nhật có điều kiện `Unpaid → Overdue`; gửi `Tuition` cho Phụ huynh và Gia sư. Chỉ nhắc một lần vì trạng thái đã rời `Unpaid` | S08-02 |
| `reputation-score-recalculation` | FR-28, D30 | Mỗi 24 giờ (86400s) | Mọi gia sư và phụ huynh có ít nhất một lộ trình; chạy từ 02:00 giờ VN, mỗi ngày một lần (lưu mốc lượt chạy gần nhất) | Tính lại `reputation_score` theo công thức FR-28 (D30). Chạy lại trong ngày cho kết quả giống nhau nên không cần chống trùng; không gửi thông báo | S09-01 |

- **Nghiệm thu:** AC-REQUEST-11, AC-SESSION-05, AC-SESSION-09, AC-PROGRESS-06, AC-PROGRESS-07,
  AC-TUITION-01, AC-TUITION-06, AC-REVIEW-06, AC-WORKER-01, AC-WORKER-02.

---

## 17. Module REVIEW — Đánh giá, điểm uy tín, gắn cờ

Đánh giá gắn với **một lộ trình**: gia sư và phụ huynh của lộ trình đánh giá lẫn nhau. Điểm uy tín
tính từ đánh giá, tỷ lệ buổi hoàn thành và số lần bị xử lý vi phạm (D30). Cờ cảnh báo chỉ đưa gia
sư vào danh sách cho Admin xem xét, không tự khóa tài khoản (D31).

### FR-27 — Đánh giá hai chiều và phản hồi
- **Tác nhân:** Gia sư, Phụ huynh · **Ưu tiên:** Cao
- **Mô tả:** Khi lộ trình đã có ít nhất một buổi học hoàn thành, mỗi bên đánh giá bên còn lại bằng
  1–5 sao kèm nhận xét; người được đánh giá phản hồi một lần.
- **Luồng chính:**
  1. Ở chi tiết lộ trình (SCR-TUT-08, SCR-PAR-07), người dùng mở khối "Đánh giá". Server trả đánh
     giá mình đã viết, đánh giá bên kia viết cho mình và cờ `canReview`.
  2. `canReview = true` khi: lộ trình `Active` hoặc `Ended`, có ≥ 1 buổi `Completed`, mình chưa
     đánh giá lộ trình này. Người dùng chọn số sao, viết nhận xét (không bắt buộc) → gửi.
  3. Server lưu `reviews` (`reviewer_id` = người gửi, `reviewee_id` = bên còn lại của lộ trình),
     tính lại điểm uy tín của người được đánh giá (FR-28), kiểm điều kiện gắn cờ nếu người được
     đánh giá là gia sư (FR-29), ghi `audit_logs`, gửi thông báo `Roadmap` cho người được đánh giá
     (link chi tiết lộ trình của họ).
  4. Người được đánh giá đọc đánh giá và gửi phản hồi một lần → server đặt `reply`, `replied_at`,
     gửi thông báo `Roadmap` cho người viết đánh giá.
  5. Đánh giá hiển thị ngay sau khi gửi, không chờ bên kia đánh giá (D29, bỏ quy tắc 14 ngày của
     SSD-12).
- **Quy tắc:** BR-19, BR-22; D29; CC-04, CC-05.
- **Phân quyền & phạm vi:**
  - Chỉ Gia sư và Phụ huynh của lộ trình (Admin → 403; lộ trình của người khác → 404 "Không tìm thấy
    lộ trình."). `reviewer_id`, `reviewee_id`, `created_at` do server đặt; client không chọn người
    được đánh giá.
  - Validation (400): `stars` là số nguyên 1–5; `comment` không bắt buộc, ≤ 1000 ký tự sau khi bỏ
    khoảng trắng hai đầu (chuỗi rỗng lưu `null`); `reply` bắt buộc 1–1000 ký tự.
  - Lộ trình `Draft` hoặc `PendingParent`, hoặc chưa có buổi `Completed` → 409 "Lộ trình chưa có
    buổi học hoàn thành nên chưa đánh giá được." (SSD-44).
  - Đã đánh giá lộ trình này → 409 "Bạn đã đánh giá lộ trình này.". Ràng buộc `unique (roadmap_id,
    reviewer_id)` bảo đảm hai request đồng thời chỉ một request 201.
  - Phản hồi: chỉ người được đánh giá (người viết → 403 "Bạn không thể phản hồi đánh giá của chính
    mình."; người ngoài lộ trình → 404 "Không tìm thấy đánh giá."). Đã phản hồi → 409 "Đánh giá này
    đã được phản hồi.".
  - Không sửa, không xóa đánh giá và phản hồi đã gửi (`user-roles.md` §3, CC-05). Không kiểm duyệt
    nội dung đánh giá trong MVP; nội dung xúc phạm được báo cáo qua FR-30 (SSD-45 không làm, CC-02).
- **API dự kiến:**
  - `GET /api/learning-roadmaps/{id}/reviews` → `{ canReview, myReview: Review | null,
    receivedReview: Review | null }` với `Review = { id, stars, comment, reply, repliedAtUtc,
    createdAtUtc, reviewerName }`.
  - `POST /api/learning-roadmaps/{id}/reviews` `{ stars, comment? }` → 201 `Review`.
  - `POST /api/reviews/{id}/reply` `{ reply }` → 200 `Review`.
- **Nghiệm thu:** AC-REVIEW-01 … AC-REVIEW-04 · **Màn hình:** SCR-TUT-08, SCR-PAR-07 (khối Đánh
  giá, viết cùng thẻ FE S10-06).

### FR-28 — Điểm uy tín
- **Tác nhân:** Hệ thống (tính), Gia sư, Phụ huynh, Admin (xem) · **Ưu tiên:** Cao
- **Mô tả:** Hệ thống tính điểm uy tín 0–100 cho gia sư và phụ huynh từ sao trung bình, tỷ lệ buổi
  học hoàn thành và số lần bị xử lý vi phạm; điểm được tra cứu ở hồ sơ ứng viên và trang của chính
  mình.
- **Công thức (D30):** `score = 50 × S + 30 × C + 20 × (1 − min(V, 5) / 5)`, làm tròn 2 chữ số
  thập phân, lưu `tutors.reputation_score` hoặc `parents.reputation_score`.

  | Thành phần | Cách tính | Chưa có dữ liệu |
  | :-- | :-- | :-- |
  | `S` | Trung bình `stars` của các đánh giá mà người đó là `reviewee_id`, chia 5 | Không tính điểm, `score = null` (D30) |
  | `C` | Trên mọi lộ trình người đó là một bên: số buổi `Completed` ÷ (số buổi `Completed` + số buổi `Cancelled`). Buổi `Scheduled`, `PendingConfirm`, `Disputed` chưa tính; buổi tự hủy do kết thúc lộ trình (FR-15) không tính | `C = 1` |
  | `V` | Số báo cáo vi phạm `Resolved` nhắm vào người đó (mọi thời điểm; khác BR-21 chỉ tính 6 tháng) | `V = 0` |

  Chỉ tính và hiện điểm khi có ít nhất một đánh giá. Tài khoản chưa có đánh giá luôn có
  `score = null`, kể cả khi đã có buổi học hoặc báo cáo vi phạm; tác vụ đêm giữ `null`.
- **Luồng chính:**
  1. Tính lại ngay cho người được đánh giá khi có đánh giá mới (FR-27) và cho người bị xử lý khi
     báo cáo vi phạm chuyển `Resolved` (FR-31), trong cùng transaction của thao tác đó.
  2. Tác vụ định kỳ `reputation-score-recalculation` (§16.2) tính lại mỗi đêm cho mọi gia sư và
     phụ huynh có ít nhất một lộ trình, để phản ánh buổi học vừa hoàn thành hoặc bị hủy.
  3. Điểm hiển thị kèm `averageStars` và `reviewCount` ở: hồ sơ ứng viên (phụ huynh xem gia sư,
     SCR-PAR-05), trang của chính mình (`GET /api/reputation/me`), chi tiết báo cáo vi phạm và danh
     sách cờ (Admin).
- **Quy tắc:** D30, D15; BR-SCOPE-02, BR-SCOPE-03, BR-SCOPE-04.
- **Phân quyền & phạm vi:**
  - Không có API ghi điểm; mọi giá trị do server tính (CC-04).
  - `GET /api/reputation/me`: Gia sư, Phụ huynh (Admin → 403).
  - Phụ huynh chỉ thấy điểm của gia sư đã ứng tuyển vào tin của mình (qua FR-11). Gia sư không xem
    điểm của phụ huynh khác ngoài lộ trình của mình; ở chi tiết lộ trình, mỗi bên thấy điểm của bên
    kia trong khối `relation.counterpart`.
  - `reviewCount = 0` → API trả `score: null`, giao diện chỉ hiện "Chưa có đánh giá". Đã có đánh giá
    nhưng `reputation_score` chưa được tính → `score: null`, giao diện hiện "Chưa có điểm".
- **API dự kiến:**
  - `GET /api/reputation/me` → `{ score, averageStars, reviewCount, completedSessions,
    cancelledSessions, resolvedViolations, calculatedAtUtc }`.
  - Thêm khối `reputation: { score, averageStars, reviewCount }` vào
    `GET /api/parent-candidates/{applicationId}` (hồ sơ ứng viên), `relation.counterpart` của
    `GET /api/learning-roadmaps/{id}`, và `reportedUser` của `GET /api/violation-reports/{id}` khi
    Admin xem.
- **Nghiệm thu:** AC-REVIEW-05, AC-REVIEW-06 · **Màn hình:** SCR-PAR-05, SCR-TUT-08, SCR-PAR-07
  (S10-06), SCR-ADM-05 (S11-07).

### FR-29 — Gắn cờ cảnh báo cho Admin
- **Tác nhân:** Hệ thống (tạo cờ), Admin (xem, xử lý) · **Ưu tiên:** Cao
- **Mô tả:** Hệ thống tự tạo cờ cảnh báo cho Admin khi gia sư có tỷ lệ đánh giá 1 sao cao hoặc bị
  báo cáo lừa đảo; Admin xem xét và đánh dấu đã xử lý, cờ không tự khóa tài khoản.
- **Điều kiện tạo cờ (D31), chỉ áp cho gia sư:**

  | `kind` | Khi nào kiểm | Điều kiện | Chống trùng |
  | :-- | :-- | :-- | :-- |
  | `LowRating` | Sau mỗi đánh giá mới cho gia sư (FR-27) | Gia sư có ≥ 5 đánh giá và số đánh giá 1 sao > 30% tổng số | Không tạo nếu gia sư đang có cờ `LowRating` chưa xử lý. Đã có cờ `LowRating` đã xử lý thì chỉ tạo cờ mới khi đánh giá vừa nhận là 1 sao |
  | `FraudReport` | Khi một báo cáo vi phạm loại `Fraud` nhắm vào gia sư được gửi (FR-30) | Luôn tạo | Mỗi báo cáo một cờ (`unique (report_id)`) |

- **Luồng chính:**
  1. Điều kiện đúng → tạo `reputation_flags` (`kind`, `reason` mô tả bằng tiếng Việt, ví dụ "3/8
     đánh giá 1 sao (37,5%)", `report_id` với `FraudReport`), gửi thông báo `Violation` cho mọi
     Admin đang hoạt động (link `/admin/violations?view=flags`). Cờ tạo trong cùng transaction với
     đánh giá hoặc báo cáo.
  2. Admin xem danh sách cờ (chưa xử lý trước, cũ nhất trước): họ tên gia sư, `kind`, lý do, điểm
     uy tín hiện tại, số đánh giá và tỷ lệ 1 sao, liên kết sang báo cáo vi phạm khi là `FraudReport`.
  3. Admin xem xét (đọc đánh giá gia sư nhận được, báo cáo liên quan) rồi bấm **Đánh dấu đã xử lý**
     kèm ghi chú → đặt `handled_at`, `handled_by`, `handling_note`; ghi `audit_logs`. Muốn chế tài
     thì Admin xử lý qua báo cáo vi phạm (FR-31); cờ không có chế tài riêng.
- **Quy tắc:** D31, BR-22, BR-SCOPE-04; FR-31 (chế tài chỉ qua báo cáo vi phạm).
- **Phân quyền & phạm vi:**
  - Chỉ Admin (Gia sư, Phụ huynh → 403). Gia sư không biết mình bị gắn cờ.
  - Ghi chú xử lý bắt buộc 1–500 ký tự (400). Cờ đã xử lý → 409 "Cờ cảnh báo này đã được xử lý.";
    hai Admin cùng lúc thì một người thành công.
  - `kind`, `reason`, `created_at` do server đặt; không có API tạo hay xóa cờ.
- **API dự kiến:**
  - `GET /api/reputation-flags?status=Open|Handled&page=&pageSize=` (mặc định `Open`) →
    `{ items: [{ id, kind, reason, tutor: { userId, fullName, reputationScore, reviewCount,
    oneStarCount }, reportId, createdAtUtc, handledAtUtc, handledByName, handlingNote }], page,
    pageSize, totalCount }`.
  - `GET /api/reputation-flags/{id}/reviews` → các đánh giá gia sư đã nhận, mới nhất trước (để Admin
    xem xét).
  - `POST /api/reputation-flags/{id}/handle` `{ note }` → 200.
- **Cơ sở dữ liệu:** `reputation_flags` cần thêm `kind`, `report_id` (FK `violation_reports`, null,
  unique khi không null), `handled_by`, `handling_note` so với `database-design.md` hiện tại.
- **Nghiệm thu:** AC-REVIEW-07, AC-REVIEW-08 · **Màn hình:** SCR-ADM-05 (nhóm "Cờ cảnh báo uy tín",
  S11-07).

---

## 18. Module DASH — Thống kê quản trị

### FR-33 — Thống kê và báo cáo quản trị
- **Tác nhân:** Admin · **Ưu tiên:** Cao
- **Mô tả:** Admin xem số liệu tổng hợp về tin tuyển, hàng chờ duyệt, phễu tuyển chọn, lộ trình
  đúng/trễ tiến độ, điểm kiểm tra, học phí và vi phạm, lọc theo khoảng ngày.
- **Luồng chính:**
  1. Admin mở Tổng quan (SCR-ADM-01). Mặc định khoảng 30 ngày gần nhất tính cả hôm nay (giờ Việt
     Nam): `fromDate = hôm nay − 29 ngày`, `toDate = hôm nay`.
  2. Admin đổi `fromDate`, `toDate` → server tổng hợp và trả một bản số liệu gồm các nhóm dưới.
  3. Không có dữ liệu trong khoảng → các chỉ số bằng 0; giao diện hiện "Không có dữ liệu trong
     khoảng thời gian này." (SSD-57).
- **Số liệu.** "Trong khoảng" = bản ghi có mốc thời gian ghi ở cột 3 thuộc `[fromDate 00:00,
  toDate 23:59:59]` giờ Việt Nam. "Hiện tại" = đếm theo trạng thái lúc gọi API, không phụ thuộc
  khoảng ngày.

  | Nhóm | Chỉ số | Cách đếm |
  | :-- | :-- | :-- |
  | `queue` (hiện tại) | `pendingProfiles`, `pendingRequests`, `pendingVerifications`, `openViolationReports`, `openReputationFlags` | Hồ sơ `PendingReview`; tin `PendingReview`; xác thực `Pending`; báo cáo `Submitted` + `NeedMoreEvidence`; cờ chưa xử lý |
  | `requests` | `created`, `approved`, `hired`, `closed`, `recruitingNow` | Tin tạo trong khoảng (`created_at`); chuyển `PendingReview → Recruiting`, sang `Hired`, sang `Closed` trong khoảng (đếm theo `audit_logs`, mỗi tin tính một lần cho mỗi chỉ số); `recruitingNow` = tin `Recruiting` hiện tại |
  | `funnel` | `applications`, `viewed`, `trialInvited`, `hired` | Phiếu tạo trong khoảng, đếm theo trạng thái **hiện tại** của chính các phiếu đó: `viewed` = đang ở `Viewed`, `TrialInvited`, `Hired`, `NotHired`; `trialInvited` = `TrialInvited`, `Hired`, `NotHired`; `hired` = `Hired` |
  | `roadmaps` | `activeNow`, `onTrack`, `behind`, `startedInRange`, `endedInRange` | Lộ trình `Active` hiện tại, chia đúng/trễ tiến độ theo FR-23 (có mục kế hoạch quá hạn ≥ 2 tuần chưa xong = trễ); chuyển `Active` / `Ended` trong khoảng (`approved_at`, `ended_at`) |
  | `assessments` | `count`, `averageScore` | Bài kiểm tra có `test_date` trong khoảng; điểm trung bình làm tròn 2 chữ số, không có bài → `null` |
  | `tuition` | `invoiceCount`, `invoicedAmount`, `paidAmount`, `overdueCount`, `overdueAmount` | Kỳ học phí có `period_month` trong khoảng (theo tháng của ngày đầu kỳ); `paidAmount` = tổng kỳ `Paid`; `overdue*` = kỳ đang `Overdue` |
  | `violations` | `reportsCreated`, `resolved`, `dismissed`, `sanctions: { Warning, FeatureLock, PermanentBan }` | Báo cáo gửi trong khoảng; kết luận/bác bỏ trong khoảng (`resolved_at`); chế tài tạo trong khoảng |

- **Quy tắc:** BR-SCOPE-04; D11 (chỉ đọc); NFR-01 (một request, không N+1).
- **Phân quyền & phạm vi:**
  - Chỉ Admin (Gia sư, Phụ huynh → 403). Chỉ trả số đếm và tổng tiền, không trả danh sách người
    dùng hay dữ liệu cá nhân.
  - Validation (400): `fromDate`, `toDate` dạng `yyyy-MM-dd`; thiếu cả hai thì dùng mặc định; thiếu
    một trong hai → 400 "Cần chọn cả ngày bắt đầu và ngày kết thúc."; `fromDate > toDate` → 400
    "Ngày bắt đầu không được sau ngày kết thúc."; khoảng dài quá 366 ngày → 400 "Khoảng thời gian
    tối đa 366 ngày."; `toDate` sau hôm nay → 400 "Ngày kết thúc không được sau hôm nay.".
- **API dự kiến:** `GET /api/admin/dashboard?fromDate=&toDate=` → `{ fromDate, toDate,
  generatedAtUtc, queue, requests, funnel, roadmaps, assessments, tuition, violations }` theo bảng
  trên.
- **Nghiệm thu:** AC-DASH-01 … AC-DASH-03 · **Màn hình:** SCR-ADM-01.
