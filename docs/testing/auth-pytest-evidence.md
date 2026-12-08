# Bằng chứng chạy pytest AUTH

- Ngày chạy: 08/12/2026 (giờ Việt Nam).
- Nhánh và commit được kiểm tra: `feature/tests`, `0fdc21f`.
- Môi trường: Windows, Python 3.12.16, pytest 8.4.2.
- Phạm vi: các ca pytest đăng ký AUTH đã có trong `backend/tests/test_auth_register.py`.

Chạy tại thư mục `backend`:

```bash
uv run pytest tests/test_auth_register.py -k 'rejects_each_invalid_field_without_creating_account or rejects_duplicate_email_case_insensitively_before_supabase or maps_supabase_hidden_duplicate_to_409'
```

Kết quả được ghi nhận:

```text
collected 22 items / 11 deselected / 11 selected
tests/test_auth_register.py ...........
11 passed, 11 deselected in 2.34s
```

Trong 11 ca được chọn có:

- Mật khẩu chỉ có số bị từ chối `400`, không tạo tài khoản.
- Tự đăng ký vai trò `Admin` bị từ chối `400`, không tạo tài khoản.
- Email trùng không phân biệt chữ hoa/thường bị từ chối `409`, không tạo thêm tài khoản.
- Khi Supabase giả lập báo email trùng, Backend trả `409`.
- Các biến thể dữ liệu đăng ký không hợp lệ khác trong cùng phép kiểm thử tham số hóa.

Các ca dùng Supabase giả lập; kết quả này không chứng minh hành vi Supabase Auth thật. Đây là bản ghi kết quả chạy, không phải log CI độc lập.
