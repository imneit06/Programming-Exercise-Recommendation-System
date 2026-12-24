# Audit phễu nhãn temporal Validation

Giữ nguyên split, policy, candidates và nhãn; không train/scoring hoặc mở Test. Đã tái dựng khớp frozen labels/candidate IDs/sensitivity của mọi user.

| Bước | User | Cặp user–problem | User mất từ bước trước | Cặp mất từ bước trước |
| --- | ---: | ---: | ---: | ---: |
| Có hoạt động trong Validation | 469 | 12966 | — | — |
| Có Practice xác minh attribution/identity | 401 | 8428 | 68 | 4538 |
| Có Practice cá nhân, không ghost | 401 | 8428 | 0 | 0 |
| Có Practice AC cá nhân | 386 | 7780 | 15 | 648 |
| Có first-AC Practice cá nhân trong Validation | 381 | 7594 | 5 | 186 |
| Nhãn hợp lệ theo frozen policy | 255 | 4239 | 126 | 3355 |
| Nhãn có ít nhất 1 user AC eligible trong Train (bổ trợ) | 254 | 4177 | 1 | 62 |

Hoạt động đầu phễu tính mọi submission có timestamp trong cửa sổ, kể cả attribution chưa xác minh. Cặp chỉ đếm problem ID đã biết; user có submission thiếu problem ID vẫn được tính active. Các bước Practice dùng version precedence giống production, chỉ có attribution/identity/time xác minh. Các lần retry cùng bài chỉ là một cặp. Chẩn đoán row counts có thể gồm nhiều observation/version.

User không nhãn chỉ có CONTESTANT được quan sát trong cửa sổ: 58. per_user ghi số submission ID theo activity type thô, kể cả attribution chưa xác minh; một submission đổi type giữa versions có thể xuất hiện ở nhiều type. Thống kê loại hoạt động là bổ trợ, không phải phân hoạch user không nhãn.

Bước warm cuối chỉ phân tích độ phủ embedding, không loại nhãn khỏi ground truth. Tổng cold+warm label pairs nằm ở label_support_buckets; cold user chỉ nghĩa không có eligible Train AC.

## User không nhãn — phân hoạch không trùng

| Lý do / nhóm | Số lượng |
| --- | ---: |
| all_first_ac_practice_excluded | 126 |
| no_first_ac_practice | 5 |
| no_individual_practice_ac | 15 |
| no_verified_practice | 68 |
| no_window_activity | 531 |

## Practice AC không phải first-AC Practice hợp lệ

| Lý do / nhóm | Số lượng |
| --- | ---: |
| ambiguous_team_first_ac | 8 |
| first_ac_before_cutoff | 126 |
| first_ac_not_practice | 52 |

## First-AC Practice bị loại theo production labels

| Lý do / nhóm | Số lượng |
| --- | ---: |
| incomplete_or_ambiguous_history | 1026 |
| metadata_unverified_at_cutoff | 2092 |
| not_candidate_at_cutoff | 237 |

## Chi tiết candidates của first-AC Practice bị loại

| Lý do / nhóm | Số lượng |
| --- | ---: |
| missing_rating | 247 |
| outside_historical_catalog | 2340 |

## Support nhãn: số user AC eligible trong Train

| Lý do / nhóm | Số lượng |
| --- | ---: |
| 0 | 62 |
| 1-4 | 306 |
| 20+ | 3172 |
| 5-19 | 699 |

User không nhãn không bị gán Recall=0 trong evaluator. Audit này không đo metric ranking mới hoặc tự chứng minh nguyên nhân điểm thấp; no-label reasons là bước đầu rơi khỏi phễu. Lý do loại cặp ở hai transition có mẫu số riêng, không cộng với nhau như cùng tập.
