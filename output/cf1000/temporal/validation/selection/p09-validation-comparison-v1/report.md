# T?ng h?p m? t? s?u nh?nh Validation

B? 1.000 user; q09-all-n5, band [0,400], transform chung min?max. Ranking: 255 user c? nh?n/4.239 nh?n; 745 user kh?ng nh?n kh?ng v?o macro ranking. Band Ratio: 951 user ?? b?ng ch?ng.

**B?ng d??i l?y ?i?m mean NDCG l?n nh?t ?? th? ? t?ng nh?nh ?? m? t?, ch?a ch?n c?u h?nh cu?i theo trade-off ho?c kh?a G3.** Kh?ng c? run m?i hay nh?n Test. Tr?ng s? theo th? t? CF/Topics/Difficulty.

| Nh?nh | Tr?ng s? | Tau | NDCG@10 | Recall@10 | Band Ratio | Mean Gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0/0/0 | 100 | 0.02259105 | 0.01132166 | 12.10% | -228.22 |
| Content | 0.0/0.0/1.0 | 100 | 0.00496172 | 0.00185982 | 100.00% | 214.47 |
| CF | 1/0/0 | 100 | 0.05851203 | 0.03643606 | 28.92% | -81.18 |
| CF + Topics | 1.0/0.0/0.0 | 100 | 0.05851203 | 0.03643606 | 28.92% | -81.18 |
| CF + Difficulty | 0.9/0.0/0.1 | 200 | 0.06115786 | 0.03541528 | 49.60% | 5.39 |
| Hybrid (grid ?? 3 th?nh ph?n, cho ph?p tr?ng s? 0) | 0.9/0.0/0.1 | 200 | 0.06115786 | 0.03541528 | 49.60% | 5.39 |

C?c ?i?m c? th?nh ph?n th?c s? ???c b?t b?ng tr?ng s? d??ng:

| ?i?m b? tr? | Tr?ng s? | Tau | NDCG@10 | Recall@10 | Band Ratio |
| --- | --- | ---: | ---: | ---: | ---: |
| CF + Topics, hai tr?ng s? d??ng | 0.9/0.1/0.0 | 100 | 0.05784017 | 0.03476266 | 29.17% |
| Hybrid, ba tr?ng s? d??ng | 0.8/0.1/0.1 | 200 | 0.06065734 | 0.03499968 | 51.48% |
| Content, Topics v? Difficulty d??ng | 0.0/0.9/0.1 | 200 | 0.00408808 | 0.00360242 | 90.12% |

## Di?n gi?i

- CF + Topics t?t nh?t trong l??i l? beta=0, tr?ng CF. V?i beta>0, ?i?m NDCG cao nh?t c? alpha/beta=0,9/0,1, th?p h?n CF kho?ng 1,15%; ??y l? k?t qu? trong l??i n?y, kh?ng k?t lu?n Topics v? ?ch n?i chung.
- CF + Difficulty 0,9/0/0,1, tau200 t?ng mean NDCG m? t? 4,52%, Band Ratio t? 28,92% l?n 49,60%, nh?ng mean Recall gi?m 2,80%. Grid Hybrid ch?n theo NDCG c?ng ??t c?c ??i ? ??ng ?i?m beta=0 ??; kh?ng tuy?n b? c? ba th?nh ph?n c?ng t?o ra c?i thi?n.
- ?i?m ?? ba tr?ng s? d??ng 0,8/0,1/0,1, tau200 c? NDCG 0,06065734/Recall 0,03499968/Band Ratio51,48%; ch?a ch?t ??y l? c?u h?nh cu?i. Mean kh?ng ch?ng minh kh?c bi?t ??ng tin c?y: c?n ??i chi?u seed, paired user uncertainty v? warm/fallback.
- Content t?i ?a NDCG ? Topics weight0, Difficulty-only: Band Ratio100% nh?ng ranking th?p. B?ng b? tr? gi? ?i?m hai tr?ng s? d??ng ?? kh?ng tr?nh b?y endpoint nh? full Content.
- C?ng candidates/ground truth, factors v? seed; 35 b?o c?o ablation kh?p t?ng seed/metric v?i nh?ng ?i?m c?ng tham s? trong grid tr??c. So s?nh c?c nh?nh tuning ri?ng kh?ng thay cho ki?m tra ??ng g?p c? ki?m so?t. Gap l? ??i l??ng c? d?u, kh?ng m?c ??nh g?n 0 l? t?t h?n.

## Truy v?t

- [Grid Hybrid g?c](../p09-hybrid-grid-v1-hybrid/report.md)
- [Grid ablation g?c](../p09-hybrid-grid-v1-ablations/report.md)
- Summary gi? config IDs, seed reports/audits v? input checksums. Output g?c gi? nguy?n; ch? ??i chi?u JSON/v?n b?n nh?, kh?ng m? NPZ ho?c per-user gzip l?n trong l?n ti?p nh?n.
- Test ch?a m?; bootstrap/Holm, warm/fallback final comparisons, estimator sensitivity c?n thi?u v? analysis plan ch?a kh?a.
