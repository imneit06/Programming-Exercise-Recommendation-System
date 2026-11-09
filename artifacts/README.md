# Kết quả, review và bằng chứng cục bộ

[← Repository](../README.md) · [Dữ liệu](../data/README.md) · [P06/G2](../docs/phases/PHASE-03.md#g2-verification)

Chỉ README này được đưa vào Git. Các gói bên dưới giữ cục bộ; không phải cache có thể xóa hàng loạt. Đợt tổ chức ngày 09/11 bảo toàn toàn bộ báo cáo/manifest và chỉ gỡ các bản dữ liệu trùng có nguồn khôi phục đã xác minh.

## 1. Cấu trúc

```text
artifacts/
├── runs/                       # Kết quả G2 hiện hành + nguồn metadata giữ nguyên vị trí
├── reviews/                    # Gói review G2 và audit intake dữ liệu
├── maintenance/                # Snapshot source, kiểm chứng triển khai và các đợt tổ chức file
├── archive/
│   ├── legacy-pre-g2-v1.zip
│   └── legacy-pre-g2-v1.manifest.json
└── relocations.json            # Đường dẫn cũ → mới/archive; không tự redirect lúc chạy
```

**Gói bàn giao `pers-g2-d98ce36-v1`** chỉ chứa `runs/` và `reviews/`; `maintenance/`, `archive/` và `relocations.json` không được chép và chỉ có trên máy công bố gốc. Các đường dẫn tới chúng trong tài liệu là bằng chứng lịch sử, không cần cho luồng Validation hiện hành.

## 2. Đang dùng

| Đường dẫn dưới `artifacts/` | Vai trò |
| --- | --- |
| `runs/p06-g2-validation-practice-v1/` | Candidates tại 01/05 và nhãn Validation tháng 5–6; giữ nguyên đường dẫn/bytes để pipeline tiếp tục đọc |
| `runs/p06-g2-validation-eda-v1/` | EDA Validation đã công bố; không phải kết quả mô hình |
| `runs/p06-g2-test-cutoff-candidates-v1/` | Số đếm/hash candidates trước cutoff 01/07; không có nhãn Test |
| `runs/p02-temporal-evidence-02/` | Snapshot Wayback 16/11/2024 cùng bằng chứng; giữ nguyên vì normalization/raw provenance đã ghim đường dẫn |
| `runs/p06-metadata-evidence-v1/` | Hai snapshot 28/04 và 20/06/2025, CDX/audit; giữ nguyên vì pipeline đang tham chiếu |
| `reviews/p06-g2-review-v1/` | Review packet, kiểm tra ngưỡng và điều kiện còn thiếu; chưa phải phê duyệt G2 cuối |
| `reviews/g2-approval-v1/` | Quyết định G2/Gate thật, scope/giới hạn, protocol trước duyệt và bằng chứng freeze/input check |
| `reviews/g2-final-preparation-v1/` | Đề xuất cohort/policy/cutoffs/ngưỡng cụ thể để duyệt G2 cuối; REVIEW_REQUIRED/PENDING, không phải approval |
| `reviews/p06-g2-review-v1.final-verification.json` | Kiểm tra bổ sung được công bố riêng, không sửa packet gốc |
| `reviews/external-cf1000-import-v1/` | Audit intake/raw và đối chiếu pilot của bộ 1.000 users |

Một số checkout có thêm `runs/p01-foundation/`, `runs/p02-smoke-02/`, `runs/p02-smoke-audit-01/`, `runs/p02-temporal-evidence-01/`: bằng chứng Phase 1–2 được tham chiếu từ [PHASE-01](../docs/phases/PHASE-01.md) và [PHASE-02](../docs/phases/PHASE-02.md), không cấp dữ liệu cho pipeline hiện hành và không có trong gói bàn giao.

Sau phê duyệt người dùng ngày 09/11, G2 đã duyệt và Gate **PASS** cho protocol/dataset được khóa; các packets PENDING cũ giữ nguyên như lịch sử. Việc chuyển vị trí hoặc lưu trữ file không chốt protocol, không freeze dataset thật và không cho phép mở nhãn Test hoặc main experiments.

## 3. Bằng chứng bảo trì

| Đường dẫn dưới `maintenance/` | Nội dung |
| --- | --- |
| `source-layout-before-v1/` | Source/config/tests và lockfile trước khi nhóm package; dùng khi cần import/source hashes cũ |
| `source-layout-after-v1/` | Đối chiếu logic/import/tests sau nhóm source |
| `p06-freeze-data-implementation-v1/` | Kiểm chứng triển khai bước 1 và protocol thật còn PENDING bị chặn |
| `p06-consumer-guards-v1/` | Fixtures, regression tests, review và kiểm tra main run thật bị chặn; không chứa kết quả mô hình |
| `config-data-layout-v1/` | Source trước thay đổi, mapping config/data, checksum archive và các bản sao đã gỡ |
| `artifact-layout-v1/` | Kiểm kê gốc, kế hoạch phân loại, checksum, đối chiếu sau di chuyển và review đợt tổ chức artifacts |
| `data-cleanup-post-g2-v1/` | Kiểm kê sau freeze, nguồn khôi phục và kiểm chứng gỡ ba file đóng gói/upload trùng; không xóa nguồn dữ liệu đã ghim |

Đây là bằng chứng lịch sử, không mặc định là script có thể chạy lại ngay. Verifier có thể có output ID cố định hoặc import/layout cũ; xem phạm vi và source version trước khi chạy.

## 4. Đã lưu trữ và phần đã xóa bản sao

- **2.354 files** từ 21 thư mục lịch sử nằm lossless trong `archive/legacy-pre-g2-v1.zip`, khoảng **55,29 MiB**. Bao gồm smoke/pilot, các lần công bố cũ, development Jan–Jul, sự cố thu 300, đối chiếu equivalence và metadata inspection. Kiểm tra từng SHA-256/CRC trước khi xóa các bản materialized.
- **7 Parquet copies** trong gói inspection, khoảng **330,71 MiB**, đã xóa bản trùng. Từng file khớp chính xác member còn giữ trong `data/external/archives/drive-download-20261105T091505Z-1-001.zip`. Report/script/checksum inspection vẫn nằm trong archive lịch sử; muốn khôi phục packet inspection đầy đủ cần thêm bảy members từ ZIP nguồn, không chỉ giải nén archive artifacts.
- Các source snapshots, reports, manifests và bản ghi review không bị sửa nội dung. Toàn bộ **4.549 files gốc** được đối chiếu vào đúng một nhóm: 2.030 giữ tại chỗ, 158 chuyển nhóm, 2.354 trong archive và 7 bản trùng khôi phục từ ZIP nguồn.

## 5. Tái lập lịch sử

Đọc `relocations.json` và manifest archive để tra đường dẫn/SHA-256 cũ. Khôi phục các members dưới gốc `artifacts/` đúng tên `runs/...`, không ghi đè file đang tồn tại. Review/maintenance packets chỉ đổi prefix nên có thể cần khôi phục prefix cũ trước khi chạy script có đường dẫn tuyệt đối đã ghim. Báo cáo và manifest vẫn mô tả thời điểm công bố, không được sửa để giả vờ layout chưa thay đổi.

Verifier dùng tên import flat như `pers.datasets` cần source đã ghim tại `maintenance/source-layout-before-v1/src` qua `PYTHONPATH` của process kiểm chứng riêng. Các config/data cũ có thể còn cần khôi phục theo `configs/archive/relocations.json` và `data/archive/relocations.json`. Đây là thao tác chuẩn bị tái lập, không phải phê duyệt chạy lại thí nghiệm hoặc nhãn Test.

Các tài liệu/source ở checkout có thể thay đổi sau một run. Hash trong manifest là phiên bản tại lúc công bố; đối chiếu bản snapshot tương ứng thay vì yêu cầu mọi tài liệu hiện tại giữ nguyên. Tiến độ nghiên cứu theo [PLAN](../docs/PLAN.md), không suy từ tên hoặc vị trí thư mục.
