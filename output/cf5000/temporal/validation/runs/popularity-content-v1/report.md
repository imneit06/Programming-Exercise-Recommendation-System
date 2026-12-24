# Validation baselines

Same fixed rankings for both ground truths; no Test labels.
Precision@10 uses hits/10; ranking macros exclude users without labels.

## Solved

| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| popularity | 1312 | 0.01280488 | 0.00931692 | 0.01552766 | 0.12797644 | -181.41520317 |
| content | 1312 | 0.00525915 | 0.00175299 | 0.00579102 | 0.98197308 | 102.49068076 |

## Attempted

| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| popularity | 1370 | 0.01284672 | 0.00884954 | 0.01552193 | 0.12797644 | -181.41520317 |
| content | 1370 | 0.00518248 | 0.00164301 | 0.00574479 | 0.98197308 | 102.49068076 |
