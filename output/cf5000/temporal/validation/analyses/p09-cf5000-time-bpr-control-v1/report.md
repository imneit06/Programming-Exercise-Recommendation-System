# Time-aware BPR, Temporal Validation: control

Cùng protocol và seeds với `cf5000-historical-v2-six-methods-top50-v1`. Không mở Test. Số của mỗi user là trung bình các seed; chỉ tính user có nhãn.

**Cổng 1: ĐẠT** — NDCG@10 không decay 0.08720 / BPR đã công bố 0.08610 = 1.013 (ngưỡng 0.95). Trùng top-10 với BPR đã công bố 0.476; giữa các seed của BPR đã công bố 0.477.

## all (2405 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.08720 | 0.03132 | 0.31920 | 0.03141 |
| popularity | 0.04086 | 0.01504 | 0.19584 | 0.01510 |
| bpr | 0.08610 | 0.03042 | 0.31684 | 0.03051 |
| hybrid | 0.08659 | 0.03014 | 0.31462 | 0.03021 |
| itemknn | 0.06973 | 0.02383 | 0.23867 | 0.02389 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00110 | [-0.00099; +0.00321] |

## not_in_earlier_cohort (1897 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.08742 | 0.03114 | 0.31594 | 0.03123 |
| popularity | 0.03964 | 0.01398 | 0.19083 | 0.01403 |
| bpr | 0.08685 | 0.03030 | 0.31629 | 0.03038 |
| hybrid | 0.08784 | 0.03070 | 0.31611 | 0.03078 |
| itemknn | 0.06632 | 0.02349 | 0.23247 | 0.02354 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00057 | [-0.00195; +0.00304] |

## history_0 (9 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| popularity | 0.02787 | 0.06296 | 0.22222 | 0.06296 |
| bpr | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| hybrid | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| itemknn | 0.00000 | 0.00000 | 0.00000 | 0.00000 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00000 | [+0.00000; +0.00000] |

## history_1_9 (72 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.06262 | 0.06862 | 0.18056 | 0.06958 |
| popularity | 0.03742 | 0.04006 | 0.19444 | 0.04062 |
| bpr | 0.06211 | 0.06842 | 0.18056 | 0.06938 |
| hybrid | 0.05705 | 0.06080 | 0.17130 | 0.06166 |
| itemknn | 0.04842 | 0.04380 | 0.13889 | 0.04441 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00050 | [-0.00694; +0.00714] |

## history_10_39 (328 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.08950 | 0.04129 | 0.25102 | 0.04136 |
| popularity | 0.04072 | 0.03192 | 0.20122 | 0.03192 |
| bpr | 0.08568 | 0.04343 | 0.25102 | 0.04350 |
| hybrid | 0.09045 | 0.04572 | 0.26423 | 0.04577 |
| itemknn | 0.07631 | 0.04319 | 0.19817 | 0.04319 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00381 | [-0.00093; +0.00903] |

## history_40_plus (1996 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.08810 | 0.02847 | 0.33684 | 0.02855 |
| popularity | 0.04106 | 0.01114 | 0.19489 | 0.01121 |
| bpr | 0.08742 | 0.02705 | 0.33400 | 0.02712 |
| hybrid | 0.08742 | 0.02661 | 0.32949 | 0.02667 |
| itemknn | 0.06974 | 0.02004 | 0.25000 | 0.02009 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00068 | [-0.00181; +0.00305] |

## last_ac_30d (1727 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.09563 | 0.02724 | 0.35823 | 0.02732 |
| popularity | 0.04415 | 0.01219 | 0.21309 | 0.01224 |
| bpr | 0.09465 | 0.02626 | 0.35862 | 0.02634 |
| hybrid | 0.09480 | 0.02585 | 0.35051 | 0.02592 |
| itemknn | 0.07487 | 0.01969 | 0.26346 | 0.01974 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00098 | [-0.00174; +0.00374] |

## last_ac_31_180d (666 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.06676 | 0.04212 | 0.22272 | 0.04225 |
| popularity | 0.03269 | 0.02183 | 0.15165 | 0.02194 |
| bpr | 0.06530 | 0.04143 | 0.21321 | 0.04155 |
| hybrid | 0.06680 | 0.04163 | 0.22673 | 0.04176 |
| itemknn | 0.05744 | 0.03450 | 0.17718 | 0.03461 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00146 | [-0.00199; +0.00477] |

## last_ac_over_180d (3 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.03383 | 0.07407 | 0.22222 | 0.07407 |
| popularity | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| bpr | 0.03815 | 0.07407 | 0.22222 | 0.07407 |
| hybrid | 0.01738 | 0.03704 | 0.11111 | 0.03704 |
| itemknn | 0.04935 | 0.11111 | 0.33333 | 0.11111 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | -0.00432 | [-0.01297; +0.00000] |

Tỷ lệ nhãn là bài cold (không có tương tác train): 0.005.

| Run | Tỷ lệ top-10 thuộc contest 2000 (contest lấy cohort) |
| --- | ---: |
| control/seed-0 | 0.0475 |
| control/seed-1 | 0.0494 |
| control/seed-2 | 0.0433 |
