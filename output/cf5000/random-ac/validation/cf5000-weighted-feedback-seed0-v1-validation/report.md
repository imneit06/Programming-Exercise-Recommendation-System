# Random AC-pair benchmark

Nhãn: AC cá nhân Contest + Practice bị giữ lại; không phải first-AC Practice. Không mở Test temporal. Validation dùng Train; random Test dùng refit Train + Validation khi được chạy. Các tham số cố định theo recipe; không tuning trong lượt chạy.

Stage đã chạy: validation. Random Test chưa được đánh giá.

Macro ranking chỉ trên user có nhãn; Precision dùng hits/10. Mean ± sample SD cho mô hình ngẫu nhiên qua 1 seed; một seed có SD N/A. Band ratio và Gap dùng reference profile của stage, trên mọi user có đủ evidence.

Thí nghiệm bổ sung được chuẩn bị sau khi đã xem random Test của các mô hình cũ. Không coi Test này là đánh giá xác nhận độc lập cho quá trình phát triển mới.

[So sánh Top 10, Top 20 và Top 50](validation/top-k-report.md)

## Random validation

User không nhãn: 144/5000; trần macro Recall@10: 0.60109846.

| Model | Labelled users | Positives | P@10 | R@10 | NDCG@10 | HR@10 | MRR@10 | Band ratio | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| bpr | 4856 | 155843 | 0.19254530 | 0.16820926 | 0.25154231 | 0.79098023 | 0.42828174 | 0.25083548 | -40.34680631 |
| als | 4856 | 155843 | 0.25393328 | 0.23810933 | 0.32896108 | 0.91103789 | 0.50930856 | 0.21051842 | -113.36189087 |
| weighted_als | 4856 | 155843 | 0.25004119 | 0.23700292 | 0.32475337 | 0.90485997 | 0.50264458 | 0.21820908 | -108.46998187 |
| bpr_control | 4856 | 155843 | 0.16587727 | 0.12375692 | 0.21207414 | 0.73187809 | 0.39221516 | 0.13785347 | -165.73955293 |
| weighted_bpr | 4856 | 155843 | 0.17063427 | 0.12636006 | 0.21757252 | 0.74217463 | 0.39871498 | 0.18084833 | -132.69537562 |

Ranking–Challenge Trade-off: đối chiếu cặp (NDCG@10, Band ratio) của từng mô hình ở bảng trên; đây là cấu hình cố định, không phải kết quả quét Pareto hoặc kiểm định ý nghĩa.

Khác temporal cả cách chia, nhãn, lịch sử và cohort đánh giá. Không diễn giải mức tăng là cải thiện dự đoán tương lai hoặc learning improvement. Recall bị giới hạn bởi 10/số nhãn mỗi user.
