# Time-aware BPR, Temporal Validation: treatment

Cùng protocol và seeds với `cf1000-historical-v2-six-methods-v1`. Không mở Test. Số của mỗi user là trung bình các seed; chỉ tính user có nhãn.

## Tiêu chí GO trên bộ này (h=180)

- group: all
- beats_control: True
- beats_bpr_by_5_percent: True
- recall_and_hit_not_lower: True
- all_on_this_dataset: True

## all (419 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.09090 | 0.04063 | 0.32299 | 0.04097 |
| decay_365 | 0.08607 | 0.03597 | 0.31504 | 0.03633 |
| recent_180 | 0.03289 | 0.01436 | 0.14797 | 0.01466 |
| recent_365 | 0.03147 | 0.01242 | 0.14558 | 0.01270 |
| popularity | 0.03331 | 0.01495 | 0.17184 | 0.01520 |
| bpr | 0.07907 | 0.03748 | 0.28958 | 0.03777 |
| hybrid | 0.07773 | 0.03716 | 0.29196 | 0.03746 |
| itemknn | 0.06399 | 0.03018 | 0.23628 | 0.03056 |
| control | 0.07795 | 0.03520 | 0.29276 | 0.03560 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_minus_control | +0.01295 | [+0.00457; +0.02123] |
| decay_180_minus_bpr | +0.01183 | [+0.00342; +0.01972] |
| decay_180_minus_itemknn | +0.02691 | [+0.01238; +0.04193] |
| decay_180_minus_hybrid | +0.01317 | [+0.00376; +0.02161] |
| decay_365_minus_control | +0.00812 | [+0.00087; +0.01534] |
| decay_365_minus_bpr | +0.00700 | [-0.00012; +0.01390] |
| decay_365_minus_itemknn | +0.02208 | [+0.00847; +0.03573] |
| decay_365_minus_hybrid | +0.00834 | [-0.00005; +0.01629] |
| recent_180_minus_popularity | -0.00042 | [-0.00500; +0.00386] |
| recent_365_minus_popularity | -0.00184 | [-0.00560; +0.00175] |

## history_0 (1 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| decay_365 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| recent_180 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| recent_365 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| popularity | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| bpr | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| hybrid | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| itemknn | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| control | 0.00000 | 0.00000 | 0.00000 | 0.00000 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_minus_control | +0.00000 | [+0.00000; +0.00000] |
| decay_180_minus_bpr | +0.00000 | [+0.00000; +0.00000] |
| decay_180_minus_itemknn | +0.00000 | [+0.00000; +0.00000] |
| decay_180_minus_hybrid | +0.00000 | [+0.00000; +0.00000] |
| decay_365_minus_control | +0.00000 | [+0.00000; +0.00000] |
| decay_365_minus_bpr | +0.00000 | [+0.00000; +0.00000] |
| decay_365_minus_itemknn | +0.00000 | [+0.00000; +0.00000] |
| decay_365_minus_hybrid | +0.00000 | [+0.00000; +0.00000] |
| recent_180_minus_popularity | +0.00000 | [+0.00000; +0.00000] |
| recent_365_minus_popularity | +0.00000 | [+0.00000; +0.00000] |

## history_1_9 (12 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.14593 | 0.15311 | 0.30556 | 0.15311 |
| decay_365 | 0.16373 | 0.17622 | 0.33333 | 0.17622 |
| recent_180 | 0.04526 | 0.05093 | 0.16667 | 0.05093 |
| recent_365 | 0.03585 | 0.03009 | 0.16667 | 0.03009 |
| popularity | 0.03741 | 0.03935 | 0.16667 | 0.03935 |
| bpr | 0.15617 | 0.15678 | 0.27778 | 0.15678 |
| hybrid | 0.12579 | 0.15425 | 0.27778 | 0.15425 |
| itemknn | 0.19503 | 0.20412 | 0.33333 | 0.20412 |
| control | 0.16312 | 0.17066 | 0.33333 | 0.17066 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_minus_control | -0.01719 | [-0.05131; +0.00933] |
| decay_180_minus_bpr | -0.01024 | [-0.03564; +0.01024] |
| decay_180_minus_itemknn | -0.04910 | [-0.15791; +0.02374] |
| decay_180_minus_hybrid | +0.02014 | [-0.01228; +0.06703] |
| decay_365_minus_control | +0.00061 | [-0.01097; +0.01271] |
| decay_365_minus_bpr | +0.00756 | [-0.00509; +0.02458] |
| decay_365_minus_itemknn | -0.03130 | [-0.11371; +0.02851] |
| decay_365_minus_hybrid | +0.03794 | [-0.00500; +0.10550] |
| recent_180_minus_popularity | +0.00785 | [-0.02093; +0.04448] |
| recent_365_minus_popularity | -0.00156 | [-0.02093; +0.01627] |

## history_10_39 (45 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.12941 | 0.04714 | 0.30370 | 0.04842 |
| decay_365 | 0.12374 | 0.04028 | 0.27407 | 0.04129 |
| recent_180 | 0.02968 | 0.01413 | 0.13333 | 0.01480 |
| recent_365 | 0.02690 | 0.01191 | 0.13333 | 0.01253 |
| popularity | 0.04479 | 0.02499 | 0.22222 | 0.02608 |
| bpr | 0.10958 | 0.03581 | 0.25185 | 0.03683 |
| hybrid | 0.10862 | 0.03627 | 0.25185 | 0.03730 |
| itemknn | 0.06839 | 0.02243 | 0.15556 | 0.02293 |
| control | 0.10240 | 0.03147 | 0.22963 | 0.03228 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_minus_control | +0.02701 | [+0.00205; +0.05777] |
| decay_180_minus_bpr | +0.01983 | [-0.00270; +0.04600] |
| decay_180_minus_itemknn | +0.06101 | [+0.00917; +0.12524] |
| decay_180_minus_hybrid | +0.02079 | [-0.00034; +0.04642] |
| decay_365_minus_control | +0.02134 | [+0.00376; +0.04252] |
| decay_365_minus_bpr | +0.01416 | [-0.00122; +0.03078] |
| decay_365_minus_itemknn | +0.05535 | [+0.01240; +0.10912] |
| decay_365_minus_hybrid | +0.01513 | [+0.00044; +0.03232] |
| recent_180_minus_popularity | -0.01511 | [-0.03297; -0.00031] |
| recent_365_minus_popularity | -0.01789 | [-0.03524; -0.00374] |

## history_40_plus (361 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.08452 | 0.03619 | 0.32687 | 0.03644 |
| decay_365 | 0.07903 | 0.03087 | 0.32041 | 0.03116 |
| recent_180 | 0.03297 | 0.01322 | 0.14958 | 0.01347 |
| recent_365 | 0.03198 | 0.01193 | 0.14681 | 0.01218 |
| popularity | 0.03183 | 0.01292 | 0.16620 | 0.01310 |
| bpr | 0.07293 | 0.03383 | 0.29548 | 0.03402 |
| hybrid | 0.07250 | 0.03348 | 0.29825 | 0.03369 |
| itemknn | 0.05926 | 0.02544 | 0.24377 | 0.02580 |
| control | 0.07229 | 0.03127 | 0.30009 | 0.03160 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_minus_control | +0.01223 | [+0.00326; +0.02147] |
| decay_180_minus_bpr | +0.01160 | [+0.00282; +0.01976] |
| decay_180_minus_itemknn | +0.02526 | [+0.01086; +0.04027] |
| decay_180_minus_hybrid | +0.01203 | [+0.00250; +0.02147] |
| decay_365_minus_control | +0.00674 | [-0.00188; +0.01467] |
| decay_365_minus_bpr | +0.00611 | [-0.00218; +0.01404] |
| decay_365_minus_itemknn | +0.01977 | [+0.00491; +0.03425] |
| decay_365_minus_hybrid | +0.00654 | [-0.00324; +0.01570] |
| recent_180_minus_popularity | +0.00114 | [-0.00379; +0.00597] |
| recent_365_minus_popularity | +0.00015 | [-0.00361; +0.00393] |

## last_ac_30d (329 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.09587 | 0.03859 | 0.35360 | 0.03884 |
| decay_365 | 0.08935 | 0.03311 | 0.34752 | 0.03335 |
| recent_180 | 0.03600 | 0.01262 | 0.16109 | 0.01268 |
| recent_365 | 0.03487 | 0.01057 | 0.16109 | 0.01063 |
| popularity | 0.03573 | 0.01288 | 0.18237 | 0.01297 |
| bpr | 0.08148 | 0.03242 | 0.32016 | 0.03266 |
| hybrid | 0.08192 | 0.03284 | 0.32421 | 0.03310 |
| itemknn | 0.06749 | 0.02833 | 0.26444 | 0.02872 |
| control | 0.07989 | 0.03141 | 0.32523 | 0.03169 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_minus_control | +0.01598 | [+0.00765; +0.02456] |
| decay_180_minus_bpr | +0.01438 | [+0.00616; +0.02289] |
| decay_180_minus_itemknn | +0.02838 | [+0.01181; +0.04612] |
| decay_180_minus_hybrid | +0.01394 | [+0.00546; +0.02329] |
| decay_365_minus_control | +0.00946 | [+0.00203; +0.01692] |
| decay_365_minus_bpr | +0.00786 | [+0.00034; +0.01511] |
| decay_365_minus_itemknn | +0.02186 | [+0.00616; +0.03857] |
| decay_365_minus_hybrid | +0.00743 | [-0.00093; +0.01603] |
| recent_180_minus_popularity | +0.00027 | [-0.00512; +0.00536] |
| recent_365_minus_popularity | -0.00086 | [-0.00524; +0.00321] |

## last_ac_31_180d (89 user có nhãn)

| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |
| --- | ---: | ---: | ---: | ---: |
| decay_180 | 0.07357 | 0.04860 | 0.21348 | 0.04942 |
| decay_365 | 0.07494 | 0.04694 | 0.19850 | 0.04786 |
| recent_180 | 0.02174 | 0.02099 | 0.10112 | 0.02219 |
| recent_365 | 0.01926 | 0.01938 | 0.08989 | 0.02056 |
| popularity | 0.02473 | 0.02276 | 0.13483 | 0.02369 |
| bpr | 0.07106 | 0.05660 | 0.17978 | 0.05724 |
| hybrid | 0.06311 | 0.05353 | 0.17603 | 0.05414 |
| itemknn | 0.05177 | 0.03735 | 0.13483 | 0.03779 |
| control | 0.07167 | 0.04963 | 0.17603 | 0.05058 |

| Chênh lệch NDCG@10 | Trung bình | CI 95% |
| --- | ---: | --- |
| decay_180_minus_control | +0.00190 | [-0.02329; +0.02434] |
| decay_180_minus_bpr | +0.00251 | [-0.02012; +0.02168] |
| decay_180_minus_itemknn | +0.02180 | [-0.00409; +0.05242] |
| decay_180_minus_hybrid | +0.01046 | [-0.01516; +0.03307] |
| decay_365_minus_control | +0.00327 | [-0.01866; +0.02106] |
| decay_365_minus_bpr | +0.00388 | [-0.01623; +0.02013] |
| decay_365_minus_itemknn | +0.02316 | [-0.00120; +0.05255] |
| decay_365_minus_hybrid | +0.01183 | [-0.01259; +0.03269] |
| recent_180_minus_popularity | -0.00299 | [-0.01168; +0.00451] |
| recent_365_minus_popularity | -0.00547 | [-0.01395; +0.00118] |

## last_ac_over_180d (0 user có nhãn)


Tỷ lệ nhãn là bài cold (không có tương tác train): 0.026.

| Run | Tỷ lệ top-10 thuộc contest 2000 (contest lấy cohort) |
| --- | ---: |
| decay_180/seed-0 | 0.0389 |
| decay_180/seed-1 | 0.0393 |
| decay_180/seed-2 | 0.0405 |
| decay_365/seed-0 | 0.0401 |
| decay_365/seed-1 | 0.0445 |
| decay_365/seed-2 | 0.0423 |
| recent_180 | 0.1295 |
| recent_365 | 0.1301 |
