# Dữ liệu của dự án

**Dataset chính:** `cf1000-historical-v1` — 1.000 users, G2 đã duyệt, Gate PASS. Dữ liệu nằm cục bộ; Git chỉ theo dõi README này.

**Raw bổ sung:** `cf5000-expansion-v1` — đã thu xong 4.000 handle mới trong 8 batch ngày 15/11/2026, cộng bộ cũ là 5.000 handle raw. Chưa normalize/audit hoặc duyệt dataset mở rộng; không thay dataset G2 hiện tại.

Đã chuẩn bị [recipes chuẩn hóa tám batch](../configs/datasets/cf5000-expansion-v1/README.md); chưa chạy trên dữ liệu thật. Output dự kiến là `processed/p06-cf5000-b01-normalized-v1/` đến `p06-cf5000-b08-normalized-v1/`, giữ riêng bộ cũ trước audit/gộp.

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
├── raw/                # Raw mới: 8 batch cf5000-expansion-v1, checkpoint và queue log
├── frozen/             # Bản khóa chính thức; bắt đầu đọc từ đây
├── splits/             # Views lịch sử trước cutoff cho pipeline
├── processed/          # Snapshot Parquet đã normalize, phục vụ dựng views/audit
├── external/           # Raw và ZIP nguồn để kiểm chứng/tái lập
├── protocol-drafts/    # Cohort/policy nguồn đã được G2 duyệt và ghim checksum
└── archive/            # Dữ liệu lịch sử đã nén, không dùng train hiện tại
```

| Phần hỗ trợ | Nội dung và lý do giữ |
| --- | --- |
| `splits/p06-g2-test-cutoff-asof-v1/` | Lịch sử trước 01/07/2025; **không phải nhãn Test**. Nhãn Test chỉ được xây/audit sau G3/P10 |
| `external/cf1000-handoff-v1/` | Raw 1.000 users và provenance; được snapshot/frozen manifest tham chiếu |
| `external/archives/drive-download-20261105T091505Z-1-001.zip` | ZIP bàn giao gốc; chứa đủ bytes để khôi phục các bản giải nén đã gỡ |
| `protocol-drafts/g2-v1/` | Hai file cohort/policy đã duyệt. Tên thư mục là lịch sử; nguồn này vẫn được recipe/frozen manifest ghim, nên không xóa dù đã có bản sao trong frozen |
| `archive/legacy-pre-g2-v1.zip` | Raw/splits/processed cũ của smoke, pilot và đợt thu gián đoạn; giữ để tái lập bằng chứng lịch sử |
| `raw/cf5000-expansion-v1/` | Tám batch đã complete, responses/checkpoints/manifests và log/summary queue. Summary stopped cũ là lịch sử dừng/resume, không phải lỗi còn tồn tại trong lần hoàn tất |
| `collection-plans/cf5000-expansion-v1/` | Cohort đã chọn và nguồn/config/code hashes; giữ cùng raw để audit trước khi tích hợp |

## Những gì đã dọn

- Các bộ dữ liệu smoke/pilot/phát triển cũ đã nén vào archive lossless; không còn các bản giải nén dư.
- Các export Parquet/code bàn giao trùng, không dùng làm đầu vào hiện hành, đã gỡ sau khi xác minh còn đủ bytes trong ZIP nguồn.
- Ba file đóng gói/upload dư (`READY_TO_UPLOAD.json`, `README.txt`, `cf-observed-1000-v1.zip.sha256`) đã gỡ khỏi bản giải nén sau khi đối chiếu bản gốc trong ZIP. Chi tiết và mapping khôi phục tại `artifacts/maintenance/data-cleanup-post-g2-v1/` (chỉ có trên máy công bố gốc, không nằm trong gói bàn giao).

Raw, processed, hai views tại cutoff, cohort/policy và frozen bundle được giữ nguyên bytes/checksums. Không gộp hoặc chuyển các đường dẫn đã ghim vì sẽ làm mất liên kết của protocol đã khóa.

## Khôi phục và tái lập

Tra [archive/relocations.json](archive/relocations.json), [mapping config](../configs/archive/relocations.json) và [artifact index](../artifacts/README.md) trước khi khôi phục run cũ. Dùng đúng source/config/layout đã ghim, kiểm tra checksum và không ghi đè file hiện có. Muốn đối chiếu toàn bộ `checksums.sha256` của handoff gốc phải khôi phục các members đã gỡ từ ZIP trước.

Bằng chứng tổ chức dữ liệu trước đây ở `artifacts/maintenance/config-data-layout-v1/`; quyết định khóa dataset tại [G2 đã phê duyệt](../docs/phases/PHASE-03.md#g2-approved).
