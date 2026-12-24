# Time-aware BPR, Temporal Validation: difficulty fusion

Cùng protocol và seeds với `cf1000-historical-v2-six-methods-v1`. Không mở Test. Số của mỗi user là trung bình các seed; chỉ tính user có nhãn.

## all (419 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.09090 | 0.04063 | 0.32299 | 0.04097 |
| decay_180_difficulty | 0.09482 | 0.04082 | 0.33492 | 0.04114 |
| cf_difficulty | 0.08297 | 0.03910 | 0.30708 | 0.03942 |
| popularity | 0.03331 | 0.01495 | 0.17184 | 0.01520 |
| bpr | 0.07907 | 0.03748 | 0.28958 | 0.03777 |
| hybrid | 0.07773 | 0.03716 | 0.29196 | 0.03746 |
| itemknn | 0.06399 | 0.03018 | 0.23628 | 0.03056 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00391 | [+0.00035; +0.00766] |
| decay_180_difficulty_minus_cf_difficulty | +0.01185 | [+0.00432; +0.01924] |
| decay_180_difficulty_minus_bpr | +0.01574 | [+0.00638; +0.02434] |
| decay_180_minus_cf_difficulty | +0.00793 | [+0.00035; +0.01558] |

## history_0 (1 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| decay_180_difficulty | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| cf_difficulty | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| popularity | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| bpr | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| hybrid | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| itemknn | 0.00000 | 0.00000 | 0.00000 | 0.00000 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00000 | [+0.00000; +0.00000] |
| decay_180_difficulty_minus_cf_difficulty | +0.00000 | [+0.00000; +0.00000] |
| decay_180_difficulty_minus_bpr | +0.00000 | [+0.00000; +0.00000] |
| decay_180_minus_cf_difficulty | +0.00000 | [+0.00000; +0.00000] |

## history_1_9 (12 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.14593 | 0.15311 | 0.30556 | 0.15311 |
| decay_180_difficulty | 0.14229 | 0.15311 | 0.30556 | 0.15311 |
| cf_difficulty | 0.15820 | 0.16025 | 0.30556 | 0.16025 |
| popularity | 0.03741 | 0.03935 | 0.16667 | 0.03935 |
| bpr | 0.15617 | 0.15678 | 0.27778 | 0.15678 |
| hybrid | 0.12579 | 0.15425 | 0.27778 | 0.15425 |
| itemknn | 0.19503 | 0.20412 | 0.33333 | 0.20412 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | -0.00364 | [-0.01091; +0.00000] |
| decay_180_difficulty_minus_cf_difficulty | -0.01591 | [-0.04852; +0.00854] |
| decay_180_difficulty_minus_bpr | -0.01388 | [-0.04637; +0.01024] |
| decay_180_minus_cf_difficulty | -0.01227 | [-0.03767; +0.00854] |

## history_10_39 (45 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.12941 | 0.04714 | 0.30370 | 0.04842 |
| decay_180_difficulty | 0.12972 | 0.04853 | 0.31111 | 0.04994 |
| cf_difficulty | 0.10797 | 0.03437 | 0.25926 | 0.03536 |
| popularity | 0.04479 | 0.02499 | 0.22222 | 0.02608 |
| bpr | 0.10958 | 0.03581 | 0.25185 | 0.03683 |
| hybrid | 0.10862 | 0.03627 | 0.25185 | 0.03730 |
| itemknn | 0.06839 | 0.02243 | 0.15556 | 0.02293 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00031 | [-0.00597; +0.00675] |
| decay_180_difficulty_minus_cf_difficulty | +0.02175 | [-0.00215; +0.04896] |
| decay_180_difficulty_minus_bpr | +0.02014 | [-0.00605; +0.04785] |
| decay_180_minus_cf_difficulty | +0.02144 | [+0.00039; +0.04751] |

## history_40_plus (361 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.08452 | 0.03619 | 0.32687 | 0.03644 |
| decay_180_difficulty | 0.08915 | 0.03624 | 0.33980 | 0.03645 |
| cf_difficulty | 0.07758 | 0.03577 | 0.31394 | 0.03600 |
| popularity | 0.03183 | 0.01292 | 0.16620 | 0.01310 |
| bpr | 0.07293 | 0.03383 | 0.29548 | 0.03402 |
| hybrid | 0.07250 | 0.03348 | 0.29825 | 0.03369 |
| itemknn | 0.05926 | 0.02544 | 0.24377 | 0.02580 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00463 | [+0.00062; +0.00882] |
| decay_180_difficulty_minus_cf_difficulty | +0.01157 | [+0.00349; +0.01960] |
| decay_180_difficulty_minus_bpr | +0.01622 | [+0.00682; +0.02538] |
| decay_180_minus_cf_difficulty | +0.00694 | [-0.00165; +0.01543] |

## last_ac_30d (329 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.09587 | 0.03859 | 0.35360 | 0.03884 |
| decay_180_difficulty | 0.10212 | 0.03958 | 0.37487 | 0.03986 |
| cf_difficulty | 0.08750 | 0.03497 | 0.33941 | 0.03524 |
| popularity | 0.03573 | 0.01288 | 0.18237 | 0.01297 |
| bpr | 0.08148 | 0.03242 | 0.32016 | 0.03266 |
| hybrid | 0.08192 | 0.03284 | 0.32421 | 0.03310 |
| itemknn | 0.06749 | 0.02833 | 0.26444 | 0.02872 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00626 | [+0.00182; +0.01068] |
| decay_180_difficulty_minus_cf_difficulty | +0.01462 | [+0.00658; +0.02266] |
| decay_180_difficulty_minus_bpr | +0.02064 | [+0.01140; +0.02982] |
| decay_180_minus_cf_difficulty | +0.00837 | [+0.00020; +0.01690] |

## last_ac_31_180d (89 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.07357 | 0.04860 | 0.21348 | 0.04942 |
| decay_180_difficulty | 0.06887 | 0.04584 | 0.19101 | 0.04636 |
| cf_difficulty | 0.06715 | 0.05481 | 0.19101 | 0.05543 |
| popularity | 0.02473 | 0.02276 | 0.13483 | 0.02369 |
| bpr | 0.07106 | 0.05660 | 0.17978 | 0.05724 |
| hybrid | 0.06311 | 0.05353 | 0.17603 | 0.05414 |
| itemknn | 0.05177 | 0.03735 | 0.13483 | 0.03779 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | -0.00470 | [-0.00889; -0.00095] |
| decay_180_difficulty_minus_cf_difficulty | +0.00172 | [-0.01597; +0.01737] |
| decay_180_difficulty_minus_bpr | -0.00219 | [-0.02532; +0.01824] |
| decay_180_minus_cf_difficulty | +0.00642 | [-0.01062; +0.02158] |

## last_ac_over_180d (0 user có nhãn)


Tỷ lệ nhãn là bài cold (không có tương tác train): 0.026.

| Run | Tỷ lệ top-10 thuộc contest 2000 (contest lấy cohort) |
| --- | ---: |
| decay_180/seed-0 | 0.0389 |
| decay_180_difficulty/seed-0 | 0.0400 |
| decay_180/seed-1 | 0.0393 |
| decay_180_difficulty/seed-1 | 0.0402 |
| decay_180/seed-2 | 0.0405 |
| decay_180_difficulty/seed-2 | 0.0415 |
| cf_difficulty/seed-0 | 0.0484 |
| cf_difficulty/seed-1 | 0.0372 |
| cf_difficulty/seed-2 | 0.0484 |

## Top 10, 20, 50 (thăm dò, mọi user có nhãn)

| Phương pháp | K | Precision | Recall | NDCG | HitRate | MRR | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| decay_180 | 10 | 0.07979 | 0.04063 | 0.09090 | 0.32299 | 0.15490 | 0.33987 | -50.70370 |
| decay_180 | 20 | 0.07323 | 0.06950 | 0.09343 | 0.42084 | 0.16159 | 0.34737 | -42.35934 |
| decay_180 | 50 | 0.05889 | 0.12680 | 0.10280 | 0.55370 | 0.16593 | 0.36057 | -25.65023 |
| decay_180_difficulty | 10 | 0.08329 | 0.04082 | 0.09482 | 0.33492 | 0.16442 | 0.54636 | 27.30205 |
| decay_180_difficulty | 20 | 0.07673 | 0.06894 | 0.09721 | 0.43357 | 0.17128 | 0.54073 | 29.13428 |
| decay_180_difficulty | 50 | 0.06153 | 0.13228 | 0.10723 | 0.56802 | 0.17554 | 0.54074 | 36.56652 |
| cf_difficulty | 10 | 0.07351 | 0.03910 | 0.08297 | 0.30708 | 0.13849 | 0.50625 | 4.33034 |
| cf_difficulty | 20 | 0.06738 | 0.06385 | 0.08504 | 0.40732 | 0.14531 | 0.50987 | 9.45523 |
| cf_difficulty | 50 | 0.05612 | 0.11971 | 0.09580 | 0.55052 | 0.14999 | 0.51818 | 20.78457 |

## Tiêu chí đã chốt (so với decay_180)

- group: all
- ndcg_relative_change: 0.04306875514990257
- ndcg_within_limit: True
- band_difference: {'mean': 0.21666666666666667, 'ci95': [0.20563607085346214, 0.22745772946859905]}
- band_higher: True
- passed_on_this_dataset: True

Band ratio tăng là hệ quả được dự đoán trước (điểm Difficulty dùng cùng band và profile với metric). Band ratio trong bảng Top K tính trên mọi user có gap hợp lệ.
