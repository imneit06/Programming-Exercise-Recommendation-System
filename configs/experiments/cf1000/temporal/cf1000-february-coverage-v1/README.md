# Khảo sát Validation tháng 2–6 cho bộ 1.000 user

Run `p09-cf1000-february-coverage-v1` đã hoàn tất. Validation tháng 2–6 có **419 user có nhãn và 13.449 nhãn Practice** sau khi xử lý acmsguru, so với 277 user và 5.007 nhãn ở tháng 5–6. Có 268 user chung, 151 user chỉ có nhãn ở phương án tháng 2–6 và 9 user chỉ có nhãn ở phương án tháng 5–6. Snapshot cung cấp 9.693/9.939 candidates toàn cục (97,52% trong snapshot). Có 8.728 cặp first-AC Practice ngoài catalog. Đã đối chiếu checksum và tổng hợp lại số đếm theo user. Gate vẫn chờ review. Lệnh bên dưới ghi lại cách chạy đã dùng.

Train kết thúc tại cutoff **01/02/2025**, Validation chạy từ **01/02 đến trước 01/07/2025**. Mọi mốc tính theo UTC. Recipe dùng cohort đã freeze và snapshot catalog **16/11/2024**, bản gần nhất trước cutoff trong chỉ mục Wayback đã lưu. Khoảng cách từ snapshot đến cutoff là khoảng 76 ngày. Tỷ lệ candidates đo trong phạm vi snapshot này.

Audit dùng cùng cách đếm với [phương án tháng 3–6](../cf1000-march-coverage-v1/README.md). Báo cáo có số candidates, số user có nhãn, số nhãn Practice sau kiểm tra định danh acmsguru và số cặp first-AC Practice ngoài catalog. Để so với mốc hiện có, dùng 277 user có nhãn và 5.007 nhãn của tháng 5–6 sau replay acmsguru. Khi đổi sang 01/02, lịch sử Train và khoảng thời gian đánh giá cùng thay đổi.

Chạy từ gốc repo theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli prepare --as-of --config configs/experiments/cf1000/temporal/cf1000-february-coverage-v1/february-asof.yaml
if ($LASTEXITCODE -ne 0) { throw 'February as-of preparation failed.' }

.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.march_coverage --config configs/experiments/cf1000/temporal/cf1000-february-coverage-v1/audit.yaml
if ($LASTEXITCODE -ne 0) { throw 'February coverage audit failed.' }
```

Khi CLI báo `Complete`, đọc `summary.json` tại `output/cf1000/temporal/validation/analyses/p09-cf1000-february-coverage-v1/`. Python module `march_coverage` giữ tên cũ để dùng chung với recipe tháng 3. Audit chỉ nhận hai cutoff phát triển và cửa sổ kết thúc trước 01/07/2025. Test từ 01/07 đến trước 01/11/2025 là phương án để review sau khi có độ phủ Validation.
