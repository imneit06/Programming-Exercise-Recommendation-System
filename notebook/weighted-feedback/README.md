# Weighted Feedback trên Kaggle — CF1000, seed 0

Notebook [weighted-feedback-kaggle.ipynb](weighted-feedback-kaggle.ipynb) chạy hai benchmark Validation bằng trainer và recipe hiện hành. Các cấu hình gồm ALS, Weighted ALS, BPR, BPR control, Weighted BPR. Kết quả Top 10/20/50 được xuất cùng manifest.

## 1. Chuẩn bị bundle trên Windows

Từ gốc repository, chạy PowerShell:

```powershell
.\.venv\Scripts\python.exe notebook/weighted-feedback/export_kaggle_bundle.py
.\.venv\Scripts\python.exe notebook/weighted-feedback/export_kaggle_bundle.py --encode-kaggle
```

Mặc định là CF1000. Với CF5000, thêm `--dataset cf5000` vào cả hai lệnh và đặt `DATASET = 'cf5000'` ở cell đầu notebook. `--protocols random` chỉ đóng gói Random AC; Temporal CF5000 cần thư mục nhãn Validation đã chuẩn bị `output/preparation/cf5000/cf5000-historical-v2-validation-acmsguru`, nếu thiếu thì exporter dừng với `FileNotFoundError`. Bundle sinh ra mang tên `codeforces-<dataset>-validation-benchmark.bundle.txt`; notebook tự bỏ qua protocol không có trong bundle.

Script tạo ZIP local và file `notebook/weighted-feedback/codeforces-cf1000-validation-benchmark.bundle.txt` để upload. File transport dạng Base64 giữ nguyên byte ZIP, tránh Kaggle tự giải nén các file `.json.gz` lồng trong ZIP. Bundle chứa source hiện tại, cấu hình, feature views và nhãn Validation đã chuẩn bị. Không cần clone repository trên Kaggle.

## 2. Chạy Kaggle

1. Tạo **private Dataset** hoặc version mới của Dataset đã có trên Kaggle và tải file `codeforces-cf1000-validation-benchmark.bundle.txt` lên. Dữ liệu nghiên cứu chịu quy định chia sẻ/lưu giữ của repo, nên xác nhận quyền tải lên trước khi thực hiện. Bundle chỉ chứa input Validation và internal IDs. Giữ cả Dataset và Notebook ở chế độ private.
2. Import `weighted-feedback-kaggle.ipynb`, gắn Dataset vừa tạo bằng **Add Input**.
3. Chọn CPU và bật Internet để uv tạo môi trường Python 3.11 cùng dependencies đã ghim. Kernel Kaggle Python 3.13 có thể điều khiển subprocess này; `implicit==0.7.2` giữ nguyên phiên bản theo repo.
4. Chọn **Run All**. Có thể đặt `RUN_TEMPORAL` hoặc `RUN_RANDOM` thành `False` ở cell cấu hình để chỉ chạy một protocol. Cả hai dùng seed mô hình `0`.
5. Khi kết thúc, tải `weighted-feedback-<dataset>-<protocol>-seed0-results.zip` từ Output (ví dụ `weighted-feedback-cf5000-temporal-seed0-results.zip`). Nếu chỉ một protocol hoàn thành, chạy cell 5 để đóng gói kết quả đã có.

## 3. Đầu ra

- Temporal Validation v2: `output/cf1000/temporal/validation/runs/cf1000-weighted-feedback-seed0-v1/`.
- Random AC Validation: `output/cf1000/random-ac/validation/cf1000-weighted-feedback-seed0-v1-validation/`.
- ZIP kết quả chứa manifest nguồn, `manifest.json`, bảng `top-k-report.md`, số liệu `top-k-summary.json` và artifact ranking của các lượt hoàn tất.

Một seed là kết quả thăm dò; không có ước lượng SD giữa seed. Trainer và ground truth tách theo recipe đã kiểm thử. Thời gian thực thi trên Kaggle chưa được đo.

Kiểm chứng local: script export `--check` đã tìm đủ các file cần thiết. Notebook được kiểm tra cú pháp từng cell. Lượt Kaggle dùng file transport đã nạp đủ 3.118 file, cài Python 3.11.17 và train xong năm cấu hình Temporal, sau đó bị chặn ở checksum manifest Validation. Git stash đã chuyển bốn file văn bản từ LF sang CRLF. Notebook cập nhật khôi phục đúng byte LF khi và chỉ khi SHA-256 trùng checksum đã công bố, rồi kiểm tra toàn bộ output hash của cả hai Validation trước khi train. Có thể dùng lại Dataset `.bundle.txt` hiện tại.
