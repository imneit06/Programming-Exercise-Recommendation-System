# Audit metadata lúc crawl — Validation

Chỉ thay metadata trong nhánh audit; giữ bằng chứng khả dụng lịch sử, history và first-AC Practice. Không train/scoring, không mở Test temporal, không thay artifacts/protocol chính.

Metadata API đã có sẵn trong dataset, chọn observation mới nhất từng bài không vượt boundary đã freeze. Các observation được chọn trải từ 2026-11-04T16:11:31.892792+00:00 đến 2026-11-04T16:11:31.892792+00:00; đây không phải dữ liệu live hiện tại.

## Metadata

| Thống kê | Số bài |
| --- | ---: |
| historical_problems | 10393 |
| collection_problems | 11488 |
| common | 10374 |
| historical_only | 19 |
| current_only | 1114 |
| current_only_with_rating | 1079 |
| rating_changed | 29 |
| tags_changed | 15 |
| rating_gained | 29 |
| rating_lost | 0 |
| outside_historical_with_contest_ended_before_cutoff | 16 |
| historical_global_candidates | 10105 |
| collection_metadata_global_candidates_with_approved_availability | 10115 |

Bài ngoài catalog lịch sử được đếm riêng. Contest đã kết thúc không thay thế bằng chứng membership lịch sử; nhóm này chưa được đưa vào candidates/nhãn.

## Validation

| Nhánh | Candidates (cặp) | Nhãn dương | User có nhãn | User không nhãn |
| --- | ---: | ---: | ---: | ---: |
| historical | 9888807 | 4239 | 255 | 745 |
| metadata_at_collection | 9897738 | 4471 | 273 | 727 |

Baseline đã tái dựng khớp toàn bộ frozen Validation labels, gồm sensitivity. Các thay đổi cộng/trừ theo user nằm trong summary/per_user; rating_changed gồm cả chuyển thiếu/có rating.

Đây là metadata hồi cứu tại lúc crawl, không được coi là historically available. Audit đo độ phủ, không đo Recall/NDCG hoặc ảnh hưởng số học tới profile/scoring. Thêm nhãn/candidates không bảo đảm metric ranking tăng. Bài ngoài availability evidence cần review riêng trước bất kỳ thử nghiệm nới policy. Các nhãn audit chỉ thuộc nhánh evaluator/audit.
