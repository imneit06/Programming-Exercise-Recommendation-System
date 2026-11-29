# Item-based CF và implicit ALS — bộ 1.000 user

Yêu cầu ngày 22/11/2026: bổ sung **hai phương pháp riêng biệt**, chạy trên cả temporal và random A đã có. Đây là thí nghiệm bổ trợ; bốn mô hình chính, raw, frozen dataset, catalog và split cũ giữ nguyên. **Chưa chạy dữ liệu thật, chưa có kết quả ranking mới.**

Code được tách theo từng phương pháp: [itemknn.py](../../../../../src/pers/models/itemknn.py) chứa Item-based CF (`ItemKnnScorer`, `train_itemknn`); [als.py](../../../../../src/pers/models/als.py) chứa implicit ALS (`AlsScorer`, `train_als`). [_cf_common.py](../../../../../src/pers/models/_cf_common.py) chỉ chứa tiện ích cấu hình, fallback và metadata dùng chung, không phải mô hình kết hợp. File `additional_cf.py` trước đây đã được thay bằng ba file này; lệnh chạy và tham số YAML giữ nguyên.

## Cấu hình khởi đầu

| Thành phần | Cấu hình cố định |
| --- | --- |
| Train | Binary user–problem AC cá nhân đủ điều kiện, mỗi cặp chỉ tính một lần; không dùng WA làm negative tường minh |
| ItemKNN | Cosine giữa các vector item theo user; bỏ self-neighbor; tối đa K=100 hàng xóm/item, hòa điểm theo problem ID tăng dần; score = tổng similarity từ lịch sử AC qua các outgoing neighbors |
| Implicit ALS | `implicit.cpu.als` 0.7.2; 128 factors, regularization=0,01, alpha=20, 20 iterations, CG solver, 1 thread; seeds 0/1/2 |
| Confidence ALS | Với binary input và backend đã khóa: positive=20, missing=1; không dùng công thức `1+20` hoặc số lần submit |
| Cold user / item | User không có train AC dùng Content fallback giống BPR; item không có train AC có score dưới warm candidates, gắn cờ; user warm nhưng không có neighbor vẫn nhận score 0 |
| Reference | Cùng q=0,9/all/n5 và challenge band [0,400] của bốn phương pháp cf1000/full metrics; Content fallback 0,5/0,5, tau100 |
| Chọn tham số | Một cấu hình khởi đầu do agent chọn; chưa grid/tuning hoặc xác nhận tối ưu |

Không chuẩn hóa tổng score ItemKNN bằng tổng similarity. Top-K hàng xóm được chọn theo từng item nguồn nên ma trận sau cắt có thể bất đối xứng; scoring đúng chiều `X @ S`. Tính similarity từng hàng sparse, tránh cấp phát ma trận dense item×item. ALS giới hạn BLAS khi fit; không cần cài thêm dependency hoặc GPU.

`models.yaml` chứa tham số mới. `experiments.yaml` ghim profiles, Content và model config theo checksum; reference BPR được giữ để tương thích schema runner, **không train BPR** vì danh sách models chỉ có `itemknn` và `als`. Mỗi stage có **4 lượt scoring: ItemKNN một lần, ALS ba seed**.

## Chạy Validation trên cả hai cách chia

Chạy từ gốc repository bằng PowerShell, tuần tự. **Không cần prepare/crawl lại.** Agent bàn giao lệnh theo [quy tắc lệnh nặng](../../../../../.claude/rules/heavy-commands.md); người dùng chạy dữ liệu thật. Chưa có số đo thời gian/RAM cho hai adapter này trên dataset thật.

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli validate --config configs/experiments/cf1000/temporal/cf1000-itemknn-als-v1/experiments.yaml
if ($LASTEXITCODE -ne 0) { throw 'Temporal Validation failed; stop here.' }

.\.venv\Scripts\python.exe -B -m pers.experiments.random_ac.runner run --config configs/experiments/cf1000/random-ac/cf1000-itemknn-als-v1/random.yaml --stage validation
if ($LASTEXITCODE -ne 0) { throw 'Random Validation failed; stop here.' }
```

| Cách chia | Dữ liệu/nhãn | Output mới |
| --- | --- | --- |
| Temporal Validation | Train trước 01/05/2025 UTC; Validation [01/05,01/07); Solved first-AC Practice và Attempted báo riêng | `output/cf1000/temporal/validation/runs/cf1000-itemknn-als-temporal-v1/` |
| Random Validation | Dùng nguyên manifest `data/benchmarks/random/cf1000-ac-pair-v1/`, split seed42, Train70%; AC pair holdout Contest + Practice | `output/cf1000/random-ac/validation/cf1000-itemknn-als-random-v1-validation/` |

Thành công khi CLI báo manifest và file `manifest.json` xuất hiện sau cùng; random có `status=complete`. Mỗi run có `report.md`, `summary.json`, rankings/per-user và provenance. Random lưu thêm ba bộ factors ALS; temporal ghi seed/config/mappings hashes để tái lập, không yêu cầu xuất factors. Output đã tồn tại sẽ bị từ chối, kể cả khi lần trước dở; không tự xóa hoặc ghi đè.

## Random Test tùy chọn, sau Validation

Nếu tiếp tục đánh giá trên random Test đã có, chạy riêng:

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.random_ac.runner run --config configs/experiments/cf1000/random-ac/cf1000-itemknn-als-v1/random.yaml --stage test
if ($LASTEXITCODE -ne 0) { throw 'Random Test failed; stop here.' }
```

Output: `output/cf1000/random-ac/test/cf1000-itemknn-als-random-v1-test/`, refit Train + Validation85%, dùng reference profile refit tương ứng. Không dùng kết quả Test để chọn K/alpha/factors. **Random Test cf1000 của bốn mô hình cũ đã được xem trước khi phát triển hai baseline này**: config/manifest ghi `post_test_development=true`, `parameters_fixed_before_random_test=false`. Test này chỉ là so sánh bổ trợ sau phát triển, không được mô tả là đánh giá xác nhận độc lập. **Test temporal vẫn đóng cho đến G3/P10**, CLI này chỉ hỗ trợ temporal Validation.

## Đọc và so sánh

Đủ Precision/Recall/NDCG/Hit Rate/MRR@10, Gap (kèm phân vị trong manifest/per-user), Challenge-Band Ratio và bảng Ranking–Challenge Trade-off. Macro ranking chỉ trên user có nhãn; Precision chia 10. ALS báo từng seed và mean/sample SD; SD không phải bootstrap CI theo user. Các model xếp hạng toàn bộ cùng candidates trước khi evaluator đọc nhãn. Chế độ random một stage không mở features/labels/assignments của stage khác.

So temporal với [bốn phương pháp temporal/full metrics](../cf1000-four-methods-full-v1/README.md), so random với [bốn phương pháp random](../../random-ac/cf1000-random-ac-v1/README.md), đúng stage/relevance/reference tương ứng. Không trộn random Test với temporal Validation hoặc dùng mức chênh giữa hai protocol để kết luận mô hình dự đoán tương lai tốt hơn. Chưa có kết quả, CI hoặc kết luận mô hình thắng.

Nguồn đối chiếu (đọc từng phần, 22/11/2026): [Sarwar et al., 2001 — item-based CF, abstract/ý tưởng cosine và weighted sum](https://grouplens.org/site-content/uploads/Item-Based-WWW-2001.pdf); [implicit 0.7.2 CPU ALS — fit user×item và confidence semantics](https://benfred.github.io/implicit/api/models/cpu/als.html). Recipe là lựa chọn triển khai cho binary AC, không tuyên bố sao chép nguyên cấu hình thí nghiệm của paper.
