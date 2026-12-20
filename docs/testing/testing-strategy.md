# Chiến lược kiểm thử

## 0. Về tài liệu này

Kiểm gì, bằng gì, ca kiểm bám vào mã nào, dữ liệu test lấy ở đâu, phải kiểm gì trước khi mở hay
duyệt PR. SV4 giữ file này (thẻ S02-09).

### 0.1 Các loại kiểm thử

| Loại | Công cụ | Phạm vi | Ai viết |
| :-- | :-- | :-- | :-- |
| Unit/API test | pytest, `backend/tests` | Service, repository và endpoint FastAPI; mỗi `BR-xx` | Người làm thẻ backend; SV4 bổ sung ca biên |
| Kiểm thử API | Postman Collection, chạy bằng Runner hoặc `newman` | Mỗi endpoint: đúng, dữ liệu sai, sai vai trò, ngoài phạm vi | Người làm thẻ backend; SV4 gom và dọn |
| Kiểm thử giao diện | Kiểm tay theo checklist §3.3 | Mỗi màn hình SCR | Người làm thẻ frontend; người review chạy lại |
| Nghiệm thu | AC trong `requirements/acceptance-criteria.md` | Mỗi AC là một kịch bản | Kịch bản theo vai trò ở S12 |

CI (`.github/workflows/ci.yml`) chạy Ruff, pytest, Alembic trên PostgreSQL test, `npm run lint`
và `npm run build` cho mọi PR.

### 0.2 Gắn ca kiểm với mã

- Mỗi AC của thẻ có **ít nhất một ca kiểm** trước khi merge: unit test, request Postman, hoặc kiểm tay.
- Mục "Đã test thế nào" của PR liệt kê theo mã AC: mỗi dòng là mã AC, đã làm gì, ra kết quả gì.
  AC không kiểm được thì ghi lý do.
- Tên unit test nói điều kiện và kết quả, kèm mã trong chú thích:
  `def test_gui_duyet_khi_chua_co_minh_chung_thi_bi_tu_choi():  # AC-PROFILE-06, BR-04`.
- Postman: tên folder có mã module (`PROFILE — Hồ sơ gia sư (FR-03, FR-04, FR-36)`), tên request
  `<mã AC> - <mô tả> (<status>)`, ví dụ `AC-PROFILE-02 - Tạo hồ sơ thứ 6 (409)`.
- Cuối kỳ (S13), SV4 chép các ca này sang sheet P4T_01 thành `TC-xx`, mỗi TC ghi mã FR/AC.

### 0.3 Dữ liệu test trên database dùng chung

Cả nhóm dùng chung một database, nên:

- Mỗi vai trò có một tài khoản test cố định (biến môi trường của Postman Collection): `admin@giasu.local`,
  `giasu.test@giasu.local`, `phuhuynh.test@giasu.local`. Không khóa, không đổi mật khẩu các tài
  khoản này.
- Ưu tiên ca không ghi dữ liệu: xem danh sách, 400, 401, 403, 404.
- Bản ghi tạo ra khi test có tên bắt đầu bằng `[TEST]` (tiêu đề hồ sơ, tiêu đề tin, họ tên học
  sinh). Tài khoản tạo thêm để thử đăng ký dùng email `test.<tên>.<số>@giasu.local`.
- Thao tác gửi thông báo tới người thật hoặc không hoàn tác được (duyệt, từ chối, ghi nhận thanh
  toán) chỉ làm trên dữ liệu `[TEST]`.
- Đăng nhập/đăng ký đi qua Supabase Auth và giới hạn 5 lần/phút/IP theo D08; gặp 429 thì chờ hết phút.

---

## 1. Lệnh

```bash
cd backend && uv run ruff check . && uv run pytest
npx newman run docs/testing/GiaSu.postman_collection.json -e docs/testing/local.postman_environment.json
cd frontend && npm run lint && npm run build
```

Collection và environment do SV4 tạo ở thẻ S01-09; environment **không** chứa mật khẩu thật của
tài khoản cá nhân, chỉ tài khoản test.

---

## 2. Backend

### 2.1 pytest

- Test Service bằng repository giả nhỏ hoặc fixture SQLAlchemy; test endpoint dùng FastAPI app với
  dependency override. Không gọi Supabase/JWKS thật trong unit test: dùng cặp khóa test và resolver cục bộ.
- Mỗi `BR-xx` của thẻ: một ca đúng, một ca vi phạm, và ca biên (đúng giới hạn, vượt 1). Ví dụ
  BR-23: có 4 hồ sơ tạo được, có 5 hồ sơ thì 409.
- Auth tối thiểu có token đúng, thiếu, sai chữ ký, hết hạn, tài khoản khóa và Supabase user chưa có
  hồ sơ nghiệp vụ.

### 2.2 Migration

- Dùng PostgreSQL local/test có schema `auth.users`; không dùng SQLite để chứng minh Alembic.
- Với schema cũ: chạy baseline `0001_initial_auth`, chèn row di sản, nâng `head`, rồi kiểm row/cột
  cũ còn nguyên và FK/index mới tồn tại.
- Không chạy, stamp hoặc downgrade DB Supabase dùng chung trong lúc làm PR (D11).

### 2.3 Postman

- Collection chạy đúng thứ tự: folder 0 đăng nhập 3 vai trò và lưu token vào biến; folder cuối là
  ca giới hạn tần suất.
- Mỗi endpoint mới: ca đúng, ca 400, ca sai vai trò (403); đụng bản ghi cụ thể thì thêm ca ngoài
  phạm vi (404).
- Request ghi dữ liệu để trong folder riêng, đặt tên `W — ...`, chỉ ghi dữ liệu `[TEST]`.

---

## 3. Frontend

### 3.1 Công cụ

Chrome hoặc Edge với DevTools: Device toolbar (375×812, 1280), Network → Slow 3G / Offline,
Lighthouse → Accessibility. Kiểm cuộn ngang bằng Console:
`document.documentElement.scrollWidth > document.documentElement.clientWidth` phải là `false`.

### 3.2 Dữ liệu giả khi API chưa có

Màn hình có API ghi "(chờ Sxx-yy)" trong mục SCR thì dựng giao diện với dữ liệu giả trước:

- Kiểu dữ liệu viết trước trong `src/types/` theo dòng "API" của SCR và FR.
- Dữ liệu giả ở `_lib/<tài-nguyên>-mock.ts`; hook trong `_lib/*-api.ts` giữ đúng tên và kiểu trả
  về như khi có API, chỉ `queryFn` trả dữ liệu giả, kèm chú thích
  `// DỮ LIỆU GIẢ: thay bằng apiClient khi có <endpoint>`.
- Thử rỗng và lỗi bằng cách cho `queryFn` giả trả `[]` hoặc `throw`.
- **Không merge khi còn dữ liệu giả.** Muốn xin góp ý sớm thì mở PR Draft, ghi rõ phần nào còn giả.

### 3.3 Checklist kiểm một màn hình

Người làm chạy hết trước khi mở PR; người review chạy lại. Mục nào không kiểm được thì ghi lý do
vào PR.

**A. Build** — [ ] `npm run lint`, `npm run build` sạch.

**B. Đúng đặc tả**
- [ ] Đủ các vùng trong khối Bố cục và bảng Vùng của mục SCR.
- [ ] Từng dòng trong Hành vi: bấm thử, xem Network gửi đúng endpoint, tham số, body.
- [ ] Câu rỗng, câu lỗi, nhãn đúng `ui-screens.md`; giá trị liệt kê dùng nhãn tiếng Việt.
- [ ] Ngày giờ theo giờ Việt Nam; tiền định dạng `vi-VN`.
- [ ] Không có mã FR, BR, AC hay id kỹ thuật trên giao diện.

**C. Ba trạng thái**
- [ ] Đang tải: Slow 3G, tải lại trang, thấy vòng quay hoặc hàng chờ.
- [ ] Lỗi lần đầu: Offline rồi tải lại, thấy lỗi kèm "Thử lại"; bật mạng, bấm "Thử lại" có dữ liệu.
- [ ] Lỗi khi tải lại: đang có dữ liệu thì chuyển Offline rồi làm mới; dữ liệu cũ vẫn còn, có cảnh báo.
- [ ] Rỗng: dùng tài khoản hoặc bộ lọc không có bản ghi, thấy đúng câu rỗng.

**D. Lỗi từ backend**
- [ ] Ít nhất một lỗi 4xx thật hiện đúng `message` của backend (ví dụ 409: cùng thao tác ở hai tab).
- [ ] Ghi thành công: có dải thành công, dữ liệu trên màn hình đổi theo.
- [ ] 401: đăng xuất ở tab khác rồi thao tác ở tab này, phải về `/login`.

**E. Điện thoại** — [ ] 375 px không cuộn ngang, bảng thành thẻ, nút chính cao ≥ 44 px.
[ ] 1280 px đúng bố cục desktop.

**F. Truy cập** — [ ] Tab qua mọi nút và ô, thấy viền focus; hộp thoại đóng bằng Esc.
[ ] Mọi ô có nhãn.

**G. Phân quyền** — [ ] Đăng nhập vai trò khác rồi mở thẳng URL màn hình, phải bị đưa về cổng
của vai trò đó.

### 3.4 Review PR frontend

- Merge thử `develop` vào nhánh PR ở máy mình, `npm run build`, rồi đi checklist §3.3 với mục SCR.
- Ghi góp ý dạng "file:dòng — đặc tả nói gì — code làm gì".
- Chia "cần sửa trước khi merge" (lệch đặc tả, lỗi hành vi, thiếu trạng thái) và "nên sửa" (hình
  thức, gọn code).

---

## 4. Kịch bản người dùng (S12)

Mỗi vai trò một kịch bản trọn vòng đời, chạy trên bản `develop` sau khi đóng băng; lỗi ghi vào tab
"Lỗi" của file kế hoạch. Các bước, kết quả mong đợi và thứ tự chạy giữa ba vai trò ở
`testing/user-scenarios.md`; phần đo NFR-01 … NFR-03 (S12-03) ở §5 của file đó.

---

## 5. Kế hoạch kiểm thử (P4T_01)

### 5.1 Khuôn ca kiểm `TC-xx`

Mỗi TC kiểm một tình huống. Tách ca đúng, ca sai và ca biên khi cần chạy riêng hoặc có kết quả
mong đợi khác nhau. Mỗi ca dùng một mã `TC-xx` duy nhất trong P4T_01. Giữ mã khi chạy lại ca.

Dùng khuôn dưới đây để ghi ca kiểm trong tài liệu. Khi chép sang P4T_01, điền vào các cột tương ứng
của biểu mẫu OOAD trên Drive nhóm.

```text
TC-xx — <Tên ca kiểm>
Module / vai trò: <Module và vai trò trong ca>
Truy vết: <Mã yêu cầu liên quan>
Cho trước: <Môi trường, trạng thái và dữ liệu cần chuẩn bị>
Khi: <Các bước thực hiện>
Thì: <Kết quả mong đợi>
Cách kiểm: <Tên test pytest, request Postman hoặc màn hình kiểm tay>
Kết quả thực tế: <Kết quả quan sát được sau khi chạy>
Trạng thái: <Chưa chạy / Đạt / Không đạt / Bị chặn>
Người chạy / ngày chạy: <Người thực hiện và ngày>
Bằng chứng: <Link log, ảnh, CI hoặc PR>
```

- Với API, ghi mã HTTP, thông báo và thay đổi dữ liệu nếu có. Với UI, ghi nội dung hoặc trạng thái
  cần thấy trên màn hình.
- Chạy xong mới ghi `Đạt` hoặc `Không đạt`. Ca không đạt thì dẫn tới lỗi đã ghi. Ca bị chặn thì ghi
  lý do, ví dụ API chưa có trên bản đang kiểm.
- Dữ liệu test theo §0.3. Log và ảnh đính kèm không chứa mật khẩu, token hoặc key.

### 5.2 Truy vết FR/BR

- Lấy mã FR từ `requirements/functional-requirements.md`. Đọc quy tắc ở
  `business/business-rules.md` hoặc `business/user-roles.md` nếu là quy tắc phạm vi.
- Đọc dòng "Truy vết" của AC trong `requirements/acceptance-criteria.md`. Ghi các mã yêu cầu mà
  ca kiểm xác nhận. Với ca kiểm NFR, ghi mã NFR tương ứng và các mã liên quan nếu có.
- Khi lập ma trận `P4_02_TruyVet`, đối chiếu từng FR/BR trong phạm vi với các mã TC trong P4T_01.
  Một FR/BR có thể cần nhiều TC. Yêu cầu chưa có ca kiểm thì ghi rõ phần còn thiếu.
- Đối chiếu thêm từng mã NFR trong `requirements/non-functional-requirements.md` với ca kiểm
  tương ứng trong P4T_01. Ghi rõ mã NFR nào còn thiếu ca.

**Ví dụ — AUTH, email trùng khác hoa/thường**

`TC-xx` là mã minh họa. Kết quả thực tế, người chạy và bằng chứng được điền khi ghi nhận một lần chạy.

```text
TC-xx — Từ chối email trùng khác hoa/thường
Module / vai trò: AUTH / Khách
Truy vết: FR-01 | BR-01 | AC-AUTH-03
Cho trước: Database test có một tài khoản với email Loc.S01-04@Example.com.
Khi: Gửi POST /api/auth/register với email LOC.S01-04@Example.com,
     vai trò Tutor và các trường còn lại hợp lệ.
Thì: API trả 409 "Email đã được sử dụng." và không tạo thêm tài khoản.
Cách kiểm: pytest, file backend/tests/test_auth_register.py,
           hàm test_register_rejects_duplicate_email_case_insensitively_before_supabase.
Kết quả thực tế:
Trạng thái: Chưa chạy
Người chạy / ngày chạy:
Bằng chứng:
```

### 5.3 Phân vai kiểm thử

- Người làm thẻ backend viết và chạy pytest, Postman cho API của thẻ. Ghi kết quả theo mã AC trong PR.
- Người làm thẻ frontend chạy checklist §3.3 theo mục SCR. Ghi mục chưa kiểm được và lý do.
- Người review chạy lại các ca quan trọng của PR và đối chiếu kết quả với đặc tả.
- Người tham gia nghiệm thu S12 chạy kịch bản theo vai trò được giao trên `develop`, ghi lỗi theo §4.
- SV4 cấp mã `TC-xx`, gom ca và bằng chứng vào P4T_01 ở S13, đối chiếu mã TC với ma trận truy vết
  để tìm các yêu cầu còn thiếu ca kiểm.