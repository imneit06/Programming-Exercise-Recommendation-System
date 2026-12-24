# Random AC-pair benchmark

Nhãn: AC cá nhân Contest + Practice bị giữ lại; không phải first-AC Practice. Không mở Test temporal. Validation dùng Train; random Test dùng refit Train + Validation khi được chạy. Các tham số cố định theo recipe; không tuning trong lượt chạy.

Stage đã chạy: validation. Random Test chưa được đánh giá.

Macro ranking chỉ trên user có nhãn; Precision dùng hits/10. Mean ± sample SD cho mô hình ngẫu nhiên qua ba seed; baseline xác định có SD N/A. Band ratio và Gap dùng reference profile của stage, trên mọi user có đủ evidence.

Thí nghiệm bổ sung được chuẩn bị sau khi đã xem random Test của các mô hình cũ. Không coi Test này là đánh giá xác nhận độc lập cho quá trình phát triển mới.

[So sánh Top 10, Top 20 và Top 50](validation/top-k-report.md)

## Random validation

User không nhãn: 144/5000; trần macro Recall@10: 0.60109846.

| Model | Labelled users | Positives | P@10 | R@10 | NDCG@10 | HR@10 | MRR@10 | Band ratio | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| popularity | 4856 | 155843 | 0.14820840 | 0.12423265 | 0.21143121 | 0.73228995 | 0.43726604 | 0.11842331 | -257.07245001 |
| content | 4856 | 155843 | 0.00914333 | 0.00214070 | 0.00816656 | 0.07763591 | 0.01821172 | 0.99265210 | 184.27748397 |
| bpr | 4856 | 155843 | 0.19063015 ± 0.00279952 | 0.16952190 ± 0.00257695 | 0.24962852 ± 0.00382864 | 0.79427512 ± 0.00611930 | 0.42446365 ± 0.00784256 | 0.27098686 ± 0.00494122 | -90.11115955 ± 3.11990679 |
| hybrid | 4856 | 155843 | 0.16614498 ± 0.00221613 | 0.14552980 ± 0.00190163 | 0.21433046 ± 0.00280598 | 0.74485173 ± 0.00164745 | 0.37425889 ± 0.00635589 | 0.51221080 ± 0.00289227 | 15.12791852 ± 1.06466976 |
| itemknn | 4856 | 155843 | 0.23432867 | 0.18595816 | 0.29834542 | 0.85893740 | 0.49328126 | 0.16998715 | -180.84886787 |
| als | 4856 | 155843 | 0.25248490 ± 0.00193359 | 0.23700593 ± 0.00104360 | 0.32772914 ± 0.00209912 | 0.90808622 ± 0.00206274 | 0.51035353 ± 0.00253231 | 0.20256355 ± 0.00231088 | -167.90201803 ± 0.99073599 |

Ranking–Challenge Trade-off: đối chiếu cặp (NDCG@10, Band ratio) của từng mô hình ở bảng trên; đây là cấu hình cố định, không phải kết quả quét Pareto hoặc kiểm định ý nghĩa.

Khác temporal cả cách chia, nhãn, lịch sử và cohort đánh giá. Không diễn giải mức tăng là cải thiện dự đoán tương lai hoặc learning improvement. Recall bị giới hạn bởi 10/số nhãn mỗi user.
