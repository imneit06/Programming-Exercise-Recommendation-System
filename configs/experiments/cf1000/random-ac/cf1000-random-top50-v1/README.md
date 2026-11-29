# Top 10, 20 và 50 trên random Validation của bộ 1.000 user

Dùng split random A đã chuẩn bị với seed 42, gồm 967 user có nhãn và 31.569 cặp AC trong Validation. Giữ cùng candidates và cấu hình của lượt Top 20 cho Popularity, Content, BPR, Hybrid, ItemKNN và implicit ALS. BPR, Hybrid và ALS chạy ba seed. Recipe chỉ chạy Validation.

Mỗi cấu hình xếp hạng một lượt đến hạng 50 rồi lấy các đoạn đầu để chấm K = 10, 20 và 50. Báo cáo có Precision, Recall, NDCG, Hit Rate, MRR, Band Ratio và Mean Gap. Hai bảng bổ sung ghi số bài trúng và số user có hit đầu tiên ở hạng 11–20 và 21–50, tính trên user có nhãn.

Theo [quy định chạy lệnh nặng](../../../../../.claude/rules/heavy-commands.md), người dùng chạy lệnh từ gốc repo bằng PowerShell.

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.random_ac.runner run --config configs/experiments/cf1000/random-ac/cf1000-random-top50-v1/benchmark.yaml --stage validation
if ($LASTEXITCODE -ne 0) { throw 'Random Top 10/20/50 Validation failed.' }
```

Khi hoàn tất, thư mục `output/cf1000/random-ac/validation/cf1000-random-top50-v1-validation/validation/` có `top-k-report.md`, `top-k-summary.json`, `rankings.json` và `rankings-top50.json`. Manifest của lượt chạy nằm ở thư mục cha.
