# Cổng 0: tương tác gần có dự đoán tốt hơn không

Chỉ dùng lịch sử trước cutoff 2025-02-01; mốc giả 2024-09-01. Không mở nhãn Validation/Test. Đây là chẩn đoán bằng ItemKNN, không đủ để một mình bác bỏ Time-aware BPR.

## Hồ sơ `fixed_size` (tuổi trung vị: gần 15.0, cũ 261.25 ngày)

| Nhóm | User | NDCG gần | NDCG ngẫu nhiên | NDCG cũ | NDCG đủ lịch sử | Gần − ngẫu nhiên (CI 95%) | Gần − cũ (CI 95%) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| all | 440 | 0.1422 | 0.1021 | 0.0879 | 0.1098 | +0.0402 [+0.0236; +0.0568] | +0.0543 [+0.0335; +0.0758] |

## Hồ sơ `half_history` (tuổi trung vị: gần 36.0, cũ 156.0 ngày)

| Nhóm | User | NDCG gần | NDCG ngẫu nhiên | NDCG cũ | NDCG đủ lịch sử | Gần − ngẫu nhiên (CI 95%) | Gần − cũ (CI 95%) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| all | 557 | 0.1108 | 0.1051 | 0.0834 | 0.1089 | +0.0057 [-0.0053; +0.0165] | +0.0274 [+0.0116; +0.0435] |

## Recent Popularity so với Popularity

| Nhóm | User | Phương pháp | NDCG@10 | Recall@10 | HitRate@10 |
| --- | ---: | --- | ---: | ---: | ---: |
| all | 590 | popularity | 0.0658 | 0.0297 | 0.2593 |
| all | 590 | recent_180 | 0.0715 | 0.0288 | 0.2492 |
| all | 590 | recent_365 | 0.0702 | 0.0285 | 0.2525 |
