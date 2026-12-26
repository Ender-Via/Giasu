# Màn hình và điều hướng

## 0. Về tài liệu này

Mỗi màn hình hiện gì, gọi API nào, bấm nút thì làm gì. Frontend code theo đúng mục SCR của màn
hình; người review đối chiếu với mục đó. Cuối kỳ, bảng §3 và các mục SCR được chép sang sheet
**P3D_05_MauGiaoDien** (mã `UI-xx` của biểu mẫu ghi ở cột cuối bảng §3).

**Viết dần theo sprint.** Màn hình được viết chi tiết trước sprint frontend của nó một sprint
(thẻ `[Docs]` trong file kế hoạch). Màn hình có ghi "chưa viết" ở §3 thì **chưa code**, kể cả
khi đã có khung `UnderConstruction`.

Giao diện tham khảo: prototype EJS 20 màn hình (`views/pages/ui01…ui20` ở repo cũ `D:\Giasu`).
Prototype chỉ để tham khảo bố cục; chỗ nào prototype khác tài liệu này thì theo tài liệu này
(ví dụ prototype có "Quên mật khẩu", "Ghi nhớ đăng nhập", học phí theo giờ — không làm).

Đọc cùng: `frontend/design-system.md` (hình thức), `frontend/frontend-conventions.md` (cách viết
code), `requirements/acceptance-criteria.md` (kiểm gì trước khi mở PR).

---

## 1. Mã màn hình và khuôn mô tả

### 1.1 Mã màn hình

`SCR-<NHÓM>-<số>`:

| Nhóm | Route group | Tiền tố URL | Vai trò |
| :-- | :-- | :-- | :-- |
| `AUTH` | `(auth)` | — | Chưa đăng nhập |
| `TUT` | `(tutor)` | `/tutor` | `Tutor` |
| `PAR` | `(parent)` | `/parent` | `Parent` |
| `ADM` | `(admin)` | `/admin` | `Admin` |
| `COM` | mỗi vai trò một route, dùng chung một component | `/<vai-trò>/...` | Nhiều vai trò |

Màn hình `COM` có một component trong `src/components/screens/`; `page.tsx` của mỗi vai trò chỉ
render component đó (`frontend-conventions.md` §1). Mã đã cấp không đổi, màn hình bị bỏ thì mã
không dùng lại.

### 1.2 Khuôn mô tả một màn hình

```markdown
### SCR-XXX-NN — Tên màn hình

- **Mục đích:** một câu: ai dùng để làm gì
- **Route:** `/...` · **Vai trò:** ...
- **Yêu cầu:** FR-.. · UC-.. · AC-..
- **API:** endpoint, ghi "(chờ Sxx-yy)" nếu backend chưa có trên develop

**Bố cục** — wireframe chữ, các vùng đánh số [1], [2]...
**Vùng** — bảng # | Thành phần | Dữ liệu | API
**Trạng thái** — chỉ ghi chỗ khác §4.2
**Hành vi** — từng thao tác: kiểm tra phía client, gọi API nào, thành công/thất bại thì sao
**Quy tắc liên quan** — BR, D mà giao diện phải thể hiện
```

Wireframe chỉ cho biết các vùng nằm đâu và chứa gì, không quyết màu hay cỡ chữ. Chữ mẫu (họ tên,
số tiền, ngày) là ví dụ.

---

## 2. Điều hướng

### 2.1 Vào app, đăng nhập, đăng xuất

```text
Mở một URL bất kỳ
   │
   ▼
Đang khôi phục phiên? ── có ──▶ vòng quay
   │ không
   ▼
Có phiên? ── không ──▶ /login (SCR-AUTH-01) ⇄ /register (SCR-AUTH-02)
   │ có                        │ đăng nhập / đăng ký thành công
   ▼                           ▼
"/" chuyển tới /<role viết thường> ──▶ trang đầu của vai trò (bảng 2.2)
```

- Chỉ `src/app/page.tsx` chọn trang theo vai trò. Đăng nhập xong, đăng ký xong và layout gặp
  sai vai trò đều chỉ `router.replace("/")`.
- Mở `/login` hay `/register` khi đã có phiên → về `/`.
- Layout mỗi vai trò bọc `RoleGuard`: đang khôi phục phiên → vòng quay; không có phiên →
  `/login`; sai vai trò → `/`. Không có trang "Không có quyền".
- **Đăng xuất:** nút ở đầu trang gọi `logout()` → Supabase `signOut({ scope: "local" })` rồi xóa phiên ở máy.
  Có hiệu lực trên mọi thiết bị (D06).
- **Hết hạn phiên:** timer theo `expiresAtUtc` chỉ xóa phiên ở máy, không gọi API.
- **Bị thu hồi phiên:** API nào trả 401 thì interceptor xóa phiên và tải lại `/login`.

### 2.2 Bản đồ màn hình theo vai trò

| Vai trò | Tên cổng | `/<vai-trò>` chuyển tới | Menu, theo thứ tự |
| :-- | :-- | :-- | :-- |
| `Tutor` | Cổng Gia Sư | `/tutor/profiles` | SCR-TUT-01 Hồ sơ gia sư · SCR-TUT-03 Xác thực sinh viên · SCR-TUT-04 Tìm tin tuyển · SCR-TUT-06 Ứng tuyển của tôi · SCR-TUT-07 Lộ trình và buổi học · SCR-TUT-09 Học phí · SCR-COM-03 Tin nhắn · SCR-COM-01 Thông báo |
| `Parent` | Cổng Phụ Huynh | `/parent/jobs` | SCR-PAR-01 Học sinh của tôi · SCR-PAR-02 Tin tìm gia sư · SCR-PAR-06 Lộ trình và buổi học · SCR-PAR-08 Học phí · SCR-COM-03 Tin nhắn · SCR-COM-01 Thông báo |
| `Admin` | Cổng Quản Trị | `/admin/dashboard` | SCR-ADM-01 Tổng quan · SCR-ADM-02 Duyệt hồ sơ gia sư · SCR-ADM-03 Xác thực sinh viên · SCR-ADM-04 Duyệt tin · SCR-ADM-05 Báo cáo vi phạm · SCR-COM-01 Thông báo |

Màn hình không có trên menu, mở từ màn hình khác: SCR-TUT-02, SCR-TUT-05, SCR-TUT-08, SCR-PAR-03,
SCR-PAR-04, SCR-PAR-05, SCR-PAR-07, SCR-COM-02, SCR-COM-04 (cả danh sách "Báo cáo đã gửi", mở từ
thông báo `Violation` và từ form gửi).

Menu khai báo trong `src/app/(<nhóm>)/layout.tsx`. **Khung hiện tại thiếu** mục "Xác thực sinh
viên" (Gia sư và Admin) và "Học sinh của tôi" (Phụ huynh); thẻ S01 "[FE] Rà khung" bổ sung theo
bảng này.

### 2.3 Thứ tự dữ liệu giữa các màn hình

| Màn hình | Cần có trước | Chưa có thì hiện |
| :-- | :-- | :-- |
| SCR-TUT-01 nút "Gửi duyệt" | Hồ sơ đủ điều kiện BR-04, có ≥ 1 minh chứng (SCR-TUT-02) | Nút khóa, kèm dòng "Cần bổ sung: ..." liệt kê điều còn thiếu |
| SCR-ADM-02 danh sách chờ duyệt | Gia sư gửi duyệt hồ sơ (SCR-TUT-01) | Rỗng: "Chưa có hồ sơ nào chờ duyệt." |
| SCR-ADM-03 danh sách chờ xác thực | Gia sư gửi xác thực (SCR-TUT-03) | Rỗng: "Chưa có yêu cầu xác thực nào." |
| SCR-PAR-03 đăng tin | Phụ huynh có ít nhất một học sinh (SCR-PAR-01) | Thay form bằng "Bạn cần thêm học sinh trước khi đăng tin.", nút sang SCR-PAR-01 |
| SCR-TUT-04 có tin để tìm | Admin duyệt tin (SCR-ADM-04) | Rỗng theo SCR-TUT-04 |
| SCR-TUT-04 Matching Score | Hồ sơ **mặc định** của gia sư ở `Approved` (FR-08) | Không có cột điểm phù hợp, kèm dòng nhắc hoàn thiện hồ sơ |
| SCR-TUT-05 form ứng tuyển | Gia sư có ≥ 1 hồ sơ `Approved` (SCR-ADM-02) | Thay form bằng "Bạn cần một hồ sơ đã được duyệt để ứng tuyển." |
| SCR-PAR-04 có ứng viên | Gia sư ứng tuyển (SCR-TUT-05) | Rỗng theo SCR-PAR-04 |
| SCR-COM-03 có hội thoại | Phụ huynh mở hồ sơ ứng viên, phiếu sang `Viewed` (SCR-PAR-05) | Rỗng theo SCR-COM-03; nút "Nhắn tin" chỉ có từ `Viewed` |
| SCR-COM-04 gửi báo cáo | Một phiếu ứng tuyển mà người dùng là một bên | `EmptyState` theo SCR-COM-04 |
| SCR-TUT-07, SCR-PAR-06 lộ trình | Có phiếu `Hired` (SCR-PAR-05), gia sư tạo lộ trình | Gia sư: nút tạo từ phiếu `Hired` hoặc rỗng; Phụ huynh: rỗng |
| SCR-TUT-08, SCR-PAR-07 tab buổi học / tiến độ | Lộ trình được phụ huynh đồng ý (`Active`, SCR-PAR-07) | Thao tác ghi nhận, đổi lịch, nhập điểm, tạo báo cáo bị khóa khi chưa `Active` |
| SCR-ADM-05 xử lý vi phạm | Người dùng gửi báo cáo vi phạm (SCR-COM-04) | Rỗng: "Chưa có báo cáo vi phạm nào ở trạng thái này." |

---

## 3. Bảng tổng hợp

| Mã | Tên | Route | FR | Sprint FE | Người làm | Đặc tả | UI biểu mẫu |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| SCR-AUTH-01 | Đăng nhập | `/login` | FR-01 | đã có, sửa ở S02 | SV2 | **đã viết** | UI-01 |
| SCR-AUTH-02 | Đăng ký | `/register` | FR-01 | S02 | SV2 | **đã viết** | UI-01 |
| SCR-TUT-01 | Hồ sơ gia sư | `/tutor/profiles` | FR-03, FR-04, FR-36 | S03 | SV2 | **đã viết** | UI-02 |
| SCR-TUT-02 | Tạo / sửa hồ sơ | `/tutor/profiles/new`, `/tutor/profiles/[id]` | FR-03, FR-04 | S03 | SV2 | **đã viết** | UI-02 |
| SCR-TUT-03 | Xác thực sinh viên | `/tutor/verification` | FR-02 | S03 | SV2 | **đã viết** | UI-02 |
| SCR-TUT-04 | Tìm tin tuyển | `/tutor/jobs` | FR-07, FR-08, FR-34 | S05 | SV2 | **đã viết** | UI-03 |
| SCR-TUT-05 | Chi tiết tin | `/tutor/jobs/[id]` | FR-07, FR-08, FR-09, FR-34 | S05 | SV2 | **đã viết** | UI-19 |
| SCR-TUT-06 | Ứng tuyển của tôi | `/tutor/applications` | FR-09, FR-10, FR-12 | S05 | SV2 | **đã viết** | UI-04 |
| SCR-TUT-07 | Lộ trình và buổi học | `/tutor/roadmaps` | FR-15–FR-18 | S07 | SV2 | **đã viết** | UI-08 |
| SCR-TUT-08 | Chi tiết lộ trình | `/tutor/roadmaps/[id]` | FR-15–FR-23, FR-27, FR-28 | S07–S10 | SV2 | **đã viết** | UI-08, UI-09, UI-10 |
| SCR-TUT-09 | Học phí | `/tutor/tuition` | FR-24–FR-26 | S10 | SV2 | **đã viết** | UI-11 |
| SCR-PAR-01 | Học sinh của tôi | `/parent/students` | FR-05 | S04 | SV4 | **đã viết** | UI-05 |
| SCR-PAR-02 | Tin tìm gia sư | `/parent/jobs` | FR-05, FR-35 | S04 (vùng gia hạn: S05) | SV4 | **đã viết** | UI-05 |
| SCR-PAR-03 | Đăng / sửa tin | `/parent/jobs/new`, `/parent/jobs/[id]/edit` | FR-05 | S04 | SV4 | **đã viết** | UI-05 |
| SCR-PAR-04 | Ứng viên của tin | `/parent/jobs/[id]` | FR-11, FR-13 | S06 | SV4 | **đã viết** | UI-06 |
| SCR-PAR-05 | Hồ sơ ứng viên | `/parent/candidates/[applicationId]` | FR-11–FR-13, FR-28 | S06, S10 | SV4 | **đã viết** | UI-20 |
| SCR-PAR-06 | Lộ trình và buổi học | `/parent/roadmaps` | FR-15–FR-19 | S07 | SV4 | **đã viết** | UI-08 |
| SCR-PAR-07 | Chi tiết lộ trình | `/parent/roadmaps/[id]` | FR-15–FR-23, FR-27, FR-28 | S07–S10 | SV4 | **đã viết** | UI-09, UI-10 |
| SCR-PAR-08 | Học phí | `/parent/payments` | FR-24–FR-26 | S09 | SV4 | **đã viết** | UI-11 |
| SCR-ADM-01 | Tổng quan | `/admin/dashboard` | FR-33 | S11 | SV4 | **đã viết** | UI-18 |
| SCR-ADM-02 | Duyệt hồ sơ gia sư | `/admin/tutor-profiles` | FR-04 | S04 | SV4 | **đã viết** | UI-15 |
| SCR-ADM-03 | Xác thực sinh viên | `/admin/student-verifications` | FR-02 | S03 | SV4 | **đã viết** | UI-15 |
| SCR-ADM-04 | Duyệt tin | `/admin/jobs` | FR-06 | S04 | SV4 | **đã viết** | UI-16 |
| SCR-ADM-05 | Báo cáo vi phạm | `/admin/violations` | FR-28–FR-31 | S07, S11 | SV4 | **đã viết** | UI-17 |
| SCR-COM-01 | Thông báo | `/<vai-trò>/notifications` | FR-32 | S03 | SV2 | **đã viết** | UI-14 |
| SCR-COM-02 | Cài đặt email | `/<vai-trò>/notifications/settings` | FR-32 | S03 | SV2 | **đã viết** | UI-14 |
| SCR-COM-03 | Tin nhắn | `/tutor/chat`, `/parent/chat` | FR-14 | S06 | SV2 | **đã viết** | UI-07 |
| SCR-COM-04 | Báo cáo vi phạm | `/<vai-trò>/reports`, `/<vai-trò>/reports/new` (Gia sư, Phụ huynh) | FR-30 | S06 | SV2 | **đã viết** | UI-13 |

Cột "Đặc tả": "chưa viết (Sxx)" = sprint của thẻ `[Docs]` sẽ viết mục đó. Đánh giá (FR-27) nằm
trong SCR-TUT-08 và SCR-PAR-07 (khối [7], S10-06); cờ cảnh báo uy tín (FR-29) nằm trong SCR-ADM-05
(nhóm `?view=flags`, S11-07).

---

## 4. Quy ước chung cho mọi màn hình

### 4.1 Khung trang

Mọi màn hình trừ `AUTH` nằm trong `DashboardLayout`, bọc ngoài bằng `RoleGuard`.

```text
┌──────────────────┬──────────────────────────────────────────────────────────────┐
│ [1] Gia Sư Kết   │ [3] ☰  Tên cổng / Tên màn hình        [7] 🔔 3  [4] Họ tên [5]│
│     Nối          │                                                Vai trò   ⏻  │
│     Tên cổng     ├──────────────────────────────────────────────────────────────┤
│ [2] Menu         │ [6] Nội dung màn hình                                        │
└──────────────────┴──────────────────────────────────────────────────────────────┘
```

| # | Thành phần | Dữ liệu |
| :-- | :-- | :-- |
| 1 | Thương hiệu, tên cổng, tên nhóm | Bảng 2.2 |
| 2 | Menu | Mục đang mở tô màu, `aria-current="page"`. Từ `lg` cố định bên trái; nhỏ hơn thì là ngăn kéo mở bằng [3] |
| 3 | Nút "Mở menu" (dưới `lg`), đường dẫn (từ `sm`) | Tên mục menu đang mở; trang không có trên menu thì lấy tên mục cha |
| 4 | Người dùng | `user.fullName`, nhãn vai trò tiếng Việt |
| 5 | Đăng xuất | Dưới `sm` chỉ còn biểu tượng |
| 6 | Nội dung | Màn hình đang mở |
| 7 | Chuông thông báo | Số chưa đọc từ `GET /api/notifications/unread-count`, tải lại mỗi 60 giây và khi đổi trang; 0 thì không hiện số, > 99 hiện "99+". Bấm → SCR-COM-01. Thuộc thẻ NOTI (SCR-COM-01) |

### 4.2 Trạng thái và lỗi

Mỗi vùng có dữ liệu từ API có đủ ba trạng thái (NFR-05), dùng `StateFeedback.tsx`, `Table.tsx`:

| Trạng thái | Khi nào | Hiển thị | Component |
| :-- | :-- | :-- | :-- |
| Đang tải | Lần tải đầu (`isPending`) | Vòng quay "Đang tải ..."; bảng thì hàng chờ | `LoadingSpinner`, `TableLoading` |
| Lỗi | Lỗi khi chưa có dữ liệu | `message` qua `toApiError`, nút "Thử lại" | `ErrorAlert`, `TableError` |
| Rỗng | Danh sách rỗng | Một câu nói vì sao rỗng, kèm bước tiếp theo | `EmptyState`, `TableEmpty` |

Đã có dữ liệu mà lần tải lại lỗi thì giữ dữ liệu cũ, hiện cảnh báo phía trên.

Lỗi luôn đọc qua `toApiError(err)`, hiện `message` của backend, không `if/else` theo mã:

| Mã | Giao diện làm gì |
| :-- | :-- |
| 400 | Có `errors` thì liệt kê từng dòng (trong form: một khung phía trên các ô); không có thì hiện `message` |
| 401 | Interceptor tự xử lý |
| 403 | Hiện thông báo, không đăng xuất |
| 404 | Bản ghi không tồn tại hoặc ngoài phạm vi; hiện message, tải lại danh sách |
| 409 | Xung đột trạng thái, thường do dữ liệu vừa đổi; hiện message, tải lại dữ liệu liên quan |
| 429 | Chỉ ở `AUTH` |
| 500 | Message chung của backend |

Ghi thành công → dải `role="status"` phía trên nội dung, tự ẩn sau 6 giây, có nút đóng. Ghi thất
bại → dải `role="alert"` cùng chỗ, **không tự ẩn**.

### 4.3 Form

- React Hook Form; kiểm tra phía client lặp đúng giới hạn và câu thông báo của validator backend;
  lỗi hiện dưới ô. Họ tên, email, tiêu đề, mô tả đo độ dài sau khi bỏ khoảng trắng hai đầu; mật
  khẩu không bỏ.
- Ô chọn giá trị liệt kê bắt đầu rỗng, không chọn sẵn.
- Đang gửi thì khóa nút gửi. Chỉ đóng hộp thoại hay xóa form khi gửi thành công.
- Thao tác không hoàn tác được luôn qua `ConfirmDialog` nêu đối tượng và hậu quả: gửi duyệt hồ
  sơ, lưu thay đổi hồ sơ đã duyệt, gỡ minh chứng, gửi xác thực, duyệt/từ chối (Admin), rút phiếu,
  mời dạy thử, nhận/không nhận gia sư, đóng tin, gửi/đồng ý/yêu cầu sửa/kết thúc lộ trình, xác
  nhận/khiếu nại/hủy buổi học, chấp nhận/từ chối hoặc gửi lần hai đổi lịch, ghi nhận thanh toán,
  gửi báo cáo vi phạm, yêu cầu bổ sung/bác bỏ/áp chế tài.
- Ngoại lệ bấm một lần là ghi: đổi trạng thái nhận dạy, đặt hồ sơ mặc định, lưu tin, đánh dấu
  thông báo đã đọc — đều đổi lại được ngay.
- Rời trang khi form có thay đổi chưa lưu → hỏi "Bạn có thay đổi chưa lưu. Rời trang?" (sự kiện
  `beforeunload` và khi bấm "Hủy").

### 4.4 Hiển thị dữ liệu

Giá trị liệt kê lưu tiếng Anh, hiển thị tiếng Việt; bảng nhãn khai báo một chỗ trong
`src/types/<tài-nguyên>.ts`. Danh sách đầy đủ và tông màu: `business/business-rules.md` §2,
`frontend/design-system.md` §3.2.

| Loại | Giá trị → nhãn |
| :-- | :-- |
| Vai trò | `Admin` → Quản trị viên · `Tutor` → Gia sư · `Parent` → Phụ huynh |
| Hồ sơ | `Draft` → Nháp · `PendingReview` → Chờ duyệt · `Approved` → Đã duyệt · `Rejected` → Bị từ chối |
| Nhận dạy | `Accepting` → Đang nhận thêm học sinh · `Full` → Đã đủ lịch · `Paused` → Tạm ngừng |
| Xác thực | `Unverified` → Chưa xác thực · `Pending` → Chờ xác thực · `Verified` → Đã xác thực · `Rejected` → Bị từ chối |
| Cấp học | `Primary` → Tiểu học · `LowerSecondary` → THCS · `UpperSecondary` → THPT · `Other` → Khác |
| Hình thức dạy | `Offline` → Tại nhà · `Online` → Trực tuyến · `Both` → Cả hai |
| Lộ trình | `Draft` → Nháp · `PendingParent` → Chờ phụ huynh duyệt · `Active` → Đang học · `Ended` → Đã kết thúc |
| Buổi học | `Scheduled` → Đã lên lịch · `PendingConfirm` → Chờ phụ huynh xác nhận · `Completed` → Đã hoàn thành · `Disputed` → Đang khiếu nại · `Cancelled` → Đã hủy |
| Đổi lịch | `Pending` → Chờ phản hồi · `Accepted` → Đã chấp nhận · `Rejected` → Đã từ chối |
| Kỳ học phí | `Unpaid` → Chưa thanh toán · `Overdue` → Quá hạn · `Paid` → Đã thanh toán |
| Phương thức thanh toán | `Cash` → Tiền mặt · `BankTransfer` → Chuyển khoản |
| Cờ cảnh báo uy tín | `LowRating` → Nhiều đánh giá 1 sao · `FraudReport` → Bị báo cáo lừa đảo |
| Báo cáo vi phạm | `Submitted` → Đã gửi · `NeedMoreEvidence` → Cần bổ sung · `Resolved` → Đã xử lý · `Dismissed` → Bác bỏ |
| Chế tài | `None` → Chỉ ghi nhận · `Warning` → Cảnh cáo · `FeatureLock` → Khóa tính năng · `PermanentBan` → Khóa vĩnh viễn |

**Ngày giờ.** Trường kết thúc bằng `Utc` hiển thị theo giờ Việt Nam dạng `dd/MM/yyyy HH:mm`.
Trường chỉ có ngày hiển thị `dd/MM/yyyy`, không đổi múi giờ. Thông báo trong 24 giờ hiện tương
đối ("5 phút trước", "3 giờ trước"), cũ hơn hiện ngày giờ.

**Tiền.** Định dạng `vi-VN`, đơn vị đồng, ví dụ `200.000 ₫`; học phí luôn ghi "/buổi".

**Văn bản người dùng nhập** (giới thiệu, lý do, nội dung thông báo) hiển thị văn bản thuần, giữ
xuống dòng (`whitespace-pre-wrap`), không render HTML.

### 4.5 Tệp tải lên

- Chặn phía client trước khi gửi: quá số tệp cho phép, tệp > 5 MB, tệp không phải JPG/PNG/PDF;
  backend vẫn kiểm lại (D16).
- Gửi `multipart/form-data`; không đặt header `Content-Type` bằng tay (để trình duyệt tự gắn
  `boundary`).
- Xem tệp luôn bằng URL ký API trả về, hạn 60 phút; không lưu URL lâu dài. Ảnh tải lỗi (thường do
  URL hết hạn) thì gọi lại API lấy URL mới. PDF mở ở tab mới.

### 4.6 Responsive

- Dùng được ở 375 px và từ 1280 px; không cuộn ngang ở 375 px.
- Bảng nhiều cột: bảng từ `xl`, thẻ dưới `xl`.
- Nút thao tác chính trên điện thoại cao ≥ 44 px (`min-h-11`).

---

## 5. Tài khoản

### SCR-AUTH-01 — Đăng nhập

- **Mục đích:** Mọi người dùng đăng nhập để vào cổng của vai trò mình.
- **Route:** `/login` · **Vai trò:** chưa đăng nhập
- **Yêu cầu:** FR-01 · UC-01 · AC-AUTH-04, AC-AUTH-05
- **API:** Supabase Auth `signInWithPassword`, sau đó `GET /api/auth/me` qua `AuthContext` (đã có)

**Bố cục**

```text
┌────────────────────────────────────┐
│ Đăng nhập                          │
│ Nền tảng tìm gia sư và quản lý ... │
│ [1] (khung lỗi)                    │
│ [2] Email     [                  ] │
│ [3] Mật khẩu  [                  ] │
│ [4] (          Đăng nhập         ) │
│ [5] Chưa có tài khoản? Đăng ký     │
└────────────────────────────────────┘
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Lỗi từ server | `errors` hoặc `message` | — |
| 2 | Email | Bỏ khoảng trắng hai đầu; bắt buộc; ≤ 254 ký tự; đúng định dạng | — |
| 3 | Mật khẩu | Bắt buộc; không bỏ khoảng trắng; nút hiện/ẩn mật khẩu | — |
| 4 | Nút Đăng nhập | "Đang đăng nhập..." khi gửi; "Thử lại sau (Ns)" khi Supabase giới hạn | Supabase Auth → `GET /api/auth/me` |
| 5 | Liên kết | Sang `/register` | — |

**Hành vi**

1. Kiểm tra khi rời ô: "Vui lòng nhập email", "Email không đúng định dạng", "Email không được
   vượt quá 254 ký tự", "Vui lòng nhập mật khẩu".
2. Thành công → `router.replace("/")`.
3. 401 → "Email hoặc mật khẩu không đúng.", giữ chữ đã gõ (AC-AUTH-04).
4. 429 → hiện message, khóa form, nút đếm ngược 60 giây (D08).
5. Supabase trả mã `email_not_confirmed` → "Email chưa được xác nhận. Vui lòng kiểm tra hộp thư.".
6. `/api/auth/me` lỗi → xóa phiên Supabase vừa tạo, giữ trang đăng nhập để hiện message.
7. Không có "Quên mật khẩu", "Ghi nhớ đăng nhập", tài khoản demo (D17).

**Hiện trạng:** [1]–[4] đã theo token và component dùng chung (thẻ S01-08). [5] đang chờ: link
tạm ẩn vì chưa có route `/register`, bật lại cùng SCR-AUTH-02 (S02-07). Chưa kiểm với backend thật
hai ca: đăng nhập thành công của cả ba vai trò, và 429 ở lần gọi thứ sáu trong một phút.

**Quy tắc liên quan** — D06, D08.

---

### SCR-AUTH-02 — Đăng ký

- **Mục đích:** Sinh viên hoặc phụ huynh tự tạo tài khoản rồi vào thẳng cổng của mình.
- **Route:** `/register` · **Vai trò:** chưa đăng nhập
- **Yêu cầu:** FR-01 · UC-01 · AC-AUTH-01, AC-AUTH-02, AC-AUTH-03, AC-AUTH-05
- **API:** `POST /api/auth/register` (chờ S01-04), rồi `login()`

**Bố cục**

```text
┌──────────────────────────────────────────────────────┐
│ Tạo tài khoản                                        │
│ [1] (khung lỗi)                                      │
│ [2] Bạn tham gia với vai trò:                        │
│     ┌───────────────────┐  ┌───────────────────┐     │
│     │ Sinh viên / Gia sư│  │ Phụ huynh         │     │
│     │ Tìm lớp, nhận dạy │  │ Đăng tin tìm gia sư│    │
│     └───────────────────┘  └───────────────────┘     │
│ [3] Họ và tên        [                            ]  │
│ [4] Số điện thoại    [                            ]  │
│ [5] Email            [                            ]  │
│ [6] Mật khẩu         [              ] Nhập lại [   ] │
│ [7] ☐ Tôi đồng ý Quy chế hoạt động và cam kết không  │
│       thu hoặc đóng phí giữ chỗ, phí cọc.            │
│ [8] (              Tạo tài khoản              )      │
│ [9] Đã có tài khoản? Đăng nhập                       │
└──────────────────────────────────────────────────────┘
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Lỗi từ server | `errors` hoặc `message` | — |
| 2 | Chọn vai trò | Hai thẻ chọn một (`role="radiogroup"`), bắt đầu **chưa chọn**; gửi `Tutor` hoặc `Parent` | — |
| 3 | Họ và tên | 2–100 ký tự sau khi bỏ khoảng trắng | — |
| 4 | Số điện thoại | 10 chữ số, bắt đầu bằng 0; bàn phím số (`inputMode="numeric"`) | — |
| 5 | Email | Như SCR-AUTH-01. Vai trò Gia sư thì có gợi ý dưới ô: "Nên dùng email sinh viên để xác thực nhanh hơn." | — |
| 6 | Mật khẩu, nhập lại | 8–128 ký tự, có chữ và số; "Nhập lại" phải trùng (chỉ kiểm phía client, không gửi lên) | — |
| 7 | Đồng ý quy chế | Bắt buộc tick; gửi `acceptTerms: true` | — |
| 8 | Nút gửi | "Đang tạo tài khoản..." khi gửi | `POST /api/auth/register` |
| 9 | Liên kết | Sang `/login` | — |

**Hành vi**

1. Câu thông báo phía client: "Vui lòng chọn vai trò", "Họ tên từ 2 đến 100 ký tự", "Số điện thoại
   gồm 10 chữ số, bắt đầu bằng 0", "Mật khẩu từ 8 đến 128 ký tự, có cả chữ và số", "Mật khẩu nhập
   lại không khớp", "Bạn cần đồng ý quy chế để tiếp tục".
2. Gửi `{ role, fullName, phone, email, password, acceptTerms }`.
3. 201 → gọi `login(email, password)` → `router.replace("/")`. Nếu bước đăng nhập lỗi (ví dụ 429)
   → chuyển `/login` kèm dải "Tạo tài khoản thành công, vui lòng đăng nhập."
4. 409 → hiện message ("Email đã được sử dụng."), giữ dữ liệu đã nhập, focus ô Email.
5. 400 → liệt kê `errors` ở [1]. 429 → như SCR-AUTH-01.

**Quy tắc liên quan** — BR-01; D05, D08.

---

## 6. Gia sư

### SCR-TUT-01 — Hồ sơ gia sư

- **Mục đích:** Gia sư xem các hồ sơ của mình, biết hồ sơ nào đang công khai, đổi trạng thái nhận
  dạy, đặt mặc định và gửi duyệt.
- **Route:** `/tutor/profiles` (`/tutor` chuyển tới đây) · **Vai trò:** Gia sư
- **Yêu cầu:** FR-03, FR-04, FR-36 · UC-02, UC-13 · AC-PROFILE-01, AC-PROFILE-03, AC-PROFILE-06,
  AC-PROFILE-07, AC-PROFILE-09
- **API:** `GET /api/tutor-profiles/mine`, `GET /api/student-verifications/mine`,
  `PUT /api/tutor-profiles/{id}/availability`, `POST /api/tutor-profiles/{id}/set-default`,
  `POST /api/tutor-profiles/{id}/submit` (chờ S02-05, S02-03)

**Bố cục**

```text
Hồ sơ gia sư                                          [1] ( + Tạo hồ sơ mới ) 2/5
Tạo hồ sơ riêng cho từng nhóm môn/cấp học để phụ huynh tìm thấy bạn.

[2] ┌ Xác thực sinh viên: ● Chưa xác thực — Xác thực để có huy hiệu tin cậy. (Xác thực ngay →) ┐

[3] ┌──────────────────────────────────────────────────────────────────────┐
    │ ★ Mặc định   ● Đã duyệt                                              │
    │ Toán THPT & luyện thi đại học                                        │
    │ Toán, Vật lý · THPT · Cả hai                                          │
    │ TP. Hồ Chí Minh — Phường Bến Thành, Phường Sài Gòn                    │
    │ 200.000 ₫/buổi · 3 minh chứng · Cập nhật 10/11/2026 14:20             │
    │ Nhận dạy: [ Đang nhận thêm học sinh ▾ ]                               │
    │ ( Sửa )                                                               │
    ├──────────────────────────────────────────────────────────────────────┤
    │ ● Bị từ chối                                                          │
    │ Tiếng Anh THCS                                                        │
    │ ⚠ Lý do: Minh chứng IELTS mờ, không đọc được số báo danh.             │
    │ ...                                                                   │
    │ ( Sửa )  ( Đặt làm mặc định )  ( Gửi duyệt lại )                      │
    └──────────────────────────────────────────────────────────────────────┘
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Nút tạo hồ sơ, bộ đếm | Sang SCR-TUT-02 (`/new`). Đủ 5 hồ sơ thì khóa nút, kèm "Tối đa 5 hồ sơ" (BR-23) | — |
| 2 | Dải xác thực sinh viên | Nhãn trạng thái xác thực; `Unverified`/`Rejected` có liên kết "Xác thực ngay"/"Gửi lại"; `Pending` ghi "Đang chờ Admin duyệt"; `Verified` chỉ hiện huy hiệu | `GET /api/student-verifications/mine` |
| 3 | Danh sách hồ sơ | Mỗi hồ sơ một thẻ, hồ sơ mặc định lên đầu, còn lại mới cập nhật trước. Thẻ gồm: nhãn mặc định, nhãn trạng thái duyệt, tiêu đề, môn (nối bằng dấu phẩy), cấp học, hình thức dạy, tỉnh + phường, học phí/buổi, số minh chứng, `updatedAtUtc`, lý do từ chối (khi `Rejected`), ô chọn trạng thái nhận dạy, các nút | `GET /api/tutor-profiles/mine` |

**Trạng thái** — rỗng: "Bạn chưa có hồ sơ nào. Tạo hồ sơ đầu tiên để phụ huynh tìm thấy bạn.",
kèm nút "Tạo hồ sơ". Lỗi tải [2] chỉ ẩn dải [2], không chặn [3].

**Hành vi**

1. **Nút theo trạng thái hồ sơ:**

   | Trạng thái | Sửa | Đặt mặc định | Gửi duyệt |
   | :-- | :-- | :-- | :-- |
   | `Draft` | ✓ | ✓ (nếu chưa mặc định) | ✓ — khóa nếu thiếu điều kiện BR-04 |
   | `PendingReview` | — (hiện "Đang chờ duyệt, chưa sửa được") | ✓ | — |
   | `Approved` | ✓ | ✓ | — |
   | `Rejected` | ✓ | ✓ | ✓ "Gửi duyệt lại" — khóa nếu thiếu BR-04 |

2. **Trạng thái nhận dạy:** đổi ô chọn là ghi ngay `PUT .../availability`, không hỏi lại. Đang
   gửi thì khóa ô của thẻ đó. Lỗi → trả ô về giá trị cũ, hiện dải lỗi. Hồ sơ chưa `Approved`
   có dòng phụ "Chỉ hiển thị cho phụ huynh khi hồ sơ đã duyệt."
3. **Đặt mặc định:** bấm là ghi, thành công thì danh sách tải lại (thẻ mặc định lên đầu).
4. **Gửi duyệt:** nút khóa khi thiếu điều kiện, kèm dòng "Cần bổ sung: minh chứng, phường/xã..."
   tính phía client từ dữ liệu hồ sơ. Bấm → `ConfirmDialog` "Gửi hồ sơ '<tiêu đề>' cho Admin
   duyệt? Trong lúc chờ duyệt bạn không sửa được hồ sơ." → `POST .../submit`. 400 → liệt kê
   `errors` (điều kiện còn thiếu do backend xác định). Thành công → nhãn chuyển "Chờ duyệt".
5. Mọi thao tác ghi xong làm mới query `["tutor-profiles", "mine"]`.

**Quy tắc liên quan** — BR-02, BR-04, BR-23, BR-25; D36.

---

### SCR-TUT-02 — Tạo / sửa hồ sơ

- **Mục đích:** Gia sư nhập nội dung hồ sơ và quản lý minh chứng.
- **Route:** `/tutor/profiles/new` (tạo), `/tutor/profiles/[id]` (sửa) · **Vai trò:** Gia sư
- **Yêu cầu:** FR-03, FR-04 · UC-02 · AC-PROFILE-01, AC-PROFILE-02, AC-PROFILE-04, AC-PROFILE-05,
  AC-PROFILE-07, AC-PROFILE-08
- **API:** `GET /api/subjects`, `GET /api/tutor-profiles/{id}`, `POST /api/tutor-profiles`,
  `PUT /api/tutor-profiles/{id}`, `POST /api/tutor-profiles/{id}/evidences`,
  `DELETE /api/tutor-profiles/{id}/evidences/{evidenceId}` (chờ S02-05)

**Bố cục**

```text
← Hồ sơ gia sư
Sửa hồ sơ  ● Bị từ chối                       [0] ⚠ Lý do từ chối: ...

[A] Thông tin hồ sơ
[1] Tiêu đề              [ Toán THPT & luyện thi đại học              ]
[2] Môn dạy (1–5)        [ ☐ Toán ☐ Vật lý ☐ Hóa học ☐ Tiếng Anh ... ]
[3] Cấp học              [ Chọn cấp học ▾ ]   [4] Hình thức [ Chọn ▾ ]
[5] Tỉnh/thành           [ Chọn tỉnh/thành ▾ ]
[6] Phường/xã (1–5)      [ Phường Bến Thành  ×] [ + Thêm phường/xã ]
[7] Học phí mong muốn    [ 200000 ] ₫/buổi
[8] Giới thiệu, kinh nghiệm [                                  ] 0/2000
                                            ( Hủy )  [9] ( Lưu )

[B] Minh chứng năng lực (tối đa 5)          — chỉ hiện khi hồ sơ đã được lưu
[10] Bang-diem.pdf   1,2 MB   ( Xem )  ( Gỡ )
     Giay-khen.jpg   800 KB   ( Xem )  ( Gỡ )
[11] ( + Tải lên minh chứng )  JPG, PNG, PDF · tối đa 5 MB mỗi tệp
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 0 | Nhãn trạng thái, lý do từ chối | Chỉ khi sửa | `GET /api/tutor-profiles/{id}` |
| 1 | Tiêu đề | 10–150 ký tự | — |
| 2 | Môn dạy | Nhiều lựa chọn từ danh mục, 1–5 môn | `GET /api/subjects` |
| 3 | Cấp học | `EducationLevel`, bắt đầu rỗng | — |
| 4 | Hình thức dạy | `TeachingMode`, bắt đầu rỗng | — |
| 5 | Tỉnh/thành | Danh mục 34 tỉnh/thành trong `src/lib/provinces.ts` (D37) | — |
| 6 | Phường/xã | 1–5 ô chữ, mỗi ô ≤ 100 ký tự. Ẩn khi hình thức là `Online` | — |
| 7 | Học phí | Số nguyên 50.000–2.000.000, bội số 1.000; hiện kèm bản định dạng "200.000 ₫" | — |
| 8 | Giới thiệu | ≤ 2000 ký tự, có bộ đếm | — |
| 9 | Nút Lưu | Tạo → `POST`; sửa → `PUT` | xem bên dưới |
| 10 | Danh sách minh chứng | Tên tệp, dung lượng; "Xem" mở URL ký ở tab mới | `GET /api/tutor-profiles/{id}` (trả `evidences[].url`) |
| 11 | Tải lên | Chọn nhiều tệp một lần, không quá số chỗ còn lại | `POST .../evidences` |

**Trạng thái** — hồ sơ không tồn tại hoặc của người khác (404): thay cả trang bằng `EmptyState`
"Không tìm thấy hồ sơ." kèm nút về SCR-TUT-01. Hồ sơ `PendingReview`: mọi ô chỉ đọc, ẩn nút Lưu,
Gỡ, Tải lên, kèm dải "Hồ sơ đang chờ duyệt, chưa sửa được."

**Hành vi**

1. Câu thông báo phía client khớp validator: "Tiêu đề từ 10 đến 150 ký tự", "Chọn từ 1 đến 5 môn",
   "Vui lòng chọn cấp học", "Vui lòng chọn hình thức dạy", "Vui lòng chọn tỉnh/thành", "Nhập ít
   nhất một phường/xã", "Học phí từ 50.000 đến 2.000.000 đồng, làm tròn đến nghìn", "Giới thiệu
   không quá 2000 ký tự".
2. **Tạo:** `POST` → 201 → chuyển `/tutor/profiles/<id mới>` (thay URL bằng `router.replace`) với
   dải "Đã lưu hồ sơ nháp. Tải lên minh chứng rồi gửi duyệt ở trang Hồ sơ gia sư." 409 (đã đủ 5)
   → hiện message, nút về SCR-TUT-01.
3. **Sửa hồ sơ `Approved`:** bấm Lưu → `ConfirmDialog` cảnh báo "Hồ sơ sẽ chuyển sang Chờ duyệt
   và tạm ẩn với phụ huynh cho tới khi Admin duyệt lại." (BR-25). Hồ sơ `Draft`/`Rejected` lưu
   không hỏi.
4. **Tải minh chứng:** kiểm phía client theo §4.5 trước khi gửi; gửi `multipart` trường `files`.
   Đang tải thì khóa [11], hiện vòng quay. Thành công → danh sách [10] tải lại. Chỉ hiện [11] khi
   hồ sơ `Draft` hoặc `Rejected` (BR-26).
5. **Gỡ minh chứng:** `ConfirmDialog` "Gỡ tệp '<tên>' khỏi hồ sơ?" → `DELETE`.
6. **Hủy / mũi tên quay lại:** có thay đổi chưa lưu thì hỏi (§4.3), rồi về SCR-TUT-01.
7. Không có nút Gửi duyệt trên trang này; gửi duyệt ở SCR-TUT-01 để gia sư thấy cả danh sách.

**Quy tắc liên quan** — BR-03, BR-04, BR-23 – BR-26; D16, D37.

---

### SCR-TUT-03 — Xác thực sinh viên

- **Mục đích:** Gia sư gửi minh chứng sinh viên và theo dõi kết quả.
- **Route:** `/tutor/verification` · **Vai trò:** Gia sư
- **Yêu cầu:** FR-02 · UC-18 · AC-VERIFY-01, AC-VERIFY-02, AC-VERIFY-03, AC-VERIFY-05,
  AC-VERIFY-07
- **API:** `GET /api/student-verifications/mine`, `POST /api/student-verifications` (chờ S02-03)

**Bố cục**

```text
Xác thực sinh viên
Gia sư đã xác thực có huy hiệu "Đã xác thực" trên hồ sơ, giúp phụ huynh tin tưởng hơn.

[1] Trạng thái: ● Bị từ chối — gửi lúc 12/11/2026 09:15
    ⚠ Lý do: Ảnh thẻ bị che mất mã số sinh viên.

[2] Gửi yêu cầu xác thực
    Trường đang học      [ Trường Đại học Công nghệ Thông tin – ĐHQG-HCM ]
    Mã số sinh viên      [ 22520001 ]
    Ảnh thẻ sinh viên hoặc giấy xác nhận  ( Chọn tệp )  the-sv.jpg 1,1 MB
    JPG, PNG, PDF · tối đa 5 MB
                                                  ( Gửi yêu cầu )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Trạng thái hiện tại | Nhãn trạng thái; `createdAtUtc`; khi `Rejected` có lý do; khi `Pending`/`Verified` có trường, mã số sinh viên đã gửi | `GET /api/student-verifications/mine` |
| 2 | Form gửi | Trường (2–150 ký tự), mã số sinh viên (3–20 ký tự, chữ và số), đúng 1 tệp | `POST /api/student-verifications` |

**Trạng thái** — `data: null` (chưa gửi lần nào): [1] ghi "Chưa xác thực". Form [2] chỉ hiện khi
`Unverified` hoặc `Rejected`; `Pending` thay [2] bằng "Yêu cầu đang chờ Admin duyệt. Bạn sẽ nhận
thông báo khi có kết quả."; `Verified` thay bằng huy hiệu "Đã xác thực sinh viên".

**Hành vi**

1. Câu thông báo phía client: "Tên trường từ 2 đến 150 ký tự", "Mã số sinh viên từ 3 đến 20 ký
   tự, chỉ gồm chữ và số", "Vui lòng chọn một tệp minh chứng", cùng các câu tệp ở §4.5.
2. Gửi → `ConfirmDialog` "Gửi yêu cầu xác thực? Sau khi gửi bạn không sửa được cho tới khi có kết
   quả." → `POST` multipart (`university`, `studentCode`, `file`).
3. 201 → làm mới `["student-verifications", "mine"]`, dải thành công. 409 (đã có yêu cầu chờ) →
   hiện message và làm mới.
4. Không có nút xem lại tệp đã gửi: gia sư không cần, và bớt một chỗ phải cấp URL ký.

**Quy tắc liên quan** — BR-03, BR-05; D16, D36.

---

### SCR-TUT-04 — Tìm tin tuyển

- **Mục đích:** Gia sư tìm tin đang tuyển hợp với mình, xếp theo điểm phù hợp, lưu tin để xem sau.
- **Route:** `/tutor/jobs` (tab "Tin đã lưu": `/tutor/jobs?tab=saved`) · **Vai trò:** Gia sư
- **Yêu cầu:** FR-07, FR-08, FR-34 · UC-03, UC-12 · AC-SEARCH-01 … AC-SEARCH-08
- **API:** `GET /api/subjects`, `GET /api/tutor-requests/search`, `GET /api/saved-tutor-requests`,
  `PUT /api/saved-tutor-requests/{requestId}`, `DELETE /api/saved-tutor-requests/{requestId}`
  (chờ S04-03)

**Bố cục**

```text
Tìm tin tuyển
[1] ( Tìm tin ) ( Tin đã lưu 4 )

[2] Bộ lọc
    Môn [ Tất cả ▾ ]  Cấp học [ Tất cả ▾ ]  Hình thức [ Tất cả ▾ ]
    Tỉnh/thành [ Tất cả ▾ ]  Phường/xã [            ]  Học phí từ [      ] đến [      ] ₫
    ( Xóa bộ lọc )                                                ( Áp dụng )
[3] ⓘ Hoàn thiện và gửi duyệt hồ sơ mặc định để xem điểm phù hợp.  (Hồ sơ gia sư →)
[4] 25 tin                                        Sắp xếp: [ Phù hợp nhất ▾ ]

[5] ┌──────────────────────────────────────────────────────────────────────┐
    │ [ 85 ] Phù hợp        Toán · THPT · Học sinh lớp 11       ☆ Lưu tin │
    │ Tại nhà · TP. Hồ Chí Minh — Phường Bến Thành · 2 buổi/tuần          │
    │ 150.000 – 250.000 ₫/buổi · Đăng 23/11/2026                          │
    │ Sinh viên năm 3 trở lên, dạy tối thứ 3, thứ 6...                     │
    │ ✓ Đã ứng tuyển                                     ( Xem chi tiết ) │
    └──────────────────────────────────────────────────────────────────────┘
[6] < 1 2 >
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Tab | "Tìm tin" (mặc định) và "Tin đã lưu" kèm `totalCount`; `aria-pressed`. Tab ghi vào query `tab` | `GET /api/saved-tutor-requests` |
| 2 | Bộ lọc | Mọi ô bắt đầu "Tất cả"/rỗng. Hình thức chỉ có `Offline`, `Online` (FR-07). Phường/xã chỉ bật khi đã chọn tỉnh/thành. Học phí số nguyên. Dưới `lg` bộ lọc gập trong nút "Bộ lọc (N)" | `GET /api/subjects` |
| 3 | Dải nhắc | Chỉ khi `scoringProfileId = null` | — |
| 4 | Số kết quả, sắp xếp | `totalCount`; `match` → "Phù hợp nhất" (mặc định), `newest` → "Mới nhất" | — |
| 5 | Danh sách | Mỗi tin một thẻ: điểm `matchingScore` (ẩn khi `null`), môn · cấp học · "Học sinh lớp N", hình thức + khu vực (tin `Online` ghi "Trực tuyến"), số buổi/tuần, khoảng học phí "/buổi", `approvedAtUtc`, `requirements` cắt 2 dòng, nhãn "Đã ứng tuyển" khi `hasOpenApplication`, nút lưu theo `isSaved` | `GET /api/tutor-requests/search` |
| 6 | Phân trang | Server, 20/trang | — |

Tab "Tin đã lưu": ẩn [2]–[4]; mỗi thẻ như [5] nhưng không có điểm, có `savedAtUtc`; tin
`isAvailable = false` mờ đi, nhãn "Tin không còn tuyển", không có "Xem chi tiết", chỉ còn "Bỏ lưu".

**Trạng thái** — tìm không có kết quả: "Không có tin nào khớp bộ lọc." kèm nút "Xóa bộ lọc"; chưa có
tin nào đang tuyển (không lọc): "Chưa có tin nào đang tuyển. Quay lại sau nhé.". Tab đã lưu rỗng:
"Bạn chưa lưu tin nào. Bấm ☆ trên một tin để lưu lại xem sau.".

**Hành vi**

1. Bộ lọc chỉ gửi khi bấm "Áp dụng" (không gọi API mỗi lần gõ); bộ lọc và trang ghi vào URL để
   quay lại giữ nguyên. Đổi bộ lọc hoặc sắp xếp → về trang 1.
2. Kiểm tra phía client: "Học phí từ không được lớn hơn học phí đến". Tham số rỗng không gửi.
3. **Lưu / bỏ lưu:** bấm là ghi (`PUT`/`DELETE`), không hỏi lại, cập nhật ngay trên thẻ rồi làm mới
   `["tutor-requests", "search"]` và `["saved-tutor-requests"]`. 404 (tin vừa rời `Recruiting`) →
   hiện message, làm mới danh sách.
4. "Xem chi tiết" sang SCR-TUT-05. Cả thẻ bấm được trên điện thoại.
5. Điểm phù hợp có tông theo mức: ≥ 70 `success`, 40–69 `info`, < 40 `neutral`; luôn kèm chữ
   "Phù hợp", không chỉ dựa vào màu.

**Quy tắc liên quan** — BR-07; D25, D37.

---

### SCR-TUT-05 — Chi tiết tin

- **Mục đích:** Gia sư đọc kỹ một tin, xem vì sao phù hợp, lưu tin và ứng tuyển bằng một hồ sơ đã
  duyệt.
- **Route:** `/tutor/jobs/[id]` · **Vai trò:** Gia sư
- **Yêu cầu:** FR-07, FR-08, FR-09, FR-34 · UC-03, UC-04 · AC-SEARCH-01, AC-SEARCH-03,
  AC-APPLY-01 … AC-APPLY-06
- **API:** `GET /api/tutor-requests/{id}`, `GET /api/tutor-profiles/mine`,
  `GET /api/tutor-applications/mine`, `POST /api/tutor-applications`,
  `PUT`/`DELETE /api/saved-tutor-requests/{id}` (chờ S04-03, S04-04)

**Bố cục**

```text
← Tìm tin tuyển
Toán · THPT — Học sinh lớp 11                                      [1] ☆ Lưu tin
[2] Tại nhà · TP. Hồ Chí Minh — Phường Bến Thành · 2 buổi/tuần
    150.000 – 250.000 ₫/buổi · Đăng 23/11/2026
[3] Yêu cầu với gia sư
    Sinh viên năm 3 trở lên, dạy tối thứ 3, thứ 6...
[4] Điểm phù hợp: 85/100 (theo hồ sơ "Toán THPT & luyện thi")
    Môn 50/50 · Khu vực 15/30 · Học phí 20/20

[5] Ứng tuyển                                    Phiếu đang chờ: 3/5
    Hồ sơ dùng để ứng tuyển [ Toán THPT & luyện thi đại học ▾ ]
    Lời giới thiệu [                                          ] 0/1000
    Nêu kinh nghiệm phù hợp với học sinh này và lịch bạn dạy được.
                                                       ( Gửi ứng tuyển )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Nút lưu | `isSaved`; như SCR-TUT-04 hành vi 3 | `PUT`/`DELETE` |
| 2 | Tóm tắt | Các trường FR-07; không có họ tên học sinh, địa chỉ, phụ huynh | `GET /api/tutor-requests/{id}` |
| 3 | Yêu cầu | `requirements`, văn bản thuần, giữ xuống dòng | như trên |
| 4 | Điểm phù hợp | `matchingScore`, `matchingBreakdown`; tên hồ sơ tính điểm lấy từ `GET /api/tutor-profiles/mine` theo `scoringProfileId`. Ẩn khi `null`, thay bằng dải nhắc như SCR-TUT-04 [3] | như trên |
| 5 | Form ứng tuyển | Ô chọn chỉ gồm hồ sơ `Approved` của mình, chọn sẵn hồ sơ mặc định nếu nó `Approved`, còn lại bắt đầu rỗng; lời giới thiệu 20–1000 ký tự, có bộ đếm; bộ đếm phiếu đang chờ từ `openCount` | `GET /api/tutor-profiles/mine`, `GET /api/tutor-applications/mine?pageSize=1`, `POST /api/tutor-applications` |

**Trạng thái** — 404: thay cả trang bằng `EmptyState` "Tin không còn tuyển hoặc không tồn tại."
kèm nút về SCR-TUT-04. Thay [5] theo điều kiện, theo thứ tự:

| Điều kiện | Hiện thay form |
| :-- | :-- |
| `hasOpenApplication = true` | "Bạn đã ứng tuyển tin này." kèm liên kết "Xem phiếu ứng tuyển" sang SCR-TUT-06 |
| Không có hồ sơ `Approved` | "Bạn cần một hồ sơ đã được duyệt để ứng tuyển." kèm nút sang SCR-TUT-01 |
| `openCount ≥ 5` | "Bạn đã có 5 phiếu đang chờ xử lý. Rút bớt phiếu hoặc chờ phụ huynh phản hồi." kèm liên kết SCR-TUT-06 |

**Hành vi**

1. Câu thông báo phía client: "Vui lòng chọn hồ sơ", "Lời giới thiệu từ 20 đến 1000 ký tự".
2. **Gửi ứng tuyển:** không hỏi lại (gia sư rút được khi phiếu còn chờ). `POST` → 201 → dải "Đã gửi
   ứng tuyển. Phụ huynh sẽ xem hồ sơ của bạn.", làm mới tin (`hasOpenApplication`) và
   `["tutor-applications"]`, thay [5] bằng dòng "Bạn đã ứng tuyển tin này.".
3. 403 (bị khóa tính năng, BR-10) → dải lỗi hiện message kèm ngày hết khóa, khóa form. 404/409 →
   hiện message ở khung lỗi phía trên form, làm mới tin và danh sách hồ sơ.
4. Lời giới thiệu có thay đổi mà rời trang → hỏi (§4.3).
5. Trạng thái nhận dạy của hồ sơ, xác thực sinh viên không chặn ứng tuyển (FR-09); ô chọn hồ sơ ghi
   kèm nhãn nhận dạy để gia sư tự cân nhắc.

**Quy tắc liên quan** — BR-07, BR-08, BR-10; D21, D25, D36.

---

### SCR-TUT-06 — Ứng tuyển của tôi

- **Mục đích:** Gia sư theo dõi các phiếu đã gửi, biết phụ huynh đã xem, mời dạy thử hay nhận
  chưa; rút phiếu còn chờ; nhắn tin với phụ huynh.
- **Route:** `/tutor/applications` · **Vai trò:** Gia sư
- **Yêu cầu:** FR-09, FR-10, FR-12, FR-14, FR-30 · UC-04 · AC-APPLY-01, AC-APPLY-02,
  AC-APPLY-07 … AC-APPLY-09
- **API:** `GET /api/tutor-applications/mine?status=&page=&pageSize=`,
  `GET /api/tutor-applications/{id}`, `POST /api/tutor-applications/{id}/withdraw`,
  `POST /api/conversations` (chờ S04-04; nhắn tin chờ S05-01)

**Bố cục**

```text
Ứng tuyển của tôi                                [1] Phiếu đang chờ: 3/5
[2] Trạng thái: [ Tất cả ▾ ]

[3] ┌──────────────────────────────────────────────────────────────────────┐
    │ ● Mời dạy thử                                   Cập nhật 24/11 20:10 │
    │ Toán · THPT · Học sinh lớp 11 — Tại nhà · TP. Hồ Chí Minh            │
    │ Hồ sơ: Toán THPT & luyện thi đại học · Gửi 23/11/2026 09:00          │
    │ 📅 Dạy thử 19:00 03/12/2026 — Buổi thử tại nhà, mang theo đề lớp 11. │
    │ ( Nhắn tin )  ( Xem tin )                     ⋯ Báo cáo vi phạm      │
    ├──────────────────────────────────────────────────────────────────────┤
    │ ● Đang chờ xử lý                                                     │
    │ Tiếng Anh · THCS ...                                                 │
    │ ( Xem tin )  ( Rút phiếu )                                           │
    └──────────────────────────────────────────────────────────────────────┘
[4] < 1 2 >
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Bộ đếm | `openCount`/5; đủ 5 thì tông `warning` kèm "Rút bớt phiếu để ứng tuyển tin mới" | `GET .../mine` |
| 2 | Lọc trạng thái | Ô chọn "Tất cả" (mặc định) và 7 trạng thái §2.4 business-rules, nhãn tiếng Việt; gửi qua `params.status` | — |
| 3 | Danh sách | Mới cập nhật trước. Thẻ: nhãn trạng thái §2.4, `updatedAtUtc`; tóm tắt tin; `profileTitle`, `createdAtUtc`; khi `TrialInvited`: thời điểm và ghi chú dạy thử; khi `Rejected`/`NotHired` có `decisionReason`: "Phụ huynh ghi: …"; `requestAvailable = false` thì "Tin không còn tuyển"; các nút | `GET .../mine`, `GET .../{id}` |
| 4 | Phân trang | Server, 20/trang | — |

**Trạng thái** — chưa có phiếu nào: "Bạn chưa ứng tuyển tin nào." kèm nút "Tìm tin tuyển" sang
SCR-TUT-04. Tab không có phiếu: "Không có phiếu nào ở trạng thái này.".

**Hành vi**

1. **Nút theo trạng thái phiếu:**

   | Trạng thái | Rút phiếu | Nhắn tin | Xem tin |
   | :-- | :-- | :-- | :-- |
   | `Pending` | ✓ | — | ✓ nếu `requestAvailable` |
   | `Viewed` | ✓ | ✓ | ✓ nếu `requestAvailable` |
   | `TrialInvited` | — | ✓ | ✓ nếu `requestAvailable` |
   | `Hired` | — | ✓ | — |
   | `Rejected`, `NotHired`, `Withdrawn` | — | ✓ "Xem tin nhắn" nếu đã có hội thoại | — |

   "Báo cáo vi phạm" (menu phụ ⋯) có ở mọi phiếu, sang SCR-COM-04 `?applicationId=<id>`.
2. **Rút phiếu:** `ConfirmDialog` (variant `danger`) "Rút phiếu ứng tuyển tin Toán · THPT? Phụ huynh
   sẽ không xét phiếu này nữa. Bạn có thể ứng tuyển lại sau." → `POST .../withdraw`. Thành công →
   dải "Đã rút phiếu.", làm mới `["tutor-applications"]`. 409 (phụ huynh vừa mời dạy thử) → hiện
   message, làm mới.
3. **Nhắn tin:** đã có `conversationId` thì sang thẳng SCR-COM-03 `?c=<conversationId>`; chưa có
   thì `POST /api/conversations` `{ applicationId }` rồi sang. Phiếu đã kết thúc chỉ hiện "Xem tin
   nhắn" khi có `conversationId`. 409 → hiện message, làm mới.
4. Đổi trạng thái lọc → về trang 1.
5. Phiếu `Hired` có nút "Tạo lộ trình" sang `/tutor/roadmaps?applicationId=<id>` (SCR-TUT-07, làm ở S07; trước đó ẩn).

**Quy tắc liên quan** — BR-08, BR-09; §2.4 business-rules; D21, D26.

---

### SCR-TUT-07 — Lộ trình và buổi học

- **Mục đích:** Gia sư theo dõi danh sách lộ trình học của mình và lập lộ trình nháp mới cho
  các phiếu đã được nhận dạy chính thức (`Hired`).
- **Route:** `/tutor/roadmaps` (nhận `?applicationId=<id>` để mở sẵn hộp thoại tạo lộ trình cho
  phiếu đó) · **Vai trò:** Gia sư
- **Yêu cầu:** FR-15, FR-16, FR-17 · UC-06 · AC-ROADMAP-01 … AC-ROADMAP-03, AC-ROADMAP-06
- **API:** `GET /api/learning-roadmaps/mine?status=&page=&pageSize=`,
  `GET /api/tutor-applications/mine?status=Hired&pageSize=50`, `POST /api/learning-roadmaps` (đã có
  trên `develop`)

**Bố cục**

```text
Lộ trình và buổi học                                  [1] ( + Tạo lộ trình )
Quản lý lộ trình đã lập, buổi học và tiến độ cho từng học sinh đã nhận dạy.

[2] ⓘ Bạn có 1 phiếu đã nhận dạy chưa lập lộ trình: Toán · THPT (Lớp 11). ( Lập ngay → )
[3] ( Tất cả ) ( Nháp ) ( Chờ phụ huynh duyệt ) ( Đang học ) ( Đã kết thúc )

[4] ┌──────────────────────────────────────────────────────────────────────┐
    │ ● Đang học                               Cập nhật 05/12/2026 19:00 │
    │ Toán · Học sinh Nguyễn Minh An (Lớp 11)                              │
    │ Phụ huynh: Trần Thị B · Bắt đầu 08/12/2026 · 200.000 ₫/buổi         │
    │                                                     ( Xem chi tiết ) │
    └──────────────────────────────────────────────────────────────────────┘
[5] < 1 2 >

[6] Hộp thoại "Tạo lộ trình học" (Modal size="xl")
    Phiếu nhận dạy     [ Toán · Học sinh Nguyễn Minh An (Lớp 11) ▾ ]
    Mục tiêu           [                                          ] 0/1000
    Lịch học (1–7)     Thứ [ Thứ Ba ▾ ] Từ [ 19:00 ] Đến [ 20:30 ]  ( Gỡ )
                       ( + Thêm khung lịch )
    Ghi chú lịch       [                                          ] 0/500
    Học phí mỗi buổi   [ 200000 ] ₫/buổi   Ngày bắt đầu [ 2026-12-08 ] Kết thúc [ ]
    Kế hoạch theo tuần (1–52)
      Tuần [ 1 ] · Số buổi [ 2 ] · Nội dung [                      ] ( Gỡ )
      ( + Thêm tuần )
                                                ( Hủy )  ( Lưu lộ trình nháp )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Nút tạo lộ trình | Mở [6]. Khóa nếu không có phiếu `Hired` nào có `roadmapId = null`, kèm gợi ý | `GET /api/tutor-applications/mine?status=Hired&pageSize=50` |
| 2 | Dải nhắc | Chỉ hiện khi có ít nhất 1 phiếu `Hired` có `roadmapId = null`; bấm "Lập ngay" mở [6] chọn sẵn phiếu đầu tiên | như trên |
| 3 | Tab trạng thái | `Tất cả` (mặc định), `Draft` (Nháp), `PendingParent` (Chờ phụ huynh duyệt), `Active` (Đang học), `Ended` (Đã kết thúc); `aria-pressed` | — |
| 4 | Danh sách | Mới cập nhật trước (`updatedAtUtc` giảm dần). Thẻ: nhãn trạng thái (§4.4), `updatedAtUtc`; `subjectName`, `studentName`, `studentGradeLevel`; `counterpart.fullName`, `startDate`, `feePerSession` (`/buổi`); nút "Xem chi tiết" sang SCR-TUT-08 (khi `Active`, thêm nút "Buổi học" sang `?tab=sessions` ở S08-04) | `GET /api/learning-roadmaps/mine` |
| 5 | Phân trang | Server, 20/trang | — |
| 6 | Hộp thoại tạo lộ trình | Chọn phiếu `Hired` chưa có lộ trình (tự chọn nếu có `?applicationId=`); đủ trường FR-16 (`goal`, `scheduleSlots`, `scheduleNote`, `feePerSession`, `startDate`, `endDate`) và FR-17 (`planItems`) | `POST /api/learning-roadmaps` |

**Trạng thái** — chưa có lộ trình và chưa có phiếu `Hired`: `EmptyState` "Bạn chưa có lộ trình học
nào. Khi phụ huynh nhận bạn dạy chính thức, bạn có thể lập lộ trình tại đây." kèm nút sang
SCR-TUT-06. Đã có phiếu `Hired` nhưng chưa tạo lộ trình: "Chưa có lộ trình nào. Bấm 'Tạo lộ trình'
để bắt đầu.". Tab lọc không có lộ trình: "Không có lộ trình nào ở trạng thái này.".

**Hành vi**

1. **Câu thông báo phía client ở [6]** (khớp validator `learning_roadmaps.py` — FR-16, FR-17):
   - "Vui lòng chọn phiếu nhận dạy"
   - "Mục tiêu từ 10 đến 1000 ký tự"
   - "Cần ít nhất một khung lịch học", "Giờ kết thúc phải sau giờ bắt đầu", "Các khung lịch cùng ngày không được chồng nhau"
   - "Ghi chú lịch không quá 500 ký tự"
   - "Học phí từ 50.000 đến 2.000.000 đồng, bội số của 1.000"
   - "Vui lòng chọn ngày bắt đầu", "Ngày kết thúc phải từ ngày bắt đầu trở đi"
   - "Cần ít nhất một mục kế hoạch tuần", "Số tuần từ 1 đến 52 và không được trùng", "Số buổi mỗi tuần từ 1 đến 7", "Nội dung tuần từ 1 đến 1000 ký tự"
2. **Lưu tạo lộ trình:** `POST /api/learning-roadmaps` → 201 → đóng [6], làm mới
   `["learning-roadmaps"]` và `["tutor-applications"]`, chuyển sang `/tutor/roadmaps/<id mới>`
   (SCR-TUT-08) để gia sư kiểm tra lại rồi gửi duyệt. 400 → liệt kê `errors` trong khung lỗi
   phía trên form. 409 (phiếu vừa có lộ trình hoặc không `Hired`) → hiện message, làm mới danh sách.
3. Đổi tab → về trang 1. Có thay đổi chưa lưu trong [6] mà bấm Hủy/đóng → hỏi (§4.3).
4. Trên điện thoại: các ô lịch học và kế hoạch tuần xếp dọc từng thẻ nhỏ, nút chính cao ≥ 44 px
   (`min-h-11`).

**Quy tắc liên quan** — BR-11, BR-12; §2.5 business-rules; D24, D34.

---

### SCR-TUT-08 — Chi tiết lộ trình

- **Mục đích:** Gia sư chỉnh sửa và gửi duyệt lộ trình nháp, đánh dấu hoàn thành kế hoạch tuần,
  lên lịch/ghi nhận/đổi lịch buổi học, nhập điểm kiểm tra, tạo báo cáo tiến độ, đánh giá phụ huynh
  và phản hồi đánh giá phụ huynh viết cho mình.
- **Route:** `/tutor/roadmaps/[id]` (nhận `?tab=plan|sessions|progress`, mặc định `plan`) ·
  **Vai trò:** Gia sư
- **Yêu cầu:** FR-15–FR-23, FR-27, FR-28 · UC-06, UC-07, UC-08, UC-09 · AC-ROADMAP-03 …
  AC-ROADMAP-09, AC-SESSION-01 … AC-SESSION-03, AC-SESSION-06 … AC-SESSION-08, AC-PROGRESS-01 …
  AC-PROGRESS-05, AC-REVIEW-01 … AC-REVIEW-05
- **API:**
  - `S07-04` (đã có): `GET /api/learning-roadmaps/{id}`, `PUT /api/learning-roadmaps/{id}`,
    `POST /api/learning-roadmaps/{id}/submit`,
    `PUT /api/learning-roadmaps/{id}/plan-items/{itemId}/completion`
  - `S09-02`: `POST /api/learning-roadmaps/{id}/end` (chờ S09-02; trước đó ẩn nút kết thúc)
  - `S08-04` (chờ S07-03): `GET /api/learning-roadmaps/{id}/sessions`,
    `POST /api/learning-roadmaps/{id}/sessions/generate`,
    `POST /api/learning-roadmaps/{id}/sessions/schedule`,
    `POST /api/learning-roadmaps/{id}/sessions`, `POST /api/class-sessions/{id}/record`,
    `POST /api/class-sessions/{id}/cancel`, `POST /api/class-sessions/{id}/reschedule-requests`,
    `POST /api/reschedule-requests/{id}/accept`, `POST /api/reschedule-requests/{id}/reject`
  - `S09-04` (chờ S07-01, S08-01): `GET /api/learning-roadmaps/{id}/assessments`,
    `POST /api/learning-roadmaps/{id}/assessments`, `PUT /api/assessments/{id}`,
    `GET /api/learning-roadmaps/{id}/progress-reports`,
    `POST /api/learning-roadmaps/{id}/progress-reports`
  - `S10-06` (đã có trên `develop`, BE S09-01): `GET /api/learning-roadmaps/{id}/reviews`,
    `POST /api/learning-roadmaps/{id}/reviews`, `POST /api/reviews/{id}/reply`; khối
    `relation.counterpart.reputation` của `GET /api/learning-roadmaps/{id}`

**Bố cục**

```text
← Lộ trình và buổi học
[1] Toán · Học sinh Nguyễn Minh An (Lớp 11)                            ● Đang học
    Phụ huynh: Trần Thị B · 📞 0987 654 321 · Tại nhà: 12 Lê Lợi, P. Bến Thành, TP. HCM
    Uy tín phụ huynh: 86,5/100 · ★ 4,5 (2 đánh giá)
    200.000 ₫/buổi · Bắt đầu 08/12/2026                [ ( Gửi duyệt ) | ( Kết thúc lộ trình ) ]
[2] ⚠ Góp ý của phụ huynh: Xin đổi lịch sang thứ Bảy. (chỉ hiện khi Draft có parentFeedback)

[7] Đánh giá (chỉ khi Active hoặc Ended)
    ┌ Bạn đánh giá phụ huynh ──────────────┐ ┌ Phụ huynh đánh giá bạn ───────────────┐
    │ ★★★★☆ · 10/12/2026                    │ │ ★★★★★ · Trần Thị B · 09/12/2026       │
    │ Phụ huynh hợp tác tốt...              │ │ Dạy dễ hiểu, đúng giờ.                │
    │ ↳ Phản hồi của phụ huynh: Cảm ơn thầy │ │ ↳ ( Phản hồi )                        │
    └───────────────────────────────────────┘ └───────────────────────────────────────┘
    (chưa đánh giá và canReview: "Bạn chưa đánh giá phụ huynh."  ( Viết đánh giá ))

[3] ( Lộ trình & Kế hoạch )  ( Buổi học & Đổi lịch )  ( Điểm số & Tiến độ )

[4] Tab "Lộ trình & Kế hoạch" (S07-04)
    - Khi Draft: form sửa thông tin FR-16 & danh sách planItems FR-17 + nút ( Lưu thay đổi )
    - Khi PendingParent/Active/Ended: chỉ đọc thông tin + danh sách kế hoạch tuần
      [☑] Tuần 1 (2 buổi): Ôn tập nền tảng ...         [☐] Tuần 2 (2 buổi): ...

[5] Tab "Buổi học & Đổi lịch" (S08-04)
    Lọc: [ Tất cả ▾ ]  ( Sinh thêm 4 tuần lịch ) ( + Lên lịch buổi ) ( + Ghi nhận buổi học )
    - Bảng (xl) / thẻ (< xl): Thời gian · Trạng thái · Nội dung dạy · Tiếp thu · Đổi lịch · Nút

[6] Tab "Điểm số & Tiến độ" (S09-04)
    - Dải trạng thái tiến độ (FR-23): Đúng tiến độ / ⚠ Cảnh báo lệch tiến độ (Tuần ...)
    - Biểu đồ điểm kiểm tra (so với mục tiêu) + bảng bài kiểm tra + nút ( + Nhập điểm )
    - Danh sách báo cáo tiến độ tuần/tùy chọn + nút ( + Tạo báo cáo tiến độ )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Đầu trang, liên hệ | Tên môn, học sinh + lớp, nhãn trạng thái lộ trình; `relation` (tên, SĐT phụ huynh, địa chỉ dạy, hình thức, số buổi/tuần, yêu cầu gốc); điểm uy tín phụ huynh `relation.counterpart.reputation` (hành vi 7); `feePerSession`, `startDate`, `endDate`, `endedAtUtc`; nút hành động theo trạng thái | `GET /api/learning-roadmaps/{id}` |
| 2 | Dải góp ý | Chỉ hiện khi `parentFeedback` khác rỗng (`Draft` bị trả về sửa) | như trên |
| 3 | Thanh tab | Ba tab (`plan`, `sessions`, `progress`), ghi vào query `?tab=` | — |
| 4 | Tab Lộ trình & Kế hoạch | Nội dung FR-16; danh sách `planItems` theo `weekNumber` tăng dần. Khi `Active`, mỗi mục có checkbox `isDone` | `PUT /api/learning-roadmaps/{id}`, `PUT .../plan-items/{itemId}/completion` |
| 5 | Tab Buổi học & Đổi lịch | Lọc theo 5 trạng thái buổi; danh sách buổi sắp mới nhất trước; hộp thoại ghi nhận buổi, lên lịch buổi, đề nghị đổi lịch | `GET/POST .../sessions`, `POST .../record`, `POST .../cancel`, `POST .../reschedule-requests`, `accept`/`reject` |
| 6 | Tab Điểm số & Tiến độ | Dải `scheduleStatus` (FR-23); biểu đồ cột bằng HTML/Tailwind thuần (so `score` và `targetScore`, không cài thư viện ngoài — D03); bảng bài kiểm tra (`formatScore`); danh sách báo cáo tiến độ (`formatPercent`, `formatScore`) | `GET/POST .../assessments`, `PUT /api/assessments/{id}`, `GET/POST .../progress-reports` |
| 7 | Khối Đánh giá | Nằm giữa [2] và thanh tab [3], không phụ thuộc tab đang mở (thông báo đánh giá mới dẫn về trang không kèm `?tab=`). Chỉ hiện khi lộ trình `Active` hoặc `Ended`. Hai ô: `myReview` ("Bạn đánh giá phụ huynh") và `receivedReview` ("Phụ huynh đánh giá bạn"); `canReview` bật nút "Viết đánh giá"; `receivedReview.reply === null` bật nút "Phản hồi" | `GET/POST .../reviews`, `POST /api/reviews/{id}/reply` |

**Trạng thái** — 404: `EmptyState` "Không tìm thấy lộ trình." kèm nút về SCR-TUT-07. Chưa `Active`:
ở tab [5] hiện dải "Lộ trình cần được phụ huynh đồng ý trước khi lên lịch hoặc ghi nhận buổi
học."; ở tab [6] khóa các nút nhập điểm và tạo báo cáo. Rỗng tab [5]: "Chưa có buổi học nào.".
Rỗng bài kiểm tra: "Chưa có bài kiểm tra nào. Nhập điểm để theo dõi biểu đồ tiến bộ.". Rỗng báo
cáo: "Chưa có báo cáo tiến độ nào. Hệ thống sẽ tự tổng hợp vào Chủ nhật hằng tuần.". Khối [7]:
đang tải → `LoadingSpinner` nhỏ trong khối; lỗi tải → `ErrorAlert` "Không tải được đánh giá." kèm
"Thử lại", phần còn lại của trang vẫn dùng được.

**Hành vi**

1. **Sửa & gửi lộ trình (`Draft` — S07-04):**
   - Bấm Lưu → `PUT /api/learning-roadmaps/{id}` (validation như SCR-TUT-07). Có thay đổi chưa
     lưu mà bấm Gửi duyệt → nhắc lưu trước hoặc lưu xong mới gửi.
   - Bấm "Gửi phụ huynh duyệt": kiểm client `startDate >= hôm nay` (giờ VN qua
     `getTodayVietnamDateString()`; sai → báo ngay "Ngày bắt đầu phải từ hôm nay trở đi"), rồi
     `ConfirmDialog` "Gửi lộ trình học cho phụ huynh duyệt? Trong lúc chờ duyệt bạn không sửa được
     nội dung." → `POST .../submit`. Thành công → làm mới `["learning-roadmaps"]`, dải "Đã gửi lộ
     trình cho phụ huynh.".
2. **Đánh dấu kế hoạch tuần (`Active` — S07-04):** bấm checkbox một tuần → gọi ngay
   `PUT .../plan-items/{itemId}/completion` `{ isDone }`, không hỏi lại; khóa ô trong lúc gửi; lỗi
   → hoàn lại trạng thái ô cũ, hiện message.
3. **Kết thúc lộ trình (`Active` — S09-02):** `ConfirmDialog` (variant `warning`) "Kết thúc lộ
   trình học của Nguyễn Minh An? Các buổi học đã lên lịch sắp tới sẽ bị hủy và không thể ghi nhận
   thêm buổi mới." → `POST .../end`. Thành công → làm mới lộ trình và buổi học.
4. **Buổi học & Đổi lịch (S08-04):**
   - **Ghi nhận buổi (`Scheduled` có `canRecord = true`, hoặc "+ Ghi nhận buổi học"):** mở hộp
     thoại nhập `taughtContent` (5–2000 ký tự), `homework` (≤ 1000 ký tự), `understandingLevel` (ô
     chọn 1–5 bắt đầu rỗng), `tutorNote` (≤ 1000 ký tự); nếu tạo trực tiếp cần thêm ngày và giờ
     bắt đầu/kết thúc (phải `≤ hiện tại`, `endTime > startTime`). Thành công → dải "Đã ghi nhận
     buổi học và gửi phụ huynh xác nhận.", làm mới `["class-sessions", id]`.
   - **Lên lịch / Sinh thêm lịch:** bấm "Sinh thêm 4 tuần lịch" → `POST .../sessions/generate` →
     hiện số buổi mới tạo. Bấm "+ Lên lịch buổi" → chọn ngày giờ tương lai → `POST .../sessions/schedule`.
   - **Đề nghị đổi lịch (FR-20):** chỉ bật ở buổi `Scheduled` trước giờ học ≥ 2 giờ và chưa có đề
     nghị `Pending`.
     - Nếu `myRescheduleCount === 0`: hộp thoại nhập giờ bắt đầu mới, giờ kết thúc mới và `reason`
       (1–500 ký tự) → `POST /api/class-sessions/{sessionId}/reschedule-requests` → 201, thông báo
       phụ huynh.
     - Nếu `myRescheduleCount === 1`: hiển thị cảnh báo rõ "Bạn đã dùng 1 lượt đổi lịch cho buổi
       này. Đề nghị lần thứ hai sẽ chuyển buổi học sang Đã hủy để hai bên tự sắp xếp lại." và yêu
       cầu xác nhận qua `ConfirmDialog` (variant `danger`) trước khi gọi API.
   - **Phản hồi đề nghị đổi lịch từ phụ huynh (`canRespond = true`):** `ConfirmDialog` "Chấp
     nhận đổi buổi học sang <giờ mới>?" → `POST .../accept` hoặc "Từ chối đề nghị đổi lịch, giữ
     nguyên giờ cũ?" → `POST .../reject`.
   - **Hủy buổi đang khiếu nại (`canCancel = true`):** `ConfirmDialog` (variant `danger`) "Hủy
     buổi học đang khiếu nại này? Buổi đã hủy sẽ không tính vào học phí." → `POST .../cancel`.
5. **Điểm kiểm tra & Báo cáo tiến độ (S09-04):**
   - **Nhập / sửa điểm (FR-21):** hộp thoại gồm `title` (2–150 ký tự), `testDate` (`yyyy-MM-dd`,
     từ `startDate` đến hôm nay giờ VN), `score` (0–10, tối đa 2 chữ số thập phân), `targetScore`
     (tùy chọn, 0–10), `note` (≤ 500 ký tự) → `POST .../assessments` hoặc `PUT /api/assessments/{aid}`.
   - **Tạo báo cáo tiến độ (FR-22):** hộp thoại chọn `periodStart`, `periodEnd` (`startDate <=
     periodStart <= periodEnd <= hôm nay`) và `tutorComment` (≤ 1000 ký tự) → `POST
     .../progress-reports`. Không có nút xuất PDF (D17).
6. **Đánh giá (FR-27 — S10-06):** khối [7] gọi `GET .../reviews` (query key `["learning-roadmaps",
   roadmapId, "reviews"]`, cùng tiền tố với chi tiết lộ trình) khi lộ trình `Active` hoặc `Ended`; `Draft`, `PendingParent` không gọi và không hiện
   khối. Khối này dùng chung cho SCR-TUT-08 và SCR-PAR-07, chỉ khác tên bên kia ("phụ huynh" /
   "gia sư").
   - **Hiển thị một đánh giá:** số sao bằng 5 ký tự ★/☆ kèm `aria-label` "4 trên 5 sao"; ngày
     `createdAtUtc` (dd/MM/yyyy, giờ VN); `comment` (`whitespace-pre-wrap`, `break-words`; `null` →
     "Không có nhận xét."); ô "Phụ huynh đánh giá bạn" có thêm `reviewerName`. Có `reply` → dòng
     "Phản hồi của …: <reply>" kèm ngày `repliedAtUtc`.
   - **Ô "Bạn đánh giá phụ huynh":** có `myReview` → hiện đánh giá; không có mà `canReview = true`
     → câu "Bạn chưa đánh giá phụ huynh." và nút "Viết đánh giá"; không có mà `canReview = false`
     → câu "Bạn có thể đánh giá sau khi lộ trình có ít nhất một buổi học hoàn thành.".
   - **Ô "Phụ huynh đánh giá bạn":** không có `receivedReview` → "Phụ huynh chưa đánh giá bạn.". Có
     mà `reply === null` → nút "Phản hồi". Dưới đánh giá nhận được có liên kết nhỏ "Nội dung
     không phù hợp? Báo cáo vi phạm" sang SCR-COM-04 `?applicationId=<applicationId của lộ trình>`
     (MVP không kiểm duyệt đánh giá, nội dung xúc phạm đi qua FR-30).
   - **Viết đánh giá:** `Modal` gồm ô chọn sao bắt buộc (nhóm 5 nút ★ có `role="radiogroup"`, mỗi
     nút `role="radio"` + `aria-checked`, ban đầu chưa chọn, dưới hiện nhãn 1 "Rất không hài lòng",
     2 "Không hài lòng", 3 "Bình thường", 4 "Hài lòng", 5 "Rất hài lòng") và `comment` (không bắt
     buộc, ≤ 1000 ký tự sau khi bỏ khoảng trắng hai đầu, có bộ đếm). Gợi ý cố định "Đánh giá hiện
     ngay cho phụ huynh và không sửa, xóa được sau khi gửi.". Câu client: "Vui lòng chọn số sao",
     "Nhận xét không quá 1000 ký tự". Gửi → `POST .../reviews` `{ stars, comment }` (chỉ hai trường;
     không gửi id người được đánh giá). 201 → đóng hộp thoại, dải "Đã gửi đánh giá.", làm mới
     `["learning-roadmaps"]` (gồm khối đánh giá và điểm uy tín bên kia ở [1]). 409 ("Bạn đã
     đánh giá lộ trình này.", "Lộ trình chưa có buổi học hoàn thành nên chưa đánh giá được.") →
     hiện message trong hộp thoại, làm mới `["learning-roadmaps"]`.
   - **Phản hồi:** `Modal` có `reply` bắt buộc 1–1000 ký tự sau khi bỏ khoảng trắng hai đầu, có bộ
     đếm; hiện lại đánh giá đang phản hồi phía trên ô nhập; gợi ý "Mỗi đánh giá chỉ phản hồi được
     một lần và không sửa được sau khi gửi.". Câu client: "Phản hồi từ 1 đến 1000 ký tự". Gửi →
     `POST /api/reviews/{receivedReview.id}/reply` `{ reply }`. 200 → đóng hộp thoại, dải "Đã gửi
     phản hồi.", làm mới `["learning-roadmaps"]`. 409 "Đánh giá này đã được phản hồi." → hiện
     message, làm mới.
   - Nút gửi khóa trong lúc gửi; đóng hộp thoại khi đang gõ dở thì không hỏi lại (nội dung ngắn).
7. **Điểm uy tín bên kia (FR-28 — S10-06):** ở [1] hiện "Uy tín phụ huynh: <score>/100 · ★
   <averageStars> (<reviewCount> đánh giá)" từ `relation.counterpart.reputation`. `score` dùng
   `formatScore` (tối đa 2 chữ số thập phân, dấu phẩy); `reviewCount === 0` → chỉ hiện "Uy tín phụ
   huynh: Chưa có đánh giá", bỏ phần sao; đã có đánh giá mà `score === null` → "Chưa có điểm" kèm
   phần sao. Có chú thích (dòng phụ khi bấm biểu tượng ⓘ) "Điểm 0–100 tính từ đánh giá, tỷ lệ buổi học hoàn thành và số lần bị
   xử lý vi phạm.". Chỉ đọc, không có thao tác.

**Quy tắc liên quan** — BR-11 – BR-16, BR-19, BR-22; §2.5, §2.6 business-rules; D15, D17, D22,
D27, D29, D30, D34, D35.

---

### SCR-TUT-09 — Học phí

- **Mục đích:** Gia sư theo dõi các kỳ học phí hằng tháng của mình và xác nhận đã nhận tiền khi
  phụ huynh ghi nhận thanh toán.
- **Route:** `/tutor/tuition` (nhận `?status=Unpaid|Overdue|Paid&roadmapId=<id>&page=`) ·
  **Vai trò:** Gia sư
- **Yêu cầu:** FR-24, FR-25 (phần gia sư), FR-26 · UC-16 · AC-TUITION-02, AC-TUITION-05 …
  AC-TUITION-07
- **API (chờ S08-03):** `GET /api/tuition-invoices/mine?status=&roadmapId=&page=&pageSize=`,
  `GET /api/tuition-invoices/{id}`, `POST /api/tuition-invoices/{id}/confirm-payment`;
  `GET /api/learning-roadmaps/mine?pageSize=100` cho ô lọc lộ trình (đã có trên `develop`)

**Bố cục**

```text
Học phí
Học phí tính theo tháng từ các buổi học đã hoàn thành. Phụ huynh thanh toán trước ngày 7 tháng sau.

[1] ⚠ Có 2 thanh toán chờ bạn xác nhận đã nhận tiền.               ( Xem ngay )
[2] ( Tất cả ) ( Chưa thanh toán ) ( Quá hạn ) ( Đã thanh toán )    Lộ trình [ Tất cả ▾ ]

[3] ┌──────────────────────────────────────────────────────────────────────┐
    │ Tháng 11/2026                                       ● Đã thanh toán │
    │ Toán · Học sinh Nguyễn Minh An · Phụ huynh Trần Thị B                │
    │ 5 buổi × 200.000 ₫ = 1.000.000 ₫ · Hạn 07/12/2026                   │
    │ Chuyển khoản · Mã GD VCB123456 · 05/12/2026 20:15                    │
    │ ⓘ Chờ bạn xác nhận đã nhận tiền                                      │
    │                          ( Xem các buổi )  ( Xác nhận đã nhận tiền ) │
    └──────────────────────────────────────────────────────────────────────┘
[4] < 1 2 >

[5] Hộp thoại "Học phí tháng 11/2026" (Modal size="lg", chỉ xem)
    Toán · Học sinh Nguyễn Minh An · 5 buổi × 200.000 ₫ = 1.000.000 ₫
    Thứ Ba, 04/11/2026 19:00–20:30 · Phương trình bậc hai · Xác nhận 05/11/2026 08:00
    ...
                                                                    ( Đóng )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Dải nhắc xác nhận | Tông `info`; hiện khi có kỳ `Paid` mà `payment.confirmedByTutorAtUtc = null`. Đếm bằng một query riêng `status=Paid&pageSize=100` lọc ở client. "Xem ngay" chuyển tab `Paid` | `GET /api/tuition-invoices/mine` |
| 2 | Tab trạng thái, ô lọc lộ trình | Tab `Tất cả` (mặc định), `Unpaid`, `Overdue`, `Paid`, `aria-pressed`. Ô lộ trình liệt kê "Môn · Học sinh" của mọi lộ trình, mặc định "Tất cả" | `GET /api/learning-roadmaps/mine?pageSize=100` |
| 3 | Danh sách kỳ | Thứ tự backend (kỳ mới trước). Thẻ: "Tháng MM/yyyy" từ `periodMonth`, nhãn trạng thái (§4.4); `subjectName`, `studentName`, `counterpart.fullName`; `sessionCount × feePerSession = amount`, `dueDate`. Khi có `payment`: phương thức (§4.4), `transactionCode` nếu có, `paidAtUtc`, và dòng "Chờ bạn xác nhận đã nhận tiền" hoặc "Bạn đã xác nhận ngày dd/MM/yyyy". Kỳ `Overdue` thêm dòng tông `danger` "Quá hạn từ dd/MM/yyyy" (ngày sau `dueDate`) | như trên |
| 4 | Phân trang | Server, 20/trang | — |
| 5 | Hộp thoại các buổi tính tiền | `completedSessions` theo thời gian tăng dần: ngày giờ học, `taughtContent` (cắt 1 dòng, bấm mở rộng), `confirmedAtUtc` | `GET /api/tuition-invoices/{id}` |

**Trạng thái** — chưa có kỳ nào: `EmptyState` "Chưa có kỳ học phí nào. Kỳ học phí được tạo vào ngày
1 hằng tháng từ các buổi học đã hoàn thành của tháng trước." kèm nút sang SCR-TUT-07. Tab hoặc lộ
trình không có kỳ: "Không có kỳ học phí nào phù hợp bộ lọc." kèm nút "Xóa bộ lọc". Lỗi
`GET /api/tuition-invoices/{id}` trong [5]: `ErrorAlert` trong hộp thoại, nút "Thử lại".

**Hành vi**

1. Đổi tab hoặc lộ trình → về trang 1, ghi vào query.
2. **Xác nhận đã nhận tiền:** nút chỉ có khi `payment` khác `null` và `confirmedByTutorAtUtc =
   null`. `ConfirmDialog` "Xác nhận bạn đã nhận 1.000.000 ₫ học phí tháng 11/2026 của Nguyễn Minh
   An? Chỉ xác nhận khi đã nhận đủ tiền; không hủy được sau khi xác nhận." → `POST
   .../confirm-payment`. Thành công → dải "Đã xác nhận nhận tiền.", làm mới `["tuition-invoices"]`.
   409 → hiện message trong hộp thoại, làm mới.
3. Chưa nhận được tiền dù phụ huynh đã ghi nhận: dòng gợi ý dưới nút "Chưa nhận được tiền? Nhắn
   tin cho phụ huynh hoặc báo cáo vi phạm." — "Nhắn tin" sang SCR-COM-03, "báo cáo vi phạm" sang
   SCR-COM-04 với `?applicationId=` của lộ trình (lấy từ `GET /api/learning-roadmaps/{roadmapId}`
   khi bấm).
4. Gia sư không có nút ghi nhận thanh toán hay sửa số tiền (FR-25, CC-04).

**Quy tắc liên quan** — BR-17, BR-18, BR-SCOPE-02; §2.7 business-rules; D14, D28.

---

## 7. Phụ huynh

Không có bộ chọn học sinh dùng chung giữa các màn hình (chốt mục 2 của §10): mỗi màn hình cần
lọc theo học sinh tự có ô chọn riêng, bắt đầu ở "Tất cả học sinh", không nhớ lựa chọn khi đổi
trang.

### SCR-PAR-01 — Học sinh của tôi

- **Mục đích:** Phụ huynh khai báo học sinh để đăng tin tìm gia sư cho từng học sinh.
- **Route:** `/parent/students` · **Vai trò:** Phụ huynh
- **Yêu cầu:** FR-05 · UC-14 · AC-REQUEST-01, AC-REQUEST-02, AC-REQUEST-03
- **API:** `GET /api/students/mine`, `POST /api/students`, `PUT /api/students/{id}` (chờ S03-03)

**Bố cục**

```text
Học sinh của tôi                                         [1] ( + Thêm học sinh )
Thêm học sinh trước khi đăng tin tìm gia sư cho học sinh đó.

[2] ┌──────────────────────────────────────────────────────────────────────┐
    │ Nguyễn Minh An                                                       │
    │ Lớp 11                                                               │
    │ ( Sửa )  ( Đăng tin cho học sinh này )                               │
    ├──────────────────────────────────────────────────────────────────────┤
    │ Nguyễn Minh Châu                                                     │
    │ Lớp 6                                                                │
    │ ( Sửa )  ( Đăng tin cho học sinh này )                               │
    └──────────────────────────────────────────────────────────────────────┘

[3] Hộp thoại "Thêm học sinh" / "Sửa học sinh"
    Họ và tên    [                    ]
    Lớp          [ Chọn lớp ▾ ]
                                     ( Hủy )  ( Lưu )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Nút thêm | Mở [3] trống | — |
| 2 | Danh sách | Mỗi học sinh một thẻ: `fullName`, "Lớp `gradeLevel`". Thứ tự backend trả (thêm trước lên trước). Không phân trang | `GET /api/students/mine` |
| 3 | Hộp thoại | Họ và tên (2–100 ký tự sau khi bỏ khoảng trắng); Lớp: ô chọn "Lớp 1" … "Lớp 12", bắt đầu rỗng | `POST /api/students`, `PUT /api/students/{id}` |

**Trạng thái** — rỗng: "Bạn chưa thêm học sinh nào. Thêm học sinh để đăng tin tìm gia sư.", kèm
nút "Thêm học sinh".

**Hành vi**

1. Câu thông báo phía client: "Họ tên từ 2 đến 100 ký tự", "Vui lòng chọn lớp".
2. **Lưu:** thêm → `POST`, sửa → `PUT`; thành công thì đóng [3], dải "Đã thêm học sinh." / "Đã
   cập nhật học sinh.", làm mới `["students", "mine"]`. Lỗi → khung lỗi trong hộp thoại, giữ dữ
   liệu đã nhập. 404 khi sửa → hiện message, đóng hộp thoại, làm mới.
3. **Đăng tin cho học sinh này:** sang `/parent/jobs/new?studentId=<id>` (SCR-PAR-03 chọn sẵn học
   sinh).
4. Không có nút xóa học sinh (CC-05).

**Quy tắc liên quan** — D24; CC-05.

---

### SCR-PAR-02 — Tin tìm gia sư

- **Mục đích:** Phụ huynh theo dõi các tin đã đăng: chờ duyệt, bị từ chối vì sao, đang tuyển tới
  khi nào, có bao nhiêu ứng viên; sửa hoặc đóng tin.
- **Route:** `/parent/jobs` (`/parent` chuyển tới đây) · **Vai trò:** Phụ huynh
- **Yêu cầu:** FR-05, FR-35 · UC-14, UC-17 · AC-REQUEST-07, AC-REQUEST-09, AC-REQUEST-10,
  AC-REQUEST-12, AC-REQUEST-13
- **API:** `GET /api/students/mine`, `GET /api/tutor-requests/mine?status=&studentId=&page=&pageSize=`,
  `POST /api/tutor-requests/{id}/close` (chờ S03-03), `POST /api/tutor-requests/{id}/extend` (chờ S04-02)

**Bố cục**

```text
Tin tìm gia sư                                                [1] ( + Đăng tin )
Tin chỉ hiển thị với gia sư sau khi Quản trị viên duyệt.

[2] ( Tất cả ) ( Chờ duyệt ) ( Đang tuyển ) ( Bị từ chối ) ( Đã tuyển ) ( Đã đóng )
[3] Học sinh: [ Tất cả học sinh ▾ ]

[4] ┌ ⚠ 1 tin đã đăng quá 30 ngày mà chưa tuyển được. Gia hạn thêm 30 ngày hoặc sửa tiêu chí. ┐

[5] ┌──────────────────────────────────────────────────────────────────────┐
    │ ● Đang tuyển                                      Hạn tuyển 23/12/2026 │
    │ Toán · THPT — cho Nguyễn Minh An (Lớp 11)                            │
    │ Tại nhà · TP. Hồ Chí Minh — Phường Bến Thành · 2 buổi/tuần            │
    │ 150.000 – 250.000 ₫/buổi · Duyệt lúc 23/11/2026 10:00                 │
    │ 3 ứng viên đang chờ                                                   │
    │ ( Xem ứng viên )  ( Sửa )  ( Đóng tin )                               │
    ├──────────────────────────────────────────────────────────────────────┤
    │ ● Bị từ chối                                                          │
    │ Tiếng Anh · THCS — cho Nguyễn Minh Châu (Lớp 6)                       │
    │ ⚠ Lý do: Tin yêu cầu phí nhận lớp, vi phạm quy chế.                   │
    │ ( Sửa và gửi lại )                                                    │
    └──────────────────────────────────────────────────────────────────────┘
[6] < 1 2 >
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Nút đăng tin | Sang SCR-PAR-03 (`/parent/jobs/new`) | — |
| 2 | Tab trạng thái | Tất cả (mặc định) và 5 trạng thái §2.3 business-rules; `aria-pressed` | — |
| 3 | Chọn học sinh | "Tất cả học sinh" + từng học sinh. Chỉ hiện khi có từ 2 học sinh | `GET /api/students/mine` |
| 4 | Dải gia hạn | Tông `warning`; đếm tin `canExtend = true` trên trang đang xem; ẩn khi bằng 0. Bấm dải → chuyển tab "Đang tuyển". Thẻ tin `canExtend` có thêm dòng "Đã quá hạn từ dd/MM/yyyy" và nút "Gia hạn 30 ngày" | `GET /api/tutor-requests/mine` |
| 5 | Danh sách | Mới cập nhật trước. Mỗi thẻ: nhãn trạng thái; `subjectName` · cấp học; học sinh và lớp; hình thức dạy, tỉnh + phường (tin `Online` ghi "Trực tuyến"), số buổi/tuần; khoảng học phí "/buổi"; mốc thời gian theo trạng thái (`submittedAtUtc` khi chờ duyệt, `reviewedAtUtc` khi đã xử lý); "Hạn tuyển `expiresAtUtc`" khi `Recruiting` (quá hạn tin vẫn hiện với gia sư — FR-35); lý do khi `Rejected`; "N ứng viên đang chờ" từ `openApplicationCount` khi `Recruiting` và N > 0; các nút | `GET /api/tutor-requests/mine` |
| 6 | Phân trang | Server, 20/trang | — |

**Trạng thái** — chưa có học sinh: thay [2]–[6] bằng `EmptyState` "Bạn cần thêm học sinh trước khi
đăng tin.", nút "Thêm học sinh" sang SCR-PAR-01. Có học sinh nhưng chưa có tin: "Bạn chưa đăng tin
nào.", nút "Đăng tin". Tab hoặc học sinh đang chọn không có tin: "Không có tin nào ở trạng thái
này.".

**Hành vi**

1. **Nút theo trạng thái tin:**

   | Trạng thái | Sửa | Đóng tin | Xem ứng viên |
   | :-- | :-- | :-- | :-- |
   | `PendingReview` | ✓ | — | — |
   | `Rejected` | ✓ "Sửa và gửi lại" | — | — |
   | `Recruiting` | ✓ | ✓ | ✓ (cùng "Gia hạn 30 ngày" khi `canExtend`) |
   | `Hired` | — | — | ✓ |
   | `Closed` | — | — | — |

   "Sửa" sang SCR-PAR-03 (`/parent/jobs/[id]/edit`). "Xem ứng viên" sang SCR-PAR-04
   (`/parent/jobs/[id]`); màn hình đó làm ở S06, trước đó **ẩn** nút này.
2. **Đóng tin:** `ConfirmDialog` (variant `danger`) "Đóng tin Toán · THPT cho Nguyễn Minh An? Tin
   ngừng nhận ứng tuyển, các ứng viên đang chờ sẽ được báo không được nhận. Tin đã đóng không mở lại
   được." → `POST .../close`. Thành công → dải "Đã đóng tin.", làm mới `["tutor-requests", "mine"]`.
   409 (tin vừa đổi trạng thái) → hiện message, làm mới.
3. Đổi tab hoặc học sinh → về trang 1. Tham số lọc gửi qua `params` (`status`, `studentId`).
   Mở trang với `?status=Recruiting` (link của thông báo `RequestExpiry`) thì chọn sẵn tab đó.
4. **Gia hạn (FR-35):** bấm là ghi, không hỏi lại (không làm mất gì; tin vẫn đang tuyển) →
   `POST .../extend`. Thành công → dải "Đã gia hạn tin đến dd/MM/yyyy.", làm mới
   `["tutor-requests", "mine"]`. 409 → hiện message, làm mới. Muốn điều chỉnh tiêu chí thì dùng
   nút "Sửa" như thường (tin về Chờ duyệt — SCR-PAR-03 hành vi 4).

**Quy tắc liên quan** — BR-06; §2.3, §2.4 business-rules; D15, D33.

---

### SCR-PAR-03 — Đăng / sửa tin

- **Mục đích:** Phụ huynh nhập nội dung tin tìm gia sư để gửi Quản trị viên duyệt.
- **Route:** `/parent/jobs/new` (nhận `?studentId=` để chọn sẵn học sinh),
  `/parent/jobs/[id]/edit` · **Vai trò:** Phụ huynh
- **Yêu cầu:** FR-05 · UC-14 · AC-REQUEST-03 … AC-REQUEST-08
- **API:** `GET /api/students/mine`, `GET /api/subjects`, `GET /api/tutor-requests/{id}`,
  `POST /api/tutor-requests`, `PUT /api/tutor-requests/{id}` (chờ S03-03)

**Bố cục**

```text
← Tin tìm gia sư
Đăng tin tìm gia sư                          [0] (khi sửa) ● Bị từ chối — ⚠ Lý do: ...
[1] (khung lỗi)

[2] Học sinh            [ Chọn học sinh ▾ ]   + Thêm học sinh
[3] Môn học             [ Chọn môn ▾ ]        [4] Cấp học  [ Chọn cấp học ▾ ]
[5] Hình thức dạy       [ Chọn hình thức ▾ ]
[6] Tỉnh/thành          [ Chọn tỉnh/thành ▾ ]  [7] Phường/xã [                ]
[8] Địa chỉ cụ thể      [                                          ] (không bắt buộc)
    Chỉ Quản trị viên xem được; gia sư không thấy địa chỉ này.
[9] Số buổi mỗi tuần    [ Chọn ▾ ]
[10] Học phí mỗi buổi   từ [ 150000 ] đến [ 250000 ] ₫   = 150.000 – 250.000 ₫/buổi
[11] Yêu cầu với gia sư [                                          ] 0/2000
     Ghi lịch học mong muốn, yêu cầu về gia sư. Tin đòi đặt cọc, phí giữ chỗ, phí nhận lớp sẽ
     bị từ chối.
                                          ( Hủy )  [12] ( Gửi duyệt )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 0 | Nhãn trạng thái, lý do từ chối | Chỉ khi sửa; lý do chỉ hiện khi `Rejected` | `GET /api/tutor-requests/{id}` |
| 1 | Lỗi từ server | `errors` hoặc `message` | — |
| 2 | Học sinh | Học sinh của mình, "Họ tên (Lớp N)"; bắt đầu rỗng, trừ khi `?studentId=` khớp một học sinh. Liên kết "Thêm học sinh" sang SCR-PAR-01 | `GET /api/students/mine` |
| 3 | Môn học | Danh mục môn, bắt đầu rỗng | `GET /api/subjects` |
| 4 | Cấp học | `EducationLevel`, bắt đầu rỗng | — |
| 5 | Hình thức dạy | `TeachingMode`, bắt đầu rỗng | — |
| 6 | Tỉnh/thành | Danh mục 34 tỉnh/thành `src/lib/provinces.ts` (D37). Ẩn khi `Online` | — |
| 7 | Phường/xã | 1–100 ký tự. Ẩn khi `Online` | — |
| 8 | Địa chỉ cụ thể | ≤ 200 ký tự, không bắt buộc. Ẩn khi `Online` | — |
| 9 | Số buổi mỗi tuần | Ô chọn 1–7, bắt đầu rỗng | — |
| 10 | Học phí | Hai số nguyên 50.000–2.000.000, từ ≤ đến; hiện kèm bản định dạng | — |
| 11 | Yêu cầu | Bắt buộc, ≤ 2000 ký tự, có bộ đếm | — |
| 12 | Nút gửi | Tạo: "Gửi duyệt" → `POST`. Sửa: "Lưu và gửi duyệt" → `PUT`. "Đang gửi..." khi gửi | xem trên |

**Trạng thái** — chưa có học sinh nào: thay form bằng `EmptyState` "Bạn cần thêm học sinh trước khi
đăng tin.", nút sang SCR-PAR-01. Sửa tin không tồn tại hoặc của người khác (404): `EmptyState`
"Không tìm thấy tin." kèm nút về SCR-PAR-02. Tin `Hired`/`Closed`: mọi ô chỉ đọc, ẩn nút gửi, dải
"Tin đã tuyển hoặc đã đóng, không sửa được.".

**Hành vi**

1. Câu thông báo phía client: "Vui lòng chọn học sinh", "Vui lòng chọn môn học", "Vui lòng chọn
   cấp học", "Vui lòng chọn hình thức dạy", "Vui lòng chọn tỉnh/thành", "Phường/xã từ 1 đến 100
   ký tự", "Địa chỉ không quá 200 ký tự", "Vui lòng chọn số buổi mỗi tuần", "Học phí từ 50.000 đến
   2.000.000 đồng", "Học phí tối thiểu không được lớn hơn tối đa", "Vui lòng nhập yêu cầu với gia
   sư", "Yêu cầu không quá 2000 ký tự".
2. Đổi hình thức sang `Online` thì ẩn [6]–[8] và không gửi ba trường đó; đổi lại thì hiện giá trị
   đã nhập trước đó.
3. **Tạo:** `POST` → 201 → `router.replace("/parent/jobs")` với dải "Đã gửi tin. Tin hiển thị với
   gia sư sau khi Quản trị viên duyệt.".
4. **Sửa tin `Recruiting`:** bấm gửi → `ConfirmDialog` "Tin sẽ chuyển sang Chờ duyệt và tạm ẩn với
   gia sư cho tới khi được duyệt lại. Ứng viên đã ứng tuyển vẫn giữ nguyên." Tin `PendingReview`,
   `Rejected` gửi không hỏi. Thành công → về SCR-PAR-02 với dải "Đã gửi lại tin để duyệt.".
5. 400 → liệt kê `errors` ở [1]. 404 `studentId` (học sinh vừa không còn thuộc mình) → hiện
   message, làm mới danh sách học sinh. 409 (tin vừa đổi sang `Hired`/`Closed`) → hiện message,
   tải lại tin.
6. **Hủy / mũi tên quay lại:** có thay đổi chưa lưu thì hỏi (§4.3), rồi về SCR-PAR-02.

**Quy tắc liên quan** — BR-06, BR-24; §2.3 business-rules; D24, D33, D37.

---

### SCR-PAR-04 — Ứng viên của tin

- **Mục đích:** Phụ huynh xem và so sánh các gia sư đã ứng tuyển vào một tin, mở hồ sơ từng người.
- **Route:** `/parent/jobs/[id]` · **Vai trò:** Phụ huynh
- **Yêu cầu:** FR-11, FR-13 · UC-15 · AC-APPLY-10, AC-APPLY-15, AC-APPLY-17
- **API:** `GET /api/tutor-requests/{id}`, `GET /api/tutor-requests/{id}/applications?status=&page=&pageSize=`
  (chờ S05-03)

**Bố cục**

```text
← Tin tìm gia sư
[1] Toán · THPT — cho Nguyễn Minh An (Lớp 11)                     ● Đang tuyển
    Tại nhà · TP. Hồ Chí Minh — Phường Bến Thành · 150.000 – 250.000 ₫/buổi
[2] ( Tất cả 6 ) ( Đang xét ) ( Mời dạy thử ) ( Đã kết thúc )

[3] ┌───────────────────┬──────────────────────┬──────────────┬───────────┬──────────────┬─────────┐
    │ Gia sư            │ Hồ sơ                │ Khu vực      │ Học phí   │ Trạng thái   │         │
    ├───────────────────┼──────────────────────┼──────────────┼───────────┼──────────────┼─────────┤
    │ Nguyễn Văn A      │ Toán THPT & luyện thi│ TP. HCM —    │ 200.000 ₫ │ ● Đang chờ   │ ( Xem   │
    │ ✓ Đã xác thực     │ Toán, Vật lý · THPT  │ P. Bến Thành │ /buổi     │ Gửi 23/11    │  hồ sơ )│
    └───────────────────┴──────────────────────┴──────────────┴───────────┴──────────────┴─────────┘
[4] < 1 2 >
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Tóm tắt tin | Môn · cấp học, học sinh, hình thức + khu vực, khoảng học phí, nhãn trạng thái tin | `GET /api/tutor-requests/{id}` |
| 2 | Nhóm | Tất cả (mặc định, kèm `totalCount`) · Đang xét (`Pending`, `Viewed`) · Mời dạy thử (`TrialInvited`) · Đã kết thúc (`Hired`, `NotHired`, `Rejected`, `Withdrawn`). Lọc phía client trên trang đang tải, vì API chỉ nhận một `status` | — |
| 3 | Bảng / thẻ | Bảng từ `xl` để so sánh, thẻ dưới `xl`. Mỗi ứng viên: họ tên, huy hiệu "Đã xác thực" chỉ khi `verificationStatus = Verified` (chưa xác thực thì ghi "Chưa xác thực sinh viên", tông `neutral` — D36); tiêu đề hồ sơ, môn, cấp học; tỉnh + phường hoặc "Trực tuyến"; học phí mong muốn "/buổi"; nhãn trạng thái phiếu, `createdAtUtc`; với `TrialInvited` thêm giờ dạy thử. Thứ tự backend trả | `GET .../applications` |
| 4 | Phân trang | Server, 20/trang | — |

**Trạng thái** — tin chưa có ứng viên: "Chưa có gia sư nào ứng tuyển tin này." (tin `Recruiting`
thêm "Tin đang hiển thị với gia sư, bạn sẽ nhận thông báo khi có ứng viên."). Tin không tồn tại
hoặc của người khác (404): `EmptyState` "Không tìm thấy tin." kèm nút về SCR-PAR-02. Nhóm không có
ứng viên: "Không có ứng viên nào ở nhóm này.".

**Hành vi**

1. "Xem hồ sơ" (cả hàng bấm được) sang SCR-PAR-05. Mở hồ sơ ứng viên `Pending` làm phiếu sang "Đã
   xem" (FR-11) — quay lại trang này thì danh sách làm mới.
2. Tin `Hired`: dải `success` "Bạn đã nhận gia sư Nguyễn Văn A cho tin này." lấy từ phiếu `Hired`.
   Tin `Closed`: dải `neutral` "Tin đã đóng.". Hai trường hợp vẫn xem được hồ sơ, không có thao tác.
3. Không có thao tác hàng loạt; mọi quyết định làm ở SCR-PAR-05 để phụ huynh đọc kỹ từng hồ sơ.

**Quy tắc liên quan** — BR-07, BR-SCOPE-03; §2.4 business-rules; D36.

---

### SCR-PAR-05 — Hồ sơ ứng viên

- **Mục đích:** Phụ huynh đọc hồ sơ và lời giới thiệu của một ứng viên, rồi từ chối, mời dạy thử,
  nhận hoặc không nhận.
- **Route:** `/parent/candidates/[applicationId]` · **Vai trò:** Phụ huynh
- **Yêu cầu:** FR-11, FR-12, FR-13, FR-14, FR-28, FR-30 · UC-15 · AC-APPLY-11 … AC-APPLY-17,
  AC-REVIEW-05
- **API:** `GET /api/tutor-applications/{id}`, `POST .../{id}/reject`, `POST .../{id}/invite-trial`,
  `POST .../{id}/hire`, `POST .../{id}/not-hire`, `POST /api/conversations` (chờ S05-03, S05-01).
  Khối `reputation` của `GET /api/tutor-applications/{id}` (vai trò Phụ huynh) đã có trên
  `develop` từ BE S09-01, giao diện ở S10-06.

**Bố cục**

```text
← Ứng viên của tin Toán · THPT
[1] Nguyễn Văn A   ✓ Đã xác thực sinh viên                       ● Đã xem
    Ứng tuyển 23/11/2026 09:00 · 📞 0912 345 678 (chỉ khi đã nhận dạy)
    Uy tín: 92/100 · ★ 4,8 (5 đánh giá) ⓘ
[2] Lời giới thiệu cho tin này
    Em là sinh viên năm 3 ĐH Sư phạm, đã dạy Toán lớp 11 hai năm...
[3] Hồ sơ: Toán THPT & luyện thi đại học
    Toán, Vật lý · THPT · Cả hai · TP. Hồ Chí Minh — Phường Bến Thành, Phường Sài Gòn
    200.000 ₫/buổi · 3 minh chứng đã được Quản trị viên duyệt
    Giới thiệu, kinh nghiệm: ...
[4] (khi Mời dạy thử) 📅 Dạy thử 19:00 03/12/2026 — Buổi thử tại nhà...
[5] ( Nhắn tin )                     ( Từ chối )  ( Mời dạy thử )
                                     ⋯ Báo cáo vi phạm
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Ứng viên | `tutor.fullName`, nhãn xác thực (D36), nhãn trạng thái phiếu, `createdAtUtc`; `tutor.phone` chỉ khi `Hired`; điểm uy tín từ khối `reputation` (FR-28, S10-06 — hành vi 8) | `GET /api/tutor-applications/{id}` |
| 2 | Lời giới thiệu | `introduction`, văn bản thuần giữ xuống dòng | như trên |
| 3 | Hồ sơ | Khối `profile`: tiêu đề, môn, cấp học, hình thức, tỉnh + phường, học phí, `evidenceCount`, `description`. Không có tệp minh chứng (FR-11) | như trên |
| 4 | Dạy thử | Khi `TrialInvited`: `trialScheduledAtUtc`, `trialNote`. Khi `Rejected`/`NotHired` có `decisionReason`: "Bạn đã ghi: …" | như trên |
| 5 | Thao tác | Theo bảng ở hành vi 1 | xem hành vi |

**Trạng thái** — 404: `EmptyState` "Không tìm thấy phiếu ứng tuyển." kèm nút về SCR-PAR-02.

**Hành vi**

1. **Nút theo trạng thái phiếu** (tin phải `Recruiting` mới có Từ chối, Mời dạy thử, Nhận, Không
   nhận). Mở trang là phiếu `Pending` đã sang `Viewed` (FR-11), nên trang không hiện `Pending`:

   | Trạng thái | Từ chối | Mời dạy thử | Nhận chính thức | Không nhận | Nhắn tin |
   | :-- | :-- | :-- | :-- | :-- | :-- |
   | `Viewed` | ✓ | ✓ | — | — | ✓ |
   | `TrialInvited` | — | — | ✓ | ✓ | ✓ |
   | `Hired` | — | — | — | — | ✓ |
   | `Rejected`, `NotHired`, `Withdrawn` | — | — | — | — | ✓ "Xem tin nhắn" nếu có `conversationId` |

   "Báo cáo vi phạm" (menu phụ ⋯) có ở mọi trạng thái, sang SCR-COM-04 `?applicationId=<id>`.
2. **Từ chối:** hộp thoại xác nhận "Từ chối ứng viên Nguyễn Văn A? Gia sư sẽ nhận thông báo." với ô
   "Lý do (không bắt buộc)" ≤ 500 ký tự, có bộ đếm, gợi ý "Lý do được gửi cho gia sư." →
   `POST .../reject`.
3. **Mời dạy thử:** hộp thoại với ô ngày giờ (bắt buộc, từ bây giờ tới 30 ngày sau, giờ Việt Nam,
   gửi đi dạng UTC) và "Ghi chú" (≤ 500 ký tự, gợi ý "Địa điểm, nội dung buổi thử"); câu xác nhận
   "Gia sư sẽ nhận thông báo và không rút được phiếu sau khi được mời." → `POST .../invite-trial`.
   Câu phía client: "Vui lòng chọn thời gian dạy thử", "Thời gian dạy thử phải trong 30 ngày tới",
   "Ghi chú không quá 500 ký tự".
4. **Nhận chính thức:** `ConfirmDialog` (variant `primary`) "Nhận Nguyễn Văn A dạy chính thức cho
   Nguyễn Minh An? Tin sẽ chuyển Đã tuyển và các ứng viên còn lại được báo không được nhận. Không
   hoàn tác được." → `POST .../hire`.
5. **Không nhận:** như Từ chối, câu "Không nhận Nguyễn Văn A sau buổi dạy thử?" → `POST .../not-hire`.
6. Mọi thao tác thành công → dải thành công, làm mới phiếu, `["tutor-applications"]`,
   `["tutor-requests"]`. 409 (gia sư vừa rút, tin vừa đổi trạng thái) → hiện message, làm mới.
7. **Nhắn tin:** như SCR-TUT-06 hành vi 3.
8. **Điểm uy tín gia sư (FR-28 — S10-06):** dòng "Uy tín: <score>/100 · ★ <averageStars>
   (<reviewCount> đánh giá)" ở [1], cùng cách định dạng và chú thích ⓘ như SCR-TUT-08 hành vi 7
   (`reviewCount === 0` → chỉ hiện "Uy tín: Chưa có đánh giá"). Hiện ở mọi trạng thái phiếu, chỉ
   đọc. Dưới [3] có khối "Đánh giá gần đây": tối đa 5 đánh giá mới nhất từ `recentReviews` gồm số
   sao, nội dung, ngày, không có tên người đánh giá; rỗng → "Gia sư chưa có đánh giá nào.".

**Quy tắc liên quan** — BR-07, BR-11, BR-22; §2.3, §2.4 business-rules; D26, D30, D36.

---

### SCR-PAR-06 — Lộ trình và buổi học

- **Mục đích:** Phụ huynh xem danh sách lộ trình học của các con/học sinh, nhận biết lộ trình
  đang chờ mình duyệt và đi tới màn hình theo dõi buổi học, tiến độ.
- **Route:** `/parent/roadmaps` · **Vai trò:** Phụ huynh
- **Yêu cầu:** FR-15, FR-16, FR-17 · UC-06 · AC-ROADMAP-03 … AC-ROADMAP-05
- **API:** `GET /api/learning-roadmaps/mine?status=&page=&pageSize=` (đã có trên `develop`)

**Bố cục**

```text
Lộ trình và buổi học
Xem lộ trình gia sư đề xuất, theo dõi buổi học và tiến độ của từng học sinh.

[1] ⚠ Có 1 lộ trình đang chờ bạn xem và duyệt.
[2] ( Tất cả ) ( Chờ duyệt ) ( Đang học ) ( Nháp ) ( Đã kết thúc )

[3] ┌──────────────────────────────────────────────────────────────────────┐
    │ ● Chờ phụ huynh duyệt                     Cập nhật 05/12/2026 19:00 │
    │ Toán · Học sinh Nguyễn Minh An (Lớp 11)                              │
    │ Gia sư: Nguyễn Văn A · Bắt đầu 08/12/2026 · 200.000 ₫/buổi          │
    │                                              ( Xem và duyệt lộ trình )│
    ├──────────────────────────────────────────────────────────────────────┤
    │ ● Đang học                                                           │
    │ Tiếng Anh · Học sinh Nguyễn Minh Châu (Lớp 6)                        │
    │ Gia sư: Lê Thị C · Bắt đầu 01/12/2026 · 180.000 ₫/buổi              │
    │                                                     ( Xem chi tiết ) │
    └──────────────────────────────────────────────────────────────────────┘
[4] < 1 2 >
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Dải nhắc | Tông `warning`; hiện khi có lộ trình ở `PendingParent` trên danh sách đang xem (hoặc từ query kiểm đếm); bấm lọc nhanh tab `PendingParent` | `GET /api/learning-roadmaps/mine` |
| 2 | Tab trạng thái | `Tất cả` (mặc định), `PendingParent` (Chờ duyệt), `Active` (Đang học), `Draft` (Nháp), `Ended` (Đã kết thúc); `aria-pressed` | — |
| 3 | Danh sách | Mới cập nhật trước. Thẻ: nhãn trạng thái §2.5, `updatedAtUtc`; `subjectName`, `studentName`, `studentGradeLevel`; `counterpart.fullName`, `startDate`, `feePerSession`; nút sang SCR-PAR-07 (khi `Active`, thêm nút "Buổi học" sang `?tab=sessions` ở S08-05) | `GET /api/learning-roadmaps/mine` |
| 4 | Phân trang | Server, 20/trang | — |

**Trạng thái** — chưa có lộ trình nào: `EmptyState` "Chưa có lộ trình học nào. Sau khi bạn nhận
gia sư chính thức, gia sư sẽ tạo lộ trình gửi bạn duyệt tại đây." kèm nút sang SCR-PAR-02. Tab
không có lộ trình: "Không có lộ trình nào ở trạng thái này.".

**Hành vi**

1. Đổi tab → về trang 1.
2. Cả thẻ bấm được trên điện thoại, sang `/parent/roadmaps/[id]` (SCR-PAR-07).

**Quy tắc liên quan** — BR-11, BR-SCOPE-03; §2.5 business-rules; D24, D34.

---

### SCR-PAR-07 — Chi tiết lộ trình

- **Mục đích:** Phụ huynh xem và duyệt hoặc yêu cầu sửa lộ trình do gia sư gửi; xác nhận hoặc
  khiếu nại buổi học; đề nghị/phản hồi đổi lịch; theo dõi điểm số và báo cáo tiến độ; đánh giá
  gia sư và phản hồi đánh giá gia sư viết cho mình.
- **Route:** `/parent/roadmaps/[id]` (nhận `?tab=plan|sessions|progress`, mặc định `plan`) ·
  **Vai trò:** Phụ huynh
- **Yêu cầu:** FR-15–FR-23, FR-27, FR-28 · UC-06, UC-07, UC-08, UC-09 · AC-ROADMAP-03 …
  AC-ROADMAP-05, AC-ROADMAP-09, AC-SESSION-04, AC-SESSION-06 … AC-SESSION-08, AC-PROGRESS-03,
  AC-REVIEW-01 … AC-REVIEW-05
- **API:**
  - `S07-05` (đã có): `GET /api/learning-roadmaps/{id}`, `POST /api/learning-roadmaps/{id}/approve`,
    `POST /api/learning-roadmaps/{id}/request-changes`
  - `S09-02`: `POST /api/learning-roadmaps/{id}/end` (chờ S09-02; trước đó ẩn nút kết thúc)
  - `S08-05` (chờ S07-03): `GET /api/learning-roadmaps/{id}/sessions`,
    `POST /api/class-sessions/{id}/confirm`, `POST /api/class-sessions/{id}/dispute`,
    `POST /api/class-sessions/{id}/reschedule-requests`, `POST /api/reschedule-requests/{id}/accept`,
    `POST /api/reschedule-requests/{id}/reject`
  - `S10-07` (chờ S07-01, S08-01): `GET /api/learning-roadmaps/{id}/assessments`,
    `GET /api/learning-roadmaps/{id}/progress-reports`
  - `S10-06` (đã có trên `develop`, BE S09-01): `GET /api/learning-roadmaps/{id}/reviews`,
    `POST /api/learning-roadmaps/{id}/reviews`, `POST /api/reviews/{id}/reply`; khối
    `relation.counterpart.reputation` của `GET /api/learning-roadmaps/{id}`

**Bố cục**

```text
← Lộ trình và buổi học
[1] Toán · Học sinh Nguyễn Minh An (Lớp 11)                 ● Chờ phụ huynh duyệt
    Gia sư: Nguyễn Văn A · 📞 0912 345 678 · 200.000 ₫/buổi · Bắt đầu 08/12/2026
    Uy tín gia sư: 92/100 · ★ 4,8 (5 đánh giá)
[2] ⚠ Lộ trình đang chờ bạn duyệt.  [ ( Yêu cầu sửa )  ( Đồng ý lộ trình ) ]
    (khi Active có nút ( Kết thúc lộ trình ))

[7] Đánh giá (chỉ khi Active hoặc Ended) — như SCR-TUT-08 [7]
    ( Bạn đánh giá gia sư )  ( Gia sư đánh giá bạn )

[3] ( Lộ trình & Kế hoạch )  ( Buổi học & Xác nhận )  ( Điểm số & Tiến độ )

[4] Tab "Lộ trình & Kế hoạch" (S07-05)
    - Chỉ đọc: mục tiêu, lịch học từng thứ + giờ, ghi chú lịch, học phí, ngày bắt đầu/kết thúc
    - Kế hoạch theo tuần: từng tuần kèm trạng thái [✓ Đã dạy xong | ○ Chưa hoàn thành]

[5] Tab "Buổi học & Xác nhận" (S08-05)
    - Dải giải thích (D27): Xác nhận hoặc khiếu nại trong 48 giờ; quá 48 giờ hệ thống tự xác nhận.
    - Lọc trạng thái: [ Tất cả ▾ ]
    - Bảng (xl) / thẻ (< xl): Thời gian · Trạng thái · Nội dung đã dạy · Bài tập · Tiếp thu ·
      Đổi lịch · Nút ( Xác nhận ) ( Khiếu nại ) ( Đề nghị đổi lịch ) ( Chấp nhận / Từ chối )

[6] Tab "Điểm số & Tiến độ" (S10-07)
    - Dải cảnh báo lệch tiến độ (FR-23, chỉ đọc)
    - Biểu đồ tiến bộ điểm số + danh sách bài kiểm tra (chỉ đọc)
    - Danh sách báo cáo tiến độ tuần/tùy chọn (chỉ đọc)
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Đầu trang | Tên môn, học sinh + lớp, nhãn trạng thái lộ trình; `relation.counterpart.fullName`, `phone`, hình thức, khu vực; điểm uy tín gia sư `relation.counterpart.reputation` (hành vi 7); `feePerSession`, `startDate`, `endDate`, `endedAtUtc` | `GET /api/learning-roadmaps/{id}` |
| 2 | Dải duyệt / kết thúc | Khi `PendingParent`: nút "Yêu cầu sửa" và "Đồng ý lộ trình". Khi `Active`: nút "Kết thúc lộ trình" (chờ S09-02) | `POST .../approve`, `request-changes`, `end` |
| 3 | Thanh tab | Ba tab (`plan`, `sessions`, `progress`), ghi vào query `?tab=` | — |
| 4 | Tab Lộ trình & Kế hoạch | Chỉ đọc toàn bộ nội dung FR-16 và danh sách `planItems` FR-17 | — |
| 5 | Tab Buổi học & Xác nhận | Danh sách buổi mới nhất trước; nút thao tác phụ huynh theo trạng thái buổi và `canConfirm`, `canDispute`, `rescheduleRequests` | `GET .../sessions`, `POST .../confirm`, `dispute`, `reschedule-requests`, `accept`/`reject` |
| 6 | Tab Điểm số & Tiến độ | Chỉ đọc `scheduleStatus`, biểu đồ + danh sách `assessments`, danh sách `progressReports` | `GET .../assessments`, `GET .../progress-reports` |
| 7 | Khối Đánh giá | Như SCR-TUT-08 [7]: giữa [2] và thanh tab, chỉ khi `Active` hoặc `Ended`. Hai ô "Bạn đánh giá gia sư" (`myReview`) và "Gia sư đánh giá bạn" (`receivedReview`) | `GET/POST .../reviews`, `POST /api/reviews/{id}/reply` |

**Trạng thái** — 404: `EmptyState` "Không tìm thấy lộ trình." kèm nút về SCR-PAR-06. Lộ trình còn
`Draft`: dải "Gia sư đang soạn lộ trình, bạn sẽ nhận thông báo khi gia sư gửi duyệt."; tab [5],
[6] rỗng. Chưa có buổi học: "Chưa có buổi học nào được ghi nhận.". Chưa có điểm / báo cáo: "Gia
sư chưa nhập bài kiểm tra nào." / "Chưa có báo cáo tiến độ nào.". Khối [7]: như SCR-TUT-08.

**Hành vi**

1. **Duyệt / yêu cầu sửa lộ trình (`PendingParent` — S07-05):**
   - **Đồng ý:** `ConfirmDialog` (variant `primary`) "Đồng ý lộ trình học môn Toán với gia sư
     Nguyễn Văn A? Lộ trình sẽ bắt đầu hoạt động và lên lịch buổi học." → `POST .../approve`.
     Thành công → dải "Đã duyệt lộ trình. Hai bên có thể bắt đầu theo dõi buổi học.", làm mới
     `["learning-roadmaps"]`.
   - **Yêu cầu sửa:** hộp thoại nhập `feedback` bắt buộc 1–1000 ký tự, có bộ đếm (câu client:
     "Góp ý từ 1 đến 1000 ký tự") → `POST .../request-changes`. Thành công → dải "Đã gửi yêu cầu
     chỉnh sửa cho gia sư.". 409 (gia sư hoặc tab khác vừa đổi trạng thái) → hiện message, làm mới.
2. **Kết thúc lộ trình (`Active` — S09-02):** như SCR-TUT-08 hành vi 3.
3. **Xác nhận / khiếu nại buổi học (S08-05):**
   - **Xác nhận (`canConfirm = true`):** `ConfirmDialog` (variant `primary`) "Xác nhận buổi học
     ngày <dd/MM/yyyy HH:mm> đã diễn ra? Buổi đã hoàn thành sẽ được tính vào kỳ học phí tháng." →
     `POST /api/class-sessions/{sessionId}/confirm`. Thành công → dải "Đã xác nhận buổi học.", làm
     mới `["class-sessions", id]`.
   - **Khiếu nại (`canDispute = true`):** hộp thoại nhập lý do `reason` bắt buộc 1–500 ký tự (câu
     client: "Lý do khiếu nại từ 1 đến 500 ký tự") → `POST /api/class-sessions/{sessionId}/dispute`.
     Thành công → dải "Đã gửi khiếu nại buổi học. Hãy trao đổi thêm với gia sư qua Tin nhắn.", làm
     mới buổi học.
4. **Đổi lịch & phản hồi đổi lịch (S08-05):** giống SCR-TUT-08 hành vi 4 (gồm cảnh báo khi
   `myRescheduleCount === 1` rằng gửi lần hai sẽ chuyển buổi sang `Cancelled`, và các nút Chấp
   nhận / Từ chối cho đề nghị `Pending` do gia sư gửi).
5. **Điểm số & Tiến độ (S10-07):** chỉ đọc; sử dụng cùng biểu đồ cột thuần HTML/Tailwind và hàm
   `formatScore`, `formatPercent`.
6. **Đánh giá (FR-27 — S10-06):** như SCR-TUT-08 hành vi 6, đổi "phụ huynh" thành "gia sư" trong
   mọi câu (tiêu đề ô, câu trống, gợi ý "Đánh giá hiện ngay cho gia sư …"). Liên kết "Báo cáo vi
   phạm" dưới đánh giá nhận được sang SCR-COM-04 phía phụ huynh
   `/parent/reports/new?applicationId=<applicationId của lộ trình>`.
7. **Điểm uy tín gia sư (FR-28 — S10-06):** như SCR-TUT-08 hành vi 7, nhãn "Uy tín gia sư".

**Quy tắc liên quan** — BR-11, BR-15, BR-16, BR-19, BR-22; §2.5, §2.6 business-rules; D15, D17,
D22, D27, D29, D30, D34, D35.

---

### SCR-PAR-08 — Học phí

- **Mục đích:** Phụ huynh xem học phí hằng tháng của từng lộ trình, ghi nhận đã thanh toán và theo
  dõi gia sư đã xác nhận nhận tiền chưa.
- **Route:** `/parent/payments` (nhận `?status=Unpaid|Overdue|Paid&roadmapId=<id>&page=`) ·
  **Vai trò:** Phụ huynh
- **Yêu cầu:** FR-24, FR-25, FR-26 · UC-16 · AC-TUITION-02 … AC-TUITION-04, AC-TUITION-06,
  AC-TUITION-07
- **API (chờ S08-03):** `GET /api/tuition-invoices/mine?status=&roadmapId=&page=&pageSize=`,
  `GET /api/tuition-invoices/{id}`, `POST /api/tuition-invoices/{id}/payments`;
  `GET /api/learning-roadmaps/mine?pageSize=100` cho ô lọc lộ trình (đã có trên `develop`)

**Bố cục**

```text
Học phí
Thanh toán học phí hằng tháng trước ngày 7 tháng sau. Hệ thống không thu tiền hộ: bạn trả trực
tiếp cho gia sư rồi ghi nhận tại đây.

[1] ⚠ Bạn có 1 kỳ học phí quá hạn và 1 kỳ chưa thanh toán, tổng 1.600.000 ₫.
[2] ( Tất cả ) ( Chưa thanh toán ) ( Quá hạn ) ( Đã thanh toán )    Lộ trình [ Tất cả ▾ ]

[3] ┌──────────────────────────────────────────────────────────────────────┐
    │ Tháng 11/2026                                           ● Quá hạn   │
    │ Toán · Học sinh Nguyễn Minh An · Gia sư Nguyễn Văn A                 │
    │ 5 buổi × 200.000 ₫ = 1.000.000 ₫ · Hạn 07/12/2026                   │
    │                       ( Xem các buổi )  ( Ghi nhận đã thanh toán )   │
    └──────────────────────────────────────────────────────────────────────┘
[4] < 1 2 >

[5] Hộp thoại "Ghi nhận thanh toán học phí tháng 11/2026" (Modal size="md")
    Số tiền: 1.000.000 ₫ (5 buổi × 200.000 ₫) — không sửa được
    Phương thức  ( ) Tiền mặt  ( ) Chuyển khoản
    Mã giao dịch [                ] 0/100   (bắt buộc khi Chuyển khoản)
    ⓘ Chỉ ghi nhận sau khi đã trả tiền. Ghi nhận không sửa hay hủy được.
                                                 ( Hủy )  ( Ghi nhận )

[6] Hộp thoại các buổi tính tiền — như SCR-TUT-09 [5]
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Dải nhắc | Tông `danger` nếu có kỳ `Overdue`, ngược lại `warning` nếu có kỳ `Unpaid`; không hiện khi không có cả hai. Đếm và cộng `amount` bằng hai query `status=Overdue` và `status=Unpaid` (`pageSize=100`) | `GET /api/tuition-invoices/mine` |
| 2 | Tab, ô lọc lộ trình | Như SCR-TUT-09 [2] | `GET /api/learning-roadmaps/mine?pageSize=100` |
| 3 | Danh sách kỳ | Như SCR-TUT-09 [3], thay "Phụ huynh" bằng "Gia sư". Khi có `payment`: phương thức, mã giao dịch, `paidAtUtc`, và "Chờ gia sư xác nhận đã nhận tiền" (tông `warning`) hoặc "Gia sư đã xác nhận ngày dd/MM/yyyy" (tông `positive`) | `GET /api/tuition-invoices/mine` |
| 4 | Phân trang | Server, 20/trang | — |
| 5 | Hộp thoại ghi nhận | `amount`, `sessionCount`, `feePerSession` chỉ đọc; nhóm radio `method` bắt đầu chưa chọn; ô `transactionCode` chỉ hiện khi chọn Chuyển khoản | `POST /api/tuition-invoices/{id}/payments` |
| 6 | Hộp thoại các buổi | Như SCR-TUT-09 [5] | `GET /api/tuition-invoices/{id}` |

**Trạng thái** — chưa có kỳ nào: `EmptyState` "Chưa có kỳ học phí nào. Kỳ học phí được tạo vào ngày
1 hằng tháng từ các buổi học đã hoàn thành của tháng trước." kèm nút sang SCR-PAR-06. Bộ lọc không
có kỳ: như SCR-TUT-09.

**Hành vi**

1. Đổi tab hoặc lộ trình → về trang 1, ghi vào query.
2. **Câu thông báo phía client ở [5]** (khớp validator FR-25): "Vui lòng chọn phương thức thanh
   toán"; Chuyển khoản mà mã trống sau khi bỏ khoảng trắng: "Vui lòng nhập mã giao dịch"; quá 100
   ký tự: "Mã giao dịch không quá 100 ký tự". Chuyển từ Chuyển khoản sang Tiền mặt thì ẩn và xóa ô
   mã giao dịch.
3. **Ghi nhận:** bấm "Ghi nhận" → `ConfirmDialog` "Ghi nhận đã thanh toán 1.000.000 ₫ học phí tháng
   11/2026 cho gia sư Nguyễn Văn A? Không sửa hay hủy được sau khi gửi." → `POST .../payments`
   `{ method, transactionCode? }` (không gửi số tiền). 201 → đóng [5], dải "Đã ghi nhận thanh
   toán. Gia sư sẽ xác nhận khi nhận được tiền.", làm mới `["tuition-invoices"]`. 400 → liệt kê
   `errors` phía trên form. 409 (kỳ vừa được ghi nhận) → hiện message, đóng hộp thoại, làm mới.
4. Nút "Ghi nhận đã thanh toán" chỉ có ở kỳ `Unpaid` và `Overdue`; kỳ `Paid` không có thao tác
   ghi (BR-18).
5. Có thay đổi trong [5] mà bấm Hủy/đóng → hỏi (§4.3).

**Quy tắc liên quan** — BR-17, BR-18, BR-22, BR-SCOPE-03; §2.7 business-rules; D14, D28.

---

## 8. Quản trị viên

### SCR-ADM-01 — Tổng quan

- **Mục đích:** Admin xem số liệu tổng hợp của nền tảng trong một khoảng ngày và mở nhanh các hàng
  chờ cần xử lý.
- **Route:** `/admin/dashboard` (nhận `?fromDate=&toDate=` dạng `yyyy-MM-dd`) · **Vai trò:** Admin
- **Yêu cầu:** FR-33 · UC-19 · AC-DASH-01 … AC-DASH-03
- **API:** `GET /api/admin/dashboard?fromDate=&toDate=` (chờ S10-01)

**Bố cục**

```text
Tổng quan
[1] Từ ngày [ 08/11/2026 ]  Đến ngày [ 07/12/2026 ]  ( Xem )  ( 30 ngày gần nhất )   ( Làm mới )
    Số liệu lúc 07/12/2026 09:15

[2] Việc cần xử lý (hiện tại)
    ┌────────────────┬────────────────┬────────────────┬────────────────┬────────────────┐
    │ Hồ sơ chờ duyệt│ Tin chờ duyệt  │ Xác thực SV    │ Báo cáo vi phạm│ Cờ cảnh báo    │
    │ 5   ( Xem → )  │ 3   ( Xem → )  │ 2   ( Xem → )  │ 4   ( Xem → )  │ 1   ( Xem → )  │
    └────────────────┴────────────────┴────────────────┴────────────────┴────────────────┘

[3] Tin tìm gia sư                         [4] Phễu tuyển chọn
    Tạo mới 42 · Đã duyệt 38                   Phiếu ứng tuyển  120 ████████████████ 100%
    Nhận gia sư 15 · Đã đóng 6                 Đã xem             80 ███████████      67%
    Đang tuyển (hiện tại) 21                   Mời dạy thử        30 ████             25%
                                               Nhận dạy           15 ██               13%

[5] Lộ trình học                           [6] Điểm kiểm tra
    Đang học (hiện tại) 18                     Số bài 64 · Điểm trung bình 7,25
    ● Đúng tiến độ 15 · ⚠ Lệch tiến độ 3
    Bắt đầu trong khoảng 9 · Kết thúc 2

[7] Học phí                                [8] Vi phạm
    12 kỳ · Tổng 9.600.000 ₫                   Báo cáo mới 7 · Đã xử lý 5 · Bác bỏ 1
    Đã thanh toán 7.200.000 ₫                  Chế tài: Cảnh cáo 2 · Khóa tính năng 1 · Khóa vĩnh viễn 0
    Quá hạn 2 kỳ · 1.400.000 ₫
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Bộ lọc khoảng ngày | Hai ô `date`, mặc định 30 ngày gần nhất tính cả hôm nay giờ VN (`fromDate` = hôm nay − 29 ngày, `toDate` = hôm nay, dùng `getTodayVietnamDateString()` và `addDaysToDateString()`); `max` của cả hai ô là hôm nay. Dòng "Số liệu lúc" từ `generatedAtUtc` | `GET /api/admin/dashboard` |
| 2 | Việc cần xử lý | Năm thẻ số của `queue`, **không phụ thuộc khoảng ngày** (ghi chú "hiện tại" ở tiêu đề vùng). Mỗi thẻ có liên kết: `pendingProfiles` → SCR-ADM-02, `pendingRequests` → SCR-ADM-04, `pendingVerifications` → SCR-ADM-03, `openViolationReports` → SCR-ADM-05; `openReputationFlags` → SCR-ADM-05 (liên kết bật khi vùng cờ cảnh báo của SCR-ADM-05 có ở S11-07, trước đó chỉ hiện số). Số > 0 dùng tông Cảnh báo | như trên |
| 3 | Tin tìm gia sư | `requests.created`, `approved`, `hired`, `closed` trong khoảng; `recruitingNow` ghi "(hiện tại)" | như trên |
| 4 | Phễu tuyển chọn | `funnel.applications`, `viewed`, `trialInvited`, `hired`; thanh ngang HTML/Tailwind thuần, độ dài = tỷ lệ so với `applications` (`formatPercent`), `applications = 0` thì không vẽ thanh. Không cài thư viện biểu đồ (D03) | như trên |
| 5 | Lộ trình học | `roadmaps.activeNow` (hiện tại) chia `onTrack` / `behind` theo FR-23; `startedInRange`, `endedInRange` | như trên |
| 6 | Điểm kiểm tra | `assessments.count`; `averageScore` qua `formatScore` (`null` → "—") | như trên |
| 7 | Học phí | `tuition.invoiceCount`, `invoicedAmount`, `paidAmount`, `overdueCount`, `overdueAmount` (`formatMoney`) | như trên |
| 8 | Vi phạm | `violations.reportsCreated`, `resolved`, `dismissed`; `sanctions.Warning`, `FeatureLock`, `PermanentBan` với nhãn chế tài ở §4.4 | như trên |

**Trạng thái** — Đang tải lần đầu: `LoadingSpinner` "Đang tải số liệu...". Lỗi khi chưa có dữ liệu:
`ErrorAlert` thay vùng [2]–[8]. Đổi khoảng ngày thì giữ số liệu cũ (`placeholderData:
keepPreviousData`) và làm mờ nhẹ các vùng đang tải. Mọi chỉ số trong khoảng ([3]–[8], trừ phần ghi
"hiện tại") bằng 0 và `averageScore = null` → hiện dải "Không có dữ liệu trong khoảng thời gian
này." dưới bộ lọc, vẫn hiện vùng [2] và các số 0. Màn hình chỉ đọc, không có thao tác ghi.

**Hành vi**

1. Mở trang: đọc `fromDate`, `toDate` từ query; thiếu hoặc sai dạng thì dùng mặc định và không
   ghi lại vào URL.
2. **Xem:** kiểm tra phía client đúng thứ tự và câu của FR-33 rồi mới gọi API: thiếu một ô →
   "Cần chọn cả ngày bắt đầu và ngày kết thúc."; `fromDate > toDate` → "Ngày bắt đầu không được sau
   ngày kết thúc."; `toDate` sau hôm nay → "Ngày kết thúc không được sau hôm nay."; dài quá 366 ngày
   → "Khoảng thời gian tối đa 366 ngày.". Lỗi hiện dưới ô. Hợp lệ → `router.replace` với
   `?fromDate=&toDate=` (không cuộn trang), query key `["admin-dashboard", { fromDate, toDate }]`.
3. **30 ngày gần nhất:** đặt lại hai ô về mặc định và bỏ tham số khỏi URL.
4. **Làm mới:** `refetch()` khoảng đang xem; nút khóa trong lúc tải. Không tự tải lại theo chu kỳ.
5. 400 từ backend (ví dụ đổi tay tham số trên URL) → `ApiErrorAlert` dưới bộ lọc, giữ số liệu cũ
   nếu có.
6. Bấm liên kết ở vùng [2] → sang màn hình duyệt tương ứng, mở sẵn tab chờ xử lý mặc định của màn
   hình đó.
7. Trên điện thoại: vùng [2] xếp lưới 2 cột (5 thẻ), các vùng [3]–[8] xếp dọc một cột; từ `lg` xếp
   hai cột như bố cục.

**Quy tắc liên quan** — BR-SCOPE-04; D03, D11; NFR-01, NFR-02 (không hiện họ tên hay dữ liệu cá
nhân).

---

### SCR-ADM-02 — Duyệt hồ sơ gia sư

- **Mục đích:** Admin đối chiếu nội dung và minh chứng của hồ sơ gia sư rồi duyệt hoặc từ chối.
- **Route:** `/admin/tutor-profiles` · **Vai trò:** Admin
- **Yêu cầu:** FR-04 · UC-02 · AC-ADMIN-REVIEW-01 … AC-ADMIN-REVIEW-04, AC-ADMIN-REVIEW-07
- **API:** `GET /api/tutor-profiles?status=&page=&pageSize=`, `GET /api/tutor-profiles/{id}`,
  `POST /api/tutor-profiles/{id}/approve`, `POST /api/tutor-profiles/{id}/reject` (chờ S03-01)

**Bố cục**

```text
Duyệt hồ sơ gia sư
[1] ( Chờ duyệt 5 ) ( Đã duyệt ) ( Bị từ chối )                        ( Làm mới )
[2] ┌───────────────────┬──────────────────────────┬──────────────────┬────────────┬─────────┐
    │ Gia sư            │ Hồ sơ                    │ Khu vực / Học phí│ Gửi duyệt  │         │
    ├───────────────────┼──────────────────────────┼──────────────────┼────────────┼─────────┤
    │ Nguyễn Văn A      │ Toán THPT & luyện thi    │ TP. HCM          │ 22/11 08:00│ ( Xem ) │
    │ ✓ Đã xác thực     │ Toán, Vật lý · THPT      │ 200.000 ₫/buổi   │            │         │
    └───────────────────┴──────────────────────────┴──────────────────┴────────────┴─────────┘
[3] < 1 2 >   Hiển thị 1 - 20 trong 25 kết quả

[4] Hộp thoại "Hồ sơ gia sư"
    Nguyễn Văn A · a@gm.uit.edu.vn · 0912345678 · ✓ Đã xác thực sinh viên
    ● Chờ duyệt · Gửi lúc 22/11/2026 08:00
    ⚠ Lần trước bị từ chối: Thiếu bảng điểm.
    Toán THPT & luyện thi đại học
    Toán, Vật lý · THPT · Cả hai · TP. Hồ Chí Minh — Phường Bến Thành
    200.000 ₫/buổi
    Giới thiệu: ...
    Minh chứng (2): [ảnh] Bang-diem.pdf ( Mở tệp PDF )
    ( Từ chối )                                                 ( Duyệt )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Tab trạng thái | `PendingReview` (mặc định, số đếm từ `totalCount`), `Approved`, `Rejected`; `aria-pressed` | — |
| 2 | Bảng / thẻ | Họ tên gia sư và huy hiệu xác thực (chỉ khi `Verified`); tiêu đề, môn, cấp học; tỉnh/thành (hồ sơ chỉ `Online` ghi "Trực tuyến"), học phí/buổi; `submittedAtUtc`. Tab `PendingReview` cũ nhất trước; hai tab còn lại mới xử lý trước, thêm cột người duyệt và `reviewedAtUtc` | `GET /api/tutor-profiles?status=` |
| 3 | Phân trang | Server, 20/trang | — |
| 4 | Hộp thoại chi tiết | Khối `tutor` (họ tên, email, số điện thoại, nhãn xác thực sinh viên); nhãn trạng thái, `submittedAtUtc`; `rejectReason` (với `PendingReview` ghi "Lần trước bị từ chối: …", với `Rejected` ghi "Lý do: …"); toàn bộ nội dung hồ sơ, giới thiệu giữ xuống dòng; minh chứng: ảnh hiện thẳng, PDF có nút mở tab mới | `GET /api/tutor-profiles/{id}` |

**Trạng thái** — rỗng theo tab: "Chưa có hồ sơ nào chờ duyệt." / "Chưa có hồ sơ nào được duyệt." /
"Chưa có hồ sơ nào bị từ chối.". Chi tiết lỗi tải → `ErrorAlert` trong hộp thoại, nút "Thử lại".

**Hành vi**

1. Đổi tab → về trang 1.
2. **Duyệt:** `ConfirmDialog` (variant `primary`) "Duyệt hồ sơ 'Toán THPT & luyện thi đại học' của
   Nguyễn Văn A? Gia sư dùng được hồ sơ này để ứng tuyển." → `POST .../approve`.
3. **Từ chối:** mở form trong hộp thoại, ô "Lý do" bắt buộc, ≤ 500 ký tự, có bộ đếm; gợi ý dưới ô:
   "Lý do sẽ gửi cho gia sư, nêu rõ cần sửa hoặc bổ sung gì." → `POST .../reject` `{ reason }`.
   Câu phía client: "Vui lòng nhập lý do từ chối", "Lý do không quá 500 ký tự".
4. Thành công → đóng hộp thoại, dải thành công, làm mới `["tutor-profiles"]` (hồ sơ rời tab Chờ
   duyệt) và `["notifications"]`. 409 (Admin khác vừa xử lý) → hiện message, đóng hộp thoại, làm
   mới.
5. Nút Duyệt/Từ chối chỉ có ở hồ sơ `PendingReview`. Không có nút sửa nội dung hồ sơ
   (BR-SCOPE-04).
6. Ảnh minh chứng tải lỗi → gọi lại chi tiết để lấy URL mới (§4.5).

**Quy tắc liên quan** — BR-05, BR-22, BR-25, BR-SCOPE-04; D16, D36.

---

### SCR-ADM-04 — Duyệt tin

- **Mục đích:** Admin kiểm nội dung tin tìm gia sư trước khi tin hiện với gia sư.
- **Route:** `/admin/jobs` · **Vai trò:** Admin
- **Yêu cầu:** FR-06 · UC-14 · AC-ADMIN-REVIEW-05, AC-ADMIN-REVIEW-06, AC-ADMIN-REVIEW-07
- **API:** `GET /api/tutor-requests?status=&page=&pageSize=`, `GET /api/tutor-requests/{id}`,
  `POST /api/tutor-requests/{id}/approve`, `POST /api/tutor-requests/{id}/reject` (chờ S03-01)

**Bố cục**

```text
Duyệt tin
[1] ┌ Từ chối tin có yêu cầu đặt cọc, phí giữ chỗ, phí nhận lớp, học phí bất thường ┐
    └ hoặc nội dung không phù hợp. Lý do từ chối được gửi cho phụ huynh.            ┘
[2] ( Chờ duyệt 3 ) ( Đang tuyển ) ( Bị từ chối ) ( Đã tuyển ) ( Đã đóng )     ( Làm mới )
[3] ┌──────────────────────┬──────────────┬──────────────────┬──────────────────┬────────────┬─────────┐
    │ Tin                  │ Phụ huynh    │ Khu vực          │ Học phí          │ Gửi duyệt  │         │
    ├──────────────────────┼──────────────┼──────────────────┼──────────────────┼────────────┼─────────┤
    │ Toán · THPT          │ Trần Thị B   │ TP. HCM —        │ 150.000–250.000 ₫│ 23/11 09:30│ ( Xem ) │
    │ Học sinh lớp 11      │              │ Phường Bến Thành │ 2 buổi/tuần      │            │         │
    └──────────────────────┴──────────────┴──────────────────┴──────────────────┴────────────┴─────────┘
[4] < 1 2 >

[5] Hộp thoại "Tin tìm gia sư"
    ● Chờ duyệt · Gửi lúc 23/11/2026 09:30
    ⚠ Lần trước bị từ chối: ...
    Phụ huynh: Trần Thị B · b@example.com · 0987654321
    Học sinh: Nguyễn Minh An · Lớp 11
    Toán · THPT · Tại nhà · TP. Hồ Chí Minh — Phường Bến Thành
    Địa chỉ: 12 Lê Lợi
    2 buổi/tuần · 150.000 – 250.000 ₫/buổi
    Yêu cầu với gia sư: ...
    ( Từ chối )                                                 ( Duyệt )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Tiêu chí duyệt | Chữ cố định (BR-06) | — |
| 2 | Tab trạng thái | `PendingReview` (mặc định, có số đếm) và 4 trạng thái còn lại §2.3; `aria-pressed` | — |
| 3 | Bảng / thẻ | Môn · cấp học, lớp học sinh; họ tên phụ huynh; tỉnh + phường hoặc "Trực tuyến"; khoảng học phí/buổi, số buổi/tuần; `submittedAtUtc`. Tab `PendingReview` cũ nhất trước; tab khác mới xử lý trước, thêm cột người duyệt và `reviewedAtUtc`; tab `Recruiting` thêm cột "Hạn tuyển" (`expiresAtUtc`) | `GET /api/tutor-requests?status=` |
| 4 | Phân trang | Server, 20/trang | — |
| 5 | Hộp thoại chi tiết | Nhãn trạng thái, `submittedAtUtc`; `rejectReason` như SCR-ADM-02; khối `parent` (họ tên, email, số điện thoại); họ tên, lớp học sinh; toàn bộ nội dung tin kể cả `address`; yêu cầu giữ xuống dòng, văn bản thuần | `GET /api/tutor-requests/{id}` |

**Trạng thái** — rỗng theo tab: "Chưa có tin nào chờ duyệt." / "Chưa có tin nào đang tuyển." /
"Chưa có tin nào bị từ chối." / "Chưa có tin nào đã tuyển." / "Chưa có tin nào đã đóng.".

**Hành vi**

1. Đổi tab → về trang 1.
2. **Duyệt:** `ConfirmDialog` (variant `primary`) "Duyệt tin Toán · THPT của Trần Thị B? Tin hiển
   thị với gia sư, hạn tuyển 30 ngày." → `POST .../approve`.
3. **Từ chối:** như SCR-ADM-02 hành vi 3, gợi ý dưới ô: "Lý do sẽ gửi cho phụ huynh, nêu rõ cần sửa
   gì để tin được duyệt."
4. Thành công, 409: như SCR-ADM-02 hành vi 4, làm mới `["tutor-requests"]` và `["notifications"]`.
5. Nút Duyệt/Từ chối chỉ có ở tin `PendingReview`. Không có nút sửa hay đóng tin (BR-SCOPE-04).

**Quy tắc liên quan** — BR-05, BR-06, BR-22, BR-SCOPE-04; D33.

---

### SCR-ADM-03 — Xác thực sinh viên

- **Mục đích:** Admin đối chiếu minh chứng sinh viên và duyệt hoặc từ chối.
- **Route:** `/admin/student-verifications` · **Vai trò:** Admin
- **Yêu cầu:** FR-02 · UC-18 · AC-VERIFY-04, AC-VERIFY-05, AC-VERIFY-06
- **API:** `GET /api/student-verifications?status=&page=&pageSize=`,
  `GET /api/student-verifications/{id}`, `POST .../{id}/approve`, `POST .../{id}/reject`
  (chờ S02-03)

**Bố cục**

```text
Xác thực sinh viên
[1] ( Chờ xác thực 5 ) ( Đã xác thực ) ( Bị từ chối )                 ( Làm mới )
[2] ┌──────────────┬──────────────────────┬───────────┬──────────────────┬─────────┐
    │ Gia sư       │ Trường / MSSV        │ Gửi lúc   │ Trạng thái       │         │
    ├──────────────┼──────────────────────┼───────────┼──────────────────┼─────────┤
    │ Nguyễn Văn A │ ĐH CNTT – ĐHQG-HCM   │ 12/11 09:15│ ● Chờ xác thực  │ ( Xem ) │
    │ a@gm.uit...  │ 22520001             │           │                  │         │
    └──────────────┴──────────────────────┴───────────┴──────────────────┴─────────┘
[3] < 1 2 3 >   Hiển thị 1 - 20 trong 45 kết quả

[4] Hộp thoại "Yêu cầu xác thực"
    Nguyễn Văn A · a@gm.uit.edu.vn · 0912345678
    Trường: ĐH CNTT – ĐHQG-HCM · MSSV: 22520001 · Gửi lúc 12/11/2026 09:15
    [ ảnh minh chứng / nút "Mở tệp PDF" ]
    ( Từ chối )                                       ( Duyệt )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Tab trạng thái | `Pending` (mặc định, có số đếm từ `totalCount`), `Verified`, `Rejected`; `aria-pressed` | — |
| 2 | Bảng / thẻ | Họ tên, email, trường, mã số sinh viên, `createdAtUtc`, nhãn trạng thái. Tab `Pending` sắp **cũ nhất trước**; hai tab còn lại mới duyệt trước, thêm cột người duyệt và `reviewedAtUtc` | `GET /api/student-verifications?status=` |
| 3 | Phân trang | Server, 20/trang | — |
| 4 | Hộp thoại chi tiết | Thông tin gia sư, số điện thoại, minh chứng: ảnh hiện thẳng; PDF có nút mở tab mới. Tab `Rejected` hiện thêm lý do | `GET /api/student-verifications/{id}` |

**Trạng thái** — rỗng theo tab: "Chưa có yêu cầu nào chờ xác thực." / "Chưa có yêu cầu nào đã
xác thực." / "Chưa có yêu cầu nào bị từ chối."

**Hành vi**

1. Đổi tab → về trang 1.
2. **Duyệt:** `ConfirmDialog` (variant `primary`) "Xác thực sinh viên Nguyễn Văn A? Gia sư sẽ có
   huy hiệu Đã xác thực." → `POST .../approve`.
3. **Từ chối:** mở form trong hộp thoại, ô "Lý do" bắt buộc, ≤ 500 ký tự, có bộ đếm; câu gợi ý
   dưới ô: "Lý do sẽ gửi cho gia sư, nêu rõ cần bổ sung gì." → `POST .../reject` `{ reason }`.
4. Thành công → đóng hộp thoại, dải thành công, làm mới danh sách (yêu cầu rời tab Chờ).
   409 (người khác vừa xử lý) → hiện message, đóng hộp thoại, làm mới.
5. Nút Duyệt/Từ chối chỉ có ở yêu cầu `Pending`.
6. Ảnh minh chứng tải lỗi → gọi lại chi tiết để lấy URL mới (§4.5).

**Quy tắc liên quan** — BR-05, BR-22, BR-SCOPE-04; D16.

---

### SCR-ADM-05 — Báo cáo vi phạm

- **Mục đích:** Quản trị viên tra cứu báo cáo vi phạm kèm minh chứng, lịch sử vi phạm và tin nhắn
  hội thoại liên quan để yêu cầu bổ sung, bác bỏ hoặc kết luận và áp chế tài theo bậc D23; xem và
  đánh dấu đã xử lý các cờ cảnh báo uy tín của gia sư (FR-29, S11-07).
- **Route:** `/admin/violations` (nhận `?view=reports|flags`, mặc định `reports`) · **Vai trò:** Admin
- **Yêu cầu:** FR-28, FR-29, FR-30, FR-31 · UC-09, UC-10 · AC-VIOLATION-06 … AC-VIOLATION-10,
  AC-REVIEW-07, AC-REVIEW-08
- **API:** `GET /api/violation-reports?status=&category=&page=&pageSize=`,
  `GET /api/violation-reports/{id}`,
  `GET /api/violation-reports/{id}/messages?before=&beforeId=&limit=`,
  `POST /api/violation-reports/{id}/request-evidence`, `POST /api/violation-reports/{id}/dismiss`,
  `POST /api/violation-reports/{id}/resolve` (đã có trên `develop`, S06-01). Cờ cảnh báo (S11-07,
  đã có trên `develop` từ BE S09-01): `GET /api/reputation-flags?status=Open|Handled&page=&pageSize=`,
  `GET /api/reputation-flags/{id}/reviews?page=&pageSize=`, `POST /api/reputation-flags/{id}/handle`;
  khối `reportedUser.reputation` của `GET /api/violation-reports/{id}`

**Bố cục**

```text
Báo cáo vi phạm
[1] ( Báo cáo vi phạm )  ( Cờ cảnh báo uy tín 2 )

[2] Bậc chế tài D23: Lần 1 Ghi nhận · Lần 2 Cảnh cáo · Từ lần 3 Khóa tính năng 30–90 ngày ·
    Nghiêm trọng: Khóa vĩnh viễn

[3] ( Đã gửi 4 ) ( Cần bổ sung ) ( Đã xử lý ) ( Bác bỏ )   Loại: [ Tất cả ▾ ]  ( Làm mới )
[4] ┌──────────────────┬─────────────┬──────────────┬─────────────────┬────────────┬─────────┐
    │ Loại vi phạm     │ Người báo   │ Bị báo cáo   │ Gửi lúc         │ Trạng thái │         │
    ├──────────────────┼─────────────┼──────────────┼─────────────────┼────────────┼─────────┤
    │ Không đến buổi   │ Trần Thị B  │ Nguyễn Văn A │ 05/12/2026 09:00│ ● Đã gửi   │ ( Xem ) │
    └──────────────────┴─────────────┴──────────────┴─────────────────┴────────────┴─────────┘
[5] < 1 2 >

[6] Hộp thoại "Chi tiết báo cáo vi phạm" (Modal size="xl")
    ● Đã gửi · Không đến buổi học · Gửi 05/12/2026 09:00
    Người báo cáo: Trần Thị B (Phụ huynh) · b@example.com · 0987654321
    Bị báo cáo:    Nguyễn Văn A (Gia sư)  · a@example.com · 0912345678
                   Uy tín 78,4/100 · ★ 3,9 (8 đánh giá)
    Phiếu ứng tuyển: Toán · Tìm gia sư Toán 11 · Trạng thái: Mời dạy thử
    Mô tả: ...
    Minh chứng (2): [ảnh] anh-chup.jpg  |  bien-ban.pdf ( Mở tệp PDF )
    [6a] Lịch sử người bị báo cáo: 1 vi phạm Đã xử lý trong 6 tháng gần nhất
         - Các báo cáo khác · Các chế tài đã áp (nếu có)
    [6b] Tin nhắn hội thoại của phiếu: ( Xem tin cũ hơn ) ...
    [6c] Xử lý (chỉ hiện khi status = Submitted):
         ( Yêu cầu bổ sung )  ( Bác bỏ )  ( Kết luận vi phạm & chế tài )

— Nhóm "Cờ cảnh báo uy tín" (?view=flags, S11-07) —
[7] Cờ không tự khóa tài khoản. Muốn áp chế tài, hãy kết luận qua báo cáo vi phạm.
[8] ( Chưa xử lý 2 ) ( Đã xử lý )                                              ( Làm mới )
[9] ┌──────────────┬──────────────────┬──────────────────────────┬──────────────┬───────────┬─────────┐
    │ Gia sư       │ Loại             │ Lý do                    │ Uy tín       │ Tạo lúc   │         │
    ├──────────────┼──────────────────┼──────────────────────────┼──────────────┼───────────┼─────────┤
    │ Nguyễn Văn A │ Nhiều đánh giá   │ 3/8 đánh giá 1 sao       │ 61,2 · 3/8   │ 10/12 ... │ ( Xem ) │
    │              │ 1 sao            │ (37,5%)                  │ 1 sao        │           │         │
    └──────────────┴──────────────────┴──────────────────────────┴──────────────┴───────────┴─────────┘
[10] < 1 2 >

[11] Hộp thoại "Cờ cảnh báo uy tín" (Modal size="lg")
     Nhiều đánh giá 1 sao · Tạo 10/12/2026 08:00
     Gia sư: Nguyễn Văn A · Uy tín 61,2/100 · 8 đánh giá, 3 đánh giá 1 sao
     Lý do: 3/8 đánh giá 1 sao (37,5%)
     ( Xem báo cáo vi phạm ) (chỉ khi FraudReport)
     [11a] Đánh giá gia sư đã nhận (mới nhất trước): ★☆☆☆☆ Trần Thị B · 09/12/2026 ...  < 1 2 >
     [11b] Chưa xử lý: Ghi chú xử lý [            ] 0/500  ( Đánh dấu đã xử lý )
           Đã xử lý: Đã xử lý bởi Admin X lúc 11/12/2026 09:00 — <ghi chú>
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Nhóm chính | Hai nút nhóm có `aria-pressed`: "Báo cáo vi phạm" (S07-06, `?view=reports`) và "Cờ cảnh báo uy tín" (S11-07, `?view=flags`) kèm số cờ chưa xử lý (`totalCount` của `status=Open`, ẩn khi 0). `view` khác hai giá trị trên → coi như `reports`. Vùng [2]–[6] thuộc nhóm báo cáo, [7]–[11] thuộc nhóm cờ | `GET /api/reputation-flags?status=Open&page=1&pageSize=1` (đếm) |
| 2 | Thẻ nhắc bậc D23 | Ba/bốn mức chế tài cố định theo D23, BR-21 | — |
| 3 | Tab trạng thái & lọc | 4 tab bắt buộc (API không có `All`): `Submitted` (mặc định, kèm `totalCount`), `NeedMoreEvidence`, `Resolved`, `Dismissed`; `aria-pressed`. Ô lọc `category`: "Tất cả" + 5 loại BR-20 | — |
| 4 | Bảng / thẻ | `Submitted` cũ nhất trước; tab khác mới cập nhật trước. Hiện: loại (`category`), `reporterName`, `reportedUserName`, `createdAtUtc` (tab đã xử lý thêm `resolvedAtUtc`), nhãn `status`, nút "Xem" | `GET /api/violation-reports` |
| 5 | Phân trang | Server, 20/trang | — |
| 6 | Hộp thoại chi tiết | `reporter`, `reportedUser` (họ tên, vai trò, email, SĐT, `reputation` — S11-07), `application`, `description` (`whitespace-pre-wrap`), `evidences[].url` (ảnh hiện thẳng, PDF mở tab mới), `evidenceRequest`, `supplementNote`, `resolution`, `handledByName`, `history` (`resolvedCountLast6Months`, `otherReports`, `sanctions`), `suggestedSanction`, danh sách tin nhắn hội thoại kèm nút "Xem tin cũ hơn" (`hasMore`) | `GET /api/violation-reports/{id}`, `GET /api/violation-reports/{id}/messages` |
| 7 | Dải giải thích cờ | Tông `info`, câu cố định "Cờ cảnh báo không tự khóa tài khoản. Muốn áp chế tài, hãy kết luận qua báo cáo vi phạm." (D31, FR-29) | — |
| 8 | Tab cờ | `Open` "Chưa xử lý" (mặc định, kèm `totalCount`) và `Handled` "Đã xử lý"; `aria-pressed`; nút "Làm mới". Đây là bộ lọc của API, không phải trạng thái nghiệp vụ ở §2 business-rules nên không dùng `Badge` trạng thái | — |
| 9 | Bảng / thẻ cờ | Thứ tự do server: `Open` cũ nhất trước, `Handled` mới xử lý trước. Cột: `tutor.fullName`; loại `kind` (`LowRating` "Nhiều đánh giá 1 sao", `FraudReport` "Bị báo cáo lừa đảo"); `reason`; uy tín `tutor.reputationScore` (`formatScore`, `null` → "Chưa có") kèm "`oneStarCount`/`reviewCount` 1 sao"; `createdAtUtc`; tab `Handled` thêm `handledAtUtc`, `handledByName`; nút "Xem". Bảng từ `xl`, thẻ dưới `xl` | `GET /api/reputation-flags?status=&page=&pageSize=` |
| 10 | Phân trang cờ | Server, 20/trang | — |
| 11 | Hộp thoại cờ | Thông tin cờ như một dòng của [9] (lấy từ danh sách, không có API chi tiết riêng); [11a] đánh giá gia sư đã nhận, mới nhất trước, 10/trang, mỗi đánh giá như SCR-TUT-08 hành vi 6 (sao, `reviewerName`, ngày, `comment`, `reply`); [11b] ô ghi chú và nút xử lý khi `handledAtUtc === null`, ngược lại hiện `handledByName`, `handledAtUtc`, `handlingNote` chỉ đọc | `GET /api/reputation-flags/{id}/reviews`, `POST /api/reputation-flags/{id}/handle` |

**Trạng thái** — rỗng theo tab: "Chưa có báo cáo vi phạm nào đang chờ xử lý." / "Chưa có báo cáo
nào đang chờ bổ sung." / "Chưa có báo cáo nào đã xử lý." / "Chưa có báo cáo nào bị bác bỏ.". Chi
tiết lỗi tải → `ErrorAlert` trong hộp thoại, nút "Thử lại". Hội thoại của phiếu chưa tồn tại hoặc
chưa có tin nhắn → "Chưa có tin nhắn nào trong hội thoại của phiếu ứng tuyển này.". Nhóm cờ (S11-07):
rỗng `Open` → "Không có cờ cảnh báo nào đang chờ xem xét."; rỗng `Handled` → "Chưa có cờ cảnh
báo nào đã xử lý."; gia sư chưa có đánh giá ở [11a] → "Gia sư chưa nhận đánh giá nào."; lỗi tải
danh sách hoặc đánh giá → `ErrorAlert` kèm "Thử lại".

**Hành vi**

1. Đổi tab trạng thái hoặc `category` → về trang 1. Khi gọi `GET /api/violation-reports`, luôn
   truyền `status` cụ thể (không gửi rỗng hay `All`).
2. **Xem tin cũ hơn trong [6b]:** giữ nguyên `before` + `beforeId` theo tin cũ nhất đang có để nối
   tiếp tin nhắn lên phía trên (`GET .../messages?before=...&beforeId=...&limit=50`).
3. **Yêu cầu bổ sung (`status === "Submitted"`):** mở ô nhập `message` bắt buộc 1–500 ký tự, có bộ
   đếm (câu client: "Lời nhắn yêu cầu bổ sung từ 1 đến 500 ký tự") → `ConfirmDialog` "Gửi yêu cầu
   bổ sung minh chứng cho người báo cáo?" → `POST .../request-evidence`.
4. **Bác bỏ (`status === "Submitted"`):** mở ô nhập `reason` bắt buộc 1–500 ký tự (câu client: "Lý
   do bác bỏ từ 1 đến 500 ký tự") → `ConfirmDialog` "Bác bỏ báo cáo vi phạm này? Chỉ người báo
   cáo nhận thông báo kết quả." → `POST .../dismiss`.
5. **Kết luận vi phạm & áp chế tài (`status === "Submitted"`):**
   - Ô `resolution` bắt buộc 1–500 ký tự (câu client: "Kết luận xử lý từ 1 đến 500 ký tự").
   - Ô chọn `sanctionType` mặc định chọn `suggestedSanction`, chỉ cho chọn giữa `suggestedSanction`
     (ghi rõ "Theo bậc D23 — vi phạm lần thứ `resolvedCountLast6Months + 1` trong 6 tháng") và
     `PermanentBan` ("Khóa vĩnh viễn — vi phạm nghiêm trọng").
   - Khi chọn `FeatureLock`: hiện thêm ô số nguyên `lockDays` bắt buộc từ 30 đến 90 ngày (câu
     client: "Số ngày khóa tính năng từ 30 đến 90 ngày"). Khi chọn loại khác thì không gửi
     `lockDays`.
   - Bấm "Xác nhận kết luận" → `ConfirmDialog` (variant `danger` nếu áp `FeatureLock` hoặc
     `PermanentBan`) nêu rõ tên người bị xử lý và hiệu lực chế tài (riêng `PermanentBan` nhấn mạnh
     tài khoản sẽ bị khóa đăng nhập vĩnh viễn) → `POST .../resolve`.
6. Thành công cả ba thao tác → đóng hộp thoại, dải thành công, làm mới `["violation-reports"]` và
   `["notifications"]`. 409 (Admin khác vừa xử lý) → hiện message, đóng hộp thoại, làm mới.
7. Ảnh minh chứng tải lỗi → gọi lại `GET /api/violation-reports/{id}` để lấy URL ký mới (§4.5).
8. **Đổi nhóm (S11-07):** bấm nút nhóm ở [1] → `router.replace` đổi `?view=` (giữ `scroll:
   false`), về trang 1 tab mặc định của nhóm đó. Thông báo cờ mới (FR-29, link
   `/admin/violations?view=flags`) mở thẳng nhóm cờ, tab `Open`.
9. **Uy tín người bị báo cáo (FR-28 — S11-07):** trong [6], dưới dòng "Bị báo cáo" hiện "Uy tín
   <score>/100 · ★ <averageStars> (<reviewCount> đánh giá)" từ `reportedUser.reputation`, cùng
   định dạng SCR-TUT-08 hành vi 7.
10. **Xem cờ (S11-07):** bấm "Xem" ở [9] → mở [11] và gọi `GET /api/reputation-flags/{id}/reviews`
    (query key `["reputation-flags", id, "reviews", page]`, 10/trang). Cờ `FraudReport` có nút "Xem
    báo cáo vi phạm" → đóng [11], mở hộp thoại [6] với `reportId` ngay trên trang (không đổi
    `view`).
11. **Đánh dấu đã xử lý (`handledAtUtc === null`):** ô `note` bắt buộc 1–500 ký tự sau khi bỏ
    khoảng trắng hai đầu, có bộ đếm (câu client: "Ghi chú xử lý từ 1 đến 500 ký tự"), gợi ý "Ghi
    lại đã xem xét gì và kết luận. Cờ không khóa tài khoản." → `ConfirmDialog` (variant `primary`)
    "Đánh dấu đã xử lý cờ cảnh báo của Nguyễn Văn A? Không hoàn tác được." → `POST
    /api/reputation-flags/{id}/handle` `{ note }`. 200 → đóng hộp thoại, dải "Đã đánh dấu xử lý cờ
    cảnh báo.", làm mới `["reputation-flags"]` (cả số đếm ở [1]). 409 "Cờ cảnh báo này đã được xử
    lý." (Admin khác vừa xử lý) → hiện message, đóng hộp thoại, làm mới. Không có nút khóa hay áp
    chế tài trong hộp thoại cờ (FR-29: chế tài chỉ qua báo cáo vi phạm).

**Quy tắc liên quan** — BR-10, BR-21, BR-22, BR-SCOPE-04, BR-SCOPE-06; §2.8 business-rules; D16,
D23, D30, D31.

---

## 9. Dùng chung

### SCR-COM-01 — Thông báo

- **Mục đích:** Người dùng xem thông báo của mình và đi tới chỗ cần xử lý.
- **Route:** `/tutor/notifications`, `/parent/notifications`, `/admin/notifications` · **Vai trò:**
  mọi vai trò
- **Yêu cầu:** FR-32 · UC-11 · AC-NOTI-01, AC-NOTI-02, AC-NOTI-03
- **API:** `GET /api/notifications?unreadOnly=&page=&pageSize=`,
  `GET /api/notifications/unread-count`, `POST /api/notifications/{id}/read`,
  `POST /api/notifications/read-all` (chờ S02-02)
- **Code:** `src/components/screens/NotificationsScreen.tsx`; ba `page.tsx` chỉ render component
  này. Chuông ở khung trang (§4.1 [7]) thuộc cùng thẻ.

**Bố cục**

```text
Thông báo                        [1] ( Tất cả ) ( Chưa đọc 3 )   [2] ( Đánh dấu đã đọc tất cả )
                                                                  [3] Cài đặt email →
[4] ● Hồ sơ gia sư đã được duyệt                                   5 phút trước
      Hồ sơ "Toán THPT & luyện thi đại học" đã được duyệt và hiển thị với phụ huynh.
    ─────────────────────────────────────────────────────────────────────────
      Yêu cầu xác thực bị từ chối                                  12/11/2026 09:15
      Ảnh thẻ bị che mất mã số sinh viên.
[5] < 1 2 >
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Bộ lọc | Tất cả / Chưa đọc (`unreadOnly=true`); số chưa đọc lấy từ `unread-count` | `GET .../unread-count` |
| 2 | Đánh dấu tất cả | Khóa khi số chưa đọc = 0 | `POST .../read-all` |
| 3 | Liên kết | Sang SCR-COM-02 | — |
| 4 | Danh sách | Mới nhất trước. Mỗi dòng: chấm chưa đọc + chữ đậm nếu `isRead = false`, `title`, `message` (văn bản thuần), thời gian (§4.4) | `GET /api/notifications` |
| 5 | Phân trang | Server, 20/trang | — |

**Trạng thái** — rỗng: "Bạn chưa có thông báo nào." / lọc Chưa đọc: "Bạn đã đọc hết thông báo."

**Hành vi**

1. Bấm một thông báo: chưa đọc thì gọi `POST .../{id}/read` (không chờ xong mới chuyển trang);
   có `link` thì `router.push(link)`, không có thì chỉ đánh dấu đã đọc.
2. Đánh dấu tất cả: bấm là ghi, không hỏi lại.
3. Mọi thao tác ghi làm mới tiền tố `["notifications"]` (gồm cả `unread-count` của chuông).
4. Không có nút xóa thông báo (BR-27).

**Quy tắc liên quan** — BR-27, BR-SCOPE-01.

---

### SCR-COM-02 — Cài đặt email

- **Mục đích:** Người dùng chọn loại thông báo nào được gửi thêm qua email.
- **Route:** `/<vai-trò>/notifications/settings` · **Vai trò:** mọi vai trò
- **Yêu cầu:** FR-32 · UC-11 · AC-NOTI-04, AC-NOTI-05
- **API:** `GET /api/notification-preferences`, `PUT /api/notification-preferences` (chờ S02-02)
- **Code:** `src/components/screens/NotificationSettingsScreen.tsx`.

**Bố cục**

```text
← Thông báo
Cài đặt email
Thông báo trong ứng dụng luôn được gửi. Tắt một loại ở đây chỉ ngừng gửi email loại đó.

[1] Kết quả duyệt hồ sơ, tin, xác thực             [ ● Bật ]
    Có ứng viên mới                                [ ● Bật ]
    ...
[2]                                           ( Hủy )  ( Lưu )
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Danh sách loại | Mỗi dòng: nhãn tiếng Việt, công tắc `emailEnabled`. Chỉ hiện các loại liên quan tới vai trò (bảng bên dưới) | `GET /api/notification-preferences` |
| 2 | Lưu | Gửi **toàn bộ** danh sách | `PUT /api/notification-preferences` |

| Loại `type` | Nhãn | Gia sư | Phụ huynh | Admin |
| :-- | :-- | :-- | :-- | :-- |
| `ModerationResult` | Kết quả duyệt hồ sơ, tin, xác thực | ✓ | ✓ | |
| `NewApplication` | Có ứng viên mới | | ✓ | |
| `ApplicationStatus` | Thay đổi trạng thái ứng tuyển | ✓ | | |
| `Roadmap` | Lộ trình học | ✓ | ✓ | |
| `Session` | Buổi học và nhắc lịch | ✓ | ✓ | |
| `RequestExpiry` | Tin sắp hết hạn | | ✓ | |
| `Tuition` | Học phí | ✓ | ✓ | |
| `Progress` | Tiến độ học tập | ✓ | ✓ | |
| `Violation` | Báo cáo vi phạm | ✓ | ✓ | ✓ |
| `ModerationQueue` | Có hồ sơ, tin, yêu cầu xác thực mới cần duyệt | | | ✓ |

**Hành vi**

1. Công tắc chỉ đổi trên màn hình; bấm Lưu mới gửi. Có thay đổi chưa lưu mà rời trang → hỏi (§4.3).
2. Thành công → dải "Đã lưu cài đặt email.". 400 → liệt kê `errors`.

**Quy tắc liên quan** — BR-27; D13; `business/business-rules.md` §4.

---

### SCR-COM-03 — Tin nhắn

- **Mục đích:** Gia sư và phụ huynh nhắn tin theo từng phiếu ứng tuyển để hẹn dạy thử, thương
  lượng điều kiện dạy.
- **Route:** `/tutor/chat`, `/parent/chat` (`?c=<conversationId>` mở sẵn một hội thoại) ·
  **Vai trò:** Gia sư, Phụ huynh
- **Yêu cầu:** FR-14 · UC-05 · AC-CHAT-01 … AC-CHAT-06
- **API:** `GET /api/conversations/mine`, `GET /api/conversations/{id}`,
  `GET /api/conversations/{id}/messages?after=&before=&limit=`,
  `POST /api/conversations/{id}/messages` (chờ S05-01)
- **Code:** `src/components/screens/ChatScreen.tsx`; hai `page.tsx` chỉ render component này.

**Bố cục**

```text
Tin nhắn
┌[1] Hội thoại ────────────────────┬[2] ─────────────────────────────────────────────┐
│ Trần Thị B · Phụ huynh           │ ← Trần Thị B · Toán · THPT · lớp 11  ● Mời dạy thử │
│ Toán · THPT — lớp 11             │                          ⋯ Báo cáo vi phạm      │
│ Bạn: Em dạy thử tối thứ 3… 20:10 │ [3]            ( Xem tin cũ hơn )               │
├──────────────────────────────────┤      Chào chị, em dạy thử tối thứ 3 được không? │
│ Lê Văn C · Phụ huynh             │ Được em, 19h nhé.                       20:12   │
│ Tiếng Anh · THCS — lớp 7         │                                                 │
│ Hẹn em thứ Bảy nhé.      Hôm qua │ [4] [ Nhập tin nhắn...                ] ( Gửi ) │
└──────────────────────────────────┴─────────────────────────────────────────────────┘
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 1 | Danh sách hội thoại | Thứ tự backend trả (tin mới nhất trước). Dòng: `counterpart.fullName` + nhãn vai trò, tóm tắt tin (`subjectName` · cấp học — lớp), `lastMessage` cắt 1 dòng ("Bạn: " khi `isMine`), thời gian (§4.4). Hội thoại đang mở tô màu, `aria-current`. "Tải thêm" 20 hội thoại mỗi lần | `GET /api/conversations/mine` |
| 2 | Đầu hội thoại | Bên kia, tóm tắt tin, nhãn trạng thái phiếu; menu phụ "Báo cáo vi phạm" sang SCR-COM-04 `?applicationId=`. Dưới `lg` có nút ← về [1] | `GET /api/conversations/{id}` |
| 3 | Tin nhắn | Cũ trên, mới dưới. Tin của mình bên phải, tông `primary`; của bên kia bên trái. Văn bản thuần, giữ xuống dòng, đường dẫn **không** tự thành link. Thời gian `HH:mm`, có dòng ngăn cách theo ngày. Nút "Xem tin cũ hơn" khi `hasMore` | `GET .../messages` |
| 4 | Ô soạn | 1–2000 ký tự sau khi bỏ khoảng trắng, bộ đếm hiện khi > 1800; Enter gửi, Shift+Enter xuống dòng; nút Gửi cao ≥ 44 px. `canSend = false` thì thay bằng dải "Phiếu ứng tuyển đã kết thúc, hội thoại chỉ còn để xem lại." | `POST .../messages` |

**Bố cục theo màn hình** — từ `lg`: [1] cột trái cố định, [2]–[4] bên phải. Dưới `lg`: không có
`?c` thì chỉ hiện [1]; có `?c` thì chỉ hiện [2]–[4].

**Trạng thái** — chưa có hội thoại: "Bạn chưa có cuộc trò chuyện nào. Hội thoại mở khi phụ huynh đã
xem phiếu ứng tuyển." kèm nút sang SCR-TUT-06 (gia sư) hoặc SCR-PAR-02 (phụ huynh). Từ `lg`, chưa
chọn hội thoại: [2] ghi "Chọn một cuộc trò chuyện.". Hội thoại chưa có tin nhắn: "Hãy gửi lời chào
đầu tiên.". `?c` không tồn tại (404) → hiện message, bỏ `?c` khỏi URL. Lỗi khi polling không hiện
lỗi mỗi 5 giây: giữ tin đã có, hiện dải nhỏ "Mất kết nối, đang thử lại…" sau 3 lần lỗi liên tiếp.

**Hành vi**

1. **Polling (D12):** khi một hội thoại đang mở và tab trình duyệt đang hiện
   (`document.visibilityState = "visible"`), gọi `GET .../messages?after=<sentAtUtc tin mới nhất
   đang có>` mỗi 5 giây; gộp vào danh sách, loại trùng theo `id`. Rời hội thoại hoặc ẩn tab thì
   dừng; hiện lại thì gọi ngay một lần. Danh sách [1] làm mới mỗi 30 giây khi trang đang mở.
2. Đang ở cuối danh sách thì tin mới tự cuộn xuống; đang đọc tin cũ thì hiện nút "Có tin mới ↓".
3. **Gửi:** khóa nút khi đang gửi; thành công → thêm tin vào cuối, xóa ô soạn, làm mới [1]. Lỗi →
   giữ nguyên chữ trong ô soạn, hiện message dưới ô. 409 (phiếu vừa kết thúc) → hiện message, làm
   mới hội thoại để chuyển sang chỉ đọc.
4. **Xem tin cũ hơn:** `before=<sentAtUtc tin cũ nhất>`; giữ nguyên vị trí cuộn sau khi chèn.
5. Không có trạng thái đã đọc, chấm chưa đọc hay thông báo cho tin nhắn (FR-14).

**Quy tắc liên quan** — D12, D17, D26; BR-SCOPE-06.

---

### SCR-COM-04 — Báo cáo vi phạm

- **Mục đích:** Gia sư hoặc phụ huynh báo cáo bên còn lại của một phiếu ứng tuyển kèm minh chứng,
  theo dõi kết quả và bổ sung khi Admin yêu cầu.
- **Route:** `/tutor/reports/new?applicationId=`, `/parent/reports/new?applicationId=` (gửi);
  `/tutor/reports`, `/parent/reports` (báo cáo đã gửi) · **Vai trò:** Gia sư, Phụ huynh
- **Yêu cầu:** FR-30 · UC-10 · AC-VIOLATION-01 … AC-VIOLATION-05
- **API:** `GET /api/tutor-applications/{id}`, `POST /api/violation-reports`,
  `GET /api/violation-reports/mine`, `GET /api/violation-reports/{id}`,
  `POST /api/violation-reports/{id}/supplement` (chờ S05-02)
- **Code:** `src/components/screens/ViolationReportFormScreen.tsx`,
  `src/components/screens/ViolationReportsScreen.tsx`.

**Bố cục — gửi báo cáo**

```text
← Quay lại                                             Báo cáo đã gửi →
Báo cáo vi phạm
Báo cáo gửi cho Quản trị viên. Người bị báo cáo chỉ được báo khi có kết luận vi phạm.
[0] Báo cáo về: Nguyễn Văn A (Gia sư) — tin Toán · THPT, lớp 11
[1] (khung lỗi)
[2] Loại vi phạm   ( ) Lừa đảo, đòi phí  ( ) Không đến buổi học  ( ) Quấy rối
                   ( ) Tranh chấp tiền   ( ) Khác
[3] Mô tả          [                                              ] 0/2000
                   Kể rõ chuyện gì xảy ra, khi nào.
[4] Minh chứng     ( + Chọn tệp )  JPG, PNG, PDF · tối đa 5 tệp, 5 MB mỗi tệp
                   anh-chup-tin-nhan.jpg 800 KB  ( Bỏ )
                                                      ( Hủy )  [5] ( Gửi báo cáo )
```

**Bố cục — báo cáo đã gửi**

```text
Báo cáo đã gửi
[6] ┌──────────────────────────────────────────────────────────────────────┐
    │ ● Cần bổ sung      Không đến buổi học · Gửi 01/12/2026 09:00         │
    │ Báo cáo về: Nguyễn Văn A                                             │
    │ ⚠ Quản trị viên: Cần ảnh chụp tin nhắn hẹn buổi học.                 │
    │ ( Xem chi tiết )  ( Bổ sung minh chứng )                             │
    └──────────────────────────────────────────────────────────────────────┘
[7] Hộp thoại chi tiết / bổ sung
```

**Vùng**

| # | Thành phần | Dữ liệu | API |
| :-- | :-- | :-- | :-- |
| 0 | Đối tượng | Bên còn lại của phiếu và tóm tắt tin, chỉ đọc. Phụ huynh báo cáo: `tutor.fullName`. Gia sư báo cáo: "Phụ huynh của tin …" (FR-07 không trả họ tên phụ huynh cho gia sư) | `GET /api/tutor-applications/{id}` |
| 1 | Lỗi từ server | `errors` hoặc `message` | — |
| 2 | Loại | Năm giá trị BR-20, bắt đầu chưa chọn: `Fraud` → Lừa đảo, đòi phí · `NoShow` → Không đến buổi học · `Harassment` → Quấy rối · `Payment` → Tranh chấp tiền · `Other` → Khác | — |
| 3 | Mô tả | 20–2000 ký tự sau khi bỏ khoảng trắng, có bộ đếm | — |
| 4 | Minh chứng | 0–5 tệp, kiểm theo §4.5; danh sách tệp đã chọn với nút Bỏ | — |
| 5 | Nút gửi | "Đang gửi..." khi gửi | `POST /api/violation-reports` |
| 6 | Danh sách | Mới gửi trước. Thẻ: nhãn trạng thái §2.8 (`Submitted` → Đã gửi · `NeedMoreEvidence` → Cần bổ sung · `Resolved` → Đã xử lý · `Dismissed` → Bác bỏ), loại, `createdAtUtc`, `reportedUserName`; lời yêu cầu bổ sung khi `NeedMoreEvidence`. Phân trang 20/trang | `GET /api/violation-reports/mine` |
| 7 | Chi tiết | Loại, mô tả, minh chứng (ảnh hiện thẳng, PDF mở tab mới), lời yêu cầu bổ sung, ghi chú bổ sung, kết luận khi `Resolved`/`Dismissed`. Khi `NeedMoreEvidence`: form ghi chú (1–1000 ký tự) và tệp thêm (tổng không quá 5) | `GET .../{id}`, `POST .../{id}/supplement` |

**Trạng thái** — mở `/reports/new` không có `applicationId`, hoặc phiếu không thuộc mình (404):
`EmptyState` "Hãy mở báo cáo từ phiếu ứng tuyển, hồ sơ ứng viên hoặc cuộc trò chuyện." kèm nút sang
SCR-TUT-06 (gia sư) hoặc SCR-PAR-02 (phụ huynh). Danh sách rỗng: "Bạn chưa gửi báo cáo nào.".

**Hành vi**

1. Câu thông báo phía client: "Vui lòng chọn loại vi phạm", "Mô tả từ 20 đến 2000 ký tự", "Ghi chú
   bổ sung từ 1 đến 1000 ký tự", "Tối đa 5 tệp minh chứng", cùng các câu tệp ở §4.5.
2. **Gửi:** `ConfirmDialog` "Gửi báo cáo vi phạm? Sau khi gửi bạn không sửa hay xóa được báo cáo."
   → `POST` multipart (`applicationId`, `category`, `description`, `files`). 201 →
   `router.replace("/<vai-trò>/reports")` với dải "Đã gửi báo cáo. Quản trị viên sẽ xem xét và
   thông báo kết quả.". 409 (đã có báo cáo đang xử lý) → hiện message kèm liên kết "Báo cáo đã gửi".
3. **Bổ sung:** gửi → `POST .../supplement` multipart (`note`, `files`); thành công → đóng hộp
   thoại, dải "Đã gửi bổ sung.", làm mới `["violation-reports"]`. 409 → hiện message, làm mới.
4. Rời form có thay đổi chưa lưu → hỏi (§4.3).
5. Không hiện chế tài áp cho bên kia, chỉ hiện kết luận (FR-30).

**Quy tắc liên quan** — BR-03, BR-20; §2.8 business-rules; D16.

---

## 10. Còn mở

1. ~~Gia sư có nhiều hồ sơ: giao diện chọn hồ sơ khi ứng tuyển~~ — đã chốt ở SCR-TUT-05 [5].
2. ~~Phụ huynh có nhiều học sinh: bộ chọn học sinh dùng chung~~ — đã chốt ở §7: không có bộ chọn
   dùng chung, mỗi màn hình tự lọc theo học sinh.
