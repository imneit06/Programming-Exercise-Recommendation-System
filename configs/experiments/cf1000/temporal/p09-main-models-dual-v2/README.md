# Báo cáo main models với Hit Rate@10 và MRR@10

**Trạng thái 21/11/2026:** đây là recipe replay nguồn cũ, chưa có manifest hoàn tất tại output v2. Nếu chỉ cần đọc kết quả bốn phương pháp với HR/MRR đã chạy thật, mở [run temporal full-metrics](../cf1000-four-methods-full-v1/README.md). Run đó train/score mới, không phải output của recipe replay này.

Người dùng yêu cầu bổ sung hai metric ngày 21/11/2026. Recipe giữ bốn phương pháp/config IDs của v1 (Popularity, Content, CF, Hybrid), gồm tám lượt rankings đã train AC trên bộ 1.000. Hybrid vẫn là điểm đại diện Validation, chưa khóa G3. Chỉ evaluator dùng nhãn; không train, score, tuning hoặc mở Test.

Định nghĩa chung cho Solved/Attempted, sensitivity và user chung:

- Hit Rate@10: trung bình indicator có ít nhất một hit trong top 10.
- MRR@10: trung bình `1 / vị trí hit đầu tiên`, không hit nhận 0; chỉ xét top 10.
- User không nhãn là N/A, loại khỏi macro như Recall/NDCG. User có nhãn nhưng danh sách rỗng nhận 0.
- Báo từng seed và mean ± SD giữa seed; không gộp thành ensemble hoặc suy CI theo user. NDCG vẫn là tiêu chí chọn cấu hình.

Chạy từ gốc repository bằng PowerShell, theo quy định heavy-commands người dùng chạy dữ liệu thật:

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.temporal.dual_evaluation --config configs/experiments/cf1000/temporal/p09-main-models-dual-v2/evaluation.yaml
```

Output mới: `output/cf1000/temporal/validation/runs/p09-main-models-dual-v2/`, gồm `report.md`, `summary.json`, `per_user.json.gz`, `labels.json`, `manifest.json`. Không ghi đè v1 hoặc bất kỳ report nguồn nào; runner dừng nếu output đã tồn tại. Có `prepared.json` chỉ chứng minh bước chuẩn bị, chưa phải kết quả. Thành công phải có manifest cuối `status=complete`, `new_training_runs=0`, `new_scoring_runs=0`, `test_labels_loaded=false`; summary ghi `first_hit_policy`.

Source cũ được replay NDCG/Recall/counts và Precision nếu có, rồi tính Hit Rate/MRR từ rankings + nhãn. Source có metric mới thì phải replay khớp cả hai, không suy MRR từ điểm NDCG/Recall. Scope chỉ bốn config đã chỉ định, không đánh giá toàn grid hoặc đổi cohort.

Chưa chạy dữ liệu thật hoặc đo runtime/RAM của recipe v2. Runner dùng DuckDB giới hạn 512 MB/2 threads; Python cần thêm bộ nhớ cho rankings/nhãn. Giữ nguyên inputs/factors và chờ kết quả thật trước khi báo số liệu mới. Có thể dùng `.venv/Scripts/python.exe -B -m pers.experiments.temporal.dual_evaluation --help` để xem CLI mà không chạy dataset.
