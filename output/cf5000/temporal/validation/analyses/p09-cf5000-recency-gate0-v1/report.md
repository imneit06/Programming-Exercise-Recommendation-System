# Cổng 0: tương tác gần có dự đoán tốt hơn không

Chỉ dùng lịch sử trước cutoff 2024-12-01; mốc giả 2024-05-01. Không mở nhãn Validation/Test. Đây là chẩn đoán bằng ItemKNN, không đủ để một mình bác bỏ Time-aware BPR.

## Hồ sơ `fixed_size` (tuổi trung vị: gần 26.5, cũ 288.0 ngày)

| Nhóm | User | NDCG gần | NDCG ngẫu nhiên | NDCG cũ | NDCG đủ lịch sử | Gần − ngẫu nhiên (CI 95%) | Gần − cũ (CI 95%) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| all | 1515 | 0.1507 | 0.1159 | 0.0986 | 0.1219 | +0.0348 [+0.0250; +0.0442] | +0.0521 [+0.0400; +0.0645] |
| not_in_earlier_cohort | 1213 | 0.1524 | 0.1157 | 0.0983 | 0.1219 | +0.0366 [+0.0260; +0.0481] | +0.0541 [+0.0409; +0.0672] |

## Hồ sơ `half_history` (tuổi trung vị: gần 69.0, cũ 185.0 ngày)

| Nhóm | User | NDCG gần | NDCG ngẫu nhiên | NDCG cũ | NDCG đủ lịch sử | Gần − ngẫu nhiên (CI 95%) | Gần − cũ (CI 95%) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| all | 2110 | 0.1405 | 0.1321 | 0.1255 | 0.1334 | +0.0084 [+0.0021; +0.0143] | +0.0150 [+0.0067; +0.0232] |
| not_in_earlier_cohort | 1692 | 0.1385 | 0.1295 | 0.1226 | 0.1311 | +0.0089 [+0.0025; +0.0162] | +0.0159 [+0.0072; +0.0250] |

## Recent Popularity so với Popularity

| Nhóm | User | Phương pháp | NDCG@10 | Recall@10 | HitRate@10 |
| --- | ---: | --- | ---: | ---: | ---: |
| all | 3515 | popularity | 0.1575 | 0.0660 | 0.4222 |
| all | 3515 | recent_180 | 0.0885 | 0.0248 | 0.2765 |
| all | 3515 | recent_365 | 0.0968 | 0.0367 | 0.3587 |
| not_in_earlier_cohort | 2815 | popularity | 0.1527 | 0.0645 | 0.4146 |
| not_in_earlier_cohort | 2815 | recent_180 | 0.0866 | 0.0251 | 0.2750 |
| not_in_earlier_cohort | 2815 | recent_365 | 0.0947 | 0.0363 | 0.3513 |
