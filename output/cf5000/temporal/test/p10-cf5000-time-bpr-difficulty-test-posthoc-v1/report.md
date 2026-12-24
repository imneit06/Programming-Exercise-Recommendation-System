# Time-aware BPR h=180 + Difficulty, Temporal Test (hậu kiểm lần hai)

So với `cf5000-historical-v2-top50-v1`, cùng candidates, nhãn và seeds. Đây là **hậu kiểm lần hai**: bản kết hợp được chọn sau khi đã thấy số Test của cả hai thành phần. Không tuning theo kết quả này.

## Tiêu chí đã chốt trên Validation (so với decay_180)

- group: not_in_earlier_cohort
- ndcg_relative_change: 0.001700082449295338
- ndcg_within_limit: True
- band_difference: {'mean': 0.2130674692751442, 'ci95': [0.20744920993227994, 0.218510158013544]}
- band_higher: True
- passed_on_this_dataset: True

## all (1698 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 0.07662 | 0.03718 | 0.28818 | 0.03728 |
| decay_180 | 0.07637 | 0.03733 | 0.28975 | 0.03744 |
| bpr | 0.06055 | 0.02979 | 0.25775 | 0.02990 |
| cf_difficulty | 0.06200 | 0.02952 | 0.26227 | 0.02961 |
| hybrid | 0.05950 | 0.02895 | 0.25108 | 0.02903 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00025 | [-0.00157; +0.00203] |
| decay_180_difficulty_minus_cf_difficulty | +0.01462 | [+0.01041; +0.01885] |
| decay_180_difficulty_minus_bpr | +0.01607 | [+0.01131; +0.02083] |
| decay_180_difficulty_minus_hybrid | +0.01713 | [+0.01268; +0.02166] |

## not_in_earlier_cohort (1340 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 0.07620 | 0.03656 | 0.28756 | 0.03666 |
| decay_180 | 0.07607 | 0.03692 | 0.28856 | 0.03704 |
| bpr | 0.05988 | 0.02914 | 0.25771 | 0.02928 |
| cf_difficulty | 0.06111 | 0.02886 | 0.26144 | 0.02896 |
| hybrid | 0.05821 | 0.02701 | 0.24801 | 0.02710 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00013 | [-0.00188; +0.00220] |
| decay_180_difficulty_minus_cf_difficulty | +0.01510 | [+0.01047; +0.01967] |
| decay_180_difficulty_minus_bpr | +0.01632 | [+0.01106; +0.02162] |
| decay_180_difficulty_minus_hybrid | +0.01800 | [+0.01311; +0.02291] |

## history_0 (1 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| decay_180 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| bpr | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| cf_difficulty | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| hybrid | 0.00000 | 0.00000 | 0.00000 | 0.00000 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00000 | [+0.00000; +0.00000] |
| decay_180_difficulty_minus_cf_difficulty | +0.00000 | [+0.00000; +0.00000] |
| decay_180_difficulty_minus_bpr | +0.00000 | [+0.00000; +0.00000] |
| decay_180_difficulty_minus_hybrid | +0.00000 | [+0.00000; +0.00000] |

## history_1_9 (25 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 0.08218 | 0.07044 | 0.22667 | 0.07044 |
| decay_180 | 0.07710 | 0.06811 | 0.21333 | 0.06811 |
| bpr | 0.07159 | 0.04490 | 0.16000 | 0.04490 |
| cf_difficulty | 0.07679 | 0.04782 | 0.16000 | 0.04782 |
| hybrid | 0.07128 | 0.04735 | 0.17333 | 0.04735 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00508 | [+0.00000; +0.01337] |
| decay_180_difficulty_minus_cf_difficulty | +0.00538 | [-0.06903; +0.07899] |
| decay_180_difficulty_minus_bpr | +0.01059 | [-0.06582; +0.08969] |
| decay_180_difficulty_minus_hybrid | +0.01089 | [-0.05917; +0.08832] |

## history_10_39 (113 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 0.08119 | 0.08535 | 0.21534 | 0.08611 |
| decay_180 | 0.08005 | 0.08537 | 0.20944 | 0.08614 |
| bpr | 0.07472 | 0.07746 | 0.19174 | 0.07815 |
| cf_difficulty | 0.07149 | 0.07640 | 0.19174 | 0.07708 |
| hybrid | 0.06627 | 0.06670 | 0.18289 | 0.06730 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00114 | [-0.00303; +0.00528] |
| decay_180_difficulty_minus_cf_difficulty | +0.00970 | [-0.00465; +0.02497] |
| decay_180_difficulty_minus_bpr | +0.00647 | [-0.00874; +0.02217] |
| decay_180_difficulty_minus_hybrid | +0.01492 | [-0.00247; +0.03492] |

## history_40_plus (1559 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 0.07625 | 0.03318 | 0.29463 | 0.03326 |
| decay_180 | 0.07614 | 0.03338 | 0.29699 | 0.03346 |
| bpr | 0.05939 | 0.02611 | 0.26427 | 0.02621 |
| cf_difficulty | 0.06112 | 0.02585 | 0.26919 | 0.02592 |
| hybrid | 0.05885 | 0.02593 | 0.25743 | 0.02600 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00011 | [-0.00182; +0.00205] |
| decay_180_difficulty_minus_cf_difficulty | +0.01513 | [+0.01091; +0.01941] |
| decay_180_difficulty_minus_bpr | +0.01686 | [+0.01202; +0.02173] |
| decay_180_difficulty_minus_hybrid | +0.01740 | [+0.01294; +0.02197] |

## last_ac_30d (1175 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 0.08655 | 0.03393 | 0.33418 | 0.03402 |
| decay_180 | 0.08629 | 0.03295 | 0.33191 | 0.03306 |
| bpr | 0.06619 | 0.02521 | 0.29418 | 0.02529 |
| cf_difficulty | 0.06842 | 0.02564 | 0.30099 | 0.02572 |
| hybrid | 0.06649 | 0.02590 | 0.28738 | 0.02598 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00026 | [-0.00204; +0.00251] |
| decay_180_difficulty_minus_cf_difficulty | +0.01814 | [+0.01293; +0.02348] |
| decay_180_difficulty_minus_bpr | +0.02036 | [+0.01458; +0.02629] |
| decay_180_difficulty_minus_hybrid | +0.02007 | [+0.01450; +0.02570] |

## last_ac_31_180d (396 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 0.05420 | 0.03870 | 0.18603 | 0.03884 |
| decay_180 | 0.05287 | 0.04169 | 0.19444 | 0.04182 |
| bpr | 0.04434 | 0.03253 | 0.17508 | 0.03278 |
| cf_difficulty | 0.04539 | 0.03209 | 0.17593 | 0.03221 |
| hybrid | 0.04132 | 0.02818 | 0.17340 | 0.02829 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | +0.00133 | [-0.00235; +0.00497] |
| decay_180_difficulty_minus_cf_difficulty | +0.00881 | [+0.00123; +0.01640] |
| decay_180_difficulty_minus_bpr | +0.00986 | [+0.00050; +0.01909] |
| decay_180_difficulty_minus_hybrid | +0.01288 | [+0.00484; +0.02090] |

## last_ac_over_180d (126 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 0.05506 | 0.06304 | 0.18254 | 0.06304 |
| decay_180 | 0.05835 | 0.06477 | 0.19841 | 0.06477 |
| bpr | 0.05945 | 0.06411 | 0.17989 | 0.06411 |
| cf_difficulty | 0.05490 | 0.05792 | 0.17460 | 0.05792 |
| hybrid | 0.05190 | 0.05995 | 0.15873 | 0.05995 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_difficulty_minus_decay_180 | -0.00329 | [-0.00878; +0.00158] |
| decay_180_difficulty_minus_cf_difficulty | +0.00016 | [-0.01122; +0.01058] |
| decay_180_difficulty_minus_bpr | -0.00439 | [-0.01883; +0.00888] |
| decay_180_difficulty_minus_hybrid | +0.00317 | [-0.01185; +0.01898] |

## Top 10, 20, 50 (solved)

| Phương pháp | K | Precision | Recall | NDCG | HitRate | MRR | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 10 | 0.06747 | 0.03718 | 0.07662 | 0.28818 | 0.13361 | 0.47211 | 50.39862 |
| decay_180_difficulty | 20 | 0.06179 | 0.06443 | 0.08044 | 0.38928 | 0.14053 | 0.45702 | 52.59740 |
| decay_180_difficulty | 50 | 0.05117 | 0.11740 | 0.09183 | 0.51669 | 0.14465 | 0.43742 | 57.27188 |
| decay_180 | 10 | 0.06714 | 0.03733 | 0.07637 | 0.28975 | 0.13462 | 0.27675 | 34.30564 |
| decay_180 | 20 | 0.06153 | 0.06345 | 0.07987 | 0.38810 | 0.14143 | 0.27578 | 42.49175 |
| decay_180 | 50 | 0.05193 | 0.11879 | 0.09212 | 0.52258 | 0.14574 | 0.27401 | 58.10514 |
| bpr | 10 | 0.05510 | 0.02979 | 0.06055 | 0.25775 | 0.10591 | 0.26821 | -2.17763 |
| bpr | 20 | 0.05113 | 0.05137 | 0.06421 | 0.35787 | 0.11285 | 0.27141 | 9.86286 |
| bpr | 50 | 0.04397 | 0.09952 | 0.07548 | 0.49607 | 0.11733 | 0.27060 | 31.85714 |
| cf_difficulty | 10 | 0.05616 | 0.02952 | 0.06200 | 0.26227 | 0.11118 | 0.47029 | 31.94487 |
| cf_difficulty | 20 | 0.05245 | 0.05443 | 0.06630 | 0.36710 | 0.11832 | 0.45387 | 34.73666 |
| cf_difficulty | 50 | 0.04482 | 0.10288 | 0.07747 | 0.49391 | 0.12242 | 0.43010 | 41.23131 |
| hybrid | 10 | 0.05373 | 0.02895 | 0.05950 | 0.25108 | 0.10573 | 0.45139 | 31.98217 |
| hybrid | 20 | 0.05015 | 0.05146 | 0.06328 | 0.35080 | 0.11262 | 0.43682 | 34.27474 |
| hybrid | 50 | 0.04315 | 0.09919 | 0.07450 | 0.48096 | 0.11687 | 0.41629 | 40.67311 |

## Top 10, 20, 50 (attempted)

| Phương pháp | K | Precision | Recall | NDCG | HitRate | MRR | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| decay_180_difficulty | 10 | 0.06603 | 0.03474 | 0.07419 | 0.28154 | 0.12987 | 0.47211 | 50.39862 |
| decay_180_difficulty | 20 | 0.06053 | 0.06121 | 0.07763 | 0.37973 | 0.13657 | 0.45702 | 52.59740 |
| decay_180_difficulty | 50 | 0.05033 | 0.11245 | 0.08851 | 0.50382 | 0.14058 | 0.43742 | 57.27188 |
| decay_180 | 10 | 0.06546 | 0.03484 | 0.07370 | 0.28042 | 0.13004 | 0.27675 | 34.30564 |
| decay_180 | 20 | 0.06020 | 0.05991 | 0.07688 | 0.37824 | 0.13678 | 0.27578 | 42.49175 |
| decay_180 | 50 | 0.05108 | 0.11366 | 0.08868 | 0.51202 | 0.14106 | 0.27401 | 58.10514 |
| bpr | 10 | 0.05390 | 0.02790 | 0.05900 | 0.24967 | 0.10316 | 0.26821 | -2.17763 |
| bpr | 20 | 0.05020 | 0.04864 | 0.06228 | 0.34898 | 0.11003 | 0.27141 | 9.86286 |
| bpr | 50 | 0.04331 | 0.09528 | 0.07295 | 0.48444 | 0.11441 | 0.27060 | 31.85714 |
| cf_difficulty | 10 | 0.05515 | 0.02779 | 0.06062 | 0.25377 | 0.10856 | 0.47029 | 31.94487 |
| cf_difficulty | 20 | 0.05156 | 0.05195 | 0.06449 | 0.35718 | 0.11561 | 0.45387 | 34.73666 |
| cf_difficulty | 50 | 0.04421 | 0.09954 | 0.07521 | 0.48314 | 0.11968 | 0.43010 | 41.23131 |
| hybrid | 10 | 0.05275 | 0.02717 | 0.05817 | 0.24278 | 0.10302 | 0.45139 | 31.98217 |
| hybrid | 20 | 0.04935 | 0.04867 | 0.06151 | 0.34209 | 0.10988 | 0.43682 | 34.27474 |
| hybrid | 50 | 0.04256 | 0.09481 | 0.07214 | 0.46916 | 0.11405 | 0.41629 | 40.67311 |

Tỷ lệ nhãn Solved là bài cold: 0.008.
