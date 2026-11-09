# Dữ liệu hiện hành và dữ liệu lưu trữ

[← Repository](../README.md) · [Configs](../configs/README.md) · [Bằng chứng](../artifacts/README.md)

Chỉ README này vào Git. ZIP, raw, Parquet, mappings và manifests dữ liệu tiếp tục được giữ cục bộ. Ngày 09/11 đã dọn layout bằng archive lossless; không thay bytes của dữ liệu hiện hành hoặc nội dung manifest đã công bố.

## 1. Cấu trúc

```text
data/
├── external/
│   ├── archives/                 # ZIP nguồn đầy đủ, nguyên SHA-256
│   └── cf1000-handoff-v1/         # Raw đã materialize + provenance gốc
├── processed/
│   └── p06-external1000-normalized-v1/
├── splits/
│   ├── p06-g2-train-asof-v1/
│   └── p06-g2-test-cutoff-asof-v1/
└── archive/
    ├── legacy-pre-g2-v1.zip      # 531 file lịch sử, lossless
    ├── legacy-pre-g2-v1.manifest.json
    └── relocations.json          # Mapping và hướng dẫn khôi phục
```

`raw/<run_id>/` vẫn là output collector cho các đợt thu mới được duyệt; hiện các run raw cũ đã nằm trong archive nên không giữ thư mục raw rỗng. `frozen/<freeze_id>/` chỉ được tạo sau phê duyệt Gate/G2 hợp lệ; dataset thật chưa freeze.

`protocol-drafts/g2-v1/` chứa `cohort.json` và `study-policy.json` đưa ra review G2 cuối. Đây là metadata dự thảo, không phải frozen dataset hoặc quyết định đã duyệt; internal user IDs vẫn giữ cục bộ. Xem [gói review](../docs/phases/PHASE-03.md#final-g2-review).

## 2. Nguồn đang dùng cho G2

| Vai trò | Đường dẫn dưới `data/` |
| --- | --- |
| ZIP gốc đầy đủ | `external/archives/drive-download-20261105T091505Z-1-001.zip` |
| Raw 1.000 users | `external/cf1000-handoff-v1/cf-observed-1000-v1/raw/` |
| Trạng thái materialize của handoff | `external/cf1000-handoff-v1/materialization.json` |
| Snapshot normalize | `processed/p06-external1000-normalized-v1/manifest.json` |
| As-of Train 01/05/2025 | `splits/p06-g2-train-asof-v1/manifest.json` |
| As-of cutoff Test 01/07/2025 | `splits/p06-g2-test-cutoff-asof-v1/manifest.json`, không có nhãn Test |

Các đường dẫn raw/normalize/hai views G2 đang được pipeline sử dụng được giữ nguyên. 7.173 tham chiếu/checksum đã được đối chiếu trước khi dọn; không có file hiện hành nào thuộc phần bị loại khỏi materialization.

## 3. Phần đã chuyển sang lưu trữ

- 12 thư mục smoke/pilot/equivalence, as-of phát triển cũ và raw 300 gián đoạn đã đóng gói vào `archive/legacy-pre-g2-v1.zip`: **531 files**, khoảng **65,91 MiB**. SHA-256 từng member và CRC được kiểm tra trước khi xóa các bản giải nén. Manifests/checkpoints giữ nguyên bytes trong ZIP.
- ZIP nguồn người dùng cung cấp được chuyển từ gốc `data/` vào `external/archives/`, giữ nguyên SHA-256 `3d71d4265a06a7de5ef556ee239eeb6e26e97ed425b67a88ae03411f80e23066`.
- Đã xóa **38 bản sao giải nén**, tổng khoảng **331,12 MiB**, thuộc `processed/` và `code/` của handoff. Đây là observed export/code gốc không dùng làm đầu vào hiện hành; từng file khớp chính xác member còn giữ trong ZIP nguồn. Raw của handoff được giữ nguyên.

Handoff hiện là **raw đã materialize, có ZIP đầy đủ để khôi phục**, không phải bản giải nén đầy đủ mọi file ban đầu. Muốn kiểm tra toàn bộ `checksums.sha256` gốc của handoff cần khôi phục các members bị gỡ trước; không tuyên bố checksum đầy đủ vẫn PASS trên materialization thiếu exports/code.

## 4. Khôi phục hoặc tái lập lịch sử

Đọc `archive/relocations.json` và manifest ZIP trước. Khôi phục member lịch sử dưới gốc `data/` theo tên `raw/...`, `processed/...`, `splits/...`, kiểm tra SHA-256 và không ghi đè file đã tồn tại. Khôi phục config cũ theo [mapping config](../configs/archive/relocations.json), dùng source/version đã ghim nếu verifier dùng import cũ.

Manifests cũ chứa đường dẫn tại thời điểm công bố, có thể cần khôi phục layout gốc trước khi chạy verifier lịch sử; relocation index không tự sửa hoặc redirect chúng. Bằng chứng đầy đủ của đợt dọn ở `artifacts/maintenance/config-data-layout-v1/`. Không tạo lại nhãn, suy Gate PASS hoặc chạy lại mô hình từ thao tác lưu trữ.
