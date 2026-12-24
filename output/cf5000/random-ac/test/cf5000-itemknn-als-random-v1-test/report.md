# Random AC-pair benchmark

Nhãn: AC cá nhân Contest + Practice bị giữ lại; không phải first-AC Practice. Không mở Test temporal. Validation dùng Train; random Test dùng refit Train + Validation khi được chạy. Các tham số cố định theo recipe; không tuning trong lượt chạy.

Stage đã chạy: test. Random Test đã được đánh giá.

Macro ranking chỉ trên user có nhãn; Precision dùng hits/10. Mean ± sample SD cho mô hình ngẫu nhiên qua ba seed; baseline xác định có SD N/A. Band ratio và Gap dùng reference profile của stage, trên mọi user có đủ evidence.

Hai baseline bổ sung được phát triển sau khi đã xem random Test cf1000 của các mô hình cũ. Không coi Test này là đánh giá xác nhận độc lập cho quá trình phát triển mới.

## Random test

User không nhãn: 91/5000; trần macro Recall@10: 0.60990429.

| Model | Labelled users | Positives | P@10 | R@10 | NDCG@10 | HR@10 | MRR@10 | Band ratio | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| itemknn | 4909 | 154238 | 0.31654105 | 0.22353433 | 0.41153512 | 0.86168262 | 0.61574635 | 0.18057264 | -167.65524128 |
| als | 4909 | 154238 | 0.31952876 ± 0.00070163 | 0.28932944 ± 0.00106861 | 0.42657250 ± 0.00063881 | 0.92204794 ± 0.00227144 | 0.61040064 ± 0.00117413 | 0.23042064 ± 0.00022479 | -142.97412072 ± 0.25377893 |

Ranking–Challenge Trade-off: đối chiếu cặp (NDCG@10, Band ratio) của từng mô hình ở bảng trên; đây là cấu hình cố định, không phải kết quả quét Pareto hoặc kiểm định ý nghĩa.

Khác temporal cả cách chia, nhãn, lịch sử và cohort đánh giá. Không diễn giải mức tăng là cải thiện dự đoán tương lai hoặc learning improvement. Recall bị giới hạn bởi 10/số nhãn mỗi user.
