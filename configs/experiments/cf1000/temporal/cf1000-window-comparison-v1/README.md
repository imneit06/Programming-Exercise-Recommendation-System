# So sánh temporal Validation tháng 2–6 và tháng 5–6

Lượt so sánh dùng lại rankings Solved của cả sáu phương pháp. Tạo lại nhãn tháng 5–6 với cùng cách xử lý acmsguru đã dùng cho tháng 2–6. Báo cáo giữ kết quả trên nhóm có nhãn của từng cửa sổ (277 và 419 user) và đối chiếu riêng 268 user có nhãn ở cả hai. Cả hai cửa sổ kết thúc trước 01/07/2025. Số nhãn và candidates của từng user được đối chiếu với đầu vào trước khi tính điểm. Summary gồm Precision, Recall, NDCG, Hit Rate và MRR ở top 10, cùng giá trị theo seed.

Theo [quy định chạy lệnh nặng](../../../../../.claude/rules/heavy-commands.md), chạy từ gốc repo.

```powershell
.\.venv\Scripts\python.exe -B -m pers.evaluation.validation_preparation --config configs/experiments/cf1000/temporal/cf1000-window-comparison-v1/may-labels.yaml --acmsguru-cohort data/frozen/cf1000-historical-v1/cohort.json
if ($LASTEXITCODE -ne 0) { throw 'May Validation label preparation failed.' }

.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.window_comparison --config configs/experiments/cf1000/temporal/cf1000-window-comparison-v1/comparison.yaml
if ($LASTEXITCODE -ne 0) { throw 'Validation window comparison failed.' }
```

Kết quả đã hoàn tất tại `output/cf1000/temporal/validation/analyses/p09-cf1000-window-comparison-v1/`. Trên 268 user chung, NDCG tăng ở cả sáu mô hình khi chuyển sang tháng 2–6, còn Recall tăng ở năm mô hình và giảm ở ItemKNN. Bảng nhóm chung kiểm soát thành phần user, còn lịch sử train, catalog và nhãn vẫn theo từng cutoff. Đã đối chiếu checksum hai báo cáo và mean theo seed. Lệnh trên ghi lại cách chạy đã dùng.
