# Review, provenance và bằng chứng cục bộ

[← Repository](../README.md) · [Dữ liệu](../data/README.md) · [Kết quả mô hình](../output/README.md)

Cập nhật **21/11/2026**. Chỉ README này được theo dõi trong `artifacts/`; các đường dẫn dưới đây mô tả workspace nghiên cứu và có thể không có trên clone mới. Đây không phải cache có thể xóa hàng loạt.

## Phân biệt ba vùng lưu trữ

| Vùng | Vai trò |
| --- | --- |
| `data/` | Raw, normalized, feature views, random prepared dataset, frozen metadata và nguồn cohort/policy |
| `output/` | Nguyên gói run: report, summary, manifest, rankings/per-user, factors và generated configs; có cả preparation candidates/labels |
| `artifacts/` | Reviews/approval, snapshot evidence, audit scripts/tests, nguồn đánh giá lịch sử, bằng chứng bảo trì và archives |

Không chuyển manifests/factors ra khỏi run hoặc sửa bytes của nguồn đã công bố để “dọn” layout. Hai dataset `cf1000-historical-v1` và `cf5000-historical-v1` có approval/freeze riêng; packet draft/PENDING cũ không phải trạng thái hiện hành. G3 chưa hoàn tất; Test temporal chưa mở.

## Các nguồn đang được tham chiếu

Đường dẫn trong bảng tính từ `artifacts/`:

| Đường dẫn | Vai trò |
| --- | --- |
| `runs/p06-g2-validation-practice-v1/` | Candidates và Solved Validation bộ 1.000; nguồn của freeze/runner |
| `runs/p06-g2-validation-eda-v1/` | EDA Validation, không phải kết quả mô hình |
| `runs/p06-g2-test-cutoff-candidates-v1/` | Audit candidates trước 01/07, không có nhãn Test |
| `runs/p02-temporal-evidence-02/` | Snapshot Wayback 16/11/2024 và provenance |
| `runs/p06-metadata-evidence-v1/` | Snapshots 28/04 và 20/06/2025, CDX/audit |
| `reviews/g2-approval-v1/` | Quyết định G2/Gate bộ 1.000 và approval bindings |
| `reviews/cf5000-g2-approval-v1/` | Quyết định G2/Gate riêng bộ 5.000 |
| `reviews/p06-g2-review-v1/`, `reviews/g2-final-preparation-v1/`, `reviews/cf5000-g2-candidate-v1/` | Packets trình review lịch sử; không sửa thành approval |
| `reviews/external-cf1000-import-v1/` | Audit intake bộ 1.000 |
| `runs/p08-*-audit-v1/`, `runs/p08-attempted-evaluation-v1/` | Scripts/provenance cho audit nhãn, hits, Train coverage và Attempted; report hiện hành tra output index |
| `runs/p09-cf1000-data-lineage-audit-v1/` | Script/test đối chiếu raw → normalized → train/candidates/labels trên mẫu chẩn đoán |

Các baseline/per-user/factors P08 đã được gom về run trong `output/validation/cf1000/`; không mặc định còn bản sao tại `artifacts/`. Gói chuẩn bị Validation bộ 5.000 nằm trong `output/data-preparation/cf5000/` và cũng là nguồn cần giữ.

## Bằng chứng bảo trì gần đây

| Đường dẫn dưới `maintenance/` | Nội dung |
| --- | --- |
| `post-p08-cleanup-v1/` | Kiểm kê, checksums và mapping các file được lưu trữ/gỡ bản trùng |
| `post-crawl-layout-v1/` | Đợt tổ chức sau thu bổ sung |
| `output-layout-v2/` | Di chuyển nguyên 16 gói/15.190 file theo dataset, giữ SHA-256 |
| `hr-mrr-v1/` | TDD/regression/review khi thêm HR/MRR, không tự tạo kết quả thực nghiệm |
| `cf1000-four-methods-full-v1/` | Kiểm chứng runner và tiếp nhận run temporal full-metrics thật |
| `cf1000-random-ac-v1/` | Kiểm chứng fixture và receipt tiếp nhận run random thật |

Registry hiện hành là [artifact-relocations.json](../configs/artifact-relocations.json) cho output, [path-relocations.json](../configs/path-relocations.json) cho raw. Registry/mapping lịch sử khác vẫn được giữ; không thay toàn bộ bằng một mapping mới hoặc sửa hashes trong manifest cũ.

## Lưu trữ và tái lập lịch sử

`archive/legacy-pre-g2-v1.zip`, `archive/maintenance-pre-p09-v1.zip` và `archive/handoff-d98ce36-preserved-v1.zip` giữ các phần lịch sử theo mapping của từng đợt. Một số thư mục nguồn cũ chỉ còn là vị trí khôi phục trong archive, không phải thư mục materialized hiện tại. Tra `relocations.json` và báo cáo cleanup trước khi giải nén; không ghi đè file hiện có.

ZIP bàn giao dữ liệu gốc và bảy Parquet export lịch sử trùng đã bị xóa theo xác nhận ngày15/11; report/checksum inspection không tái tạo được toàn bộ packet đã bỏ. Không hứa mọi handoff cũ đều có thể phục hồi đầy đủ. Raw và normalized/views/freeze đang dùng không bị xóa trong đợt đó.

Queue collector cũ đã được gỡ khỏi package/tests sau khi thu xong. Source tương ứng giữ tại `archive/expansion-queue-v1.py` để kiểm provenance, không phải lệnh hiện hành. Collector từng batch `pers.data.expansion` vẫn còn.

Scripts lịch sử có thể dùng import flat, đường dẫn tuyệt đối hoặc output IDs cũ. Tái lập cần source/version, config, mappings, nguồn và môi trường đúng theo manifest, trong workspace riêng nếu cần. Không sửa artifact để làm checksums “khớp” code mới. File `run-plan.json`/`prepared.json` chỉ là bằng chứng chuẩn bị; kiểm completion marker đúng schema của từng runner trước khi diễn giải kết quả.
