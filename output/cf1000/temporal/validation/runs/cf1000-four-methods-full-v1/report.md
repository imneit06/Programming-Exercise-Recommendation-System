# Validation baselines

Same fixed rankings for both ground truths; no Test labels.
Precision@10 uses hits/10; ranking macros exclude users without labels. Hit Rate@10 is any hit; MRR@10 uses only the first hit, with zero for labelled misses.

## Solved

| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| popularity | 255 | 0.01960784 | 0.01132166 | 0.02259105 | 0.10196078 | 0.04893713 | 0.12103049 | -228.21699714 |
| content | 255 | 0.00313725 | 0.00349123 | 0.00353115 | 0.03137255 | 0.00680672 | 0.99369085 | 185.69669227 |
| bpr/seed-0 | 255 | 0.04666667 | 0.04102482 | 0.05741964 | 0.22352941 | 0.10203392 | 0.29379600 | -78.68229729 |
| hybrid/seed-0 | 255 | 0.04549020 | 0.03408207 | 0.05788892 | 0.22745098 | 0.10960940 | 0.51524711 | 19.23462257 |
| bpr/seed-1 | 255 | 0.05019608 | 0.03404134 | 0.05939628 | 0.22352941 | 0.11012761 | 0.29411146 | -79.18198584 |
| hybrid/seed-1 | 255 | 0.05176471 | 0.03654567 | 0.06187464 | 0.23529412 | 0.10875973 | 0.52460568 | 20.17889875 |
| bpr/seed-2 | 255 | 0.05098039 | 0.03424203 | 0.05872016 | 0.22352941 | 0.10185963 | 0.27960042 | -85.66360850 |
| hybrid/seed-2 | 255 | 0.05254902 | 0.03437129 | 0.06220845 | 0.22352941 | 0.10775132 | 0.50452156 | 12.34494158 |

Sample mean +/- SD across seeds (not a user confidence interval or an ensemble).

| Model | Metric | mean | SD |
| --- | --- | ---: | ---: |
| popularity | macro_precision | 0.0196078431372549 | N/A |
| popularity | macro_recall | 0.011321664154914457 | N/A |
| popularity | macro_ndcg | 0.022591046997092083 | N/A |
| popularity | macro_hit_rate | 0.10196078431372549 | N/A |
| popularity | macro_mrr | 0.048937130407718646 | N/A |
| popularity | macro_band_ratio | 0.12103049421661409 | N/A |
| popularity | gap_mean | -228.21699713553136 | N/A |
| content | macro_precision | 0.0031372549019607846 | N/A |
| content | macro_recall | 0.0034912322925147636 | N/A |
| content | macro_ndcg | 0.0035311474766299335 | N/A |
| content | macro_hit_rate | 0.03137254901960784 | N/A |
| content | macro_mrr | 0.00680672268907563 | N/A |
| content | macro_band_ratio | 0.9936908517350158 | N/A |
| content | gap_mean | 185.6966922710995 | N/A |
| bpr | macro_precision | 0.049281045751633994 | 0.002297829520424433 |
| bpr | macro_recall | 0.03643606279370156 | 0.0039752441011216355 |
| bpr | macro_ndcg | 0.05851202656311417 | 0.0010046243312390216 |
| bpr | macro_hit_rate | 0.2235294117647059 | 0.0 |
| bpr | macro_mrr | 0.104673721340388 | 0.004724007062229256 |
| bpr | macro_band_ratio | 0.2891692954784437 | 0.008288389652550346 |
| bpr | gap_mean | -81.17596387793333 | 3.8944367866572223 |
| hybrid | macro_precision | 0.049934640522875814 | 0.003868927735149994 |
| hybrid | macro_recall | 0.0349996764439893 | 0.0013466578291489548 |
| hybrid | macro_ndcg | 0.060657337336492805 | 0.00240332329014774 |
| hybrid | macro_hit_rate | 0.22875816993464052 | 0.005990295026086059 |
| hybrid | macro_mrr | 0.10870681605975724 | 0.000930167584179079 |
| hybrid | macro_band_ratio | 0.5147914475990186 | 0.010049811386590415 |
| hybrid | gap_mean | 17.252820968787336 | 4.276490899465285 |

## Attempted

| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band ratio | Mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| popularity | 267 | 0.01910112 | 0.01055209 | 0.02193073 | 0.10112360 | 0.04767404 | 0.12103049 | -228.21699714 |
| content | 267 | 0.00299625 | 0.00206034 | 0.00298475 | 0.02996255 | 0.00650080 | 0.99369085 | 185.69669227 |
| bpr/seed-0 | 267 | 0.04494382 | 0.03605153 | 0.05427131 | 0.21348315 | 0.09744813 | 0.29379600 | -78.68229729 |
| hybrid/seed-0 | 267 | 0.04382022 | 0.02912235 | 0.05455217 | 0.21722846 | 0.10468313 | 0.51524711 | 19.23462257 |
| bpr/seed-1 | 267 | 0.04868914 | 0.03056755 | 0.05688508 | 0.21722846 | 0.10555258 | 0.29411146 | -79.18198584 |
| hybrid/seed-1 | 267 | 0.05056180 | 0.03397555 | 0.05963429 | 0.22846442 | 0.10440669 | 0.52460568 | 20.17889875 |
| bpr/seed-2 | 267 | 0.04943820 | 0.03108736 | 0.05613201 | 0.21348315 | 0.09728167 | 0.27960042 | -85.66360850 |
| hybrid/seed-2 | 267 | 0.05056180 | 0.03181407 | 0.05937592 | 0.21722846 | 0.10353279 | 0.50452156 | 12.34494158 |

Sample mean +/- SD across seeds (not a user confidence interval or an ensemble).

| Model | Metric | mean | SD |
| --- | --- | ---: | ---: |
| popularity | macro_precision | 0.019101123595505618 | N/A |
| popularity | macro_recall | 0.010552090844443167 | N/A |
| popularity | macro_ndcg | 0.02193073164280162 | N/A |
| popularity | macro_hit_rate | 0.10112359550561797 | N/A |
| popularity | macro_mrr | 0.047674038404375486 | N/A |
| popularity | macro_band_ratio | 0.12103049421661409 | N/A |
| popularity | gap_mean | -228.21699713553136 | N/A |
| content | macro_precision | 0.00299625468164794 | N/A |
| content | macro_recall | 0.0020603437082273215 | N/A |
| content | macro_ndcg | 0.0029847478656120524 | N/A |
| content | macro_hit_rate | 0.0299625468164794 | N/A |
| content | macro_mrr | 0.006500802568218299 | N/A |
| content | macro_band_ratio | 0.9936908517350158 | N/A |
| content | gap_mean | 185.6966922710995 | N/A |
| bpr | macro_precision | 0.04769038701622971 | 0.0024079028117335727 |
| bpr | macro_recall | 0.032568811058865506 | 0.003027301492206846 |
| bpr | macro_ndcg | 0.05576279982564324 | 0.0013454303923916377 |
| bpr | macro_hit_rate | 0.21473158551810237 | 0.0021623605587626485 |
| bpr | macro_mrr | 0.10009412837128193 | 0.004727893080081887 |
| bpr | macro_band_ratio | 0.2891692954784437 | 0.008288389652550346 |
| bpr | gap_mean | -81.17596387793333 | 3.8944367866572223 |
| hybrid | macro_precision | 0.048314606741573035 | 0.0038922490057727572 |
| hybrid | macro_recall | 0.03163732550308323 | 0.002431422259703652 |
| hybrid | macro_ndcg | 0.057854126774790494 | 0.002862493360392098 |
| hybrid | macro_hit_rate | 0.2209737827715356 | 0.00648708167628793 |
| hybrid | macro_mrr | 0.10420753819630224 | 0.0006004767132112085 |
| hybrid | macro_band_ratio | 0.5147914475990186 | 0.010049811386590415 |
| hybrid | gap_mean | 17.252820968787336 | 4.276490899465285 |
