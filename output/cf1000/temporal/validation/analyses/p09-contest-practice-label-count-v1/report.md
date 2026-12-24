# Audit nguồn định danh và bằng chứng ngoài catalog

Validation only; frozen labels/candidate IDs/sensitivity và tập phân tích audit phễu đều khớp. Không sửa raw/normalized/labels/candidates, không train/scoring hoặc mở Test.

## Bản ghi thiếu problem ID

434 observations, 193 submission IDs, 35 user. Raw được đối chiếu ID + payload SHA256 và chỉ chiếu trường định danh, không xuất handles. 

| Nhóm raw | Observations |
| --- | ---: |
| named_problemset_without_contest_id | 434 |

raw_valid_key_normalized_missing là dấu hiệu mất khóa trong normalize cần kiểm tra. Named problemset không có contestId có thể thuộc namespace khác; không ghép theo tên/index. Top-level contestId chỉ là gợi ý cần review, không tự phục hồi problem ID hoặc nhãn.

## First-AC Practice ngoài historical catalog

| Nhóm bằng chứng | Unique problems | Cặp user–problem | Đồng thời history ambiguous |
| --- | ---: | ---: | ---: |
| contest_ended_before_cutoff_only | 8 | 8 | 2 |
| contest_starts_at_or_after_cutoff | 86 | 1974 | 162 |
| insufficient_time_evidence | 126 | 138 | 41 |
| pre_cutoff_presence_evidence | 179 | 220 | 43 |

Submission trước cutoff/older archive là bằng chứng tồn tại được tái dựng, chưa tự chứng minh Practice Availability. Calendar start sau cutoff chỉ phù hợp với giả thuyết bài mới, không chứng minh ngày bài thực sự mở. Contest end trước cutoff đơn lẻ không thay thế catalog membership. Metadata/calendar quan sát lúc crawl là hồi cứu, không công bố thành feature lịch sử. Event evidence chỉ từ cohort frozen, đến trước Validation end; thiếu event trước cutoff không chứng minh bài chưa tồn tại. Các nhóm là mô tả evidence, không phải danh sách bài được phép thêm vào candidates.

Ambiguous-history pairs là subset của outside pairs; không cộng hai nguyên nhân loại. Missing-ID observations/versions/submissions/user là các đơn vị khác nhau, không coi là số nhãn phục hồi. Không có Recall/NDCG mới hoặc kết luận split sai từ audit này.

## Tái tạo nhãn với định danh acmsguru

Kết quả bổ trợ trên candidates cố định của Validation.

| Chỉ số | Giá trị |
| --- | ---: |
| resolved_observations | 434 |
| unresolved_observations | 0 |
| resolved_submissions | 193 |
| ambiguous_first_practice_pairs | 1026 |
| baseline_labels | 4239 |
| replayed_labels | 5007 |
| added_labels | 768 |
| baseline_users | 255 |
| replayed_users | 277 |
| newly_labelled_users | 22 |

| Lý do vẫn bị loại | Số cặp |
| --- | ---: |
| metadata_unverified_at_cutoff | 248 |
| not_candidate_at_cutoff | 10 |

## First-AC Practice và Contest + Practice

Cùng lịch sử đã nhận diện acmsguru, cutoff và candidates của Validation. Contest dùng participantType CONTESTANT.

| Chỉ số | Giá trị |
| --- | ---: |
| practice_labels | 5007 |
| contest_practice_labels | 5007 |
| added_labels | 0 |
| practice_users | 277 |
| contest_practice_users | 277 |
| newly_labelled_users | 0 |
| users_with_added_labels | 0 |
