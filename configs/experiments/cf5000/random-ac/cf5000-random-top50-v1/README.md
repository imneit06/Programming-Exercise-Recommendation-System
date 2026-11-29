# Top 10, 20 và 50 trên random Validation của bộ 5.000 user

Dùng split random A đã chuẩn bị với seed 42. Validation có 4.856 user có nhãn và 155.843 cặp AC cá nhân Contest + Practice giữ lại. Giữ cấu hình của các lượt random 5.000 trước cho Popularity, Content, BPR, Hybrid, ItemKNN và Implicit ALS. BPR, Hybrid và ALS dùng các seed 0, 1 và 2. Đây là lượt bổ trợ chỉ chạy Validation.

Mỗi mô hình và seed xếp hạng một lần đến Top 50 rồi lấy các đoạn đầu để tính Precision, Recall, NDCG, Hit Rate, MRR, Band Ratio và Mean Gap ở K = 10, 20 và 50. Báo cáo ghi thêm số bài trúng và số user có hit đầu tiên ở hạng 11–20 và 21–50.

Theo [quy định chạy lệnh nặng](../../../../../.claude/rules/heavy-commands.md), người dùng chạy lệnh từ gốc repo bằng PowerShell.

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.random_ac.runner run --config configs/experiments/cf5000/random-ac/cf5000-random-top50-v1/benchmark.yaml --stage validation
```

Lượt bốn mô hình trên cùng split mất khoảng 1 giờ 24 phút. Lượt này có thêm ItemKNN, ALS và ghi ranking sâu hơn nên dự kiến lâu hơn. Lượt hoàn tất khi `manifest.json` có trạng thái `complete` trong `output/cf5000/random-ac/validation/cf5000-random-top50-v1-validation/`. Báo cáo `top-k-report.md` và dữ liệu `top-k-summary.json` nằm trong thư mục con `validation/`.

## Random Test bổ trợ

Recipe Test dùng cùng split và cấu hình sáu mô hình. Mô hình refit bằng Train + Validation. Runner xếp hạng một lần cho mỗi cấu hình và seed, chấm Top 10/20/50 rồi lưu BPR factors cho hai nhánh ablation. Thí nghiệm được thực hiện sau khi đã xem Random Test Top 10.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.random_ac.runner run --config configs/experiments/cf5000/random-ac/cf5000-random-top50-v1/benchmark-test.yaml --stage test
```

Lượt sáu mô hình hoàn tất trong 2 giờ 17 phút 05 giây. Top 10 khớp với hai lượt cũ trên 4.909 user có nhãn và 154.238 cặp AC giữ lại. [Báo cáo Test](../../../../../output/cf5000/random-ac/test/cf5000-random-top50-test-v1-test/test/top-k-report.md)

Recipe ablation đã ghim manifest Test và manifest ablation Validation. Chạy hai nhánh với ba bộ BPR factors Test đã lưu.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.random_ac.ablations --config configs/experiments/cf5000/random-ac/cf5000-random-top50-v1/ablations-test.yaml
```

Lượt ablation hoàn tất trong 2 giờ 12 phút 16 giây. Manifest ghi `status: complete`, `stage: test`, `new_training_runs: 0` và `new_scoring_runs: 6`. Đã đối chiếu checksum ba đầu ra và xác nhận sáu cấu hình gốc khớp trong báo cáo đủ tám cấu hình. [Báo cáo Test](../../../../../output/cf5000/random-ac/test/cf5000-random-test-ablations-v1/top-k-report.md)
