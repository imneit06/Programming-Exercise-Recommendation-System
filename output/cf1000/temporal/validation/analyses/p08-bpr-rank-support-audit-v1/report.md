# Đối chiếu thứ hạng nhãn với tín hiệu Train BPR

Phân tích mô tả bổ sung trên Validation, chỉ đọc JSON kết quả đã công bố; không train hoặc quét lại dataset.
Support item = số user AC train; support user = số bài AC train khác nhau. Các ngưỡng nhóm ghi trước khi chạy phân tích, không là định nghĩa warm hoặc tiêu chí chọn cohort.
Tỷ lệ dưới đây đếm nhãn trong từng nhóm; không phải macro Recall@10 chính. Số user giữa các nhóm item có thể chồng lặp.

## bpr/seed-0

### Theo support item

| Nhóm | Nhãn | User | Top 10 | Top 100 | Sau 1.000 | Trung vị rank | Macro user top-10 fraction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 62 | 26 | 0.00% | 0.00% | 100.00% | 7631.0 | 0.00% |
| 1-4 | 306 | 72 | 0.00% | 0.98% | 76.14% | 1921.0 | 0.00% |
| 5-19 | 699 | 119 | 0.14% | 3.58% | 62.37% | 1609 | 0.02% |
| 20-99 | 1852 | 207 | 3.08% | 17.17% | 40.50% | 614.0 | 3.02% |
| 100+ | 1320 | 155 | 5.83% | 28.71% | 29.02% | 280.5 | 4.67% |

### Theo support user

| Nhóm | Nhãn | User | Top 10 | Top 100 | Sau 1.000 | Trung vị rank | Macro user top-10 fraction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2 | 1 | 0.00% | 0.00% | 100.00% | 1868.0 | 0.00% |
| 1-49 | 385 | 25 | 7.79% | 30.65% | 24.16% | 240 | 7.20% |
| 50-199 | 1214 | 91 | 4.20% | 23.64% | 33.28% | 422.5 | 4.96% |
| 200-499 | 1338 | 79 | 2.62% | 15.99% | 43.05% | 685.5 | 1.91% |
| 500+ | 1300 | 59 | 1.46% | 8.15% | 60.69% | 1716.5 | 2.62% |

Nhóm user ≥200 AC và item ≥100 user AC: 472 nhãn/69 user; top 10 2.97%, top 100 17.37%, sau hạng 1.000 46.19%; trung vị hạng 764.5.

## bpr/seed-1

### Theo support item

| Nhóm | Nhãn | User | Top 10 | Top 100 | Sau 1.000 | Trung vị rank | Macro user top-10 fraction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 62 | 26 | 0.00% | 0.00% | 100.00% | 7631.0 | 0.00% |
| 1-4 | 306 | 72 | 0.00% | 0.65% | 77.12% | 1977.5 | 0.00% |
| 5-19 | 699 | 119 | 0.29% | 5.29% | 59.66% | 1428 | 0.59% |
| 20-99 | 1852 | 207 | 2.27% | 17.28% | 40.66% | 597.0 | 2.47% |
| 100+ | 1320 | 155 | 5.98% | 29.85% | 29.62% | 269.5 | 6.77% |

### Theo support user

| Nhóm | Nhãn | User | Top 10 | Top 100 | Sau 1.000 | Trung vị rank | Macro user top-10 fraction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2 | 1 | 0.00% | 0.00% | 100.00% | 1868.0 | 0.00% |
| 1-49 | 385 | 25 | 7.53% | 36.36% | 23.64% | 185 | 6.50% |
| 50-199 | 1214 | 91 | 4.12% | 23.72% | 33.11% | 422.0 | 5.68% |
| 200-499 | 1338 | 79 | 2.02% | 14.57% | 42.53% | 703.5 | 2.76% |
| 500+ | 1300 | 59 | 1.31% | 10.00% | 61.15% | 1668.5 | 0.90% |

Nhóm user ≥200 AC và item ≥100 user AC: 472 nhãn/69 user; top 10 2.97%, top 100 16.53%, sau hạng 1.000 48.52%; trung vị hạng 787.0.

## bpr/seed-2

### Theo support item

| Nhóm | Nhãn | User | Top 10 | Top 100 | Sau 1.000 | Trung vị rank | Macro user top-10 fraction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 62 | 26 | 0.00% | 0.00% | 100.00% | 7631.0 | 0.00% |
| 1-4 | 306 | 72 | 0.00% | 1.96% | 73.86% | 1756.5 | 0.00% |
| 5-19 | 699 | 119 | 0.14% | 5.15% | 59.23% | 1501 | 0.17% |
| 20-99 | 1852 | 207 | 2.75% | 17.06% | 40.98% | 578.0 | 2.75% |
| 100+ | 1320 | 155 | 5.23% | 29.62% | 28.86% | 276.5 | 4.89% |

### Theo support user

| Nhóm | Nhãn | User | Top 10 | Top 100 | Sau 1.000 | Trung vị rank | Macro user top-10 fraction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2 | 1 | 0.00% | 0.00% | 100.00% | 1868.0 | 0.00% |
| 1-49 | 385 | 25 | 7.01% | 33.77% | 23.64% | 215 | 6.39% |
| 50-199 | 1214 | 91 | 4.53% | 24.63% | 32.62% | 379.5 | 6.07% |
| 200-499 | 1338 | 79 | 2.17% | 14.65% | 43.12% | 702.0 | 1.57% |
| 500+ | 1300 | 59 | 0.77% | 9.54% | 59.69% | 1674.0 | 0.72% |

Nhóm user ≥200 AC và item ≥100 user AC: 472 nhãn/69 user; top 10 1.06%, top 100 15.25%, sau hạng 1.000 47.03%; trung vị hạng 883.5.

## Giới hạn

Nhóm có support cao vẫn có thể khác về độ khó, độ phổ biến, sở thích, hoạt động trong cửa sổ và số nhãn/user. Bảng không tách được nguyên nhân do dataset, cấu hình hoặc số vòng train.
Đối chiếu macro theo user trong mỗi nhóm chỉ giảm ảnh hưởng user nhiều nhãn, không loại được các khác biệt nhóm. Không gộp ba seed để tăng cỡ mẫu hoặc tuyên bố ý nghĩa thống kê.
Không dùng kết quả để lọc lại cohort/candidates hay đổi ground truth. Đối chiếu mọi kết luận với summary.json và joined-labels.json; manifest/script/test ở artifacts/runs/p08-bpr-rank-support-audit-v1/.
