# Temporal Validation v2 cho sáu phương pháp

Run đã hoàn tất trong 64 phút 19 giây, đủ 12 lượt scoring. Trên Solved, BPR dẫn về Recall@10 (3,748%) và NDCG@10 (0,07907). Hybrid đạt Recall@10 3,716%, NDCG@10 0,07773 và Challenge-Band Ratio 50,10%. Đã kiểm checksum report/summary, số nhãn và mean từ từng model record. Kết quả nằm trong run directory bên dưới. Lệnh được giữ để tra cứu cách chạy.

Recipe ghim freeze `cf1000-historical-v2` trên bộ 1.000 user. Train dùng lịch sử trước 01/02/2025. Validation chấm trong khoảng 01/02 đến trước 01/07/2025 theo UTC. G2 và freeze đã hoàn tất. [Hồ sơ review](../cf1000-february-coverage-v1/REVIEW.md)

Run dùng Popularity, Content, BPR, Hybrid, ItemKNN và implicit ALS với các tham số của thí nghiệm temporal trước. BPR, Hybrid và ALS báo ba seed. Solved và Attempted được chấm riêng trên cùng rankings. Nhãn đã ghim có 419 user/13.449 cặp Solved và 439 user/14.458 cặp Attempted.

Chạy từ gốc repo theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli validate --config configs/experiments/cf1000/temporal/cf1000-historical-v2-six-methods-v1/experiments.yaml
if ($LASTEXITCODE -ne 0) { throw 'cf1000-historical-v2 Validation failed.' }
```

Run sẽ xuất `report.md`, `summary.json` và `manifest.json` vào `output/cf1000/temporal/validation/runs/cf1000-historical-v2-six-methods-v1/`. Phạm vi của lệnh là Validation. Test tháng 7–10 vẫn đóng đến G3.

## Tám cấu hình ở Top 10, 20 và 50

Lượt bổ sung dùng lại cấu hình Validation v2 đã ghim và chấm thêm CF + Topics, CF + Difficulty. BPR fit một lần mỗi seed và chia sẻ factors cho Hybrid cùng hai nhánh ablation. ALS fit riêng ba seed. Cả Solved và Attempted dùng các tiền tố Top 10/20/50 của cùng ranking. Đây là lượt đối chiếu trên Validation sau khi Temporal Test v2 đã hoàn tất.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.cli validate --config configs/experiments/cf1000/temporal/cf1000-historical-v2-six-methods-v1/experiments-top50-ablation.yaml
```

Output dự kiến ở `output/cf1000/temporal/validation/runs/cf1000-historical-v2-eight-models-top50-v1/`. Xem `top-k-report.md` khi có `manifest.json` với `exploratory_ks: [10, 20, 50]` và 18 lượt theo cấu hình và seed. Thời gian của lượt này chưa được đo.
