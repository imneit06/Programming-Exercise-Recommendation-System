# Per-User Temporal AC-pair 70/15/15

Benchmark bổ trợ trên catalog cố định của Random AC với full ranking ở K = 10, 20 và 50. Đọc NDCG và Band Ratio cùng nhau để đối chiếu đánh đổi ranking–challenge.

Model seed cố định của BPR-MF và ALS là `0`. Mỗi stage fit mô hình trên AC catalog quan sát được.

Model dùng chung có thể học từ tương tác xảy ra sau biên của user khác. Catalog, rating và tags cố định có thể đến từ sau biên sự kiện của user. Các giới hạn này chi phối diễn giải khi so sánh với Historical Temporal v2.

- [Validation](./validation/top-k-report.md)
- [Test](./test/top-k-report.md)
