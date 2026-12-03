# Chỉ mục cấu hình

[← Repository](../README.md) · [Dữ liệu](../data/README.md) · [Thực nghiệm](experiments/README.md)

Chọn config theo **dataset, protocol và run**. Hai bộ đã freeze riêng, khóa G3 và hoàn tất Temporal v2 Test. [Các báo cáo đang dùng](../output/README.md#báo-cáo-đang-dùng)

## Cấu trúc thư mục

| Thư mục | Trách nhiệm |
| --- | --- |
| [collection/](collection/README.md) | Thu thập từ API, chia batch và resume; đầu ra raw |
| [preparation/](preparation/README.md) | Normalize, merge, dựng views/candidates/labels từ dữ liệu đã thu; chia theo dataset và recipe |
| [protocols/](protocols/README.md) | Protocol theo phiên bản, freeze inputs, context Validation, khóa G3 và recipe Test |
| [experiments/](experiments/README.md) | Recipe theo `dataset/temporal/` hoặc `dataset/random-ac/`; giữ nguyên tên recipe/version |
| [templates/](templates/README.md) | Mẫu cấu hình; không phải cấu hình đã khóa hoặc được phép chạy ngay |
| [demo/](demo/cf5000-demo-v1.yaml) | Config đóng gói bundle demo cục bộ (`package-demo`); ghim checksum nguồn; bundle `cf5000-demo-v1` đã được người dùng đóng gói và chạy demo (xem [Phase 7](../docs/superpowers/plans/phases/phase07-api-and-demo.md)) |
| [archive/](archive/) | Lịch sử smoke/pilot; không chạy trực tiếp |

`collection/` gọi nguồn để thu dữ liệu; `preparation/` xử lý dữ liệu đã có. Dữ liệu và kết quả thực tế nằm trong `data/`, `output/`, `artifacts/`.

## Chọn đúng nhóm

| Công việc | Hướng dẫn / config | Trạng thái |
| --- | --- | --- |
| Thu 4.000 user bổ sung | [Collection](collection/README.md) | 8 batch đã hoàn tất; không crawl lại |
| Normalize, gộp, dựng views/nhãn bộ 5.000 | [Data preparation](preparation/cf5000/expansion-v1/README.md) | Đã hoàn tất; các lệnh là lịch sử tái lập |
| Protocol Temporal v2 bộ 1.000 | [Protocol](protocols/cf1000-historical-v2/protocol.yaml) · [Khóa G3](protocols/cf1000-historical-v2/g3-test-lock.yaml) | Validation, Test và đối chiếu tái lập đã có kết quả |
| Protocol Temporal v2 bộ 5.000 | [Protocol](protocols/cf5000-historical-v2/protocol.yaml) · [Khóa G3](protocols/cf5000-historical-v2/g3-test-lock.yaml) | Validation và Test đã có kết quả |
| Baselines, grid, ablation, full metrics và random | [Experiments](experiments/README.md) | Tra trạng thái từng recipe |
| Báo cáo, provenance và kết quả | [Output](../output/README.md), [artifacts](../artifacts/README.md) | Giữ cục bộ; không đi kèm clone |

## Cấu hình dữ liệu và G2

| File / nhóm | Vai trò |
| --- | --- |
| [cf1000/external1000-v1](preparation/cf1000/external1000-v1/README.md) | Normalize, hai views và candidates/nhãn Validation bộ 1.000 |
| [cf5000/expansion-v1](preparation/cf5000/expansion-v1/README.md) | Tám batch normalize, merge, temporal views và Validation hai relevance |
| [cf1000 freeze-inputs.yaml](protocols/cf1000-historical-v1/freeze-inputs.yaml) | Recipe freeze bộ 1.000 đã dùng, không chạy lại cùng ID |
| [cf5000-historical-v1](protocols/cf5000-historical-v1/README.md) | Protocol, freeze recipe và Validation feature config riêng bộ 5.000 |
| [Draft G2](protocols/cf1000-historical-v1/development/protocol.yaml), [candidate](protocols/cf1000-historical-v1/development/protocol_candidate.yaml) | Bản cũ trước phê duyệt; trạng thái PENDING trong file là lịch sử, không phải protocol đang chạy |
| [G2 analysis](experiments/cf1000/temporal/g2-analysis-v1/analysis.yaml) | Recipe EDA; không thay báo cáo G2 gốc, chưa có bằng chứng chạy recipe này |
| [templates/freeze_data.yaml](templates/freeze_data.yaml), [profiles.yaml](templates/profiles.yaml), [experiments.yaml](templates/experiments.yaml) | Templates; không phải cấu hình cuối đã khóa G3 |

`check-run-inputs` kiểm context feature. Recipe audit và chấm Test theo khóa G3 nằm trong thư mục protocol v2 của từng bộ.

## Đường dẫn, checksum và chạy lại

- Đường dẫn tương đối trong YAML dưới `configs/` được tính từ **gốc repository**, không phải thư mục YAML. Chạy lệnh PowerShell từ gốc repo.
- Giữ nguyên bytes của YAML/JSON theo `.gitattributes`: mặc định CRLF; các recipe đã công bố có ngoại lệ `-text` để bảo toàn LF/CRLF gốc khi clone/checkout. Không sửa config đã ghim để đổi đường dẫn, tham số hoặc vượt checksum của run cũ.
- [path-relocations.json](path-relocations.json) phân giải layout raw cũ sang `data/raw/`; [artifact-relocations.json](artifact-relocations.json) phân giải các gói run đã chuyển sang layout output theo dataset. Đây là hai registry riêng, không bỏ qua kiểm tra checksum.
- [config-relocations.json](config-relocations.json) ánh xạ chính xác từng YAML cũ sang vị trí mới và SHA256 trước khi chuyển. Shared resolver kiểm tra bytes khi đọc tham chiếu cũ trong YAML/manifest; không sửa manifest hoặc các registry lịch sử. CLI dùng đường dẫn mới trong README, không coi registry là alias cho mọi lệnh shell. Recipe mới ghi đường dẫn mới và pin checksum như cũ.
- Recipes hoàn tất có output IDs cố định. Lượt mới cần config/run ID mới và đúng phạm vi được duyệt; giữ partial output để chẩn đoán, không tự xóa rồi ghi đè.
- Theo [quy định workspace](../.claude/rules/heavy-commands.md), người dùng chạy các lệnh xử lý dữ liệu thật/train/evaluate. Việc cập nhật README không yêu cầu chạy lại pipeline.

## Lịch sử và liên kết tương thích

`archive/` chứa recipes smoke/pilot/phát triển trước G2; CLI từ chối chạy trực tiếp config trong nhóm này. [Archive registry](archive/relocations.json) giữ mapping/checksums lịch sử. Tái lập cần đúng source, config và nguồn đã ghim; không đổi manifest cũ cho khớp checkout mới.

Các anchor dưới đây được giữ cho tài liệu đã tham chiếu:

<a id="cf5000-expansion"></a>

[Thu bổ sung bộ 5.000](collection/README.md#cf5000-expansion).

<a id="cf5000-queue"></a>

[Queue lịch sử đã ngừng sử dụng](collection/README.md#cf5000-queue).

<a id="bpr-selection"></a>

[Chọn BPR](experiments/README.md#bpr-selection).

<a id="bpr-diagnostics"></a>

[Chẩn đoán BPR](experiments/README.md#bpr-diagnostics).

<a id="proficiency-band"></a>

[Proficiency/band](experiments/README.md#proficiency-band).

<a id="hybrid-grid"></a>

[Hybrid và ablation](experiments/README.md#hybrid-grid).
