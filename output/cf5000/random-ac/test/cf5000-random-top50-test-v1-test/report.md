# Random AC-pair benchmark

Nhãn: AC cá nhân Contest + Practice bị giữ lại; không phải first-AC Practice. Không mở Test temporal. Validation dùng Train; random Test dùng refit Train + Validation khi được chạy. Các tham số cố định theo recipe; không tuning trong lượt chạy.

Stage đã chạy: test. Random Test đã được đánh giá.

Macro ranking chỉ trên user có nhãn; Precision dùng hits/10. Mean ± sample SD cho mô hình ngẫu nhiên qua ba seed; baseline xác định có SD N/A. Band ratio và Gap dùng reference profile của stage, trên mọi user có đủ evidence.

Thí nghiệm bổ sung được chuẩn bị sau khi đã xem random Test của các mô hình cũ. Không coi Test này là đánh giá xác nhận độc lập cho quá trình phát triển mới.

[So sánh Top 10, Top 20 và Top 50](test/top-k-report.md)

## Random test

User không nhãn: 91/5000; trần macro Recall@10: 0.60990429.

| Model | Labelled users | Positives | P@10 | R@10 | NDCG@10 | HR@10 | MRR@10 | Band ratio | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| popularity | 4909 | 154238 | 0.17097168 | 0.14177327 | 0.25031401 | 0.72784681 | 0.48742446 | 0.12332980 | -243.21598686 |
| content | 4909 | 154238 | 0.00855571 | 0.00242385 | 0.00788375 | 0.07251986 | 0.01758804 | 0.99297985 | 185.31387384 |
| bpr | 4909 | 154238 | 0.27070686 ± 0.00216611 | 0.22306293 ± 0.00200754 | 0.36044807 ± 0.00242674 | 0.84022544 ± 0.00147366 | 0.55181701 ± 0.00104396 | 0.28638388 ± 0.00324607 | -75.90136832 ± 2.55175059 |
| hybrid | 4909 | 154238 | 0.23341482 ± 0.00153665 | 0.19207731 ± 0.00174316 | 0.30752606 ± 0.00174212 | 0.79703945 ± 0.00189276 | 0.48538736 ± 0.00312495 | 0.51764581 ± 0.00077260 | 22.90878122 ± 0.94731028 |
| itemknn | 4909 | 154238 | 0.31654105 | 0.22353433 | 0.41153512 | 0.86168262 | 0.61574635 | 0.18057264 | -167.65524128 |
| als | 4909 | 154238 | 0.31952876 ± 0.00070163 | 0.28932944 ± 0.00106861 | 0.42657250 ± 0.00063881 | 0.92204794 ± 0.00227144 | 0.61040064 ± 0.00117413 | 0.23042064 ± 0.00022479 | -142.97412072 ± 0.25377893 |

Ranking–Challenge Trade-off: đối chiếu cặp (NDCG@10, Band ratio) của từng mô hình ở bảng trên; đây là cấu hình cố định, không phải kết quả quét Pareto hoặc kiểm định ý nghĩa.

Khác temporal cả cách chia, nhãn, lịch sử và cohort đánh giá. Không diễn giải mức tăng là cải thiện dự đoán tương lai hoặc learning improvement. Recall bị giới hạn bởi 10/số nhãn mỗi user.
