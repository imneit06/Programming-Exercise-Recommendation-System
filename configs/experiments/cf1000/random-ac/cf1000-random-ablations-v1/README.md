# Ablation Top 10, 20 và 50 trên Random Validation bộ 1.000

Dùng split random A và BPR factors của lượt Top 50 đã công bố. CF + Topics bỏ Difficulty và dùng trọng số CF/Topics/Difficulty là 8/9, 1/9, 0. CF + Difficulty bỏ Topics và dùng 8/9, 0, 1/9. Giữ các cấu hình còn lại và dùng seeds 0/1/2. Mỗi nhánh và seed xếp hạng một lượt đến hạng 50 rồi chấm ở ba mức K.

Runner đối chiếu ID tập ứng viên với lượt gốc trước khi evaluator nạp nhãn Validation. Báo cáo ghép hai nhánh mới với sáu mô hình đã chạy. Đây là phân tích bổ trợ sau khi đã xem Random Test và chỉ dùng Validation.

Chạy từ gốc repo bằng PowerShell theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.random_ac.ablations --config configs/experiments/cf1000/random-ac/cf1000-random-ablations-v1/ablations.yaml
```

Kết quả ở `output/cf1000/random-ac/validation/cf1000-random-ablations-v1/`. Khi xong, `manifest.json` ghi `complete`, 0 lượt train mới, 6 lượt chấm và Test đóng. `top-k-report.md` có bảng tám cấu hình và số hit thêm ở hạng 11–20, 21–50. Chưa đo thời gian trên dữ liệu thật.
