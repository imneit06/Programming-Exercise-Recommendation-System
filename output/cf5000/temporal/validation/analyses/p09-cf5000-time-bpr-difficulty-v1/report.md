# Time-aware BPR, Temporal Validation: difficulty fusion

Cùng protocol và seeds với `cf5000-historical-v2-six-methods-top50-v1`. Không mở Test. Số của mỗi user là trung bình các seed; chỉ tính user có nhãn.

## all (2405 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.09458 | 0.03495 | 0.34151 | 0.03505 |
| decay_180_difficulty | 0.09831 | 0.03667 | 0.34414 | 0.03676 |
| cf_difficulty | 0.08974 | 0.03114 | 0.32003 | 0.03122 |
| popularity | 0.04086 | 0.01504 | 0.19584 | 0.01510 |
| bpr | 0.08610 | 0.03042 | 0.31684 | 0.03051 |
| hybrid | 0.08659 | 0.03014 | 0.31462 | 0.03021 |
| itemknn | 0.06973 | 0.02383 | 0.23867 | 0.02389 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00373 | [+0.00202; +0.00544] |
| decay_180_difficulty_minus_cf_difficulty | +0.00857 | [+0.00522; +0.01206] |
| decay_180_difficulty_minus_bpr | +0.01221 | [+0.00833; +0.01600] |
| decay_180_minus_cf_difficulty | +0.00483 | [+0.00134; +0.00853] |

## not_in_earlier_cohort (1897 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.09418 | 0.03434 | 0.34142 | 0.03445 |
| decay_180_difficulty | 0.09814 | 0.03672 | 0.34300 | 0.03681 |
| cf_difficulty | 0.09071 | 0.03135 | 0.31892 | 0.03143 |
| popularity | 0.03964 | 0.01398 | 0.19083 | 0.01403 |
| bpr | 0.08685 | 0.03030 | 0.31629 | 0.03038 |
| hybrid | 0.08784 | 0.03070 | 0.31611 | 0.03078 |
| itemknn | 0.06632 | 0.02349 | 0.23247 | 0.02354 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00397 | [+0.00203; +0.00590] |
| decay_180_difficulty_minus_cf_difficulty | +0.00744 | [+0.00373; +0.01151] |
| decay_180_difficulty_minus_bpr | +0.01130 | [+0.00701; +0.01561] |
| decay_180_minus_cf_difficulty | +0.00347 | [-0.00050; +0.00752] |

## history_0 (9 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| decay_180_difficulty | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| cf_difficulty | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| popularity | 0.02787 | 0.06296 | 0.22222 | 0.06296 |
| bpr | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| hybrid | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| itemknn | 0.00000 | 0.00000 | 0.00000 | 0.00000 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00000 | [+0.00000; +0.00000] |
| decay_180_difficulty_minus_cf_difficulty | +0.00000 | [+0.00000; +0.00000] |
| decay_180_difficulty_minus_bpr | +0.00000 | [+0.00000; +0.00000] |
| decay_180_minus_cf_difficulty | +0.00000 | [+0.00000; +0.00000] |

## history_1_9 (72 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.06281 | 0.06866 | 0.18981 | 0.06963 |
| decay_180_difficulty | 0.06929 | 0.08444 | 0.23148 | 0.08563 |
| cf_difficulty | 0.05736 | 0.06147 | 0.17130 | 0.06234 |
| popularity | 0.03742 | 0.04006 | 0.19444 | 0.04062 |
| bpr | 0.06211 | 0.06842 | 0.18056 | 0.06938 |
| hybrid | 0.05705 | 0.06080 | 0.17130 | 0.06166 |
| itemknn | 0.04842 | 0.04380 | 0.13889 | 0.04441 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00648 | [+0.00010; +0.01440] |
| decay_180_difficulty_minus_cf_difficulty | +0.01194 | [-0.00227; +0.03077] |
| decay_180_difficulty_minus_bpr | +0.00718 | [-0.00301; +0.01768] |
| decay_180_minus_cf_difficulty | +0.00546 | [-0.00994; +0.02596] |

## history_10_39 (328 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.10272 | 0.05723 | 0.29573 | 0.05727 |
| decay_180_difficulty | 0.10645 | 0.05944 | 0.30386 | 0.05946 |
| cf_difficulty | 0.08869 | 0.04536 | 0.26423 | 0.04541 |
| popularity | 0.04072 | 0.03192 | 0.20122 | 0.03192 |
| bpr | 0.08568 | 0.04343 | 0.25102 | 0.04350 |
| hybrid | 0.09045 | 0.04572 | 0.26423 | 0.04577 |
| itemknn | 0.07631 | 0.04319 | 0.19817 | 0.04319 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00373 | [+0.00020; +0.00770] |
| decay_180_difficulty_minus_cf_difficulty | +0.01775 | [+0.00793; +0.02743] |
| decay_180_difficulty_minus_bpr | +0.02076 | [+0.00994; +0.03130] |
| decay_180_minus_cf_difficulty | +0.01403 | [+0.00433; +0.02422] |

## history_40_plus (1996 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.09481 | 0.03022 | 0.35605 | 0.03032 |
| decay_180_difficulty | 0.09846 | 0.03137 | 0.35638 | 0.03145 |
| cf_difficulty | 0.09149 | 0.02785 | 0.33601 | 0.02792 |
| popularity | 0.04106 | 0.01114 | 0.19489 | 0.01121 |
| bpr | 0.08742 | 0.02705 | 0.33400 | 0.02712 |
| hybrid | 0.08742 | 0.02661 | 0.32949 | 0.02667 |
| itemknn | 0.06974 | 0.02004 | 0.25000 | 0.02009 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00365 | [+0.00174; +0.00561] |
| decay_180_difficulty_minus_cf_difficulty | +0.00697 | [+0.00312; +0.01078] |
| decay_180_difficulty_minus_bpr | +0.01104 | [+0.00688; +0.01503] |
| decay_180_minus_cf_difficulty | +0.00332 | [-0.00067; +0.00726] |

## last_ac_30d (1727 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.10295 | 0.02927 | 0.38178 | 0.02937 |
| decay_180_difficulty | 0.10644 | 0.03104 | 0.38081 | 0.03112 |
| cf_difficulty | 0.09839 | 0.02653 | 0.35958 | 0.02660 |
| popularity | 0.04415 | 0.01219 | 0.21309 | 0.01224 |
| bpr | 0.09465 | 0.02626 | 0.35862 | 0.02634 |
| hybrid | 0.09480 | 0.02585 | 0.35051 | 0.02592 |
| itemknn | 0.07487 | 0.01969 | 0.26346 | 0.01974 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00349 | [+0.00148; +0.00563] |
| decay_180_difficulty_minus_cf_difficulty | +0.00805 | [+0.00395; +0.01234] |
| decay_180_difficulty_minus_bpr | +0.01179 | [+0.00736; +0.01637] |
| decay_180_minus_cf_difficulty | +0.00455 | [+0.00027; +0.00901] |

## last_ac_31_180d (666 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.07451 | 0.05013 | 0.24274 | 0.05028 |
| decay_180_difficulty | 0.07886 | 0.05159 | 0.25425 | 0.05174 |
| cf_difficulty | 0.06877 | 0.04332 | 0.22222 | 0.04345 |
| popularity | 0.03269 | 0.02183 | 0.15165 | 0.02194 |
| bpr | 0.06530 | 0.04143 | 0.21321 | 0.04155 |
| hybrid | 0.06680 | 0.04163 | 0.22673 | 0.04176 |
| itemknn | 0.05744 | 0.03450 | 0.17718 | 0.03461 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00435 | [+0.00148; +0.00744] |
| decay_180_difficulty_minus_cf_difficulty | +0.01009 | [+0.00375; +0.01657] |
| decay_180_difficulty_minus_bpr | +0.01356 | [+0.00671; +0.02087] |
| decay_180_minus_cf_difficulty | +0.00574 | [-0.00042; +0.01193] |

## last_ac_over_180d (3 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.01570 | 0.03704 | 0.11111 | 0.03704 |
| decay_180_difficulty | 0.03077 | 0.07407 | 0.22222 | 0.07407 |
| cf_difficulty | 0.03595 | 0.07407 | 0.22222 | 0.07407 |
| popularity | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| bpr | 0.03815 | 0.07407 | 0.22222 | 0.07407 |
| hybrid | 0.01738 | 0.03704 | 0.11111 | 0.03704 |
| itemknn | 0.04935 | 0.11111 | 0.33333 | 0.11111 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.01507 | [+0.00000; +0.04522] |
| decay_180_difficulty_minus_cf_difficulty | -0.00519 | [-0.01556; +0.00000] |
| decay_180_difficulty_minus_bpr | -0.00738 | [-0.02215; +0.00000] |
| decay_180_minus_cf_difficulty | -0.02026 | [-0.06077; +0.00000] |

Tỷ lệ nhãn là bài cold (không có tương tác train): 0.005.

| Run | Tỷ lệ top-10 thuộc contest 2000 (contest lấy cohort) |
| --- | ---: |
| decay_180/seed-0 | 0.0389 |
| decay_180_difficulty/seed-0 | 0.0368 |
| decay_180/seed-1 | 0.0376 |
| decay_180_difficulty/seed-1 | 0.0351 |
| decay_180/seed-2 | 0.0388 |
| decay_180_difficulty/seed-2 | 0.0368 |
| cf_difficulty/seed-0 | 0.0439 |
| cf_difficulty/seed-1 | 0.0407 |
| cf_difficulty/seed-2 | 0.0424 |

## Top 10, 20, 50 (thăm dò, mọi user có nhãn)

| Phương pháp | K | Precision | Recall | NDCG | HitRate | MRR | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| decay_180 | 10 | 0.08574 | 0.03495 | 0.09458 | 0.34151 | 0.16121 | 0.28421 | 34.59037 |
| decay_180 | 20 | 0.07884 | 0.05993 | 0.09565 | 0.44116 | 0.16814 | 0.28400 | 42.26939 |
| decay_180 | 50 | 0.06696 | 0.11503 | 0.10367 | 0.58073 | 0.17263 | 0.28441 | 59.63052 |
| decay_180_difficulty | 10 | 0.08862 | 0.03667 | 0.09831 | 0.34414 | 0.16477 | 0.46477 | 48.17151 |
| decay_180_difficulty | 20 | 0.08027 | 0.06055 | 0.09821 | 0.43867 | 0.17131 | 0.45141 | 49.19086 |
| decay_180_difficulty | 50 | 0.06746 | 0.11485 | 0.10534 | 0.57685 | 0.17579 | 0.43898 | 54.69942 |
| cf_difficulty | 10 | 0.08054 | 0.03114 | 0.08974 | 0.32003 | 0.15754 | 0.46246 | 26.27667 |
| cf_difficulty | 20 | 0.07464 | 0.05423 | 0.09073 | 0.41927 | 0.16440 | 0.44598 | 30.05352 |
| cf_difficulty | 50 | 0.06457 | 0.10634 | 0.09867 | 0.55745 | 0.16880 | 0.42413 | 39.44905 |

## Tiêu chí đã chốt (so với decay_180)

- group: not_in_earlier_cohort
- ndcg_relative_change: 0.0421173227688945
- ndcg_within_limit: True
- band_difference: {'mean': 0.1937433155080214, 'ci95': [0.18921524064171122, 0.19868226381461676]}
- band_higher: True
- passed_on_this_dataset: True

Band ratio tăng là hệ quả được dự đoán trước (điểm Difficulty dùng cùng band và profile với metric). Band ratio trong bảng Top K tính trên mọi user có gap hợp lệ.
