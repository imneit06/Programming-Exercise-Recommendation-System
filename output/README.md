# Kết quả thực nghiệm

[Project Summary](../docs/project_summary.md) · [Recipe thực nghiệm](../configs/experiments/README.md) · [Dữ liệu](../data/README.md)

## Báo cáo đang dùng

Temporal v2 Test là kết quả chính. Random AC là benchmark bổ trợ. Số cấu hình ghi theo thứ tự Top 10, Top 20 và Top 50.

| Bộ user | Lượt | Số cấu hình | Báo cáo |
| --- | --- | --- | --- |
| 1.000 | Temporal v2 Validation | 8 / 8 / 8 | [Solved và Attempted](cf1000/temporal/validation/runs/cf1000-historical-v2-eight-models-top50-v1/top-k-report.md) |
| 1.000 | Temporal v2 Test | 8 / 8 / 8 | [Kết quả](cf1000/temporal/test/cf1000-historical-v2-top50-v1/top-k-report.md) · [Tái lập](cf1000/temporal/test/cf1000-historical-v2-top50-v1-reproduction/manifest.json) |
| 1.000 | Random Validation | 8 / 8 / 8 | [Kết quả tổng hợp](cf1000/random-ac/validation/cf1000-random-ablations-v1/top-k-report.md) |
| 1.000 | Random Test | 8 / 8 / 8 | [Kết quả tổng hợp](cf1000/random-ac/test/cf1000-random-test-ablations-v1/top-k-report.md) |
| 5.000 | Temporal v2 Validation | 8 / 8 / 8 | [Sáu mô hình](cf5000/temporal/validation/runs/cf5000-historical-v2-six-methods-top50-v1/top-k-report.md) · [Bốn nhánh ablation](cf5000/temporal/validation/analyses/cf5000-historical-v2-ablations-top50-v1/top-k-report.md) |
| 5.000 | Temporal v2 Test | 8 / 8 / 8 | [Solved và Attempted](cf5000/temporal/test/cf5000-historical-v2-top50-v1/top-k-report.md) · [Tái lập](cf5000/temporal/test/cf5000-historical-v2-top50-v1-reproduction/manifest.json) |
| 5.000 | Random Validation | 8 / 8 / 8 | [Kết quả tổng hợp](cf5000/random-ac/validation/cf5000-random-ablations-v1/top-k-report.md) |
| 5.000 | Random Test | 8 / 8 / 8 | [Kết quả tổng hợp](cf5000/random-ac/test/cf5000-random-test-ablations-v1/top-k-report.md) |

## Gói cũ đã dọn

Đã dọn sáu gói cũ, tổng khoảng **554 MiB**. Các metric trùng phạm vi đã được đối chiếu và khớp với báo cáo hiện hành. Dung lượng là tổng kích thước file trước khi dọn.

| Gói cũ | Dung lượng | Báo cáo dùng thay thế |
| --- | ---: | --- |
| `cf1000-historical-v2-top20-v1` | 99,4 | Temporal v2 Validation 1.000 đủ tám cấu hình |
| `cf1000-random-ac-v1` | 94,4 | Random Validation và Random Test 1.000 |
| `cf1000-itemknn-als-random-v1-validation` | 29,9 | Random Validation 1.000 |
| `cf1000-itemknn-als-random-v1-test` | 30,3 | Random Test 1.000 |
| `cf5000-random-ac-v1-validation` | 192,5 | Random Validation 5.000 |
| `cf5000-itemknn-als-random-v1-validation` | 107,5 | Random Validation 5.000 |

## Gói dùng cho tái lập và lịch sử

- Temporal v2 Validation 1.000 sáu mô hình là đầu vào đã ghim của khóa G3 và các audit. Random Top 50 sáu mô hình vẫn cung cấp factors, rankings và manifest cho các báo cáo ablation. [Khóa G3 1.000](../configs/protocols/cf1000-historical-v2/g3-test-lock.yaml) · [Random ablation 5.000](../configs/experiments/cf5000/random-ac/cf5000-random-ablations-v1/ablations.yaml)
- Temporal v1, các lưới tham số và audit giữ bằng chứng của những cửa sổ và câu hỏi nghiên cứu trước. [Chỉ mục Temporal lịch sử](temporal-validation-index.md)
- Các gói chuẩn bị dữ liệu, replay và audit nhãn được dùng theo tham chiếu của freeze và recipe Test. [Chỉ mục chuẩn bị](preparation/README.md) · [Protocol](../configs/protocols/README.md)

Khi tra output, mở theo thứ tự **dataset → protocol → stage → run**. Khi cần di chuyển một gói đã công bố, giữ nguyên cấu trúc nội bộ, kiểm chứng checksum và cập nhật đường dẫn theo cơ chế relocation. [Registry đường dẫn](../configs/artifact-relocations.json)
