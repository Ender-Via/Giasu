# Kịch bản người dùng (S12)

## 0. Về tài liệu này

Các bước kiểm tay trọn vòng đời theo từng vai trò, viết theo AC đã có. Dùng cho bốn thẻ S12:

| Thẻ | Phần | Người chạy |
| :-- | :-- | :-- |
| S12-01 | §3 Quản trị viên | SV1 Lộc |
| S12-02 | §4 Phụ huynh | SV1 Lộc |
| S12-03 | §5 NFR-01, NFR-02, NFR-03 | SV3 Lân |
| S12-04 | §2 Gia sư | SV4 Anh Kiệt |

Tài liệu chỉ ghi bước và kết quả mong đợi. Kết quả chạy và lỗi ghi ở tab "Lỗi" của file kế hoạch
(`testing-strategy.md` §4). Mỗi bước đã có dòng truy vết, nên S13 chép được thẳng thành `TC-xx`
trong P4T_01 theo khuôn ở `testing-strategy.md` §5.1.

### 0.1 Chuẩn bị

- **Bản kiểm:** `develop` sau khi đóng băng, chạy bằng tập lệnh demo của S11-01 ở chế độ build (không
  `--dev`): `./scripts/start-demo.sh` hoặc `.\scripts\start-demo.ps1`. Frontend ở
  `http://localhost:3000`, API ở `http://localhost:5015`, `GET /health` phải trả 200 trước khi kiểm.
  Cách chạy chi tiết ở `api/da-trien-khai.md` §5.
- **Worker:** tập lệnh demo chạy kèm worker (D15), quét mỗi 60 giây. Bước có ghi **(worker)** chỉ
  kiểm được khi đến đúng mốc giờ của tác vụ (ngày 1 hằng tháng, Chủ nhật, 02:00…). Không sửa giờ
  máy hay sửa dữ liệu trên DB dùng chung để ép mốc; chưa tới mốc thì ghi **Bị chặn** kèm lý do, và
  dẫn tới pytest đã phủ tác vụ đó (`backend/tests/test_worker_jobs.py`).
- **Tài khoản:** ba tài khoản cố định ở `testing-strategy.md` §0.3. Kịch bản gia sư cần hồ sơ và
  phiếu mới; nếu `giasu.test@giasu.local` đã đủ 5 hồ sơ hoặc 5 phiếu đang chờ thì đăng ký tài
  khoản `test.kb.<số>@giasu.local` và dùng nó cho cả §2.
- **Hai vai trò cùng lúc:** phiên Supabase lưu theo trình duyệt, nên mỗi vai trò dùng một trình
  duyệt hoặc một cửa sổ ẩn danh riêng.
- **Dữ liệu:** mọi bản ghi tạo ra có tiền tố `[TEST]` (tiêu đề hồ sơ, họ tên học sinh, tiêu đề
  tin). Đăng nhập sai quá 5 lần/phút sẽ gặp 429 (D08), chờ hết phút rồi làm tiếp.
- **Khóa tài khoản:** chế tài khóa tính năng (§3 bước KB-ADM-14) chỉ áp lên tài khoản đăng ký mới
  cho kịch bản, không áp lên ba tài khoản cố định.

### 0.2 Ghi kết quả

- Mỗi bước một mã `KB-<VAI>-xx`. Kết quả: **Đạt**, **Không đạt** hoặc **Bị chặn**.
- Một bước có nhiều ý trong cột "Mong đợi": sai một ý là Không đạt.
- Ghi lỗi: mã bước; vai trò và tài khoản; URL màn hình; các bước tái hiện; mong đợi (chép từ
  bảng); thực tế; ảnh chụp màn hình. Ảnh và log không chứa token, mật khẩu hay key.
- Câu thông báo trong ngoặc kép phải hiện đúng từng chữ trên giao diện (frontend hiện `message`
  của backend).
- Ngoài các bước trong bảng, mỗi màn hình đi qua vẫn phải đúng checklist `testing-strategy.md` §3.3
  mục C (ba trạng thái) và E (375 px). Lệch thì ghi lỗi kèm mã SCR.

---

## 1. Luồng chung và thứ tự chạy

Ba kịch bản vai trò dùng chung một bộ dữ liệu `[TEST]`, nên chạy cùng lúc theo thứ tự dưới đây;
mỗi người giữ vai trò của mình và báo người kế tiếp khi xong mốc.

| Mốc | Ai làm | Bước |
| :-- | :-- | :-- |
| 1. Hồ sơ gia sư được duyệt | Gia sư → Admin | KB-TUT-03 … 07 → KB-ADM-04 … 06 |
| 2. Tin được duyệt | Phụ huynh → Admin | KB-PAR-02 … 05 → KB-ADM-07, 08 |
| 3. Ứng tuyển | Gia sư | KB-TUT-08 … 12 |
| 4. Tuyển chọn | Phụ huynh | KB-PAR-06 … 10 |
| 5. Lộ trình được đồng ý | Gia sư → Phụ huynh | KB-TUT-13 … 15 → KB-PAR-11, 12 |
| 6. Buổi học | Gia sư ↔ Phụ huynh | KB-TUT-16 … 19 ↔ KB-PAR-13 … 15 |
| 7. Điểm và tiến độ | Gia sư → Phụ huynh | KB-TUT-20, 21 → KB-PAR-16 |
| 8. Học phí | Phụ huynh → Gia sư | KB-PAR-17, 18 → KB-TUT-22 |
| 9. Đánh giá | Phụ huynh ↔ Gia sư | KB-PAR-19 ↔ KB-TUT-23, 24 |
| 10. Vi phạm | Phụ huynh → Admin | KB-PAR-20 → KB-ADM-10 … 14 |
| 11. Kết thúc lộ trình | Phụ huynh | KB-PAR-21 |
| 12. Thống kê | Admin | KB-ADM-15 … 17 |

Các bước không có trong bảng mốc (đăng nhập, thông báo, phân quyền) chạy lúc nào cũng được.

---

## 2. Gia sư (S12-04)

### 2.1 Tài khoản và xác thực sinh viên — SCR-AUTH-01, SCR-AUTH-02, SCR-TUT-03

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-TUT-01 | Đăng ký tài khoản Gia sư mới với email đã dùng nhưng khác hoa/thường | Báo "Email đã được sử dụng.", không tạo tài khoản | FR-01, BR-01, AC-AUTH-03 |
| KB-TUT-02 | Đăng nhập sai mật khẩu, rồi đăng nhập đúng | Lần sai không nói rõ sai email hay mật khẩu; lần đúng vào cổng `/tutor` | FR-01, AC-AUTH-04 |
| KB-TUT-03 | Mở `/tutor/verification`, gửi tên trường, MSSV và một ảnh JPG; rồi thử gửi tiếp | Yêu cầu hiện "Chờ duyệt"; không gửi được yêu cầu thứ hai khi yêu cầu đầu còn chờ | FR-02, AC-VERIFY-01, AC-VERIFY-02 |

### 2.2 Hồ sơ gia sư — SCR-TUT-01, SCR-TUT-02

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-TUT-04 | Tạo hồ sơ `[TEST] Toán THPT` (môn Toán, cấp THPT, TP. Hồ Chí Minh, phường Bến Thành, 150.000–250.000 đ) | Hồ sơ ở "Nháp" trong danh sách; hồ sơ đầu tiên là mặc định | FR-03, AC-PROFILE-01, AC-PROFILE-03 |
| KB-TUT-05 | Gửi duyệt khi chưa có minh chứng | Báo "Hồ sơ cần ít nhất một minh chứng.", hồ sơ vẫn "Nháp" | FR-04, AC-PROFILE-06 |
| KB-TUT-06 | Tải lên `docs/testing/fixtures/invalid-evidence.txt`, rồi `sample-evidence.png` | Tệp giả bị từ chối; tệp thật hiện trong danh sách minh chứng | FR-03, AC-PROFILE-05 |
| KB-TUT-07 | Gửi duyệt, rồi thử sửa tiêu đề | Hồ sơ "Chờ duyệt", ô sửa bị khóa hoặc sửa bị từ chối | FR-04, AC-PROFILE-07 |
| KB-TUT-08 | Sau KB-ADM-06 (hồ sơ được duyệt): mở chuông thông báo, đổi trạng thái nhận dạy sang "Tạm nghỉ" rồi về "Đang nhận" | Có thông báo kết quả duyệt; trạng thái nhận dạy đổi ngay, hồ sơ vẫn "Đã duyệt" | FR-04, FR-36, AC-PROFILE-09, AC-NOTI-01 |

### 2.3 Tìm tin và ứng tuyển — SCR-TUT-04, SCR-TUT-05, SCR-TUT-06

Cần trước: tin `[TEST]` của KB-PAR-04 đã được duyệt (KB-ADM-07).

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-TUT-09 | Mở `/tutor/jobs`, lọc môn Toán, sắp theo độ phù hợp | Chỉ có tin đang tuyển; tin `[TEST]` có điểm phù hợp; tin chờ duyệt hay đã đóng không hiện | FR-07, FR-08, AC-SEARCH-01 … 03 |
| KB-TUT-10 | Lưu tin `[TEST]`, mở tab tin đã lưu, bỏ lưu rồi lưu lại | Tin hiện và mất khỏi danh sách đã lưu đúng theo thao tác | FR-34, AC-SEARCH-06 |
| KB-TUT-11 | Mở chi tiết tin, ứng tuyển bằng hồ sơ ở KB-TUT-04 với lời giới thiệu 50 ký tự; rồi mở lại tin | Phiếu "Chờ xem" trong `/tutor/applications`; tin báo đã ứng tuyển, không ứng tuyển lần hai được | FR-09, AC-APPLY-01, AC-APPLY-04 |
| KB-TUT-12 | Mở hội thoại từ phiếu khi phụ huynh chưa xem phiếu | Báo "Phụ huynh chưa xem phiếu này, chưa nhắn tin được." | FR-14, AC-CHAT-01 |
| KB-TUT-13 | Sau KB-PAR-07: mở hội thoại, gửi một tin nhắn; sau KB-PAR-08 thử rút phiếu | Tin nhắn hiện ở cả hai bên (polling 5 giây); phiếu "Mời dạy thử" có giờ và ghi chú, không rút được | FR-10, FR-14, AC-CHAT-02, AC-APPLY-08, AC-APPLY-13 |

### 2.4 Lộ trình và buổi học — SCR-TUT-07, SCR-TUT-08

Cần trước: phiếu đã được nhận (KB-PAR-10).

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-TUT-14 | Tạo lộ trình cho phiếu đã nhận: mục tiêu, lịch Thứ Ba và Thứ Sáu 19:00–20:30, 200.000 đ/buổi, bắt đầu ngày mai, 4 tuần kế hoạch; rồi thử tạo lộ trình thứ hai cho cùng phiếu | Lộ trình "Nháp" có 4 tuần kế hoạch, thấy địa chỉ và số điện thoại phụ huynh; lộ trình thứ hai bị từ chối | FR-15, FR-16, AC-ROADMAP-01, AC-ROADMAP-02 |
| KB-TUT-15 | Sửa ngày bắt đầu về hôm qua rồi gửi; sửa lại ngày mai rồi gửi | Lần đầu báo lỗi ngày bắt đầu, vẫn "Nháp"; lần sau "Chờ phụ huynh duyệt", không sửa được nữa | FR-15, AC-ROADMAP-03, AC-ROADMAP-08 |
| KB-TUT-16 | Sau KB-PAR-12: mở tab "Buổi học & Đổi lịch" | Có sẵn các buổi "Đã lên lịch" của 4 tuần đầu đúng giờ Việt Nam | FR-18, AC-SESSION-01 |
| KB-TUT-17 | Ghi nhận một buổi ngoài lịch đã dạy hôm qua 19:00–20:30 (nội dung, bài tập, mức tiếp thu 4, nhận xét); rồi thử ghi nhận một buổi "Đã lên lịch" ngày mai | Buổi hôm qua ở "Chờ phụ huynh xác nhận"; buổi ngày mai báo "Buổi học chưa kết thúc, chưa thể ghi nhận." | FR-18, AC-SESSION-02, AC-SESSION-03 |
| KB-TUT-18 | Gửi đề nghị đổi một buổi "Đã lên lịch" (còn hơn 2 giờ) sang hôm sau 19:00–20:30, lý do "Trùng lịch thi ở trường." | Đề nghị "Chờ phản hồi"; sau KB-PAR-15 giờ buổi đổi theo | FR-20, AC-SESSION-07 |
| KB-TUT-19 | Đánh dấu tuần 1 của kế hoạch hoàn thành, bỏ đánh dấu, đánh dấu lại | Trạng thái tuần đổi đúng theo mỗi lần bấm | FR-17, AC-ROADMAP-07 |

### 2.5 Điểm, tiến độ, học phí, đánh giá — SCR-TUT-08, SCR-TUT-09

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-TUT-20 | Tab "Điểm số & Tiến độ": thêm bài "Kiểm tra 45 phút Đại số" điểm 7,75, mục tiêu 8,5; sửa điểm thành 8,25; thử điểm 11 | Biểu đồ và điểm trung bình đổi theo (8,25); điểm 11 bị từ chối ở form | FR-21, AC-PROGRESS-01, AC-PROGRESS-02 |
| KB-TUT-21 | Tạo báo cáo tiến độ cho 7 ngày gần nhất | Số buổi hoàn thành và % kế hoạch do hệ thống tính; phụ huynh nhận thông báo | FR-22, AC-PROGRESS-04 |
| KB-TUT-22 | Sau KB-PAR-18: mở `/tutor/tuition`, xác nhận đã nhận tiền; bấm lần nữa | Kỳ có ngày xác nhận; lần hai báo "Giao dịch này đã được xác nhận nhận tiền trước đó." hoặc nút không còn | FR-25, AC-TUITION-05 |
| KB-TUT-23 | Sau khi có buổi "Đã hoàn thành": đánh giá phụ huynh 5 sao không nhận xét; thử đánh giá lần hai | Đánh giá được lưu; không còn nút đánh giá | FR-27, AC-REVIEW-01, AC-REVIEW-02 |
| KB-TUT-24 | Phản hồi đánh giá phụ huynh đã gửi (KB-PAR-19); thử phản hồi lần hai; xem điểm uy tín của mình | Phản hồi hiện dưới đánh giá; lần hai bị chặn; điểm uy tín 0–100 hiện được | FR-27, FR-28, AC-REVIEW-04, AC-REVIEW-05 |

### 2.6 Dùng chung và phân quyền — SCR-COM-01 … SCR-COM-04

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-TUT-25 | Mở thông báo, bấm một thông báo, rồi "Đánh dấu đã đọc tất cả" | Bấm thông báo đi đúng màn hình; số chưa đọc ở chuông về 0 | FR-32, AC-NOTI-01, AC-NOTI-02 |
| KB-TUT-26 | Cài đặt email: tắt một loại, lưu, tải lại trang | Cấu hình giữ nguyên sau khi tải lại | FR-32, AC-NOTI-04 |
| KB-TUT-27 | Mở thẳng `/parent/jobs` và `/admin/dashboard` | Bị đưa về cổng Gia sư | NFR-02, AC-AUTH-06 |
| KB-TUT-28 | Đăng xuất, bấm Back của trình duyệt | Về `/login`, không xem lại được trang cũ | FR-01, AC-AUTH-08 |

---

## 3. Quản trị viên (S12-01)

### 3.1 Đăng nhập và duyệt — SCR-ADM-02, SCR-ADM-03, SCR-ADM-04

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-ADM-01 | Đăng nhập `admin@giasu.local` | Vào cổng `/admin`; chuông có thông báo hàng chờ | FR-01, FR-32 |
| KB-ADM-02 | Sau KB-TUT-03: mở `/admin/student-verifications`, xem ảnh minh chứng, từ chối không lý do | Bị chặn, yêu cầu vẫn chờ | FR-02, AC-VERIFY-05 |
| KB-ADM-03 | Duyệt yêu cầu xác thực đó | Yêu cầu "Đã duyệt"; gia sư nhận thông báo | FR-02, AC-VERIFY-04 |
| KB-ADM-04 | Sau KB-TUT-07: mở `/admin/tutor-profiles`, xem hồ sơ `[TEST]` và minh chứng | Hồ sơ ở danh sách chờ duyệt; mở được minh chứng (link ký, hết hạn sau 60 phút) | FR-04, AC-ADMIN-REVIEW-01, D16 |
| KB-ADM-05 | Từ chối với lý do chỉ có khoảng trắng; rồi với "Minh chứng mờ." | Lần đầu bị chặn; lần sau hồ sơ "Bị từ chối" kèm lý do. Gia sư sửa và gửi lại | FR-04, AC-ADMIN-REVIEW-03 |
| KB-ADM-06 | Duyệt hồ sơ gửi lại, mở cùng hồ sơ ở hai tab rồi bấm duyệt ở tab thứ hai | Hồ sơ "Đã duyệt"; tab thứ hai báo lỗi trạng thái, không duyệt hai lần | FR-04, AC-ADMIN-REVIEW-02, AC-ADMIN-REVIEW-04 |
| KB-ADM-07 | Sau KB-PAR-04: mở `/admin/jobs`, duyệt tin `[TEST]` | Tin "Đang tuyển" có hạn 30 ngày; phụ huynh nhận thông báo; tin hiện ở tìm kiếm của gia sư | FR-06, AC-ADMIN-REVIEW-05 |
| KB-ADM-08 | Từ chối tin `[TEST]` thứ hai (KB-PAR-05) với lý do | Tin "Bị từ chối" kèm lý do; không có nút sửa nội dung tin ở phía Admin | FR-06, AC-ADMIN-REVIEW-06, AC-ADMIN-REVIEW-07 |

### 3.2 Vi phạm và cờ uy tín — SCR-ADM-05

Cần trước: báo cáo của KB-PAR-20.

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-ADM-10 | Mở `/admin/violations`, lọc "Đã gửi", mở báo cáo `[TEST]` | Thấy loại, mô tả, minh chứng, lịch sử tin nhắn của phiếu và điểm uy tín của người bị báo cáo | FR-31, AC-VIOLATION-06 |
| KB-ADM-11 | Yêu cầu bổ sung không lời nhắn; rồi với "Cần ảnh chụp tin nhắn hẹn buổi học." | Lần đầu bị chặn; lần sau "Cần bổ sung", phụ huynh nhận thông báo | FR-31, AC-VIOLATION-07 |
| KB-ADM-12 | Sau KB-PAR-20 bổ sung: kết luận với chế tài sai bậc (ví dụ "Cảnh cáo" cho vi phạm đầu) | Báo "Chế tài không đúng bậc theo số vi phạm." | FR-31, D23, AC-VIOLATION-08 |
| KB-ADM-13 | Kết luận đúng bậc; rồi thử bác bỏ báo cáo đã kết luận | Báo cáo "Đã xử lý"; hai bên nhận thông báo; bác bỏ sau đó bị chặn | FR-31, AC-VIOLATION-08, AC-VIOLATION-10 |
| KB-ADM-14 | Trên tài khoản gia sư đăng ký mới có đủ 2 vi phạm: kết luận vi phạm thứ ba với khóa tính năng 30 ngày; đăng nhập gia sư đó và ứng tuyển, nhắn tin | Ứng tuyển báo "Tài khoản bị khóa tính năng đến <ngày>."; nhắn tin vẫn được | FR-31, D23, AC-VIOLATION-09 |
| KB-ADM-15 | Tab cờ cảnh báo uy tín: mở một cờ "Chưa xử lý", xử lý với ghi chú rỗng rồi với ghi chú | Lần đầu bị chặn; lần sau cờ sang "Đã xử lý" có người và thời điểm xử lý. Chưa có cờ nào thì ghi Bị chặn | FR-29, AC-REVIEW-08 |

### 3.3 Thống kê và phân quyền — SCR-ADM-01

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-ADM-16 | Mở `/admin/dashboard` không chọn ngày | Khoảng mặc định 30 ngày tới hôm nay; số tin, phễu ứng tuyển, điểm, học phí, hàng chờ đều có; số hàng chờ khớp số bản ghi ở KB-ADM-02, 04, 07 | FR-33, AC-DASH-01, AC-DASH-02 |
| KB-ADM-17 | Chọn "từ" sau "đến"; chọn khoảng năm 2020 | Lần đầu báo lỗi khoảng ngày; năm 2020 mọi số bằng 0, điểm trung bình hiện "—" | FR-33, AC-DASH-02 |
| KB-ADM-18 | Mở thẳng `/tutor/profiles`, `/parent/jobs` | Bị đưa về cổng Admin; không có màn hình sửa nội dung hồ sơ hay tin | NFR-02, AC-AUTH-06, AC-ADMIN-REVIEW-07 |

---

## 4. Phụ huynh (S12-02)

### 4.1 Tài khoản, học sinh, tin — SCR-PAR-01 … SCR-PAR-03

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-PAR-01 | Đăng nhập `phuhuynh.test@giasu.local` | Vào cổng `/parent` | FR-01 |
| KB-PAR-02 | Mở `/parent/students`, thêm học sinh `[TEST] Nguyễn Văn A` lớp 11; thử thêm học sinh họ tên rỗng | Học sinh hiện trong danh sách; họ tên rỗng bị chặn ở form | FR-05, D24, AC-REQUEST-01, AC-REQUEST-02 |
| KB-PAR-03 | Đăng tin hình thức Online không chọn khu vực | Đăng được, không bắt buộc khu vực | FR-05, AC-REQUEST-06 |
| KB-PAR-04 | Đăng tin `[TEST] Toán 11` cho học sinh ở KB-PAR-02: Toán, THPT, Offline, TP. Hồ Chí Minh, phường Bến Thành, 2 buổi/tuần, 150.000–250.000 đ | Tin "Chờ duyệt", chưa có hạn; gia sư chưa tìm thấy | FR-05, FR-06, AC-REQUEST-04 |
| KB-PAR-05 | Đăng tin `[TEST]` thứ hai với học phí "từ" lớn hơn "đến"; sửa lại rồi đăng | Lần đầu bị chặn ở form; lần sau "Chờ duyệt" (Admin từ chối ở KB-ADM-08) | FR-05, AC-REQUEST-05 |

### 4.2 Tuyển chọn — SCR-PAR-04, SCR-PAR-05, SCR-COM-03

Cần trước: KB-TUT-11.

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-PAR-06 | Mở tin `[TEST] Toán 11`, xem danh sách ứng viên | Thấy phiếu của gia sư, điểm uy tín, chưa thấy số điện thoại | FR-11, AC-APPLY-10 |
| KB-PAR-07 | Mở chi tiết ứng viên hai lần | Phiếu sang "Đã xem" một lần; gia sư không nhận thông báo | FR-11, AC-APPLY-11 |
| KB-PAR-08 | Mời dạy thử với giờ đã qua; rồi với 19:00 hai ngày tới, ghi chú "Buổi thử tại nhà." | Lần đầu bị chặn; lần sau phiếu "Mời dạy thử", gia sư nhận thông báo | FR-12, AC-APPLY-13 |
| KB-PAR-09 | Nhắn tin với gia sư trong hội thoại của phiếu | Tin nhắn hai chiều hiện đúng | FR-14, AC-CHAT-02 |
| KB-PAR-10 | Nhận chính thức gia sư | Tin "Đã tuyển", phiếu "Đã nhận"; các phiếu khác của tin tự kết thúc; thấy số điện thoại gia sư | FR-13, AC-APPLY-15 |

### 4.3 Lộ trình và buổi học — SCR-PAR-06, SCR-PAR-07

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-PAR-11 | Sau KB-TUT-15: mở thông báo lộ trình, yêu cầu sửa với lời nhắn | Lộ trình về "Nháp"; gia sư nhận thông báo và gửi lại | FR-16, AC-ROADMAP-04 |
| KB-PAR-12 | Đồng ý lộ trình gửi lại | Lộ trình "Đang học"; tab buổi học có buổi của 4 tuần đầu | FR-16, FR-18, AC-ROADMAP-03, AC-SESSION-01 |
| KB-PAR-13 | Sau KB-TUT-17: xác nhận buổi "Chờ phụ huynh xác nhận" | Buổi "Đã hoàn thành"; gia sư nhận thông báo | FR-19, AC-SESSION-04 |
| KB-PAR-14 | Khiếu nại một buổi khác không lý do; rồi với "Buổi học chỉ diễn ra 45 phút."; rồi xác nhận lại | Lần đầu bị chặn; lần sau "Đang khiếu nại" kèm lý do; xác nhận lại thì "Đã hoàn thành". Cần gia sư ghi nhận thêm một buổi trước | FR-19, AC-SESSION-06 |
| KB-PAR-15 | Sau KB-TUT-18: chấp nhận đề nghị đổi lịch; bấm phản hồi lần nữa | Giờ buổi đổi; lần hai báo "Đề nghị đổi lịch đã được xử lý trước đó." hoặc nút không còn | FR-20, AC-SESSION-07 |
| KB-PAR-16 | Sau KB-TUT-20, 21: tab "Điểm số & Tiến độ" | Biểu đồ điểm, báo cáo tuần do gia sư tạo; cảnh báo lệch tiến độ nếu có | FR-21, FR-22, FR-23, AC-PROGRESS-03 |

### 4.4 Học phí, đánh giá, vi phạm — SCR-PAR-08, SCR-COM-04

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-PAR-17 | **(worker)** Ngày 1 tháng sau khi có buổi "Đã hoàn thành": mở `/parent/payments` | Có kỳ học phí tháng trước, số buổi chỉ tính buổi "Đã hoàn thành", hạn ngày 7 | FR-24, BR-17, AC-TUITION-01 |
| KB-PAR-18 | Ghi nhận thanh toán kỳ đó bằng chuyển khoản, mã giao dịch `[TEST]123`; bấm ghi nhận lần nữa | Kỳ "Đã thanh toán", số tiền lấy đúng từ kỳ; lần hai bị chặn | FR-25, BR-18, AC-TUITION-03, AC-TUITION-04 |
| KB-PAR-19 | Đánh giá gia sư 4 sao, nhận xét "  Dạy dễ hiểu  " | Đánh giá hiện, nhận xét đã cắt khoảng trắng; điểm uy tín gia sư cập nhật | FR-27, FR-28, AC-REVIEW-01 |
| KB-PAR-20 | `/parent/reports/new`: báo cáo vi phạm theo phiếu đã nhận, loại "Không đến", mô tả, 1 ảnh; sau KB-ADM-11 bổ sung 1 ảnh kèm ghi chú | Báo cáo "Đã gửi" trong danh sách của mình; gia sư không nhận thông báo; sau bổ sung quay lại "Đã gửi" | FR-30, AC-VIOLATION-01, AC-VIOLATION-04, AC-VIOLATION-05 |
| KB-PAR-21 | Kết thúc lộ trình đang học (giao diện chưa có nút, `da-trien-khai.md` §6: gọi `POST /api/learning-roadmaps/{id}/end` bằng Postman với token Phụ huynh); mở lại tab buổi học ở cả hai bên | Lộ trình "Đã kết thúc"; các buổi "Đã lên lịch" chuyển "Đã hủy"; không còn nút ghi nhận ở phía gia sư | FR-15, AC-ROADMAP-09 |
| KB-PAR-22 | Mở tin đang tuyển chưa tới hạn 30 ngày, tìm nút gia hạn | Không có nút gia hạn, hoặc báo "Tin chưa đến hạn gia hạn." | FR-35, AC-REQUEST-12, AC-REQUEST-13 |
| KB-PAR-23 | Mở thẳng `/tutor/roadmaps`, `/admin/violations` | Bị đưa về cổng Phụ huynh | NFR-02, AC-AUTH-06 |

---

## 5. NFR-01, NFR-02, NFR-03 (S12-03)

Đo trên bản demo ở §0.1 với DB dùng chung. Ghi máy chạy, mạng và thời điểm đo vào kết quả.

### 5.1 NFR-01 — Thời gian phản hồi

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-NFR-01 | Postman Runner, 50 vòng, token Gia sư: `GET /api/tutor-requests/search?page=1&pageSize=20` | Sắp 50 thời gian tăng dần, số thứ 48 (p95) ≤ 3.000 ms | NFR-01 |
| KB-NFR-02 | Như trên với `GET /api/notifications?page=1&pageSize=20` (Gia sư) và `GET /api/tutor-profiles?page=1&pageSize=20` (Admin) | p95 mỗi API ≤ 3.000 ms | NFR-01 |
| KB-NFR-03 | Gọi `GET /api/notifications?pageSize=101` và `GET /api/tutor-profiles?pageSize=101` (Admin) | 400; `pageSize` mặc định 20 khi không gửi | NFR-01, api-conventions |
| KB-NFR-04 | DevTools Network, tắt cache, mở `/tutor/jobs`, `/parent/jobs`, `/admin/dashboard` | Request API chính của mỗi màn hình ≤ 3 giây | NFR-01 |

Postman Runner xuất kết quả ra JSON (`Export Results`); lấy cột thời gian để tính p95. Chạy bằng
`newman` thì thêm `-n 50 --reporters cli,json`.

### 5.2 NFR-02 — Phân quyền

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-NFR-05 | Gọi `GET /api/auth/me` không có token, và với token sửa một ký tự | 401 cả hai | NFR-02, AC-AUTH-07 |
| KB-NFR-06 | Token Gia sư gọi `GET /api/admin/dashboard`, `POST /api/tutor-profiles/{id}/approve` | 403, không đổi dữ liệu | NFR-02, AC-AUTH-06 |
| KB-NFR-07 | Token Phụ huynh gọi `GET /api/tutor-requests/{id}` và `GET /api/learning-roadmaps/{id}` của phụ huynh khác | 404 (không phải 403) | NFR-02, D07, BR-SCOPE |
| KB-NFR-08 | Token Gia sư gọi `GET /api/tutor-profiles/{id}` hồ sơ của gia sư khác, `GET /api/tuition-invoices/{id}` kỳ không thuộc mình | 404 | NFR-02, AC-PROFILE-04, AC-TUITION-07 |
| KB-NFR-09 | Gia sư gửi body có thêm `status`, `tutorId` của người khác khi tạo hồ sơ | Server bỏ qua hai trường; hồ sơ "Nháp" thuộc người gọi | NFR-02, CC-04 |
| KB-NFR-10 | Đi checklist §3.3 mục G cho 3 vai trò (đã có ở KB-TUT-27, KB-ADM-18, KB-PAR-23) | Ghi Đạt khi ba bước kia Đạt | NFR-02 |

### 5.3 NFR-03 — Nhất quán khi thao tác đồng thời

Mở cùng một màn hình ở hai tab đã đăng nhập cùng tài khoản, thao tác ở tab thứ nhất rồi bấm cùng
nút ở tab thứ hai khi chưa tải lại; hoặc chạy hai request Postman song song.

| Mã | Thao tác | Mong đợi | Truy vết |
| :-- | :-- | :-- | :-- |
| KB-NFR-11 | Hai tab Admin cùng duyệt một hồ sơ `[TEST]` | Một lần thành công, lần kia 409; `audit_logs` một dòng | NFR-03, AC-PROFILE-03, AC-ADMIN-REVIEW-04 |
| KB-NFR-12 | Hai tab Phụ huynh cùng nhận chính thức hai phiếu khác nhau của một tin | Đúng một phiếu "Đã nhận" | NFR-03, AC-APPLY-16 |
| KB-NFR-13 | Hai tab Phụ huynh cùng ghi nhận thanh toán một kỳ | Đúng một bản ghi thanh toán; lần kia 409 | NFR-03, BR-18, AC-TUITION-04 |
| KB-NFR-14 | Gia sư có 4 phiếu đang chờ gửi đồng thời 2 phiếu ứng tuyển | Đúng một phiếu được tạo, tổng phiếu chờ = 5 | NFR-03, BR-08, AC-APPLY-03 |
| KB-NFR-15 | Hai tab cùng phản hồi một đề nghị đổi lịch | Một lần thành công, lần kia "Đề nghị đổi lịch đã được xử lý trước đó." | NFR-03, AC-SESSION-07 |
| KB-NFR-16 | Sau mỗi bước trên, tải lại trang ở tab thua | Màn hình hiện trạng thái mới, không giữ trạng thái cũ | NFR-05 |
