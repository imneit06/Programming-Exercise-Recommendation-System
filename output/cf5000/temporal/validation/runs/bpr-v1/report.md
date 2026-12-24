# Validation baselines

Same fixed rankings for both ground truths; no Test labels.
Precision@10 uses hits/10; ranking macros exclude users without labels.

## Solved

| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| bpr/seed-0 | 1312 | 0.04153963 | 0.03062942 | 0.04870965 | 0.27023559 | -4.10765008 |
| bpr/seed-1 | 1312 | 0.04367378 | 0.03036977 | 0.05104035 | 0.26870004 | -3.28284873 |
| bpr/seed-2 | 1312 | 0.04108232 | 0.03100164 | 0.04812710 | 0.26693311 | -8.55288244 |

Sample mean +/- SD across seeds (not a user confidence interval or an ensemble).

| Model | Metric | mean | SD |
| --- | --- | ---: | ---: |
| bpr | macro_precision | 0.04209857723577236 | 0.0013831969094325418 |
| bpr | macro_recall | 0.03066694171211533 | 0.0003175985817895595 |
| bpr | macro_ndcg | 0.04929236617236912 | 0.0015415666083466292 |
| bpr | macro_band_ratio | 0.26862291403730193 | 0.0016525914766843443 |
| bpr | gap_mean | -5.314460419026176 | 2.8347146612933214 |

## Attempted

| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| bpr/seed-0 | 1370 | 0.04124088 | 0.02807287 | 0.04777632 | 0.27023559 | -4.10765008 |
| bpr/seed-1 | 1370 | 0.04350365 | 0.02883972 | 0.04989571 | 0.26870004 | -3.28284873 |
| bpr/seed-2 | 1370 | 0.04065693 | 0.02805499 | 0.04665115 | 0.26693311 | -8.55288244 |

Sample mean +/- SD across seeds (not a user confidence interval or an ensemble).

| Model | Metric | mean | SD |
| --- | --- | ---: | ---: |
| bpr | macro_precision | 0.04180048661800487 | 0.0015036023898277722 |
| bpr | macro_recall | 0.02832252905930357 | 0.0004479914478494931 |
| bpr | macro_ndcg | 0.048107729090315056 | 0.0016474717658708962 |
| bpr | macro_band_ratio | 0.26862291403730193 | 0.0016525914766843443 |
| bpr | gap_mean | -5.314460419026176 | 2.8347146612933214 |
