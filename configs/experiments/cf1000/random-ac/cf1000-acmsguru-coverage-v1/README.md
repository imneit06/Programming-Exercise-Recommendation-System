# Audit độ phủ acmsguru trên random Validation 1.000 user

Audit ghim normalized manifest và split random A đã có. Lịch sử có event time trước 01/07/2025 UTC. Nhóm user chưa có nhãn lấy từ đúng file nhãn random Validation đã ghim.

Audit đối chiếu problemset và index với raw, chọn version theo policy temporal hiện tại, rồi đếm mỗi cặp AC Contest/Practice cá nhân đủ điều kiện một lần. Rating trong raw là bằng chứng có giá trị rating, cần được review riêng trước khi dùng cho catalog. Audit báo riêng rating thiếu hoặc mâu thuẫn, bằng chứng từng có submission trước cutoff catalog và số cặp đã thuộc catalog hiện tại. Số user chưa có nhãn nhưng có AC acmsguru là số user tiềm năng trước khi lọc catalog và chia cặp mới.

Chạy từ gốc repo theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.random_acmsguru_coverage --config configs/experiments/cf1000/random-ac/cf1000-acmsguru-coverage-v1/audit.yaml
```

Run đã hoàn tất. Báo cáo xác minh định danh 39 bài, với 73 cặp AC cá nhân trên 35 bài và 27 user. Cả 27 user đã có nhãn trong random Validation. Có 0 bài có rating trong raw đã đối chiếu và 0 cặp AC acmsguru nằm trong catalog hiện tại. Có 34/39 bài có submission trước cutoff, là bằng chứng về thời gian tồn tại. Đã kiểm checksum và cộng lại số đếm theo bài. Xem `summary.json` và `problem_evidence.json` trong `output/cf1000/random-ac/validation/cf1000-acmsguru-coverage-v1/`. Nhãn Test và assignments nằm ngoài phạm vi đọc.
