# Audit loại hoạt động của First AC

Validation only. Nhãn Practice tái hiện đúng số đã công bố; không đổi candidates, không train, không mở Test.

| Chỉ số | Giá trị |
| --- | ---: |
| Nhãn Solved (Practice) | 106743 |
| User có nhãn (Practice) | 2405 |
| Nhãn thêm nếu nhận mọi loại hoạt động | 5396 |
| User có nhãn nếu nhận mọi loại | 2420 |
| User mới có nhãn | 15 |

| Loại hoạt động nếu được nhận | Nhãn thêm | User có nhãn thêm |
| --- | ---: | ---: |
| CONTESTANT | 0 | 0 |
| OUT_OF_COMPETITION | 0 | 0 |
| VIRTUAL | 5396 | 420 |

## Phễu theo loại hoạt động của First AC (số cặp user–bài)

| Loại hoạt động | ambiguous_team_first_ac | label | label_if_allowed | metadata_unverified_at_cutoff | not_candidate_at_cutoff |
| --- | ---: | ---: | ---: | ---: | ---: |
| AMBIGUOUS_TIME | 0 | 0 | 0 | 5 | 4 |
| CONTESTANT | 0 | 0 | 0 | 82453 | 256253 |
| OUT_OF_COMPETITION | 0 | 0 | 0 | 2783 | 4877 |
| PRACTICE | 8 | 106743 | 0 | 85652 | 568590 |
| VIRTUAL | 469 | 0 | 5396 | 29773 | 40477 |

`label` là nhãn Practice hợp lệ. `label_if_allowed` là cặp sẽ thành nhãn nếu loại hoạt động đó được nhận. Các cột còn lại là lý do cặp bị loại ở tầng trước đó (catalog, candidates, trước cutoff, mơ hồ).
