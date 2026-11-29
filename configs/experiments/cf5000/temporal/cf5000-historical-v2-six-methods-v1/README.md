# Sáu mô hình trên Temporal Validation v2 bộ 5.000

Chấm Top 10, 20 và 50 cho Popularity, Content, BPR, Hybrid, ItemKNN và Implicit ALS trên cùng cutoff Train 01/12/2024 và nhãn Validation sau replay acmsguru đến trước 01/07/2025. Báo riêng Solved và Attempted. G2 đã duyệt và bộ dữ liệu đã freeze.

Giữ cấu hình Proficiency, Content và BPR của bộ 5.000, với band tham chiếu [0, 200]. Hybrid dùng min–max, tau 200 và trọng số 0,8/0,1/0,1 đã thử trên bộ 1.000, với band [0, 200] dùng chung trong lượt này. ItemKNN và ALS giữ tham số đã thử. Đây là các cấu hình ứng viên; chưa chọn lại tham số hoặc khóa G3.

BPR fit một lần mỗi seed, chia sẻ factors cho Hybrid. ALS fit riêng qua ba seed. Lưu BPR factors để chấm các nhánh ablation sau. Tổng cộng 12 lượt theo mô hình và seed.

## Chấm đồng thời Top 10, 20 và 50

Mỗi lượt xếp hạng đến 50 rồi chấm các đoạn đầu ở cả ba K. Top 10 là mốc chính. Báo thêm số bài trúng và số user có hit đầu tiên ở hạng 11–20 và 21–50.

Chạy từ gốc repo bằng PowerShell theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.cli validate --config configs/experiments/cf5000/temporal/cf5000-historical-v2-six-methods-v1/experiments-top50.yaml
```

Kết quả ở `output/cf5000/temporal/validation/runs/cf5000-historical-v2-six-methods-top50-v1/`. `top-k-report.md` chứa cả ba mức K, `rankings.json` giữ ranking Top 10 và `rankings-top50.json.gz` ghi danh sách mở rộng theo user. Chờ manifest cuối lượt với `exploratory_ks: [10, 20, 50]` và `test_labels_loaded: false`. Nhãn Test temporal chưa mở. Chưa đo thời gian chạy dữ liệu thật.

## Ablation trên Validation

Recipe dùng ba bộ BPR factors đã lưu để chấm CF + Topics và CF + Difficulty. Sau khi bỏ một thành phần, chuẩn hóa hai trọng số còn lại theo tỷ lệ 8:1. Runner đối chiếu Top 10 của BPR và Hybrid với lượt gốc rồi chấm cả bốn nhánh trên Solved và Attempted. Top 10/20/50 lấy từ cùng thứ tự xếp hạng trên toàn bộ ứng viên. Báo cáo nhóm warm và fallback dùng Top 10.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.analysis.g3_validation --config configs/experiments/cf5000/temporal/cf5000-historical-v2-six-methods-v1/ablations.yaml
```

Mở `output/cf5000/temporal/validation/analyses/cf5000-historical-v2-ablations-top50-v1/top-k-report.md` khi manifest ghi `status: complete`, `exploratory_ks: [10, 20, 50]`, `new_training_runs: 0` và `test_labels_loaded: false`. Lượt này còn tính coverage và độ nhạy của Proficiency trên Validation. Thời gian của recipe này chưa được đo.
