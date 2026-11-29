# Chuẩn bị dữ liệu

[← Cấu hình](../README.md) · [Thu thập](../collection/README.md) · [Protocols](../protocols/README.md)

Nhóm này xử lý dữ liệu đã thu: normalize, merge, dựng views tại cutoff và candidates/labels. Không gọi API để thu dữ liệu mới. Dữ liệu thực tế nằm trong `data/`; đường dẫn trong YAML tính từ gốc repository.

| Dataset / recipe | Nội dung |
| --- | --- |
| [cf1000/external1000-v1](cf1000/external1000-v1/README.md) | Normalize bộ 1.000, views Train/cutoff Test và nhãn Validation |
| [cf5000/expansion-v1](cf5000/expansion-v1/README.md) | Normalize tám batch, merge và chuẩn bị bộ 5.000 |

Các output đã công bố là bất biến. Đổi vị trí config không phải yêu cầu chạy lại pipeline; nhãn Test temporal vẫn chưa mở.
