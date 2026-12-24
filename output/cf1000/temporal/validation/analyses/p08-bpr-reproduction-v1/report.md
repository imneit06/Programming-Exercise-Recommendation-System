# Tái lập BPR và thứ hạng nhãn Validation

Giữ cấu hình và số vòng lặp; không tuning, mở Test hoặc kết luận hội tụ.

| Seed | User khác top 10 | Metrics khớp | Nhãn top 10 | 11–100 | 101–1.000 | >1.000 |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| 0 | 0 | True | 135 | 590 | 1650 | 1864 |
| 1 | 0 | True | 123 | 630 | 1627 | 1859 |
| 2 | 0 | True | 121 | 628 | 1648 | 1842 |

Các nhóm thứ hạng đếm cặp user–problem dương; không phải số user. Giữ user không nhãn trong cohort.
Full scores biểu diễn missing (None) bằng NaN; toàn bộ factors đã học phải hữu hạn.
Lần chạy có thêm chi phí ghi/nén chẩn đoán; không so sánh runtime trực tiếp với P08.
Xem diagnostics-summary.json, label-ranks.json và NPZ của từng seed; không gộp seed thành ensemble.
Nếu tái lập khác P08, kiểm tra môi trường/config/hiện thực trước khi diễn giải các nhóm thứ hạng.
Bảng này chưa xác định nguyên nhân chất lượng ranking và không chứng minh hội tụ.
