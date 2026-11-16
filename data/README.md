# Dữ liệu của dự án

**Dataset chính:** `cf1000-historical-v1` — 1.000 users, G2 đã duyệt, Gate PASS. Dữ liệu nằm cục bộ; Git chỉ theo dõi README này.

**Dữ liệu mở rộng:** `cf5000-expansion-v1` — đã thu và chuẩn hóa xong 4.000 handle mới trong 8 batch ngày 15/11/2026, cộng bộ cũ là 5.000 handle trước audit danh tính/gộp. Chưa audit/gộp hoặc duyệt dataset mở rộng; không thay dataset G2 hiện tại.

Người dùng đã chạy [recipes chuẩn hóa tám batch](../configs/datasets/cf5000-expansion-v1/README.md); đã tiếp nhận tám manifest complete tại `processed/p06-cf5000-b01-normalized-v1/` đến `p06-cf5000-b08-normalized-v1/`. Có 5.792.505 observations mới; tổng số ID duy nhất tính riêng từng batch là 2.686.759, **chưa khử trùng giữa các batch/bộ cũ**. Có 1.386 observations thiếu problem ID và bốn unsuccessful requests giữ trong provenance. [Bằng chứng tiếp nhận và giới hạn](../docs/phases/PHASE-03.md#cf5000-normalization).

Đã tiếp nhận [audit/gộp](../configs/datasets/cf5000-expansion-v1/README.md#cf5000-merge) complete/staged: 9 nguồn, 5.000 users, 3.368.187 submission IDs, không có blocker trong kiểm tra hiện có. Output `processed/p06-cf5000-merged-v1/` là **multi-source staging**, chưa phải dataset freeze/G2. Báo cáo tại `output/data-preparation/cf5000-merge-audit-v1/`. Reader đa nguồn đã được người dùng kiểm chứng và tích hợp vào temporal/labels; [lệnh dựng Train/Validation](../configs/datasets/cf5000-expansion-v1/README.md#cf5000-temporal-validation) đã chuẩn bị, chưa chạy thật.

## Bắt đầu ở đâu?

| Bạn cần | Mở đường dẫn này |
| --- | --- |
| Xem dataset nào đã được khóa và các nguồn liên quan | [frozen/cf1000-historical-v1/manifest.json](frozen/cf1000-historical-v1/manifest.json) |
| Làm profiles và mô hình cho Validation | [splits/p06-g2-train-asof-v1/](splits/p06-g2-train-asof-v1/) — lịch sử trước 01/05/2025 |
| Tra dữ liệu đã normalize để audit/xử lý dữ liệu | [processed/p06-external1000-normalized-v1/](processed/p06-external1000-normalized-v1/) — chứa cả lịch sử sau cutoff, không cấp trực tiếp cho trainer |
| Xem raw mở rộng và trạng thái hoàn tất | [Báo cáo queue cuối](raw/cf5000-expansion-v1/queue-summary-f2b4257d105d418c916a7f9637b14efc.json) — 4.000 complete, không partial/chưa xử lý |
| Tra kế hoạch chọn cohort mở rộng | `collection-plans/cf5000-expansion-v1/` — private plan và manifest; không đưa handles vào Git |

Các run chính phải dùng feature loader/guarded runner qua [config Validation](../configs/g2/validation_run.yaml), không tự đọc toàn bộ normalized history để tạo feature. Candidates và nhãn Validation nằm ở `artifacts/runs/p06-g2-validation-practice-v1/`.

`frozen/` là **bản ghim metadata và checksum**, không chứa bản sao toàn bộ dataset. Vì vậy vẫn cần các file nguồn mà manifest tham chiếu.

## Vai trò các thư mục

```text
data/
├── collection-plans/   # Kế hoạch cohort bổ sung, private và ghim nguồn/config
├── raw/                # cf1000-handoff-v1 và 8 batch cf5000-expansion-v1
├── frozen/             # Bản khóa chính thức; bắt đầu đọc từ đây
├── splits/             # Views lịch sử trước cutoff cho pipeline
├── processed/          # Snapshot Parquet đã normalize, phục vụ dựng views/audit
├── protocol-drafts/    # Cohort/policy nguồn đã được G2 duyệt và ghim checksum
└── archive/            # Dữ liệu lịch sử đã nén, không dùng train hiện tại
```

| Phần hỗ trợ | Nội dung và lý do giữ |
| --- | --- |
| `splits/p06-g2-test-cutoff-asof-v1/` | Lịch sử trước 01/07/2025; **không phải nhãn Test**. Nhãn Test chỉ được xây/audit sau G3/P10 |
| `raw/cf1000-handoff-v1/` | Vị trí vật lý hiện tại của raw 1.000 users và provenance; đã chuyển nguyên thư mục, giữ cấu trúc/bytes gốc |
| [configs/path-relocations.json](../configs/path-relocations.json) | Ánh xạ đường dẫn raw cũ sang vị trí mới khi bộ đọc dữ liệu gặp tham chiếu cũ; không cần thư mục `external/` hoặc junction |
| `protocol-drafts/g2-v1/` | Hai file cohort/policy đã duyệt. Tên thư mục là lịch sử; nguồn này vẫn được recipe/frozen manifest ghim, nên không xóa dù đã có bản sao trong frozen |
| `archive/legacy-pre-g2-v1.zip` | Raw/splits/processed cũ của smoke, pilot và đợt thu gián đoạn; giữ để tái lập bằng chứng lịch sử |
| `raw/cf5000-expansion-v1/` | Tám batch đã complete, responses/checkpoints/manifests và log/summary queue. Summary stopped cũ là lịch sử dừng/resume, không phải lỗi còn tồn tại trong lần hoàn tất |
| `collection-plans/cf5000-expansion-v1/` | Cohort đã chọn và nguồn/config/code hashes; giữ cùng raw để audit trước khi tích hợp |

## Những gì đã dọn

- Các bộ dữ liệu smoke/pilot/phát triển cũ đã nén vào archive lossless; không còn các bản giải nén dư.
- Các export Parquet/code bàn giao trùng, không dùng làm đầu vào hiện hành, từng được gỡ sau khi xác minh bytes trong ZIP nguồn. Ngày 15/11/2026 người dùng xác nhận bỏ luôn ZIP và export lịch sử; không còn cam kết khôi phục gói bàn giao gốc đầy đủ.
- Ba file đóng gói/upload dư (`READY_TO_UPLOAD.json`, `README.txt`, `cf-observed-1000-v1.zip.sha256`) đã gỡ khỏi bản giải nén sau khi đối chiếu bản gốc trong ZIP. Chi tiết và mapping khôi phục tại `artifacts/maintenance/data-cleanup-post-g2-v1/` (chỉ có trên máy công bố gốc, không nằm trong gói bàn giao).

Raw, processed, hai views tại cutoff, cohort/policy và frozen bundle được giữ nguyên bytes/checksums. Ngày 15/11/2026 đã chuyển 5.153 file / 92.061.807 bytes sang `raw/cf1000-handoff-v1/`; sau đó người dùng yêu cầu bỏ hẳn `external/`, nên junction và thư mục rỗng đã xóa bằng thao tác không đệ quy. Bộ đọc hiện tại dùng `configs/path-relocations.json` để phân giải tham chiếu cũ; config/manifest đã ghim không sửa. `check-run-inputs` sau khi xóa vẫn xác nhận context `ef434367…`, 1.000 user, không nạp model/nhãn. Khi chép dữ liệu sang máy khác, giữ layout raw mới cùng mapping này; code phiên bản cũ chưa có resolver cần layout tương ứng lúc công bố.

**Đã xóa theo xác nhận người dùng ngày 15/11/2026:** ZIP bàn giao `drive-download-20261105T091505Z-1-001.zip` (304.961.798 bytes, ~290,83 MiB), gồm cả bảy Parquet export lịch sử chỉ còn trong ZIP. Không giải nén hoặc tạo bản lưu mới. Thư mục `external/archives/` trống đã gỡ; raw tại `raw/cf1000-handoff-v1/`, snapshots đang dùng và provenance còn giữ không bị xóa. `check-run-inputs` sau khi xóa vẫn pass, context 1.000 user không đổi.

## Khôi phục và tái lập

Tra [archive/relocations.json](archive/relocations.json), [mapping config](../configs/archive/relocations.json) và [artifact index](../artifacts/README.md) trước khi khôi phục run cũ. Dùng đúng source/config/layout đã ghim, kiểm tra checksum và không ghi đè file hiện có. Các mapping/manifests lịch sử vẫn ghi ZIP nguồn tại thời điểm công bố; ZIP đó đã được người dùng cho xóa nên không còn là nguồn khôi phục. `checksums.sha256` của handoff giữ như provenance, không coi toàn bộ gói gốc còn materialized hoặc có thể khôi phục byte-identical từ dữ liệu hiện tại.

Bằng chứng tổ chức dữ liệu trước đây ở `artifacts/maintenance/config-data-layout-v1/`; quyết định khóa dataset tại [G2 đã phê duyệt](../docs/phases/PHASE-03.md#g2-approved).
