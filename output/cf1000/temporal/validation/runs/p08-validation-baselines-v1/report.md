# Baselines — Validation Solved

Trích từ manifest P08; không tính lại metrics. Dataset 1.000 user; macro ranking trên 255 user có nhãn.

| Run | Recall@10 | NDCG@10 | Ranking users | Users without labels |
| --- | ---: | ---: | ---: | ---: |
| popularity | 0.01132166 | 0.02259105 | 255 | 745 |
| content | 0.00319715 | 0.00524579 | 255 | 745 |
| bpr/seed-0 | 0.03674284 | 0.05787914 | 255 | 745 |
| bpr/seed-1 | 0.03724517 | 0.05482106 | 255 | 745 |
| bpr/seed-2 | 0.03444773 | 0.05661768 | 255 | 745 |

Số liệu đầy đủ: [summary.json](summary.json). Kết quả từng user và provenance: [source.md](source.md).

BPR seeds 0/1/2 là ba lần chạy riêng. Band-ratio users là mẫu số tính challenge-band ratio, không phải số user được đề xuất thành công.
