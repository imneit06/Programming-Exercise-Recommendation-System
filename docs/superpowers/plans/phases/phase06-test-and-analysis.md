# Phase 6 — Test đã khóa và phân tích thực nghiệm

[← PLAN tổng](../../../PLAN.md) · [Phase 5](phase05-hybrid-and-ablation.md) · [Phase 7](phase07-api-and-demo.md)

## Các task

<a id="p10"></a>

### P10 — Đánh giá Test và kiểm chứng tái lập

**Trạng thái.** Hoàn thành trên cả hai bộ. Đã audit nhãn, chấm đủ tám cấu hình ở Top 10/20/50 cho Solved và Attempted, phân tích bootstrap và đối chiếu lượt chạy lại.

[Test 1.000](../../../../output/cf1000/temporal/test/cf1000-historical-v2-top50-v1/top-k-report.md) · [Test 5.000](../../../../output/cf5000/temporal/test/cf5000-historical-v2-top50-v1/top-k-report.md) · [Tái lập 1.000](../../../../output/cf1000/temporal/test/cf1000-historical-v2-top50-v1-reproduction/manifest.json) · [Tái lập 5.000](../../../../output/cf5000/temporal/test/cf5000-historical-v2-top50-v1-reproduction/manifest.json) · [Checklist gốc](#p10-checklist)

## Để tiếp nhận

Khi viết báo cáo, dùng Solved@10 trên toàn bộ ứng viên làm kết quả chính. Top 20/50, Attempted và phân tích theo nhóm hỗ trợ diễn giải. Khi bàn giao demo, tra model, mappings và view đúng cutoff ở bước [P11–P12](phase07-api-and-demo.md).

**Đối chiếu bổ trợ sau Test.** Đã tiếp nhận `cf5000-test-window-comparison-v1` với trạng thái `complete`, 0 lượt train và 0 lượt tạo rankings mới. Hai checksum đầu ra khớp manifest. Đối chiếu 480 mean của năm metrics ranking qua hai nhãn, tám mô hình và K = 10/20/50 với hai báo cáo Test gốc, sai số dưới `1e-10`. Cửa sổ bốn tháng của bộ 5.000 có 1.566 user/40.365 nhãn Solved. Cả 1.000 user chung có cùng tập ứng viên chính và 328 user có nhãn Solved giống nhau ở hai bộ. Trên 328 user đó, Solved NDCG@20 của BPR là 0,06071 → 0,06068, ALS là 0,04600 → 0,05167 và CF + Difficulty là 0,06613 → 0,06369 khi chuyển từ lượt 1.000 sang 5.000. Đây là so sánh mô tả hai lượt đã khóa với cấu hình riêng. [Hướng dẫn chạy](../../../../configs/experiments/cf5000/temporal/cf5000-test-window-comparison-v1/README.md) · [Báo cáo đối chiếu](../../../../output/cf5000/temporal/test/cf5000-test-window-comparison-v1/top-k-report.md)

## Checklist và bằng chứng

<details>
<summary>Mở kế hoạch, checklist và ghi chép gốc</summary>

Các trạng thái trong phần này phản ánh thời điểm ghi nhận.

## Chuẩn bị Test Temporal v2 bộ 5.000

Khóa G3 đã có. Trước audit Test, chạy lại replay định danh trên Validation để đối chiếu 1.724 quan sát đã xác minh và checksum ứng viên, Solved và Attempted cho 5.000 user. Chạy từ gốc repo trong PowerShell theo quy định lệnh nặng. [Khóa G3](../../../../configs/protocols/cf5000-historical-v2/g3-test-lock.yaml) · [Recipe replay](../../../../configs/protocols/cf5000-historical-v2/validation-identity-replay.yaml)

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.evaluation.validation_preparation --config configs/protocols/cf5000-historical-v2/validation-identity-replay.yaml --acmsguru-cohort data/frozen/cf5000-historical-v1/cohort.json
```

Replay hoàn tất. Hai manifest khớp 15.000 checksum của candidates, Solved và Attempted, cùng 1.724 quan sát định danh. Đã kiểm checksum report, summary, code định danh và bốn đầu vào của cấu hình audit. [Manifest replay](../../../../output/preparation/cf5000/cf5000-g3-validation-identity-replay-v1/manifest.json) · [Cấu hình audit](../../../../configs/protocols/cf5000-historical-v2/test-audit.yaml)

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.evaluation.temporal_test_audit --config configs/protocols/cf5000-historical-v2/test-audit.yaml
```

**Audit nhãn hoàn tất.** Solved có 1.698 user và 52.871 cặp dương. Attempted có 1.789 user và 56.128 cặp dương. Audit xác minh 1.754 quan sát `acmsguru`, ghi nhận độ phủ catalog 97,45%, tối thiểu 7.225 ứng viên mỗi user và 49.945.082 cặp ứng viên. Manifest ghi `complete` và 0 lượt train. Đã đối chiếu khóa G3, hai checksum đầu ra và các điều kiện audit. [Manifest audit](../../../../output/cf5000/temporal/test/cf5000-historical-v2-label-audit-v1/manifest.json)

**Chạy mô hình Test.** Cấu hình đã ghim manifest audit. Lượt chạy refit BPR và ALS qua ba seed từ lịch sử trước cutoff 01/07/2025 UTC, rồi báo tám cấu hình ở Top 10/20/50 cho Solved và Attempted. [Cấu hình Test](../../../../configs/protocols/cf5000-historical-v2/test-run.yaml)

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.temporal.test_runner --config configs/protocols/cf5000-historical-v2/test-run.yaml
```

**Kết quả Test Temporal v2 bộ 5.000.** Manifest ghi `complete` sau 5 giờ 51 phút 17 giây. Có 18 lượt theo cấu hình và seed, đủ tám cấu hình tại Top 10/20/50 cho Solved và Attempted. Đã đối chiếu khóa G3, checksum gói nhãn audit và ba đầu ra báo cáo. Ở Solved@10, CF + Difficulty đạt NDCG 0,06200, Recall 2,95% và Band Ratio 47,03%, so với 0,06056, 2,98% và 26,82% của BPR. Chênh lệch NDCG +0,00145 có CI bootstrap 95% [−0,00050; +0,00336] và p Holm 0,28477. CF + Topics thấp hơn BPR 0,00240 NDCG, p Holm 0,00450. Tại Top 50, CF + Difficulty đạt Recall 10,29%, so với 9,95% của BPR. [Báo cáo Test](../../../../output/cf5000/temporal/test/cf5000-historical-v2-top50-v1/top-k-report.md) · [Phân tích bootstrap và theo nhóm](../../../../output/cf5000/temporal/test/cf5000-historical-v2-top50-v1/analysis.json)

### Tái lập Temporal v2 Test bộ 5.000

Recipe tái lập chỉ đổi thư mục output. Lượt chạy dùng cùng snapshot, audit đã ghim, seed, model configs và khóa G3. Môi trường Python và phiên bản dependency khớp lượt gốc. Checkout hiện tại khớp 63/69 checksum mã nguồn. Sáu file còn lại có thay đổi sau lượt gốc liên quan đến Random AC, runner Temporal Validation, helper trọng số ablation và giảm kiểm tra lặp trong CandidateSet. Ghi nhận đây là kiểm chứng kết quả trên checkout hiện tại. [Recipe tái lập](../../../../configs/protocols/cf5000-historical-v2/test-reproduction.yaml)

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.temporal.test_runner --config configs/protocols/cf5000-historical-v2/test-reproduction.yaml
```

**Đối chiếu tái lập đã đạt.** Lượt chạy hoàn tất sau 6 giờ 25 phút 42 giây. Hai manifest khớp 22 tham chiếu đầu vào chung, môi trường, snapshot, cutoff, checksum nhãn, ứng viên và seed. Cả 18 bản ghi theo cấu hình và seed khớp ngoài thời gian chạy. SHA-256 của báo cáo, summary và phân tích bootstrap khớp, cùng SHA-256 runner ghi cho sáu tệp factors. Hai tệp gzip có cùng kích thước file, CRC32 và độ dài dữ liệu chưa nén theo footer. Timestamp trong header và SHA-256 file nén khác nhau. Kiểm chứng hai tệp này dựa trên metadata gzip. Manifest xác nhận có sáu checksum mã nguồn khác lượt gốc như đã ghi nhận trước khi chạy. [Manifest tái lập](../../../../output/cf5000/temporal/test/cf5000-historical-v2-top50-v1-reproduction/manifest.json)

- Phiên bản bộ kế hoạch: **0.12**; cập nhật 26/10/2026.
- **Trạng thái:** P10 hoàn tất trên cả hai bộ Temporal v2, gồm đối chiếu lượt tái lập. [Hồ sơ tái lập 1.000](#p10-reproduction) · [Hồ sơ tái lập 5.000](#tái-lập-temporal-v2-test-bộ-5000)
- **Cơ sở:** [PRD](../../../PRD.md), [Architecture](../../../ARCHITECTURE.md), [References](../../../REFERENCES.md). Đọc cùng [AGENTS.md](../../../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## 1. Mục tiêu và điều kiện bắt đầu

**Mục tiêu:** Tạo kết quả cuối và phân tích độ bất định mà không chọn lại thiết kế từ Test.

**Điều kiện bắt đầu:** G3 hoàn tất, config/hash/snapshot tương thích và Feasibility Gate còn hiệu lực.

**Công việc:** P10. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p10-checklist"></a>

### P10 — Test theo kế hoạch đã khóa và báo cáo thực nghiệm

**Thời điểm/phụ thuộc:** Phase 6, tuần 5; G3 và gate có hiệu lực.

**Files:** hoàn thiện `evaluation/metrics.py`, `experiments.py`, test tương ứng; subcommand `test`. Output tại `artifacts/runs/<run_id>/`, không tạo số liệu trong tài liệu kế hoạch.

**Giao diện:** Test runner nhận freeze artifact, refit policy và snapshot/split IDs; từ chối hash/policy không khớp. Đầu ra `EvaluationReport` gồm per-user lists/metrics, aggregates, seed variation, paired-bootstrap intervals, counts và manifests.

- [x] Audit nhãn Test theo policy/ngưỡng đã khóa cho cf1000 temporal v2: first AC mọi loại, attribution, membership candidates và mất mẫu. Chỉ kiểm tra điều kiện/công bố mẫu, không dùng nhãn hay số lượng Test để chọn lại cutoff/cohort/ngưỡng. Vi phạm hoặc không đủ theo tiêu chí đã duyệt thì REVIEW_REQUIRED; không sửa Test để vượt gate.
- [x] Refit trên lịch sử hợp lệ trước `t_test` nếu quy trình G3 cho phép, gồm estimator/normalizer theo policy khóa; dự đoán một lần tại `t_test`, không cập nhật profile trong cửa sổ Test.
- [x] Chạy sáu cấu hình và số seed đã định trên full candidates; xuất NDCG@10, Recall@10, Gap có dấu/phân vị, Challenge-Band Ratio, độ dài danh sách, missing/fallback rates, số user/labels và nhóm ít lịch sử/cold item.
- [x] Thực hiện analysis plan warm/fallback đã khóa ở G3 theo Architecture §11.5: nhóm warm dựa trên artifact cuối và tương tác hợp lệ trước `t_test`, tách với bằng chứng Proficiency/Topics; báo nhóm user và đối chiếu warm-user × warm-item chung bằng điểm đã tính, không train/tuning lại. Giữ kết quả chính trên full candidates; chỉ evaluator lấy nhãn tập con. Xuất số giữ/loại, mẫu số fallback theo request-user/cặp ứng viên/vị trí top 10, score source và thành phần thực sự hoạt động; diễn giải chênh lệch ablation theo coverage/fallback. Không chọn lại nhóm, estimator/band hoặc lặp khảo sát tham số bằng Test; nhóm thiếu mẫu báo counts/N/A theo policy đã khóa.
- [x] Tính paired bootstrap theo user trên cùng mẫu của từng phép so sánh; báo biến động seed riêng theo quy tắc đã khóa, không coi user × seed là các quan sát người dùng độc lập. Báo trade-off đúng tập cấu hình định trước, không chọn lại cấu hình thắng bằng Test.
- [x] Chạy lại bằng `pers.experiments.temporal.test_runner` từ cùng snapshot và cấu hình khóa. IDs, counts, metrics theo seed và phân tích khớp lượt gốc. Xem [bằng chứng tái lập](#p10-reproduction).

**Đầu ra:** kết quả thật và giới hạn, kể cả Hybrid không cải thiện. Nếu phát hiện bug sau xem Test, lưu run lỗi và đề xuất sửa/review; không gọi Test đã dùng để quyết định sửa là tập kiểm định chưa từng sử dụng.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 6:** P10 có audit nhãn theo quy tắc khóa, sáu cấu hình/seed đã định, per-user outputs, ranking/challenge/trade-off, bootstrap và phân tích warm/fallback đã định tại G3. Kết quả không tăng metric vẫn là kết quả hợp lệ; không thêm gate chọn mô hình bằng Test.

**Nếu chưa đạt:** Vi phạm dữ liệu hoặc lỗi sau khi xem Test phải được ghi nhận để review; không đổi cutoff/cohort/ngưỡng theo Test hoặc tiếp tục gọi Test đã dùng để quyết định sửa là tập kiểm định chưa dùng. Nếu Gate mất hiệu lực, dừng các run bị ảnh hưởng và review ngay tác động tới demo/báo cáo/paper theo [quy trình Gate](../../../PLAN.md#gate-recovery).

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `src/pers/profiles.py`, `src/pers/evaluation/metrics.py`, `tests/evaluation/test_profiles_evaluation.py` | Estimator/reference band, metrics, per-user outputs và bootstrap | P07/P10 |
| `src/pers/recommendation/service.py`, `src/pers/experiments/temporal/runner.py`, `tests/integration/test_models_experiments.py` | Shared ranking/fallback, điều phối runs và khóa trước Test | P08–P10 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../../../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../../../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

**Đối chiếu trước khi mở nhãn Test v2 đã đạt.** Người dùng chạy [recipe Validation](../../../../configs/protocols/cf1000-historical-v2/validation-identity-replay.yaml). Hai manifest khớp checksum được ghi cho toàn bộ 3.000 artifact candidates/Solved/Attempted của 1.000 user và cùng 434 quan sát acmsguru đã xác minh. Đã kiểm checksum trực tiếp của hai summary và xác nhận checksum mã replay/trích bằng chứng trong manifest mới khớp khóa G3. Solved vẫn có 419 user/13.449 nhãn, Attempted có 439 user/14.458 nhãn. Manifest mới xác nhận `test_labels_loaded: false`, SHA-256 `0b98795962878f0751c755644c64f0903f945cc7a4c3d1addc1435b88a219a7a`. [Manifest đối chiếu](../../../../output/preparation/cf1000/cf1000-g3-validation-identity-replay-v1/manifest.json)

Lượt đối chiếu đầu bị ngắt trong bước phân giải đường dẫn nguồn, trước khi tạo output. Resolver nay dùng lại kết quả kiểm tra alias khi nội dung registry chưa đổi. Trên 200 tra cứu đường dẫn mẫu với 51 alias, thời gian giảm từ khoảng 41,5 xuống 1,3 giây. Đây là phép đo resolver, chưa có thời gian cho toàn bộ lượt dựng lại Validation.

**Audit nhãn Temporal Test v2.** Chạy từ gốc repo bằng PowerShell theo [quy định lệnh nặng](../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.evaluation.temporal_test_audit --config configs/protocols/cf1000-historical-v2/test-audit.yaml
```

Runner kiểm khóa G3, bộ dữ liệu đã đóng băng và manifest đối chiếu Validation trước khi đọc sự kiện dựng nhãn Test. Báo nhãn Solved/Attempted, số user không nhãn, lý do loại nhãn Solved, độ phủ candidates và số quan sát acmsguru xác minh được. Kết quả nằm ở `output/cf1000/temporal/test/cf1000-historical-v2-label-audit-v1/`. Khi manifest ghi `complete`, `labels.json.gz` chỉ dành cho evaluator. Audit sai tính toàn vẹn, thiếu nhãn Solved hoặc độ phủ ứng viên dưới ngưỡng G2 tại cutoff cần review. Chưa đo thời gian chạy dữ liệu thật.

**Kết quả audit.** Run hoàn tất với `status: complete`, không có lỗi integrity. Solved có 328 user và 8.288 cặp dương, Attempted có 346 user và 8.839 cặp dương. Độ phủ catalog 97,45%, tối thiểu 7.346 ứng viên mỗi user, 9.986.381 cặp ứng viên và 436 quan sát acmsguru được xác minh. Đã kiểm trực tiếp checksum summary và bộ nhãn evaluator, cùng SHA-256 khóa G3. Manifest có SHA-256 `e7acb722d47891ceae0071e48917912ab5398cfee32158d576f9e4b255edb2b3` và ghi 0 lượt train. [Manifest audit](../../../../output/cf1000/temporal/test/cf1000-historical-v2-label-audit-v1/manifest.json)

**Lượt mô hình Temporal Test v2.** [Recipe](../../../../configs/protocols/cf1000-historical-v2/test-run.yaml) ghim audit đã đạt và hồ sơ G3 qua config audit. Runner refit BPR/ALS với seeds 0/1/2, chia sẻ BPR factors giữa bốn nhánh, và chấm tám cấu hình gồm sáu cấu hình chính và hai baseline bổ sung. Scoring dùng view trước cutoff 01/07/2025. Evaluator chỉ mở nhãn đã audit sau khi ghi ranking. Từ cùng ranking, báo Solved/Attempted tại K = 10, 20 và 50, coi Solved@10 là kết quả chính, cùng phân tích warm/fallback và bootstrap/Holm của bốn phép so sánh đã khóa.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.temporal.test_runner --config configs/protocols/cf1000-historical-v2/test-run.yaml
```

Lượt thật do người dùng chạy theo [quy định lệnh nặng](../../../../.claude/rules/heavy-commands.md). Khi hoàn tất, `output/cf1000/temporal/test/cf1000-historical-v2-top50-v1/` có `manifest.json` với `status: complete`, `top-k-report.md`, `top-k-summary.json`, `analysis.json`, rankings và per-user Top 10. Temporal Validation v2 Top 20 trước đó mất khoảng 72 phút cho 12 lượt; Test có 18 lượt, thêm xếp hạng warm, nên thời gian có thể dài hơn. Chưa đo thời gian Test trên dữ liệu thật.

**Kết quả Temporal Test v2.** Run hoàn tất 18 lượt theo mô hình và seed trong 1 giờ 02 phút 48 giây. Đã đối chiếu checksum report, summary và analysis, kiểm liên kết với audit nhãn và tính lại mean NDCG theo seed. Solved dùng 328 user/8.288 cặp, Attempted dùng 346 user/8.839 cặp. Ở Solved@10, CF + Difficulty đạt NDCG 0,06312 và Band Ratio 52,63% so với 0,05857 và 28,57% của BPR. Chênh NDCG +0,00454, CI bootstrap 95% chưa hiệu chỉnh [+0,00019; +0,00874], p Holm 0,11549. Hybrid so với Popularity có p Holm 0,00040. Manifest có SHA-256 `da32c4fe8d37c7c57a22df9332fa2abbb3f4c23ae3c4f6ae75b849b13e38702e`. [Báo cáo Test](../../../../output/cf1000/temporal/test/cf1000-historical-v2-top50-v1/top-k-report.md)

**Độ nhạy và giới hạn.** Trên Solved@10 với toàn bộ ứng viên, NDCG mean ± SD qua seed của BPR, CF + Difficulty và Hybrid lần lượt là 0,05857 ± 0,00223, 0,06312 ± 0,00096 và 0,06087 ± 0,00359. Tập warm-user × warm-item giữ 326/328 user có nhãn và 8.012/8.288 cặp dương, với CF + Difficulty đạt 0,06350 so với 0,05893 của BPR. Tại seed 0, số vị trí Top 10 có nguồn điểm khác nguồn chính hoặc thiếu điểm là 480/10.000 ở CF + Difficulty và 80/10.000 ở BPR. Các nguồn điểm và trọng số thực dùng nằm trong manifest. Kết quả NDCG của CF + Difficulty chưa đạt ý nghĩa thống kê ở mức 5% sau Holm. Band Ratio mô tả độ phù hợp theo estimator tham chiếu; kết quả offline chưa xác minh cải thiện học tập. [Phân tích theo nhóm và bootstrap](../../../../output/cf1000/temporal/test/cf1000-historical-v2-top50-v1/analysis.json)

<a id="p10-reproduction"></a>

### Kiểm chứng tái lập

[Recipe tái lập](../../../../configs/protocols/cf1000-historical-v2/test-reproduction.yaml) chỉ đổi thư mục output. Đã đối chiếu 68 checksum mã nguồn và 23 tham chiếu đầu vào với manifest gốc. Giữ snapshot, audit, cấu hình, seed và analysis plan. Lượt gốc mất khoảng 63 phút.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pers.experiments.temporal.test_runner --config configs/protocols/cf1000-historical-v2/test-reproduction.yaml
```

Lượt tái lập ghi vào `output/cf1000/temporal/test/cf1000-historical-v2-top50-v1-reproduction/`. Sau khi có manifest, đối chiếu môi trường, IDs, counts, kết quả theo seed ở cả ba K và kết quả bootstrap với lượt gốc. Chênh lệch nếu có được ghi nhận để review, không dùng để chọn lại cấu hình.

**Đối chiếu tái lập đã đạt.** Lượt tái lập hoàn tất trong 1 giờ 08 phút 41 giây. Hai manifest khớp snapshot, split, seed, môi trường, 68 checksum mã nguồn và 22 tham chiếu chung. Cả 18 bản ghi theo mô hình và seed khớp ở mọi trường ngoài thời gian chạy. SHA-256 của report, summary và analysis khớp trực tiếp, cùng checksum do runner ghi cho sáu file factors. Hai tệp gzip rankings/per-user có cùng CRC32 và độ dài dữ liệu chưa nén ghi ở footer; thời điểm ghi ở header khác nhau. SHA-256 manifest tái lập là `c9d2267c47f69364fcc2ebbc143759306b0202b9c720b9c1eddec8b38049aadc`. [Manifest tái lập](../../../../output/cf1000/temporal/test/cf1000-historical-v2-top50-v1-reproduction/manifest.json)

Sau G3, thực hiện audit/evaluation Test theo đúng plan; phát hiện lỗi sau khi xem Test phải được ghi nhận và review.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../../../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.

</details>
