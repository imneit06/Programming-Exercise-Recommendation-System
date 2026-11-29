# Top 10 và Top 20 trên random Validation của bộ 1.000 user

Lượt thử dùng lại split random A với seed 42, cùng dữ liệu Train, cặp AC giữ lại và candidates đã chuẩn bị. Recall và các metric ranking tính trên 967 user có nhãn với 31.569 cặp AC. Popularity, Content, BPR, Hybrid, ItemKNN và implicit ALS dùng tham số đã có. BPR, Hybrid và ALS báo ba seed. Recipe này dùng `models.yaml` qua random runner, với đầu vào dữ liệu từ `benchmark.yaml`.

Top 10 và Top 20 lấy từ cùng thứ tự xếp hạng của từng lượt scoring. Báo cáo gồm Precision, Recall, NDCG, Hit Rate, MRR, Band Ratio và Mean Gap. Báo thêm số bài trúng ở hạng 11–20 trên mỗi user có nhãn và số user có hit đầu tiên ở các hạng này.

Theo [quy định chạy lệnh nặng](../../../../../.claude/rules/heavy-commands.md), chạy từ thư mục gốc.

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.random_ac.runner run --config configs/experiments/cf1000/random-ac/cf1000-random-top20-v1/benchmark.yaml --stage validation
if ($LASTEXITCODE -ne 0) { throw 'Random Top 20 Validation failed.' }
```

Kết quả nằm tại `output/cf1000/random-ac/validation/cf1000-random-top20-v1-validation/validation/`, gồm `top20-report.md`, `top20-summary.json` và hai rankings. Runner ghi manifest ở thư mục cha sau cùng. Đây là lượt bổ trợ trên Validation, được chuẩn bị sau khi đã xem random Test Top 10 của bộ này. Lượt chạy thật đang chờ người dùng.
