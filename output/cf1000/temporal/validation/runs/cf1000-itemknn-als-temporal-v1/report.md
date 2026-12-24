# Validation baselines

Same fixed rankings for both ground truths; no Test labels.
Precision@10 uses hits/10; ranking macros exclude users without labels. Hit Rate@10 is any hit; MRR@10 uses only the first hit, with zero for labelled misses.

## Solved

| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| itemknn | 255 | 0.04627451 | 0.02942891 | 0.05119574 | 0.19607843 | 0.08848428 | 0.23291272 | -126.14986519 |
| als/seed-0 | 255 | 0.03607843 | 0.02230619 | 0.04167057 | 0.20784314 | 0.08064115 | 0.28748686 | -111.16691909 |
| als/seed-1 | 255 | 0.02980392 | 0.01937340 | 0.03547492 | 0.17254902 | 0.06973078 | 0.27602524 | -110.88876569 |
| als/seed-2 | 255 | 0.03215686 | 0.01738216 | 0.03635231 | 0.16078431 | 0.06875039 | 0.28138801 | -110.86648418 |

Sample mean +/- SD across seeds (not a user confidence interval or an ensemble).

| Model | Metric | mean | SD |
| --- | --- | ---: | ---: |
| itemknn | macro_precision | 0.046274509803921574 | N/A |
| itemknn | macro_recall | 0.029428905483921654 | N/A |
| itemknn | macro_ndcg | 0.051195740016583315 | N/A |
| itemknn | macro_hit_rate | 0.19607843137254902 | N/A |
| itemknn | macro_mrr | 0.08848428260192966 | N/A |
| itemknn | macro_band_ratio | 0.23291272344900105 | N/A |
| itemknn | gap_mean | -126.14986519028521 | N/A |
| als | macro_precision | 0.0326797385620915 | 0.0031697661837861765 |
| als | macro_recall | 0.019687248328628667 | 0.0024769717149953994 |
| als | macro_ndcg | 0.03783259670957659 | 0.0033526067103932336 |
| als | macro_hit_rate | 0.1803921568627451 | 0.02449018822901333 |
| als | macro_mrr | 0.07304077186430127 | 0.006600344688196804 |
| als | macro_band_ratio | 0.28163336838415703 | 0.005734747519185658 |
| als | gap_mean | -110.97405631826986 | 0.1673952014390641 |

## Attempted

| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| itemknn | 267 | 0.04419476 | 0.02700972 | 0.04869887 | 0.18726592 | 0.08450746 | 0.23291272 | -126.14986519 |
| als/seed-0 | 267 | 0.03520599 | 0.02070874 | 0.04076792 | 0.20599251 | 0.08138636 | 0.28748686 | -111.16691909 |
| als/seed-1 | 267 | 0.02883895 | 0.01804728 | 0.03408094 | 0.16853933 | 0.06722103 | 0.27602524 | -110.88876569 |
| als/seed-2 | 267 | 0.03146067 | 0.01629270 | 0.03525626 | 0.15355805 | 0.06570210 | 0.28138801 | -110.86648418 |

Sample mean +/- SD across seeds (not a user confidence interval or an ensemble).

| Model | Metric | mean | SD |
| --- | --- | ---: | ---: |
| itemknn | macro_precision | 0.044194756554307116 | N/A |
| itemknn | macro_recall | 0.027009724568449744 | N/A |
| itemknn | macro_ndcg | 0.048698871427881 | N/A |
| itemknn | macro_hit_rate | 0.18726591760299627 | N/A |
| itemknn | macro_mrr | 0.0845074609119553 | N/A |
| itemknn | macro_band_ratio | 0.23291272344900105 | N/A |
| itemknn | gap_mean | -126.14986519028521 | N/A |
| als | macro_precision | 0.03183520599250936 | 0.003200001402740648 |
| als | macro_recall | 0.01834957585818443 | 0.0022234859770782762 |
| als | macro_ndcg | 0.036701710502312156 | 0.003570141484609203 |
| als | macro_hit_rate | 0.17602996254681647 | 0.027007874722576708 |
| als | macro_mrr | 0.07143649802825833 | 0.008650239284458417 |
| als | macro_band_ratio | 0.28163336838415703 | 0.005734747519185658 |
| als | gap_mean | -110.97405631826986 | 0.1673952014390641 |
