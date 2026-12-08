# Bằng chứng chạy pytest SESSION và điểm kiểm tra

- Ngày chạy: 08/12/2026 (giờ Việt Nam).
- Nhánh: `feature/tests`. Lượt chạy dùng mã sau khi đồng bộ `develop`, với hai thay đổi pytest sau đó được lưu trong commit `84ca785` và `0fdc21f`.
- Môi trường: Windows, Python 3.12.16, pytest 8.4.2; PostgreSQL 16 local, database test riêng `giasu_migrated_pytest_test` đã chạy migration đến `0020_tuition_invoices`.
- Phạm vi: SESSION D22, D27 và điểm kiểm tra BR-16; gồm các bài test đã có và hai thay đổi pytest nêu trên.

Chạy tại thư mục `backend` (Git Bash):

```bash
export TEST_DATABASE_URL='postgresql+psycopg://postgres@127.0.0.1:55471/giasu_migrated_pytest_test'
export PYTEST_MIGRATED_SCHEMA=1
uv run pytest tests/test_class_sessions.py tests/test_assessments.py tests/test_worker_jobs.py
```

Kết quả được ghi nhận:

```text
collected 23 items
tests/test_class_sessions.py ..........                                  [ 43%]
tests/test_assessments.py ......                                         [ 69%]
tests/test_worker_jobs.py .......                                        [100%]
23 passed in 47.33s
```

- D22: các ca đổi lịch hiện có, bao gồm giới hạn lượt, thời điểm trước giờ học và hủy buổi; assertion kiểm tra giờ được so sánh theo UTC.
- D27: bổ sung kiểm tra đúng mốc 48 giờ và thiếu một giây, lấy mốc muộn hơn giữa giờ kết thúc và giờ ghi nhận; kiểm tra tác vụ chạy lại không xử lý trùng.
- BR-16: chạy các ca điểm biên 0 và 10, ngoài khoảng và quá hai chữ số thập phân trong bộ test hiện có.
- Ruff trên hai file pytest đã sửa và `git diff --check`: qua.

Lượt chạy thêm hai ca đã sửa với cấu hình SQLite mặc định bị treo và đã dừng; chưa xác nhận SQLite. Lượt 23 passed chỉ dùng PostgreSQL test riêng, không chạy trên database Supabase dùng chung. Đây là bản ghi kết quả chạy, không phải log CI độc lập.
