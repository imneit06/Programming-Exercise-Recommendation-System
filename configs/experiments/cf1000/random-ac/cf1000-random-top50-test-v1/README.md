# Top 10, 20 và 50 trên random Test của bộ 1.000 user

Dùng split random A đã chuẩn bị với seed 42 và cấu hình sáu mô hình từ lượt random Validation. Random Test dùng Train + Validation để fit mô hình và dựa trên 982 user có nhãn với 31.244 cặp AC giữ lại. Mỗi mô hình và seed xếp hạng một lần đến Top 50 rồi lấy các đoạn đầu để tính đủ bảy metric ở K = 10, 20 và 50. Recipe ghi nhận đây là phân tích bổ trợ sau khi đã xem random Test Top 10.

Theo [quy định chạy lệnh nặng](../../../../../.claude/rules/heavy-commands.md), người dùng chạy từ gốc repo bằng PowerShell.

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.random_ac.runner run --config configs/experiments/cf1000/random-ac/cf1000-random-top50-test-v1/benchmark.yaml --stage test
```

Khi hoàn tất, thư mục `output/cf1000/random-ac/test/cf1000-random-top50-test-v1-test/` có `manifest.json` với `status: complete`. Báo cáo `test/top-k-report.md` và `test/top-k-summary.json` có kết quả ở cả ba K và số hit bổ sung ở hạng 11–20 và 21–50.

## Bổ sung hai nhánh ablation trên Random Test

Recipe ghim lượt Random Test đã hoàn tất và manifest ablation Validation. Dùng BPR factors Test của seed 0/1/2, giữ tỷ lệ 8:1 ở CF + Topics và CF + Difficulty. Runner chấm thêm hai nhánh ở Top 10/20/50 và ghép chúng với sáu kết quả đã công bố trong cùng báo cáo. Đây là phân tích bổ trợ trên Random AC.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.random_ac.ablations --config configs/experiments/cf1000/random-ac/cf1000-random-top50-test-v1/ablations.yaml
```

Kết quả dự kiến tại `output/cf1000/random-ac/test/cf1000-random-test-ablations-v1/`. Manifest hoàn tất ghi `status: complete`, `stage: test`, `new_training_runs: 0` và `new_scoring_runs: 6`. Mở `top-k-report.md` để xem cả tám cấu hình. Thời gian trên dữ liệu thật của recipe này chưa được đo.
