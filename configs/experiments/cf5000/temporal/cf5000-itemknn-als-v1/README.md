# ItemKNN và Implicit ALS trên Temporal Validation bộ 5.000

Lượt bổ trợ ở Top 10 dùng protocol `cf5000-historical-v1`, cùng cutoff, tập ứng viên và reference của lượt BPR bộ 5.000. Giữ Proficiency q=0,8, tối thiểu 5 bài có rating, lịch sử trước cutoff, band [0,200] và Content fallback hiện có. ItemKNN dùng cosine với 100 láng giềng. ALS giữ 128 factors, regularization 0,01, alpha 20, 20 iterations, 1 thread và seeds 0/1/2 như đã thử trên bộ 1.000.

Runner chấm Solved và Attempted, chỉ fit và xếp hạng ItemKNN và ALS. Các baseline đã có được dùng để đối chiếu sau khi xác nhận context và metric tương thích. Báo cáo BPR cũ có thể cần chấm lại từ rankings đã lưu để bổ sung Hit Rate/MRR.

Chạy từ gốc repo bằng PowerShell theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.cli validate --config configs/experiments/cf5000/temporal/cf5000-itemknn-als-v1/experiments.yaml
```

Kết quả ở `output/cf5000/temporal/validation/runs/cf5000-itemknn-als-temporal-v1/`. Khi có `manifest.json`, kiểm tra đủ bốn lượt theo mô hình/seed và `test_labels_loaded: false`. Báo cáo nằm trong `report.md`; thời gian chạy lượt này chưa được đo.
