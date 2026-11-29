# Kiểm tra Validation v2 trước G3

Recipe dùng manifest đã ghim của `cf1000-historical-v2-six-methods-v1`. BPR và Hybrid dùng lại BPR factors của từng seed. Runner tính điểm trên toàn bộ tập ứng viên ở cutoff, đối chiếu ID tập ứng viên, thứ tự và nguồn điểm top 10 với lượt gốc, rồi mới chuyển rankings cho evaluator nạp nhãn Validation.

- Báo Solved và Attempted trên toàn cohort, warm-user, user thiếu factor và warm-user × warm-item. Nhóm warm dùng các factor đã học từ Train. Tập con lấy top 10 từ điểm đã tính trên tập ứng viên đầy đủ, giữ phép chuẩn hóa Hybrid ban đầu. Evaluator lọc nhãn theo tập con và báo lại mẫu số.
- Đếm nguồn điểm trên toàn ứng viên và top 10, số user theo nguồn và trọng số Hybrid thực dùng. Một user có thể xuất hiện ở nhiều nguồn.
- Báo độ phủ Proficiency và khoảng trống challenge band, độ nhạy khi thay riêng quantile, cửa sổ hoặc ngưỡng bằng chứng trong các giá trị đã khảo sát ở P09, cùng kiểm tra bỏ một AC. So biên band dịch ±100 trên score/reference cố định để xem số ứng viên trong band thay đổi.

Chạy từ gốc repository trong PowerShell.

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.g3_validation --config configs/experiments/cf1000/temporal/cf1000-g3-validation-v1/audit.yaml
```

Lượt chạy đọc dữ liệu Validation thật và chấm lại BPR/Hybrid với factors có sẵn. Đây là [lệnh nặng dành cho người dùng](../../../../../.claude/rules/heavy-commands.md). Chưa đo thời gian/RAM của lượt audit. Runner in tiến độ theo seed. Thành công được xác nhận bằng `Complete: ...manifest.json` và `status=complete` tại `output/cf1000/temporal/validation/analyses/cf1000-g3-validation-v1/`. Mở `report.md` để xem bảng và `summary.json` để xem đầy đủ số liệu theo seed.

Phạm vi lượt này là BPR và Hybrid đã chạy trên v2, cùng độ nhạy hồ sơ/band trên cutoff v2. Hồ sơ G3 còn cần đối chiếu các nhánh ablation theo protocol chốt và quyết định về cấu hình, fallback và kế hoạch phân tích Test.

## Đối chiếu ablation trên Temporal Validation v2

Recipe `ablations.yaml` dùng lại ba bộ BPR factors, candidates và cấu hình tham chiếu của lượt v2. CF và Hybrid đầy đủ được đối chiếu Top 10 với lượt gốc. Hai nhánh còn lại bỏ một thành phần từ Hybrid cố định (0,8 / 0,1 / 0,1) rồi chuẩn hóa trọng số còn lại. Đây là đối chiếu thành phần với trọng số cố định, không dùng grid mới.

| Nhánh | CF | Topics | Difficulty |
| --- | ---: | ---: | ---: |
| CF + Topics | 8/9 | 1/9 | 0 |
| CF + Difficulty | 8/9 | 0 | 1/9 |

Chạy từ gốc repo trong PowerShell.

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.g3_validation --config configs/experiments/cf1000/temporal/cf1000-g3-validation-v1/ablations.yaml
```

Lượt này chấm bốn nhánh trên Validation, báo Solved và Attempted, cả toàn bộ ứng viên lẫn nhóm warm, cùng các nguồn fallback. Dùng lại factors nên không fit BPR mới. Chưa đo thời gian của lượt bốn nhánh. Xác nhận hoàn tất khi `manifest.json` có `status: complete` trong `output/cf1000/temporal/validation/analyses/cf1000-g3-ablations-v2/`. Kết quả nằm trong `report.md` và `summary.json`.

Khi review G3, phạm vi Test v2 đề xuất là 01/07–31/10/2025, với Top 10 làm kết quả chính và Top 20/50 làm phân tích bổ trợ từ cùng thứ tự xếp hạng. Cấu hình, fallback, nhóm phân tích, quy tắc bootstrap và danh sách so sánh cần được duyệt trước khi mở nhãn Test.
