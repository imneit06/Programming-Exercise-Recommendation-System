# Protocol và context thực nghiệm

[← Cấu hình](../README.md) · [Preparation](../preparation/README.md) · [Thực nghiệm](../experiments/README.md)

Mỗi phiên bản protocol có một thư mục chứa protocol, freeze inputs và Validation context. Cấu trúc thư mục không quyết định trạng thái phê duyệt; kiểm tra nội dung protocol và bằng chứng review/freeze đã ghim.

| Protocol | Trạng thái |
| --- | --- |
| [cf1000-historical-v1](cf1000-historical-v1/README.md) | Locked, G2/Gate PASS; G3 chưa hoàn tất |
| [cf5000-historical-v1](cf5000-historical-v1/README.md) | Locked, G2/Gate PASS riêng cho bộ 5.000; G3 chưa hoàn tất |

Views/candidates/labels được chuẩn bị trong `preparation/`; recipe train/evaluation ở `experiments/`. Không mở nhãn Test temporal từ việc sắp xếp thư mục.
