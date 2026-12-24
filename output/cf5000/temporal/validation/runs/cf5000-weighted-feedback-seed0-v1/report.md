# Validation baselines

Same fixed rankings for both ground truths; no Test labels.
Precision@10 uses hits/10; ranking macros exclude users without labels. Hit Rate@10 is any hit; MRR@10 uses only the first hit, with zero for labelled misses.

## Solved

| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| bpr/seed-0 | 2405 | 0.07613306 | 0.02866151 | 0.08328440 | 0.31309771 | 0.14640762 | 0.26834043 | -7.67240953 |
| als/seed-0 | 2405 | 0.06881497 | 0.03013347 | 0.07640116 | 0.31808732 | 0.13899779 | 0.26317021 | -45.21748585 |
| weighted_als/seed-0 | 2405 | 0.06997921 | 0.03245633 | 0.07813224 | 0.32681913 | 0.13899779 | 0.26848936 | -41.67527495 |
| bpr_control/seed-0 | 2405 | 0.05130977 | 0.01790154 | 0.05568581 | 0.23284823 | 0.10304805 | 0.18172340 | -112.91244835 |
| weighted_bpr/seed-0 | 2405 | 0.05600832 | 0.02000205 | 0.06106172 | 0.25280665 | 0.11387371 | 0.19714894 | -94.36612980 |

Sample mean +/- SD across seeds (not a user confidence interval or an ensemble).

| Model | Metric | mean | SD |
| --- | --- | ---: | ---: |
| bpr | macro_precision | 0.07613305613305613 | N/A |
| bpr | macro_recall | 0.02866151447505511 | N/A |
| bpr | macro_ndcg | 0.08328439673683061 | N/A |
| bpr | macro_hit_rate | 0.3130977130977131 | N/A |
| bpr | macro_mrr | 0.1464076164076164 | N/A |
| bpr | macro_band_ratio | 0.2683404255319149 | N/A |
| bpr | gap_mean | -7.672409527769439 | N/A |
| als | macro_precision | 0.06881496881496882 | N/A |
| als | macro_recall | 0.030133470924394938 | N/A |
| als | macro_ndcg | 0.07640115882931649 | N/A |
| als | macro_hit_rate | 0.3180873180873181 | N/A |
| als | macro_mrr | 0.138997788997789 | N/A |
| als | macro_band_ratio | 0.2631702127659575 | N/A |
| als | gap_mean | -45.21748584955909 | N/A |
| weighted_als | macro_precision | 0.06997920997920998 | N/A |
| weighted_als | macro_recall | 0.032456327476453814 | N/A |
| weighted_als | macro_ndcg | 0.07813224427633221 | N/A |
| weighted_als | macro_hit_rate | 0.32681912681912684 | N/A |
| weighted_als | macro_mrr | 0.138997788997789 | N/A |
| weighted_als | macro_band_ratio | 0.26848936170212767 | N/A |
| weighted_als | gap_mean | -41.6752749486495 | N/A |
| bpr_control | macro_precision | 0.05130977130977131 | N/A |
| bpr_control | macro_recall | 0.0179015396769163 | N/A |
| bpr_control | macro_ndcg | 0.05568581441188555 | N/A |
| bpr_control | macro_hit_rate | 0.23284823284823286 | N/A |
| bpr_control | macro_mrr | 0.10304804804804805 | N/A |
| bpr_control | macro_band_ratio | 0.18172340425531913 | N/A |
| bpr_control | gap_mean | -112.9124483461056 | N/A |
| weighted_bpr | macro_precision | 0.056008316008316 | N/A |
| weighted_bpr | macro_recall | 0.02000205078983988 | N/A |
| weighted_bpr | macro_ndcg | 0.061061722720166536 | N/A |
| weighted_bpr | macro_hit_rate | 0.2528066528066528 | N/A |
| weighted_bpr | macro_mrr | 0.11387370887370887 | N/A |
| weighted_bpr | macro_band_ratio | 0.19714893617021276 | N/A |
| weighted_bpr | gap_mean | -94.36612979644244 | N/A |

## Attempted

| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| bpr/seed-0 | 2505 | 0.07600798 | 0.02716612 | 0.08282594 | 0.30938124 | 0.14471660 | 0.26834043 | -7.67240953 |
| als/seed-0 | 2505 | 0.06910180 | 0.02960730 | 0.07645023 | 0.31576846 | 0.13794316 | 0.26317021 | -45.21748585 |
| weighted_als/seed-0 | 2505 | 0.06966068 | 0.03153131 | 0.07801171 | 0.32215569 | 0.13865095 | 0.26848936 | -41.67527495 |
| bpr_control/seed-0 | 2505 | 0.05105788 | 0.01701100 | 0.05517885 | 0.23153693 | 0.10156275 | 0.18172340 | -112.91244835 |
| weighted_bpr/seed-0 | 2505 | 0.05596806 | 0.01914446 | 0.06095175 | 0.25109780 | 0.11337009 | 0.19714894 | -94.36612980 |

Sample mean +/- SD across seeds (not a user confidence interval or an ensemble).

| Model | Metric | mean | SD |
| --- | --- | ---: | ---: |
| bpr | macro_precision | 0.07600798403193613 | N/A |
| bpr | macro_recall | 0.027166122273308373 | N/A |
| bpr | macro_ndcg | 0.0828259441209515 | N/A |
| bpr | macro_hit_rate | 0.3093812375249501 | N/A |
| bpr | macro_mrr | 0.14471659854893387 | N/A |
| bpr | macro_band_ratio | 0.2683404255319149 | N/A |
| bpr | gap_mean | -7.672409527769439 | N/A |
| als | macro_precision | 0.06910179640718564 | N/A |
| als | macro_recall | 0.029607302279521262 | N/A |
| als | macro_ndcg | 0.07645023155133417 | N/A |
| als | macro_hit_rate | 0.3157684630738523 | N/A |
| als | macro_mrr | 0.1379431612964547 | N/A |
| als | macro_band_ratio | 0.2631702127659575 | N/A |
| als | gap_mean | -45.21748584955909 | N/A |
| weighted_als | macro_precision | 0.06966067864271458 | N/A |
| weighted_als | macro_recall | 0.03153130538563847 | N/A |
| weighted_als | macro_ndcg | 0.07801171455647415 | N/A |
| weighted_als | macro_hit_rate | 0.3221556886227545 | N/A |
| weighted_als | macro_mrr | 0.13865095206412573 | N/A |
| weighted_als | macro_band_ratio | 0.26848936170212767 | N/A |
| weighted_als | gap_mean | -41.6752749486495 | N/A |
| bpr_control | macro_precision | 0.051057884231536926 | N/A |
| bpr_control | macro_recall | 0.017011002403983795 | N/A |
| bpr_control | macro_ndcg | 0.05517884542753776 | N/A |
| bpr_control | macro_hit_rate | 0.2315369261477046 | N/A |
| bpr_control | macro_mrr | 0.10156274752083135 | N/A |
| bpr_control | macro_band_ratio | 0.18172340425531913 | N/A |
| bpr_control | gap_mean | -112.9124483461056 | N/A |
| weighted_bpr | macro_precision | 0.05596806387225548 | N/A |
| weighted_bpr | macro_recall | 0.019144455582508827 | N/A |
| weighted_bpr | macro_ndcg | 0.060951749424948645 | N/A |
| weighted_bpr | macro_hit_rate | 0.25109780439121754 | N/A |
| weighted_bpr | macro_mrr | 0.11337008522637265 | N/A |
| weighted_bpr | macro_band_ratio | 0.19714893617021276 | N/A |
| weighted_bpr | gap_mean | -94.36612979644244 | N/A |
