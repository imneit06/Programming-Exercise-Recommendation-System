# Khảo sát Validation tháng 3–6 cho bộ 1.000 user

Khảo sát dùng Train trước 01/03/2025, Validation từ 01/03 đến trước 01/07/2025 và cohort đã freeze. Các mốc tính theo UTC. Chỉ mục Wayback đã lưu cho URL API catalog ghi nhận hai bản liên tiếp vào 16/11/2024 và 28/04/2025. Recipe hiện dùng ảnh chụp trước cutoff ngày 16/11, cách cutoff khoảng 104 ngày. Tỷ lệ candidates trong ảnh chụp chỉ đo độ phủ bên trong catalog đó. Số cặp first-AC Practice ngoài catalog giúp đánh giá phần nhãn mà ảnh chụp có thể bỏ sót. Căn cứ snapshot nằm trong `artifacts/runs/p06-metadata-evidence-v1/cdx-1.gz`.

Chạy lần lượt từ gốc repo theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli prepare --as-of --config configs/experiments/cf1000/temporal/cf1000-march-coverage-v1/march-asof.yaml
if ($LASTEXITCODE -ne 0) { throw 'March as-of preparation failed.' }

.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.march_coverage --config configs/experiments/cf1000/temporal/cf1000-march-coverage-v1/audit.yaml
if ($LASTEXITCODE -ne 0) { throw 'March coverage audit failed.' }
```

Bước đầu tạo view `p09-cf1000-march-asof-v1` từ normalized snapshot hiện có. Audit kế tiếp tái tạo nhãn Practice với kiểm tra định danh acmsguru và ghi ngày snapshot, số candidates, tỷ lệ candidates trong snapshot, số user có nhãn, tổng nhãn và số cặp first-AC Practice ngoài catalog. Đọc `summary.json` tại `output/cf1000/temporal/validation/analyses/p09-cf1000-march-coverage-v1/` khi CLI báo `Complete`.

Đây là lượt khảo sát độ phủ phục vụ review. Mốc Test tháng 7–9 là phương án đề xuất, nằm ngoài cửa sổ của lượt chạy này. Mốc tham chiếu để đọc báo cáo là 277 user có nhãn và 5.007 nhãn của Validation tháng 5–6 sau replay acmsguru. Hai thiết lập khác cả cutoff lẫn độ dài cửa sổ.
