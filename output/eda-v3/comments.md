# Nhận xét EDA

**cf1000 — Số submission mỗi user:** Trung vị 327, trung bình 686.0, lớn nhất 12,205. Có 0 user bằng 0. Nhóm 1000+ chiếm 20.9% cohort.

**cf5000 — Số submission mỗi user:** Trung vị 326, trung bình 674.6, lớn nhất 12,205. Có 0 user bằng 0. Nhóm 1000+ chiếm 21.1% cohort.

**cf1000 — Số bài AC mỗi user:** Trung vị 146, trung bình 294.0, lớn nhất 4,002. Có 7 user bằng 0. Nhóm 500+ chiếm 18.4% cohort.

**cf5000 — Số bài AC mỗi user:** Trung vị 143, trung bình 289.4, lớn nhất 4,002. Có 44 user bằng 0. Nhóm 500+ chiếm 18.5% cohort.

**cf1000 — Rating:** Có 8,865 bài có rating; trung vị 1,600. Thiếu rating ở 7,243/16,108 bài (45.0%), gồm bài ngoài catalog; rating mô tả catalog chung hiện tại.

**cf5000 — Rating:** Có 10,266 bài có rating; trung vị 1,700. Thiếu rating ở 13,166/23,432 bài (56.2%), gồm bài ngoài catalog; rating mô tả catalog chung hiện tại.

**cf1000 — Tags:** Tag nhiều bài nhất là **greedy**, có 3,203 bài. Hai bộ trùng 10/10 tag trong top 10; đây là phân bố bài đã tương tác, chưa chứng minh sở thích user.

**cf5000 — Tags:** Tag nhiều bài nhất là **greedy**, có 3,491 bài. Hai bộ trùng 10/10 tag trong top 10; đây là phân bố bài đã tương tác, chưa chứng minh sở thích user.

**cf1000 — Verdict:** OK chiếm 46.3% trên 685,948 submission duy nhất. Có 0 verdict UNKNOWN; tỷ lệ này là thống kê submission, không phải xác suất giải đúng.

**cf5000 — Verdict:** OK chiếm 46.2% trên 3,368,187 submission duy nhất. Có 0 verdict UNKNOWN; tỷ lệ này là thống kê submission, không phải xác suất giải đúng.

**cf1000 — Lần nộp đến AC:** Trung bình 1.98 lần trên 294,041 cặp đủ thời gian. 60.3% AC ngay lần nộp đầu quan sát được và 4.8% cần từ 6 lần. Ngoài mẫu số có 0 cặp AC thiếu timestamp và 25,242 cặp chưa thấy AC.

**cf5000 — Lần nộp đến AC:** Trung bình 1.98 lần trên 1,446,778 cặp đủ thời gian. 60.6% AC ngay lần nộp đầu quan sát được và 4.9% cần từ 6 lần. Ngoài mẫu số có 0 cặp AC thiếu timestamp và 125,888 cặp chưa thấy AC.

**cf1000 — Cặp user–bài:** 294,041/319,283 cặp đã AC (92.1%). Còn 25,242 cặp chưa thấy AC; nhóm này không đồng nghĩa user không thích bài.

**cf5000 — Cặp user–bài:** 1,446,778/1,572,666 cặp đã AC (92.0%). Còn 125,888 cặp chưa thấy AC; nhóm này không đồng nghĩa user không thích bài.

**cf1000 — Theo tháng:** Tổng Contest + Practice cao nhất tại 2024-08, với 50,370 submission. Đã loại 0 submission thiếu event_time khỏi hình; các loại hoạt động khác vẫn được giữ trong bảng tổng hợp.

**cf5000 — Theo tháng:** Tổng Contest + Practice cao nhất tại 2024-08, với 235,673 submission. Đã loại 0 submission thiếu event_time khỏi hình; các loại hoạt động khác vẫn được giữ trong bảng tổng hợp.

**cf1000 — Ma trận:** Attempted có mật độ 1.36%, AC 1.25%; độ thưa tương ứng 98.64% và 98.75%. Ma trận dùng 1,000 user và 23,432 cột, không lấy mẫu; vùng hàng vượt kích thước cohort để trắng nhằm giữ cùng thang trục.

**cf5000 — Ma trận:** Attempted có mật độ 1.34%, AC 1.23%; độ thưa tương ứng 98.66% và 98.77%. Ma trận dùng 5,000 user và 23,432 cột, không lấy mẫu; vùng hàng vượt kích thước cohort để trắng nhằm giữ cùng thang trục.

**cf1000 — Rating và AC:** Có 8,865 bài đủ điều kiện, tương quan Spearman mô tả là 0.062. Trung vị số user đã thử mỗi bài là 9; các điểm ít user có thể biến động mạnh, không diễn giải thành xác suất giải đúng hay quan hệ nhân quả.

**cf5000 — Rating và AC:** Có 10,266 bài đủ điều kiện, tương quan Spearman mô tả là -0.170. Trung vị số user đã thử mỗi bài là 29; các điểm ít user có thể biến động mạnh, không diễn giải thành xác suất giải đúng hay quan hệ nhân quả.

**cf1000 — MAU:** Cao nhất tại 2024-08 với 1,000/1,000 user (Contest 1,000, Practice 752). Đỉnh gần t0 một phần do cách chọn mẫu (user phải tham gia contest 2000).

**cf5000 — MAU:** Cao nhất tại 2024-08 với 5,000/5,000 user (Contest 5,000, Practice 3,724). Đỉnh gần t0 một phần do cách chọn mẫu (user phải tham gia contest 2000).

**cf1000 — Retention:** 1 tháng 63.2%, 3 tháng 49.7%, 6 tháng 47.0%, 12 tháng 32.3%, 18 tháng 19.1%. Mọi user đều hoạt động tại t0 nên đây là retention của người tham gia contest, không phải của toàn nền tảng.

**cf5000 — Retention:** 1 tháng 62.7%, 3 tháng 48.0%, 6 tháng 43.9%, 12 tháng 31.2%, 18 tháng 18.7%. Mọi user đều hoạt động tại t0 nên đây là retention của người tham gia contest, không phải của toàn nền tảng.

**cf1000 — Lifespan:** Trung vị 756 ngày (tứ phân vị 429–1,030) trên 1,000 user có submission; 0 user không có submission. Đây là khoảng quan sát được, user còn hoạt động vẫn có thể kéo dài thêm.

**cf5000 — Lifespan:** Trung vị 744 ngày (tứ phân vị 410–1,026) trên 5,000 user có submission; 0 user không có submission. Đây là khoảng quan sát được, user còn hoạt động vẫn có thể kéo dài thêm.

**cf1000 — Submission/active user:** Trung bình theo user-tháng là 39.8; từ t0 trở đi là 37.8. Các tháng đầu có rất ít user nên giá trị dao động mạnh.

**cf5000 — Submission/active user:** Trung bình theo user-tháng là 39.7; từ t0 trở đi là 37.5. Các tháng đầu có rất ít user nên giá trị dao động mạnh.

**cf1000 — First AC Practice:** Tổng 187,894 cặp; cao nhất tại 2024-08 với 13,538 cặp.

**cf5000 — First AC Practice:** Tổng 922,079 cặp; cao nhất tại 2024-08 với 61,016 cặp.
