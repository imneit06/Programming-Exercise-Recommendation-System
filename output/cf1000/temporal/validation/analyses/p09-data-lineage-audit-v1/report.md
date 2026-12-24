# Audit độc lập raw → Train → candidates → nhãn Validation

Trạng thái: **checks_passed_on_sample**; 15 user chẩn đoán, 498 kiểm tra, 0 không khớp.

Mẫu chọn theo kết quả cũ để tìm lỗi, không thay cohort chính hoặc dùng làm kết quả mô hình mới.
Xem checks.json để truy lỗi; sample-details.json dùng internal IDs và ví dụ raw, không xuất handle.

## Tuổi tín hiệu Train

Cặp AC train: 211644; user có AC: 990; items: 9091.

| Khoảng trước cutoff | Cặp có AC gần nhất trong khoảng | User có AC trong khoảng |
| --- | ---: | ---: |
| 30 ngày | 6519 | 403 |
| 90 ngày | 21652 | 590 |
| 180 ngày | 46345 | 738 |
| 365 ngày | 127266 | 987 |
| 730 ngày | 182760 | 989 |

Các hàng tích lũy, không cộng. Cặp tính một lần; AC lặp chỉ cập nhật lần gần nhất.
Không suy nguyên nhân điểm thấp chỉ từ tuổi dữ liệu. PASS trên mẫu không chứng minh toàn bộ dữ liệu đúng.
Không đổi protocol, mở Test, train hoặc score lại. Nếu có mismatch, xác định tầng lỗi trước mọi sửa chữa.
