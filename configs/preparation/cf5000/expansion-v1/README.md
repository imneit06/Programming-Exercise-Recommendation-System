# Chuẩn bị dữ liệu bộ 5.000 user

[← Cấu hình](../../../README.md) · [Dữ liệu](../../../../data/README.md) · [G2 bộ 5.000](../../../protocols/cf5000-historical-v1/README.md)

Cập nhật **21/11/2026**. Luồng **thu → normalize → audit/gộp → reader đa nguồn → Train/Validation → view cutoff Test → review G2 → freeze** đã hoàn tất. Dataset `cf5000-historical-v1` có G2/Gate **PASS** riêng từ ngày 16/11; Popularity/Content, BPR và phân tích cohort đã chạy. G3 chưa hoàn tất; nhãn Test temporal chưa mở.

**Không chạy lại các lệnh dưới đây vào output hiện có.** Chúng ghi lại recipes đã dùng để truy nguồn/tái lập; lượt mới cần config/ID mới và đúng phạm vi được duyệt. Theo [quy định workspace](../../../../.claude/rules/heavy-commands.md), người dùng chạy các lệnh dữ liệu thật.

## 1. Chuẩn hóa tám batch mới — đã hoàn tất

`b01.yaml` … `b08.yaml` ghim raw/metadata của tám batch, mỗi batch 500 handle mới. Snapshot gốc 1.000 được giữ riêng. Có 5.792.505 observations mới; không cộng số submission IDs từng batch để coi là số duy nhất của toàn bộ 5.000 trước union.

Output: `data/processed/p06-cf5000-b01-normalized-v1/` … `p06-cf5000-b08-normalized-v1/`, mỗi snapshot có sáu bảng Parquet, `quality.json` và manifest `status=complete`, kind `normalized_observations_not_as_of`.

```powershell
# Ví dụ recipe lịch sử cho một batch; không chạy lại output đã complete.
.\.venv\Scripts\python.exe -B -m pers.cli prepare --config configs/preparation/cf5000/expansion-v1/b01.yaml
```

Normalizer kiểm checksums, cohort và observed submission IDs, giữ versions/observations và nguồn. Hoàn tất normalize không tự chứng minh temporal feasibility hoặc cấp G2 PASS.

<a id="cf5000-merge"></a>

## 2. Audit/gộp chín snapshot — đã hoàn tất

[merge.yaml](merge.yaml) dùng normalized bộ 1.000 và tám batch mới. Audit ghi **5.000 user, 3.368.187 submission IDs duy nhất**, 7.275.888 dòng mỗi bảng submission versions/observations sau exact union; không có blocker trong tập kiểm tra đã hiện thực.

```powershell
# Lệnh lịch sử; snapshot/audit đã tồn tại.
.\.venv\Scripts\python.exe -B -m pers.data.merge --config configs/preparation/cf5000/expansion-v1/merge.yaml
```

Snapshot nằm tại `data/processed/p06-cf5000-merged-v1/`; [audit](../../../../output/preparation/cf5000/cf5000-merge-audit-v1/report.md) nằm tại `output/preparation/cf5000/cf5000-merge-audit-v1/`.

Kind `merged_normalized_observations_not_as_of` và trạng thái audit `staged` mô tả artifact tại bước gộp, không phải trạng thái G2 hiện tại. Giữ source snapshots để truy nguồn. Exact union không xóa theo submission ID đơn thuần; team/shared submissions và versions khác nhau vẫn còn. Audit không chứng minh mọi alias hay lịch sử nền tảng đã được giải quyết hoàn toàn.

<a id="cf5000-source-reader"></a>

## 3. Reader provenance đa nguồn — đã kiểm chứng và tích hợp

`pers.data.sources.read_normalized_sources` xác minh parent normalized/raw, checksums, backlink audit, cohort và observed-history boundary. Reader đã được nối vào temporal/labels và freeze; không còn blocker “consumer chỉ đọc được một raw manifest” của bước chuẩn bị cũ.

```powershell
# Lệnh kiểm nguồn dữ liệu thật, có đọc/hash các file lớn.
.\.venv\Scripts\python.exe -B -m pers.data.sources --manifest data/processed/p06-cf5000-merged-v1/manifest.json --observed-through 2026-11-16T00:00:00Z
```

Đầu ra kiểm reader có `status=verified`, 9 nguồn/5.000 user, không nạp nhãn. Observation boundary là mốc quan sát nguồn; khác cutoff Train và cửa sổ đánh giá. Normalized toàn lịch sử không được truyền thẳng cho trainer/scorer.

<a id="cf5000-temporal-validation"></a>

## 4. Train view và Validation hai relevance — đã hoàn tất

| Recipe | Artifact hiện hành |
| --- | --- |
| [train-asof.yaml](train-asof.yaml) | `data/processed/p06-cf5000-train-asof-v1/`, cutoff 01/05/2025 UTC |
| [validation.yaml](validation.yaml) | `output/preparation/cf5000/p06-cf5000-validation-v1/`, cửa sổ `[01/05,01/07/2025)` UTC |

```powershell
# Hai lệnh lịch sử, chạy tuần tự khi tái lập bằng config/ID mới.
.\.venv\Scripts\python.exe -B -m pers.cli prepare --as-of --config configs/preparation/cf5000/expansion-v1/train-asof.yaml
.\.venv\Scripts\python.exe -B -m pers.evaluation.validation_preparation --config configs/preparation/cf5000/expansion-v1/validation.yaml
```

Validation có **24.602 nhãn Solved / 1.312 user** và **26.306 nhãn Attempted / 1.370 user**; toàn bộ cohort 5.000 vẫn được giữ. Candidates có 49.460.774 cặp user–problem. Catalog/rating/tags dùng metadata lịch sử đã ghim; không dùng nhãn tương lai để lọc candidates hoặc BPR negatives.

Solved giữ first AC trên mọi hoạt động phải là Practice; Attempted theo policy riêng đã review. Report/summary của preparation ghi Gate PENDING tại thời điểm tạo, không phải approval hiện hành. [Report](../../../../output/preparation/cf5000/p06-cf5000-validation-v1/report.md) và candidates/labels là artifacts bất biến, vẫn được freeze/runner tham chiếu.

## 5. View trước cutoff Test — đã hoàn tất

[test-cutoff-asof.yaml](test-cutoff-asof.yaml) đã tạo `data/processed/p06-cf5000-test-cutoff-asof-v1/`, chỉ lịch sử trước **01/07/2025 UTC** và metadata hợp lệ. Đây **không phải nhãn hoặc kết quả Test**.

```powershell
# Lệnh lịch sử; không ghi đè view đã tồn tại.
.\.venv\Scripts\python.exe -B -m pers.cli prepare --as-of --config configs/preparation/cf5000/expansion-v1/test-cutoff-asof.yaml
```

<a id="cf5000-g2-candidate"></a>

## 6. Review G2 và freeze — đã hoàn tất

Candidate packet tại `artifacts/reviews/cf5000-g2-candidate-v1/` giữ trạng thái draft/REVIEW_REQUIRED của lần trình review. Người dùng đã duyệt ngày16/11; protocol/review được công bố riêng tại [configs G2 bộ 5.000](../../../protocols/cf5000-historical-v1/README.md) và `artifacts/reviews/cf5000-g2-approval-v1/`.

Freeze hiện hành là `data/frozen/cf5000-historical-v1/manifest.json`, `status=complete`, Gate PASS. Không sửa packet/report PENDING cũ để giả thành approval; không dùng approval hoặc factors của bộ 1.000 thay cho bộ mới. [Chỉ mục thực nghiệm](../../../experiments/README.md) ghi các run đã chạy và phần G3 còn mở.

## Tài nguyên và xử lý lỗi

Các bước này đọc/hash dữ liệu thật và có thể cần nhiều dung lượng TEMP hơn kích thước Parquet cuối. DuckDB có giới hạn RAM/thread theo từng module; RAM Python/NumPy nằm ngoài cap đó. Không suy runtime/RAM từ số user hoặc kích thước file.

Lượt merge từng gặp OOM; bản hiện hành union theo bucket với equality đầy đủ, không đổi cohort/ground truth hoặc nâng ngưỡng để bỏ audit. Catalog chỉ collapse các bản tương đương về feature, vẫn giữ provenance gốc; metadata mâu thuẫn bị chặn. Chi tiết sự cố/kiểm chứng tại [Phase 3](../../../../docs/superpowers/plans/phases/phase03-dataset-and-protocol.md).

Chỉ tiếp nhận artifact có manifest publication cuối theo đúng schema. Partial folder không phải run complete; giữ để kiểm tra, không tự xóa/ghi đè, sửa alias tùy ý, bỏ user hoặc nới rule để chạy tiếp.
