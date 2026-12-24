# Phân tích cohort trên cùng run 5.000

Nhóm original lấy toàn bộ IDs trong frozen cohort gốc; expansion là phần còn lại, không lọc theo nhãn.
Giữ nguyên rankings/candidates/nhãn đã lưu. Không train, rescore, tuning hoặc mở Test.
Macro ranking tính trên user có nhãn của từng nhóm/ground truth; Precision@10 = hits/10.
Mean ± SD giữa seed là độ lệch chuẩn mẫu, không phải CI theo user hoặc ensemble.

| Ground truth | Nhóm | User | Có nhãn | Tỷ lệ có nhãn | Cặp nhãn |
| --- | --- | ---: | ---: | ---: | ---: |
| Solved | all | 5000 | 1312 | 26.24% | 24602 |
| Solved | original | 1000 | 255 | 25.50% | 4239 |
| Solved | expansion | 4000 | 1057 | 26.42% | 20363 |
| Attempted | all | 5000 | 1370 | 27.40% | 26306 |
| Attempted | original | 1000 | 267 | 26.70% | 4531 |
| Attempted | expansion | 4000 | 1103 | 27.57% | 21775 |

## Solved

| Model | Nhóm | Precision@10 | Recall@10 | NDCG@10 | Band Ratio | Mean Gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| popularity | all | 0.012805 | 0.009317 | 0.015528 | 0.127976 | -181.415203 |
| popularity | original | 0.018039 | 0.010695 | 0.021521 | 0.132702 | -173.325682 |
| popularity | expansion | 0.011542 | 0.008984 | 0.014082 | 0.126795 | -183.438115 |
| content | all | 0.005259 | 0.001753 | 0.005791 | 0.981973 | 102.490681 |
| content | original | 0.004706 | 0.003197 | 0.005246 | 0.980757 | 102.248219 |
| content | expansion | 0.005393 | 0.001405 | 0.005923 | 0.982277 | 102.551312 |
| bpr | all | 0.042099 ± 0.001383 | 0.030667 ± 0.000318 | 0.049292 ± 0.001542 | 0.268623 ± 0.001653 | -5.314460 ± 2.834715 |
| bpr | original | 0.048889 ± 0.002160 | 0.030141 ± 0.003442 | 0.054992 ± 0.003437 | 0.272205 ± 0.005622 | -5.143765 ± 3.703314 |
| bpr | expansion | 0.040460 ± 0.001220 | 0.030794 ± 0.001186 | 0.047917 ± 0.001154 | 0.267727 ± 0.003360 | -5.357146 ± 2.680872 |

## Attempted

| Model | Nhóm | Precision@10 | Recall@10 | NDCG@10 | Band Ratio | Mean Gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| popularity | all | 0.012847 | 0.008850 | 0.015522 | 0.127976 | -181.415203 |
| popularity | original | 0.017603 | 0.009986 | 0.020909 | 0.132702 | -173.325682 |
| popularity | expansion | 0.011695 | 0.008575 | 0.014218 | 0.126795 | -183.438115 |
| content | all | 0.005182 | 0.001643 | 0.005745 | 0.981973 | 102.490681 |
| content | original | 0.004494 | 0.002694 | 0.004925 | 0.980757 | 102.248219 |
| content | expansion | 0.005349 | 0.001389 | 0.005943 | 0.982277 | 102.551312 |
| bpr | all | 0.041800 ± 0.001504 | 0.028323 ± 0.000448 | 0.048108 ± 0.001647 | 0.268623 ± 0.001653 | -5.314460 ± 2.834715 |
| bpr | original | 0.047066 ± 0.002379 | 0.029154 ± 0.004379 | 0.052867 ± 0.003941 | 0.272205 ± 0.005622 | -5.143765 ± 3.703314 |
| bpr | expansion | 0.040526 ± 0.001308 | 0.028121 ± 0.000746 | 0.046956 ± 0.001097 | 0.267727 ± 0.003360 | -5.357146 ± 2.680872 |

## Giới hạn và cách đọc

Kết quả all được replay khớp từng manifest nguồn trước khi tách nhóm. Summary lưu riêng từng seed và mẫu số.
So original và expansion chỉ mô tả hai nhóm trong cùng run 5.000. Không chứng minh tác động nhân quả của tăng dữ liệu,
không thay kết quả toàn cohort và chưa đối chiếu thay đổi lịch sử/nhãn với run 1.000.
Nhóm không có nhãn có Precision/Recall/NDCG N/A; vẫn giữ mọi user khi báo coverage và challenge.
