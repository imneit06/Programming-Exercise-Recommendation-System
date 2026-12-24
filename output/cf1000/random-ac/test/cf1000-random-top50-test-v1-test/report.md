# Random AC-pair benchmark

Nhãn: AC cá nhân Contest + Practice bị giữ lại; không phải first-AC Practice. Không mở Test temporal. Validation dùng Train; random Test dùng refit Train + Validation khi được chạy. Các tham số cố định theo recipe; không tuning trong lượt chạy.

Stage đã chạy: test. Random Test đã được đánh giá.

Macro ranking chỉ trên user có nhãn; Precision dùng hits/10. Mean ± sample SD cho mô hình ngẫu nhiên qua ba seed; baseline xác định có SD N/A. Band ratio và Gap dùng reference profile của stage, trên mọi user có đủ evidence.

Thí nghiệm bổ sung được chuẩn bị sau khi đã xem random Test của các mô hình cũ. Không coi Test này là đánh giá xác nhận độc lập cho quá trình phát triển mới.

[So sánh Top 10, Top 20 và Top 50](test/top-k-report.md)

## Random test

User không nhãn: 18/1000; trần macro Recall@10: 0.60906418.

| Model | Labelled users | Positives | P@10 | R@10 | NDCG@10 | HR@10 | MRR@10 | Band ratio | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| popularity | 982 | 31244 | 0.17362525 | 0.13793034 | 0.24904919 | 0.73625255 | 0.48147892 | 0.11106428 | -243.37507710 |
| content | 982 | 31244 | 0.00855397 | 0.00217106 | 0.00770845 | 0.07433809 | 0.01742597 | 0.99483667 | 187.54775729 |
| bpr | 982 | 31244 | 0.25203666 ± 0.00371656 | 0.20369622 ± 0.00377872 | 0.33393863 ± 0.00391634 | 0.83808554 ± 0.01425662 | 0.53209531 ± 0.00222793 | 0.25830699 ± 0.00222120 | -99.97975948 ± 1.71922851 |
| hybrid | 982 | 31244 | 0.21819416 ± 0.00306403 | 0.17935751 ± 0.00233443 | 0.28476572 ± 0.00412948 | 0.78920570 ± 0.00101833 | 0.45798675 ± 0.00528274 | 0.49423955 ± 0.00726877 | 7.00907571 ± 2.61397406 |
| itemknn | 982 | 31244 | 0.28462322 | 0.20058194 | 0.36093524 | 0.84826884 | 0.55413798 | 0.19726027 | -147.33941856 |
| als | 982 | 31244 | 0.32566191 ± 0.00242482 | 0.28281805 ± 0.00185125 | 0.43925822 ± 0.00262437 | 0.92464358 ± 0.00529140 | 0.65153773 ± 0.00720984 | 0.21879171 ± 0.00048670 | -151.00213348 ± 1.32643559 |

Ranking–Challenge Trade-off: đối chiếu cặp (NDCG@10, Band ratio) của từng mô hình ở bảng trên; đây là cấu hình cố định, không phải kết quả quét Pareto hoặc kiểm định ý nghĩa.

Khác temporal cả cách chia, nhãn, lịch sử và cohort đánh giá. Không diễn giải mức tăng là cải thiện dự đoán tương lai hoặc learning improvement. Recall bị giới hạn bởi 10/số nhãn mỗi user.
