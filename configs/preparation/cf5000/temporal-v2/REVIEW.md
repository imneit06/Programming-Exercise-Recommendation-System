# Hồ sơ review G2 cho Temporal v2 bộ 5.000

Đề xuất giữ toàn bộ cohort 5.000 user. Cutoff Train là 01/12/2024 UTC, Validation từ 01/12/2024 đến trước 01/07/2025, Test từ 01/07/2025 đến trước 01/01/2026. Cửa sổ Validation dùng nhãn sau replay `verified-acmsguru-problemset-index-v1`. Replay khớp checksum của 5.000 tập ứng viên với audit gốc và xác minh 1.724 quan sát. [Protocol dự thảo](protocol-draft.yaml) · [Báo cáo replay](../../../../output/preparation/cf5000/cf5000-historical-v2-validation-acmsguru/report.md)

| Chỉ số | Ngưỡng đề xuất | Bằng chứng tại 01/12/2024 | Bằng chứng tại 01/07/2025 |
| --- | ---: | ---: | --- |
| Độ phủ trên catalog lịch sử | ≥95% | 97,52% (9.693/9.939) | 97,45% (10.213/10.480) |
| Ứng viên ít nhất mỗi user | ≥100 | 7.150 | 7.225 trên đủ 5.000 user |
| User có nhãn Solved trong Validation | ≥200 | 2.405 | Phạm vi ngưỡng là Validation |
| Cặp nhãn Solved trong Validation | ≥1.000 | 106.743 | Phạm vi ngưỡng là Validation |

View 01/07 lấy từ normalized snapshot của bộ 5.000 và có ranh giới quan sát 16/11/2026, sau điểm kết thúc Test. Lượt kiểm chứng đã hoàn tất trên view trước cutoff và cohort đã đóng băng. Lệnh đã chạy từ gốc repo bằng PowerShell theo [quy định lệnh nặng](../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -X utf8 configs/preparation/cf5000/temporal-v2/check-july-candidates.py
```

Kết quả có 49.945.082 cặp ứng viên và ghi `test_labels_loaded: false`. Đã đối chiếu SHA-256 của view, cohort và protocol dự thảo, cùng phép tính độ phủ và ngưỡng. SHA-256 của báo cáo là `23c0ddb1b96be7bde53d5659624384650f8a7ee14e08351735cd13015f57d2e1`. [Báo cáo cutoff 01/07](../../../../output/preparation/cf5000/cf5000-historical-v2-july-candidates.json)

**Quyết định G2 đã duyệt:** khóa ba mốc UTC đã nêu, toàn bộ 5.000 user, bốn ngưỡng hiện có và bộ nhãn Validation sau replay. Solved chính là first AC cá nhân thuộc Practice trên bài đủ điều kiện tại cutoff; Attempted là kết quả bổ sung. Độ phủ chỉ tính trên từng catalog lịch sử đã ghim. Các giới hạn về metadata giữa hai snapshot và proxy verdict/participant vẫn áp dụng. Chính sách dựng nhãn Test được chốt ở G3, trước khi đọc nhãn. [Protocol đã khóa](../../../protocols/cf5000-historical-v2/protocol.yaml)

Chạy freeze bằng PowerShell từ gốc repo theo quy định lệnh nặng.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.cli freeze-data `
  --config configs/protocols/cf5000-historical-v2/protocol.yaml `
  --inputs configs/protocols/cf5000-historical-v2/freeze-inputs.yaml
```

Freeze đã hoàn tất. Manifest ở `data/frozen/cf5000-historical-v2/manifest.json` ghi `complete` và Gate `PASS`. Cấu hình Validation đã qua `check-run-inputs` với 5.000 user. Nhãn Test vẫn đóng. [Cấu hình đầu vào Validation](../../../protocols/cf5000-historical-v2/validation-run.yaml)
