# Ablation Top 10, 20 và 50 trên Random Validation bộ 5.000

Dùng split random A và ba BPR factors của lượt Random Validation Top 50 đã hoàn tất. **CF + Topics** dùng trọng số CF/Topics/Difficulty là 8/9, 1/9, 0. **CF + Difficulty** dùng 8/9, 0, 1/9. Giữ band tham chiếu [0, 400], seeds 0/1/2 và tập ứng viên của lượt gốc. Evaluator chấm 4.856 user có nhãn và 155.843 cặp dương.

Runner xếp hạng sáu lượt, hai nhánh nhân ba seed, rồi chấm cả ba K. Báo cáo ghép kết quả mới với sáu mô hình đã có. Đây là phân tích bổ trợ chỉ trên Validation, thực hiện sau khi đã xem kết quả Random Test Top 10.

Chạy từ gốc repo bằng PowerShell theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.random_ac.ablations --config configs/experiments/cf5000/random-ac/cf5000-random-ablations-v1/ablations.yaml
```

Kết quả nằm tại `output/cf5000/random-ac/validation/cf5000-random-ablations-v1/`. Khi xong, `manifest.json` ghi `complete`, 0 lượt train mới và 6 lượt xếp hạng. Mở `top-k-report.md` để xem đủ tám cấu hình, bảy metric và số hit tăng thêm ở hạng 11–20, 21–50. Chưa đo thời gian trên dữ liệu thật.
