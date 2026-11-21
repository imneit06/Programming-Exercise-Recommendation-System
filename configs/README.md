# Chỉ mục cấu hình

[← Repository](../README.md) · [Dữ liệu](../data/README.md) · [Thực nghiệm](experiments/README.md)

Cập nhật **21/11/2026**. Chọn config theo **dataset, protocol và run**, không chỉ theo tên mô hình. Bộ 1.000 và 5.000 đã freeze riêng; G3 chưa hoàn tất, Test temporal chưa mở.

## Chọn đúng nhóm

| Công việc | Hướng dẫn / config | Trạng thái |
| --- | --- | --- |
| Thu 4.000 user bổ sung | [Collection](collection/README.md) | 8 batch đã hoàn tất; không crawl lại |
| Normalize, gộp, dựng views/nhãn bộ 5.000 | [Data preparation](datasets/cf5000-expansion-v1/README.md) | Đã hoàn tất; các lệnh là lịch sử tái lập |
| Protocol/feature input bộ 1.000 | [protocol.yaml](protocol.yaml), [g2/validation_run.yaml](g2/validation_run.yaml) | Locked/Gate PASS, freeze `cf1000-historical-v1` |
| Protocol/feature input bộ 5.000 | [G2 bộ 5.000](g2/cf5000-historical-v1/README.md) | Locked/Gate PASS, freeze `cf5000-historical-v1` |
| Baselines, grid, ablation, full metrics và random | [Experiments](experiments/README.md) | Tra trạng thái từng recipe |
| Báo cáo, provenance và kết quả | [Output](../output/README.md), [artifacts](../artifacts/README.md) | Giữ cục bộ; không đi kèm clone |

## Cấu hình dữ liệu và G2

| File / nhóm | Vai trò |
| --- | --- |
| [datasets/external1000.yaml](datasets/external1000.yaml) | Recipe normalize bộ 1.000 đã công bố |
| [datasets/cf5000-expansion-v1/](datasets/cf5000-expansion-v1/README.md) | Tám batch normalize, merge, temporal views và Validation hai relevance |
| [g2/freeze_inputs.yaml](g2/freeze_inputs.yaml) | Recipe freeze bộ 1.000 đã dùng, không chạy lại cùng ID |
| [g2/train_as_of.yaml](g2/train_as_of.yaml), [g2/test_cutoff_asof.yaml](g2/test_cutoff_asof.yaml) | Hai views bộ 1.000 trước 01/05 và 01/07/2025 |
| [g2/validation.yaml](g2/validation.yaml) | Candidates/nhãn Validation bộ 1.000 đã công bố |
| [g2/cf5000-historical-v1/](g2/cf5000-historical-v1/README.md) | Protocol, freeze recipe và Validation feature config riêng bộ 5.000 |
| [g2/protocol.yaml](g2/protocol.yaml), [g2/protocol_candidate.yaml](g2/protocol_candidate.yaml) | Draft/candidate cũ trước phê duyệt; trạng thái PENDING trong file là lịch sử, không phải protocol đang chạy |
| [g2/analysis.yaml](g2/analysis.yaml) | Recipe EDA theo layout mới; không thay báo cáo G2 gốc, chưa có bằng chứng chạy recipe này |
| [templates/freeze_data.yaml](templates/freeze_data.yaml), [profiles.yaml](profiles.yaml), [experiments.yaml](experiments.yaml) | Templates; không phải cấu hình cuối đã khóa G3 |

Không có recipe tự mở nhãn Test temporal trong nhóm này. `check-run-inputs` kiểm context feature, không train hoặc nạp nhãn; lệnh cho hai dataset nằm tại [README gốc](../README.md#bắt-đầu-trên-máy-cục-bộ).

## Đường dẫn, checksum và chạy lại

- Đường dẫn tương đối trong YAML dưới `configs/` được tính từ **gốc repository**, không phải thư mục YAML. Chạy lệnh PowerShell từ gốc repo.
- Giữ nguyên bytes của YAML/JSON theo `.gitattributes`: mặc định CRLF; các recipe đã công bố có ngoại lệ `-text` để bảo toàn LF/CRLF gốc khi clone/checkout. Không sửa config đã ghim để đổi đường dẫn, tham số hoặc vượt checksum của run cũ.
- [path-relocations.json](path-relocations.json) phân giải layout raw cũ sang `data/raw/`; [artifact-relocations.json](artifact-relocations.json) phân giải các gói run đã chuyển sang layout output theo dataset. Đây là hai registry riêng, không bỏ qua kiểm tra checksum.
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
