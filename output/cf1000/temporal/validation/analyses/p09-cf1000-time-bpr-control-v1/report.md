# Time-aware BPR, Temporal Validation: control

Cùng protocol và seeds với `cf1000-historical-v2-six-methods-v1`. Không mở Test. Số của mỗi user là trung bình các seed; chỉ tính user có nhãn.

**Cổng 1: ĐẠT** — NDCG@10 không decay 0.07795 / BPR đã công bố 0.07907 = 0.986 (ngưỡng 0.95). Trùng top-10 với BPR đã công bố 0.473; giữa các seed của BPR đã công bố 0.468.

## all (419 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.07795 | 0.03520 | 0.29276 | 0.03560 |
| popularity | 0.03331 | 0.01495 | 0.17184 | 0.01520 |
| bpr | 0.07907 | 0.03748 | 0.28958 | 0.03777 |
| hybrid | 0.07773 | 0.03716 | 0.29196 | 0.03746 |
| itemknn | 0.06399 | 0.03018 | 0.23628 | 0.03056 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | -0.00112 | [-0.00632; +0.00422] |

## history_0 (1 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| popularity | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| bpr | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| hybrid | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| itemknn | 0.00000 | 0.00000 | 0.00000 | 0.00000 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00000 | [+0.00000; +0.00000] |

## history_1_9 (12 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.16312 | 0.17066 | 0.33333 | 0.17066 |
| popularity | 0.03741 | 0.03935 | 0.16667 | 0.03935 |
| bpr | 0.15617 | 0.15678 | 0.27778 | 0.15678 |
| hybrid | 0.12579 | 0.15425 | 0.27778 | 0.15425 |
| itemknn | 0.19503 | 0.20412 | 0.33333 | 0.20412 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00695 | [-0.00473; +0.02243] |

## history_10_39 (45 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.10240 | 0.03147 | 0.22963 | 0.03228 |
| popularity | 0.04479 | 0.02499 | 0.22222 | 0.02608 |
| bpr | 0.10958 | 0.03581 | 0.25185 | 0.03683 |
| hybrid | 0.10862 | 0.03627 | 0.25185 | 0.03730 |
| itemknn | 0.06839 | 0.02243 | 0.15556 | 0.02293 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | -0.00718 | [-0.02108; +0.00447] |

## history_40_plus (361 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.07229 | 0.03127 | 0.30009 | 0.03160 |
| popularity | 0.03183 | 0.01292 | 0.16620 | 0.01310 |
| bpr | 0.07293 | 0.03383 | 0.29548 | 0.03402 |
| hybrid | 0.07250 | 0.03348 | 0.29825 | 0.03369 |
| itemknn | 0.05926 | 0.02544 | 0.24377 | 0.02580 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | -0.00064 | [-0.00657; +0.00541] |

## last_ac_30d (329 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.07989 | 0.03141 | 0.32523 | 0.03169 |
| popularity | 0.03573 | 0.01288 | 0.18237 | 0.01297 |
| bpr | 0.08148 | 0.03242 | 0.32016 | 0.03266 |
| hybrid | 0.08192 | 0.03284 | 0.32421 | 0.03310 |
| itemknn | 0.06749 | 0.02833 | 0.26444 | 0.02872 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | -0.00159 | [-0.00808; +0.00474] |

## last_ac_31_180d (89 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| control | 0.07167 | 0.04963 | 0.17603 | 0.05058 |
| popularity | 0.02473 | 0.02276 | 0.13483 | 0.02369 |
| bpr | 0.07106 | 0.05660 | 0.17978 | 0.05724 |
| hybrid | 0.06311 | 0.05353 | 0.17603 | 0.05414 |
| itemknn | 0.05177 | 0.03735 | 0.13483 | 0.03779 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| control_minus_bpr | +0.00061 | [-0.00586; +0.00769] |

## last_ac_over_180d (0 user có nhãn)


Tỷ lệ nhãn là bài cold (không có tương tác train): 0.026.

| Run | Tỷ lệ top-10 thuộc contest 2000 (contest lấy cohort) |
| --- | ---: |
| control/seed-0 | 0.0454 |
| control/seed-1 | 0.0475 |
| control/seed-2 | 0.0476 |
