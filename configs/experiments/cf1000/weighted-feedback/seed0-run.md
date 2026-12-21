# Weighted Feedback — lượt thử seed 0

Thực nghiệm bổ trợ CF1000 trên hai lượt Validation đã có, với cùng profiles, candidate sets và nhãn của mỗi protocol. Seed mô hình duy nhất là `0` theo yêu cầu người dùng; chưa có độ lệch chuẩn giữa seed. Giữ split seed 42 của Random AC.

- ALS gốc và Weighted ALS dùng cùng cấu hình, với confidence AC 20, confidence Practice đã thử nhưng chưa AC 4 và `alpha=1` ở lượt weighted.
- BPR gốc dùng `implicit`. BPR control và Weighted BPR dùng trainer NumPy cùng seed, cùng luồng mẫu AC và loss bổ sung có trọng số lần lượt 0 và 0.2. Batch 256; learning rate tính theo từng bộ ba tương đương gradient trung bình nhân kích thước batch AC.
- Tín hiệu yếu gộp theo cặp user–problem, chỉ từ verdict thất bại xác định của Practice cá nhân đủ điều kiện train, loại cặp đã AC ở bất kỳ loại hoạt động nào. Random AC chỉ dùng feature view đã che holdout.

## Chạy từ gốc repo (PowerShell)

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli validate --config configs/experiments/cf1000/weighted-feedback/temporal-seed0.yaml
.\.venv\Scripts\python.exe -B -m pers.experiments.random_ac.runner run --config configs/experiments/cf1000/weighted-feedback/random-seed0.yaml --stage validation
```

Kết quả dự kiến là `manifest.json` và `top-k-report.md`/`top-k-summary.json` tại:

- `output/cf1000/temporal/validation/runs/cf1000-weighted-feedback-seed0-v1/`
- `output/cf1000/random-ac/validation/cf1000-weighted-feedback-seed0-v1-validation/` (báo Top K tại `validation/`).

Lượt chạy thực Temporal đã dừng theo yêu cầu người dùng, chưa xuất artifact kết quả. Random chưa chạy dữ liệu thật. Người dùng tự thực hiện hai lệnh nặng; kết quả seed 0 có tính thăm dò. Báo cáo Top K hiện dùng các metrics chung; phân tích Recall theo nhóm đã thử/chưa thử trước cutoff còn mở.
