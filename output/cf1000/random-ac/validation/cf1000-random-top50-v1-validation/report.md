# Random AC-pair benchmark

Nhãn: AC cá nhân Contest + Practice bị giữ lại; không phải first-AC Practice. Không mở Test temporal. Validation dùng Train; random Test dùng refit Train + Validation khi được chạy. Các tham số cố định theo recipe; không tuning trong lượt chạy.

Stage đã chạy: validation. Random Test chưa được đánh giá.

Macro ranking chỉ trên user có nhãn; Precision dùng hits/10. Mean ± sample SD cho mô hình ngẫu nhiên qua ba seed; baseline xác định có SD N/A. Band ratio và Gap dùng reference profile của stage, trên mọi user có đủ evidence.

Thí nghiệm bổ sung được chuẩn bị sau khi đã xem random Test của các mô hình cũ. Không coi Test này là đánh giá xác nhận độc lập cho quá trình phát triển mới.

[So sánh Top 10, Top 20 và Top 50](validation/top-k-report.md)

## Random validation

User không nhãn: 33/1000; trần macro Recall@10: 0.59873165.

| Model | Labelled users | Positives | P@10 | R@10 | NDCG@10 | HR@10 | MRR@10 | Band ratio | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| popularity | 967 | 31569 | 0.14963806 | 0.11392745 | 0.20392673 | 0.74353671 | 0.43637621 | 0.10945802 | -259.66641796 |
| content | 967 | 31569 | 0.00796277 | 0.00132019 | 0.00702705 | 0.06721820 | 0.01584757 | 0.99351753 | 184.71171004 |
| bpr | 967 | 31569 | 0.17852465 ± 0.00116234 | 0.14614623 ± 0.00149387 | 0.22781852 ± 0.00189601 | 0.77973113 ± 0.00645812 | 0.40935159 ± 0.00513169 | 0.24466879 ± 0.00191384 | -116.98561644 ± 2.55263468 |
| hybrid | 967 | 31569 | 0.15529128 ± 0.00285901 | 0.12416916 ± 0.00262766 | 0.19530494 ± 0.00367018 | 0.72768011 ± 0.00631862 | 0.36241676 ± 0.00928136 | 0.48356358 ± 0.00590954 | -4.25456085 ± 3.75155001 |
| itemknn | 967 | 31569 | 0.20413650 | 0.15653487 | 0.24912164 | 0.80558428 | 0.42613672 | 0.18395324 | -164.39272668 |
| als | 967 | 31569 | 0.23119614 ± 0.00182175 | 0.20461926 ± 0.00205893 | 0.29866578 ± 0.00146606 | 0.88900379 ± 0.00215271 | 0.49881404 ± 0.01078908 | 0.18710592 ± 0.00176015 | -177.79713924 ± 1.56053617 |

Ranking–Challenge Trade-off: đối chiếu cặp (NDCG@10, Band ratio) của từng mô hình ở bảng trên; đây là cấu hình cố định, không phải kết quả quét Pareto hoặc kiểm định ý nghĩa.

Khác temporal cả cách chia, nhãn, lịch sử và cohort đánh giá. Không diễn giải mức tăng là cải thiện dự đoán tương lai hoặc learning improvement. Recall bị giới hạn bởi 10/số nhãn mỗi user.
