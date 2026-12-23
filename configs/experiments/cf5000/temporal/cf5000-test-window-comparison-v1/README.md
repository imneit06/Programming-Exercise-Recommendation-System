# Đối chiếu cửa sổ Test Temporal v2

Phân tích bổ trợ sau Test, dùng lại thứ hạng và cấu hình đã công bố. Bộ 5.000 giữ cutoff 01/07/2025 UTC và được chấm thêm đến trước 01/11/2025 UTC. So với cửa sổ gốc đến trước 01/01/2026, sau đó đối chiếu với bộ 1.000 trên cùng cửa sổ bốn tháng.

Lượt này kiểm checksum và liên kết với khóa G3 của hai lượt Test gốc. Audit giữ bằng chứng định danh của lượt 5.000 và chỉ chuyển sự kiện trước 01/11 sang nhánh dựng nhãn bốn tháng. Nếu tập ứng viên hoặc điều kiện nhãn là tập con của nhãn sáu tháng bị vi phạm, runner báo lỗi để review.

Chạy từ gốc repo bằng PowerShell theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.temporal.window_comparison --output output/cf5000/temporal/test/cf5000-test-window-comparison-v1
```

Khi hoàn tất, `manifest.json` ghi `status: complete`, `training_runs: 0` và `scoring_runs: 0`. `top-k-report.md` đối chiếu Recall, NDCG, số user có nhãn và số nhãn ở Top 10/20/50 cho Solved và Attempted. `top-k-summary.json` lưu thêm Precision, Hit Rate, MRR và SD theo seed. Hai phần riêng báo toàn bộ cohort và user chung có nhãn. Thời gian và RAM trên dữ liệu thật chưa đo. Lượt này dựng lại nhãn và kiểm checksum rankings, nên vẫn cần đọc các artifact Test lớn.

Challenge-Band Ratio và Difficulty Gap của bộ 5.000 trên toàn cohort giữ nguyên khi rút cửa sổ nhãn vì cùng rankings, hồ sơ và challenge band. Hai bộ giữ cấu hình Test đã khóa riêng. Kết quả chung cửa sổ là so sánh mô tả, chưa tách được riêng ảnh hưởng của quy mô cohort.

[Hồ sơ Phase 6](../../../../../docs/superpowers/plans/phases/phase06-test-and-analysis.md)
