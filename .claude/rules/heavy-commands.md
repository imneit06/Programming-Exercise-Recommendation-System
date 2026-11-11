# Lệnh nặng: người dùng chạy, agent không tự chạy

Áp dụng cho cả agent chính và mọi subagent (ghi luật này vào prompt khi dispatch).

## Thế nào là lệnh nặng

Bất kỳ lệnh nào thỏa một trong các điều kiện:

- Ước tính chạy lâu hơn khoảng 2 phút, hoặc dùng nhiều CPU/RAM/đĩa.
- Chạy trên dữ liệu thật (`data/`, frozen dataset 1.000 users) thay vì fixture.
- Gọi mạng với khối lượng lớn hoặc tải/cài gói.

Ví dụ trong repo này:

- `pers.cli collect`, `prepare`, `prepare --as-of`, `audit-practice`, `pilot`, `freeze-data` trên dữ liệu thật.
- Train BPR-MF/Hybrid, chạy Validation/Test, quét tham số, nhiều seed, bootstrap.
- Truy vấn DuckDB/Parquet quét toàn bộ dataset; nén/giải nén hoặc tính checksum artifact lớn.
- `uv sync`, `npm install`, `npm run build`, tải dataset.

Không chắc lệnh có nặng hay không thì coi là nặng.

## Được tự chạy

- `pytest` trên fixture tổng hợp (cả bộ hoặc chọn file/test).
- `pers.cli --help`, `check-environment`, `check-run-inputs`.
- Lệnh đọc/tìm file, `git status`/`diff`/`log`, typecheck/lint nhanh.

## Khi gặp lệnh nặng

1. Dừng, không chạy, kể cả ở chế độ nền.
2. Đưa cho người dùng:
   - Lệnh đầy đủ, copy được, chạy từ gốc repo (PowerShell).
   - Mục đích và lý do cần chạy lúc này.
   - Ước lượng thời gian/tài nguyên nếu có cơ sở; không có thì nói rõ là chưa biết.
   - Output mong đợi: file/run ID sẽ tạo, dấu hiệu thành công hay thất bại.
3. Chờ người dùng chạy và báo lại (có thể dùng `! <lệnh>` để output vào thẳng phiên).
4. Đọc output/artifact thật rồi mới làm tiếp. Không đoán kết quả, không ghi "đã chạy" khi chưa có bằng chứng.

Trong lúc chờ, chỉ làm phần độc lập với kết quả của lệnh đó.

Không lách luật bằng cách chia nhỏ lệnh nặng, chạy trên tập con dữ liệu thật để "thử", hoặc giao cho subagent chạy thay.
