# Random AC-pair benchmark A — bộ 1.000

[← Thực nghiệm](../../../README.md) · [Dữ liệu](../../../../../data/README.md) · [Báo cáo Validation hiện hành](../../../../../output/cf1000/random-ac/validation/cf1000-random-ablations-v1/top-k-report.md) · [Báo cáo Test hiện hành](../../../../../output/cf1000/random-ac/test/cf1000-random-test-ablations-v1/top-k-report.md)

**Đã chạy hoàn tất ngày 21/11/2026**, sau khi người dùng chọn A. Runner hoàn tất hai stage trong **44 phút 50,55 giây**, đủ 16 lượt scoring và sáu lần fit BPR. Gói cũ đã dọn sau khi đối chiếu với hai báo cáo hiện hành. Recipe này lưu lịch sử của lượt bốn mô hình.

Đây là thí nghiệm khôi phục cặp AC bị giữ lại, **không thay temporal protocol hoặc mở Test temporal**. G3 chưa hoàn tất; cấu hình dưới đây là điểm đại diện cố định, không phải kết quả tuning bằng random Test.

## Dữ liệu và cách chia

- Nguồn frozen `cf1000-historical-v1`, chỉ lịch sử **trước 01/07/2025 UTC**; catalog/rating/tags và Practice Availability giữ tại cutoff temporal **01/05/2025 UTC**.
- Universe chia là cặp user–problem có **AC cá nhân Contest + Practice đủ điều kiện train**, thuộc catalog hợp lệ. Không gọi nhãn này là first-AC Practice.
- Mỗi user chia khoảng **70/15/15**, split seed **42**, xếp thứ tự cặp theo SHA-256. Làm tròn largest remainder, tie ưu tiên Train/Validation/Test; n>=3 có ít nhất một cặp mỗi tập, n=2 Train/Test, n=1 chỉ Train, n=0 giữ user không nhãn.
- **Toàn bộ submissions của cặp holdout** bị loại khỏi feature views, kể cả lần sai/loại hoạt động khác. Failed-only pairs và cặp ngoài catalog được giữ làm ngữ cảnh Train.
- Full candidates là catalog cố định trừ AC thuộc lịch sử giữ lại; không lọc bằng holdout AC hoặc dùng nó để loại BPR negatives.
- Validation dùng Train; random Test refit **Train + Validation**. Profile tính lại từ history của từng stage. Tham số được cố định trước cả hai stage, không tuning lại bằng Test.

Preparation ghi **146.547 cặp Train, 31.569 Validation, 31.244 Test**. Validation có **967 user có nhãn**, Test **982 user có nhãn**. Hai split audits ghi 0 event của cặp holdout lọt vào features; đây là số liệu do preparation tạo, lần tiếp nhận chỉ kiểm metadata và không quét lại Parquet độc lập.

## Cấu hình và metrics

Giữ cấu hình từ [run temporal full-metrics](../../temporal/cf1000-four-methods-full-v1/README.md): q=0,9/all/min5, linear, smoothing5/tag evidence2, band [0,400]; Content 0,5/0,5 tau100; BPR128/reg0,01/lr0,05/20 epochs/1 thread; Hybrid minmax/tau200/weights0,8/0,1/0,1. Model seeds **0/1/2** độc lập với split seed; BPR và Hybrid dùng chung raw factors mỗi seed/stage.

Report gồm Precision/Recall/NDCG/HR/MRR@10, Gap/quantiles, Band ratio/coverage và bảng ranking–challenge tại cấu hình cố định. Macro ranking chỉ trên user có nhãn; Precision chia cố định10. Báo mean/sample SD giữa seed, counts/fallback, per-user và trần macro Recall `mean(min(10,n)/n)` trên user có nhãn. Chưa bootstrap hoặc kết luận khác biệt có ý nghĩa.

Random Test: mean Recall/NDCG của BPR là **0,20369622 / 0,33393863**, Hybrid **0,17935751 / 0,28476572**; Band ratio lần lượt **25,83% / 49,42%**. Đây là trade-off ở cấu hình đã cố định; không chọn lại weights theo bảng Test.

## Lệnh đã dùng và output

Chạy từ gốc repo bằng PowerShell, tuần tự; các lệnh dữ liệu thật theo [quy định workspace](../../../../../.claude/rules/heavy-commands.md). Các lệnh sau là lịch sử, **không chạy lại vào ID đã complete**:

```powershell
.\.venv\Scripts\python.exe -m pers.experiments.random_ac.runner prepare --config configs/experiments/cf1000/random-ac/cf1000-random-ac-v1/benchmark.yaml
.\.venv\Scripts\python.exe -m pers.experiments.random_ac.runner run --config configs/experiments/cf1000/random-ac/cf1000-random-ac-v1/benchmark.yaml
```

| Artifact | Vị trí / nội dung |
| --- | --- |
| Prepared dataset | `data/benchmarks/random/cf1000-ac-pair-v1/`: assignments, catalog, users, hai masked views, nhãn riêng và manifest |
| Run | `output/cf1000/random-ac/combined/cf1000-random-ac-v1/`: `report.md`, `summary.json`, `manifest.json` |
| Từng stage | `validation/` và `test/`: rankings, per-user, summary và factors ba seed |
| Tiếp nhận | `artifacts/maintenance/cf1000-random-ac-v1/real-run-receipt.json`: 57 checksum metadata/config/source/báo cáo nhỏ khớp, mean/SD cả bảy metrics khớp per-seed reports trong manifest |

Manifest cấp dataset/run được ghi cuối, `status=complete`; folder/factors riêng không chứng minh hoàn tất. Giữ partial output khi lỗi để chẩn đoán. Không đưa internal IDs, labels, factors hoặc outputs lớn vào Git.

## Giới hạn so sánh

Random khác temporal cả task/nhãn, lượng lịch sử và cohort có nhãn. Train random có thể chứa hoạt động xảy ra sau sự kiện AC được giữ lại; nó không mô phỏng dự đoán tương lai. Điểm tăng không chứng minh temporal xử lý dữ liệu sai hoặc learning improvement. Test temporal tháng7–8/2025 vẫn chưa mở. Chi tiết bằng chứng và ràng buộc tại [Phase 5](../../../../../docs/superpowers/plans/phases/phase05-hybrid-and-ablation.md).
