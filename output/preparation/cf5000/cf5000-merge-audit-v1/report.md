# Audit/gộp dữ liệu mở rộng

Trạng thái: STAGED — đã gộp observations, chờ review/temporal adapter.
Gate vẫn PENDING. Không phải feature/as-of dataset hoặc quyền chạy main experiment.

Nguồn: 9; user IDs: 5000; unique submission IDs sau union: 3368187.
Submission IDs có mặt nhiều nguồn: 4487; IDs có nhiều verdict: 0.
Observations thiếu problem ID: 1844; user có lịch sử thiếu identity trước mốc tham chiếu: 126.

| Bảng | Dòng sau exact union | Dòng trùng hoàn toàn đã gỡ |
| --- | ---: | ---: |
| user_aliases | 25474 | 0 |
| submission_versions | 7275888 | 0 |
| submission_observations | 7275888 | 0 |
| problem_versions | 165272 | 215684 |
| contest_versions | 19519 | 0 |
| rating_changes | 170403 | 0 |

## Xung đột cần review

Không phát hiện blocker thuộc các kiểm tra đã hiện thực; không chứng minh mọi alias/đổi tên đã được giải quyết.

Giữ toàn bộ version/verdict và bằng chứng Accepted trên các loại hoạt động. Shared team submissions được giữ; không khử trùng theo submission ID đơn thuần. Missing identity/attribution vẫn cần xử lý bảo thủ trong temporal/labels. per_user.json chỉ mô tả lịch sử, không chọn cohort bằng nhãn tương lai. Consumer một raw manifest cũ từ chối artifact đa nguồn này; bước tích hợp provenance/temporal tiếp theo cần fixture/review riêng. Không xây nhãn Test, không thay protocol/G2 cũ.
