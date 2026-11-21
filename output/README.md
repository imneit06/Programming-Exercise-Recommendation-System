# Kết quả và đầu ra pipeline

[← Repository](../README.md) · [Recipes](../configs/experiments/README.md) · [Dữ liệu](../data/README.md)

Cập nhật **21/11/2026**. Kết quả được tổ chức theo **protocol → dataset → run**. Mỗi run giữ nguyên report, summary, manifest và các file cần tái lập. Bộ 1.000/5.000 và temporal/random khác phạm vi; không gộp chúng như cùng cohort/task. **Test temporal chưa mở**; random Test bộ 1.000 đã chạy riêng.

Chỉ README này được theo dõi trong `output/`. Chỉ mục con, reports, factors và generated configs giữ cục bộ, nên liên kết tới chúng có thể không tồn tại trên một clone Git mới.

## Mở kết quả nào?

| Nhu cầu | Kết quả / hướng dẫn |
| --- | --- |
| Bốn phương pháp temporal bộ 1.000, full metrics | [Report Solved/Attempted](validation/cf1000/main-models/cf1000-four-methods-full-v1/report.md), [recipe](../configs/experiments/cf1000-four-methods-full-v1/README.md) |
| Random A bộ 1.000: Validation và random Test | [Report](benchmarks/random/cf1000/cf1000-random-ac-v1/report.md), [recipe](../configs/experiments/cf1000-random-ac-v1/README.md) |
| Sáu nhánh scoring bộ 1.000 | [P09 comparison](validation/cf1000/hybrid-selection/p09-validation-comparison-v1/report.md) |
| Baselines, grids, profile/band và audits bộ 1.000 | [Chỉ mục bộ 1.000](validation/cf1000/README.md) |
| Popularity/Content và BPR bộ 5.000 | [Baselines](validation/cf5000/popularity-content-v1/report.md), [BPR](validation/cf5000/bpr-v1/report.md) |
| Tách cohort gốc/bổ sung trong run 5.000 | [Report cohort](validation/cf5000/cohort-analysis-v1/report.md), [recipe](../configs/experiments/cf5000-cohort-analysis-v1/README.md) |
| Audit gộp và candidates/nhãn bộ 5.000 | [Data preparation](data-preparation/README.md) |
| HR/MRR bằng replay rankings nguồn cũ | [Dual v2 recipe](../configs/experiments/p09-main-models-dual-v2/README.md) — chưa có run hoàn tất tại output này; full-metrics mới đã có ở dòng đầu |
| Liên kết hiện hành của source/report bộ 1.000 | [Bảng tham chiếu](validation/cf1000/references.md) |

## Bố cục hiện hành

```text
output/
├── README.md
├── data-preparation/cf5000/
│   ├── cf5000-merge-audit-v1/
│   └── p06-cf5000-validation-v1/
├── validation/
│   ├── cf1000/
│   │   ├── baselines/
│   │   ├── analyses/
│   │   ├── bpr-selection/
│   │   ├── proficiency-band/
│   │   ├── hybrid-selection/
│   │   └── main-models/cf1000-four-methods-full-v1/
│   └── cf5000/
│       ├── popularity-content-v1/
│       ├── bpr-v1/
│       └── cohort-analysis-v1/
└── benchmarks/random/cf1000/cf1000-random-ac-v1/
    ├── report.md, summary.json, manifest.json
    ├── validation/
    └── test/                 # Random Test, không phải Test temporal
```

Các file export/mapping/ZIP lịch sử tại gốc output giữ nguyên; cây trên tập trung các nhóm kết quả đang dùng.

## Đọc số liệu đúng phạm vi

Run full-metrics temporal bộ 1.000 có 255 user/4.239 nhãn Solved và 267 user/4.531 nhãn Attempted. Random A có 967 user/31.569 nhãn Validation, 982 user/31.244 nhãn Test; nhãn là AC cá nhân Contest + Practice bị giữ lại. Chênh lệch metric giữa các task không chứng minh xử lý temporal sai hoặc dự đoán tương lai tốt hơn.

HR/MRR chỉ có khi report thực sự được tạo với các metric này. Bổ sung evaluator không sửa report cũ. Solved/Attempted dùng cùng rankings nhưng mẫu số khác; user không nhãn là N/A. Challenge metrics cần cùng reference estimator/band khi so sánh. SD giữa seed không phải CI theo user, không ghép các seed thành ensemble.

## Giữ nguyên gói run

Không xóa/tách factors, rankings, candidates, labels, per-user hoặc generated configs khỏi run vì các manifest và run phụ thuộc còn tham chiếu. `data-preparation/` có nhãn/candidates được freeze ghim; đó cũng là đầu vào cần giữ, không chỉ báo cáo để đọc.

Đợt chuyển layout ngày 18/11/2026 gom nguyên 16 gói, bảo toàn SHA-256 của 15.190 file. [Registry tương thích](../configs/artifact-relocations.json) ánh xạ đường dẫn cũ tới vị trí cuối; nguồn/mapping các đợt cũ ở `export-manifest.json`, `relocations.json` và `artifacts/maintenance/output-layout-v2/`. Không sửa manifest/report lịch sử để phản ánh việc di chuyển. Scripts cũ không qua resolver có thể cần workspace tái lập theo layout cũ.

Thư mục output tồn tại không đủ chứng minh thành công. Kiểm publication marker/schema của runner và checksums tương ứng; giữ partial output để điều tra. Lượt mới dùng run ID mới, không chạy lại đè kết quả đã công bố. Provenance/review/script bổ sung tra ở [artifacts](../artifacts/README.md).
