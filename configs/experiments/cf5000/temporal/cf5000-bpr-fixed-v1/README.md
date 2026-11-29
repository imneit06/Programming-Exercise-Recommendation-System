# BPR cố định — bộ 5.000, Validation

**Đã chạy hoàn tất**, tiếp nhận/gom gói ngày17/11/2026. Manifest ghi từ06:36:22 đến07:13:21 UTC ngày17/11, khoảng **36 phút59 giây**. Đủ ba seed/factors mới và hai relevance Validation; không chạy lại cùng ID. Test temporal chưa mở.

Người dùng yêu cầu giữ tham số đã chọn trên bộ 1.000 và bỏ dò lại trên bộ 5.000 ngày 16/11/2026; ngày 17/11 giao chuẩn bị lượt BPR tiếp theo. Recipe chỉ train BPR: factors=128, regularization=0,01, learning_rate=0,05, iterations=20, num_threads=1, seeds=0/1/2. Đây là cấu hình chuyển từ thí nghiệm trước, không phải kết quả tối ưu mới hoặc khóa G3.

`experiments.yaml` ghim `cf5000-historical-v1` qua Validation run config riêng, dùng toàn bộ cohort và candidates hợp lệ. Không chạy lại Popularity/Content baseline; Content chỉ được dựng tại cutoff để làm fallback cho user không có embedding, đúng policy trước đây. Cấu hình profile/band/Content giữ đúng điểm ứng viên của lượt hai baseline: q=0,8, toàn bộ lịch sử Train, min_evidence=5, linear, skill smoothing=5, tag_min_evidence=2, band [0,200], Content 0,5/0,5 và tau100. Estimator/band cuối còn chờ chọn hoặc duyệt cho bộ mới; khi thay reference/fallback sau này cần chấm lại rankings với cùng factors, không tự so kết quả challenge của hai reference khác nhau.

Chạy từ gốc repo theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md):

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli validate --config configs/experiments/cf5000/temporal/cf5000-bpr-fixed-v1/experiments.yaml
```

Có ba lượt train/scoring toàn bộ candidates, cộng chuẩn bị profile/candidates và kiểm nhãn. Runtime thực tế ghi phía trên không là cam kết cho máy/lượt khác; chưa có số đo peak RAM toàn CLI đáng tin cậy. Log mỗi seed bắt đầu train và hoàn tất lưu factors/chấm top10; bước chuẩn bị dùng chung chạy trước log seed đầu tiên. Không mở nhãn Test.

Output: `output/cf5000/temporal/validation/runs/bpr-v1/`.

Đã chạy hoàn tất và gom lại ngày 17/11/2026. Recipe giữ nguyên đường dẫn lúc chạy trong YAML; resolver ánh xạ qua `configs/artifact-relocations.json` đến vị trí trên. Không chạy lại vào run đã công bố hoặc sửa YAML để thay checksum lịch sử.

- `seed-0-factors.npz`, `seed-1-factors.npz`, `seed-2-factors.npz`: user/item factors hữu hạn và mapping IDs đúng thứ tự; ghi trước khi nạp nhãn Validation. Không phải checkpoint tự resume. Fixture nạp qua `_reuse_bundle` xác nhận điểm giống bundle ban đầu; runner Hybrid hiện có vẫn cần nối nguồn fixed-run này ở gói tiếp theo, không dùng manifest grid của bộ 1.000.
- `rankings.json`: rankings cố định của từng seed; `per_user.json` là Solved tương thích runner cũ, `dual_per_user.json` chứa cả hai ground truth.
- `report.md`: hai bảng Solved/Attempted theo seed và trung bình/độ lệch chuẩn mẫu; `summary.json` lưu số liệu tổng hợp. SD giữa seed không phải CI theo user, không ghép thành ensemble.
- `manifest.json`: xuất cuối, config/source hashes, feature context, tham số/matrix/mapping summaries, kết quả từng seed và checksums mọi output kể cả factors. Chỉ coi lượt chạy hoàn tất khi có manifest này; thư mục factors dở không phải run complete và không tự ghi đè.

Tất cả rankings hoàn tất trước evaluator. Precision chia cố định10; macro ranking trên cohort có nhãn riêng của Solved/Attempted, NDCG vẫn là tiêu chí ranking chính. HR/MRR được thêm sau lượt này, không mặc định có trong report đã công bố. Factors/IDs là dữ liệu nghiên cứu cục bộ, không tự đưa lên Git. Recipe không có grid mới, không khóa G3 hoặc tạo kết quả Test.
