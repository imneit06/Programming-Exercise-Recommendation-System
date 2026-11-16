# Cấu hình theo phạm vi sử dụng

[← Repository](../README.md) · [Dữ liệu](../data/README.md) · [P06](../docs/phases/PHASE-03.md)

## Tìm cấu hình theo công việc

| Công việc | Hướng dẫn |
| --- | --- |
| Thu bổ sung, checkpoint và queue | [Thu thập dữ liệu](collection/README.md) — đã hoàn thành 8 batch, không cần chạy lại |
| Chuẩn hóa 4.000 handle raw mới | [Tám config normalize](datasets/cf5000-expansion-v1/README.md) — bước xử lý đầu tiên; chưa tạo dataset G2 mới |
| Audit/gộp 9 snapshot | [Merge staging](datasets/cf5000-expansion-v1/README.md#cf5000-merge) — đã chuẩn bị, chặn công bố khi có xung đột |
| Baselines, BPR, Proficiency/band, Hybrid và ablation | [Thực nghiệm Validation](experiments/README.md) — trên dataset 1.000 user đã khóa |
| Dữ liệu và protocol G2 | Bảng cấu hình bên dưới |
| Xem kết quả đã chạy | [Output](../output/README.md) |

Hướng dẫn được tách theo công việc ngày 15/11/2026; YAML, run IDs và đường dẫn module giữ nguyên vì đã được manifest ghim. Các lệnh trong hướng dẫn mô tả cách chạy/tái lập; không chạy lại vào output đã tồn tại.

[path-relocations.json](path-relocations.json) là mapping layout dữ liệu: bộ đọc hiện tại chuyển tham chiếu thiếu dưới `data/external/cf1000-handoff-v1` sang `data/raw/cf1000-handoff-v1`. Thư mục `external/` đã xóa; không cần junction. Registry chỉ cho prefix dữ liệu trong workspace, không hỗ trợ chaining và không thay kiểm tra checksum. Các recipes thu thập cũ đã complete vẫn là bằng chứng lịch sử; không dùng chúng để crawl lại hoặc tự đổi config/hash của private plan.

## 1. Cấu trúc hiện tại

```text
configs/
├── protocol.yaml             # Protocol chính, locked/PASS sau G2
├── profiles.yaml             # Template hồ sơ; cấu hình từng run ở experiments/
├── experiments.yaml          # Template thực nghiệm, chưa phải config G3 đã khóa
├── collection/               # Hướng dẫn và config thu raw bổ sung
│   ├── README.md
│   └── cf5000-expansion-v1/
├── experiments/              # Hướng dẫn và recipes P08/P09 theo run ID
│   ├── README.md
│   ├── p08-baselines-v1/
│   ├── p08-bpr-diagnostics-v1/
│   ├── p09-bpr-grid-v1/
│   ├── p09-proficiency-band-v1/
│   └── p09-hybrid-grid-v1/
├── datasets/
│   └── external1000.yaml      # Normalize nguồn 1.000 users
├── g2/
│   ├── protocol.yaml          # Phương án review, draft/PENDING
│   ├── protocol_candidate.yaml # Bản đưa ra review G2 cuối, draft/PENDING
│   ├── freeze_inputs.yaml     # Recipe đã duyệt, đã dùng freeze cf1000-historical-v1
│   ├── validation_run.yaml    # Run config Validation đã ghim frozen manifest
│   ├── train_as_of.yaml       # Lịch sử trước 01/05/2025
│   ├── test_cutoff_asof.yaml  # Lịch sử trước 01/07; không là nhãn Test
│   ├── validation.yaml        # Nhãn Validation tháng 5–6
│   └── analysis.yaml          # Recipe EDA ở layout mới, chưa chạy
├── templates/
│   └── freeze_data.yaml       # Template chưa điền/phê duyệt
└── archive/
    ├── smoke/                # 5 config smoke cũ
    ├── pilot50/              # 5 config pilot 50 cũ
    ├── external1000/         # 3 config phát triển 01/01–01/07/2025
    ├── collection300/        # Đợt thu gián đoạn, không tự resume
    ├── g2/                   # Recipe EDA G2 gốc trước di chuyển
    └── relocations.json      # Đường dẫn cũ → mới và SHA-256
```

## 2. Cấu hình dữ liệu và protocol

| File | Vai trò |
| --- | --- |
| [protocol.yaml](protocol.yaml) | Protocol chính đã khóa tại G2 ngày 09/11/2026, Gate PASS; tham chiếu review records thật |
| [datasets/external1000.yaml](datasets/external1000.yaml) | Ghim raw/metadata và snapshot normalize đã dùng; output đã tồn tại nên không ghi đè khi chạy lại |
| [g2/protocol.yaml](g2/protocol.yaml) | Cutoffs/ngưỡng đã đồng ý để kiểm chứng; chưa phải phê duyệt G2 cuối |
| [g2/protocol_candidate.yaml](g2/protocol_candidate.yaml) | Bản cụ thể đưa ra review G2 cuối, version dự kiến và review paths; vẫn draft/PENDING |
| [g2/freeze_inputs.yaml](g2/freeze_inputs.yaml) | Recipe đã duyệt, đã dùng freeze bộ 1.000 users; không chạy lại cùng freeze ID |
| [g2/validation_run.yaml](g2/validation_run.yaml) | Config feature-only đã ghim hash frozen manifest thật; dùng cho các run Validation P08/P09; Test chưa mở |
| [g2/train_as_of.yaml](g2/train_as_of.yaml), [g2/test_cutoff_asof.yaml](g2/test_cutoff_asof.yaml) | Hai views G2 hiện có; không tạo nhãn Test |
| [g2/validation.yaml](g2/validation.yaml) | Candidates/labels Validation đã công bố, không mở Test |
| [g2/analysis.yaml](g2/analysis.yaml) | Bản thao tác theo layout mới: trỏ protocol mới và dùng run ID mới `p06-g2-validation-eda-layout-v1`; **chưa chạy**, không thay báo cáo G2 cũ |
| [templates/freeze_data.yaml](templates/freeze_data.yaml) | Template có placeholder; chỉ dùng sau khi chuẩn bị inputs/review đúng [hợp đồng freeze](../docs/phases/PHASE-03.md#freeze-data) |

Đường dẫn tương đối bên trong YAML nằm ở bất kỳ thư mục con nào của `configs/` đều tính từ **gốc repository**; manifest do pipeline ghi ra từ 10/11/2026 cũng dùng đường dẫn tương đối với gốc này ([Architecture §5](../docs/ARCHITECTURE.md#portable-paths)). Các YAML đã ghim checksum ở dạng CRLF; `.gitattributes` giữ `eol=crlf` cho `configs/**/*.yaml`, không lưu lại chúng sang LF. Config độc lập ngoài `configs/` tiếp tục theo cách xử lý fixture trước đây; collector giữ fallback cũ. Không thêm đường dẫn ngầm phụ thuộc thư mục đang chạy.

## 3. Config lịch sử và khả năng tái lập

Khi tổ chức thư mục, 22 YAML gốc được giữ nguyên bytes: `protocol.yaml` ở gốc và các file tại vị trí mới/`archive`. Chỉ bản EDA thao tác mới là file dẫn xuất; bản EDA gốc giữ riêng ở [archive/g2/analysis_g2_validation.yaml](archive/g2/analysis_g2_validation.yaml). [relocations.json](archive/relocations.json) ghi mapping và checksum, không phải cơ chế tự đổi đường dẫn lúc chạy.

CLI **từ chối chạy config trong `configs/archive/`** để tránh tạo lại run cũ khi dữ liệu đã được lưu trữ. Các config này vẫn đọc được để review. Nếu cần tái lập lịch sử, khôi phục dữ liệu và đường dẫn gốc từ archive, dùng đúng source/version đã ghim và chuẩn bị config theo phạm vi được duyệt. Không sửa manifest cũ để khớp layout mới.

Các recipes hiện hành đã ghim output IDs. Muốn chạy lại cần ID/output mới và review phù hợp; không hiểu việc tổ chức thư mục là cho phép crawl, mở Test hoặc Gate PASS. Không có config nhãn Test trong nhóm G2.

Sau phê duyệt G2 ngày 09/11, `protocol.yaml` chính được cập nhật có chủ đích thành locked/PASS; bản trước phê duyệt lưu tại `artifacts/reviews/g2-approval-v1/protocol-before.yaml`. Các draft/candidate và manifests lịch sử không bị sửa.

## Liên kết cũ

Giữ các anchor đã được tài liệu và review tham chiếu; hướng dẫn đầy đủ nằm tại các trang con.

<a id="cf5000-expansion"></a>

[Thu bổ sung lên tổng 5.000 user](collection/README.md#cf5000-expansion).

<a id="cf5000-queue"></a>

[Queue đã ngừng sử dụng và bằng chứng lịch sử](collection/README.md#cf5000-queue).

<a id="bpr-selection"></a>

[Chọn tham số BPR](experiments/README.md#bpr-selection).

<a id="bpr-diagnostics"></a>

[Chẩn đoán và tái lập BPR](experiments/README.md#bpr-diagnostics).

<a id="proficiency-band"></a>

[Phân tích Proficiency và challenge band](experiments/README.md#proficiency-band).

<a id="hybrid-grid"></a>

[Hybrid và ablation](experiments/README.md#hybrid-grid).
