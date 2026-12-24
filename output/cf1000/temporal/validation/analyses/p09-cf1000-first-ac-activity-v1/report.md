# Audit loại hoạt động của First AC

Validation only. Nhãn Practice tái hiện đúng số đã công bố; không đổi candidates, không train, không mở Test.

| Chỉ số | Giá trị |
| --- | ---: |
| Nhãn Solved (Practice) | 13449 |
| User có nhãn (Practice) | 419 |
| Nhãn thêm nếu nhận mọi loại hoạt động | 624 |
| User có nhãn nếu nhận mọi loại | 420 |
| User mới có nhãn | 1 |

| Loại hoạt động nếu được nhận | Nhãn thêm | User có nhãn thêm |
| --- | ---: | ---: |
| CONTESTANT | 0 | 0 |
| OUT_OF_COMPETITION | 0 | 0 |
| VIRTUAL | 624 | 48 |

## Phễu theo loại hoạt động của First AC (số cặp user–bài)

| Loại hoạt động | ambiguous_team_first_ac | label | label_if_allowed | metadata_unverified_at_cutoff | not_candidate_at_cutoff |
| --- | ---: | ---: | ---: | ---: | ---: |
| AMBIGUOUS_TIME | 0 | 0 | 0 | 2 | 1 |
| CONTESTANT | 0 | 0 | 0 | 16428 | 51220 |
| OUT_OF_COMPETITION | 0 | 0 | 0 | 627 | 971 |
| PRACTICE | 3 | 13449 | 0 | 17217 | 123769 |
| VIRTUAL | 108 | 0 | 624 | 6569 | 8913 |

`label` là nhãn Practice hợp lệ. `label_if_allowed` là cặp sẽ thành nhãn nếu loại hoạt động đó được nhận. Các cột còn lại là lý do cặp bị loại ở tầng trước đó (catalog, candidates, trước cutoff, mơ hồ).
