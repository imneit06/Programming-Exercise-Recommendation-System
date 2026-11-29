# Chuẩn bị bộ 1.000 user

[← Preparation](../../README.md) · [Protocol đã khóa](../../../protocols/cf1000-historical-v1/README.md)

| Recipe | Vai trò |
| --- | --- |
| [normalization.yaml](normalization.yaml) | Normalize raw của bộ 1.000 đã công bố |
| [train-asof.yaml](train-asof.yaml) | View lịch sử trước 01/05/2025 |
| [test-cutoff-asof.yaml](test-cutoff-asof.yaml) | View lịch sử trước 01/07/2025; không mở nhãn Test |
| [validation.yaml](validation.yaml) | Candidates và nhãn Validation tháng 5–6/2025 |

Giữ nguyên bytes, IDs và output đã có; không chạy lại vào output hiện hữu. Các tham chiếu cũ trong YAML được shared resolver ánh xạ theo registry ở gốc `configs/`.
