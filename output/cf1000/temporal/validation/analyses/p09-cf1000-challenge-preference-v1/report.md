# Probe thói quen chọn độ khó theo user

Validation only, thăm dò. Đo độ ổn định của độ khó user tự chọn; không đo hiệu quả học tập và không chứng minh xếp lại danh sách sẽ cải thiện gợi ý.

Cutoff 2025-02-01, mốc giả 2024-09-01. Đủ điều kiện: 242/419 user có nhãn. Quy tắc GO: MAE of M2 at least 10% below the better of M0/M1 and 95% CI above 0.

| Nhóm | User | MAE M0 | MAE M1 | MAE M2 | Mốc − M2 (CI 95%) | Cải thiện | Spearman | GO |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |
| all | 242 | 179.4 | 186.9 | 178.7 | M0: 0.7 [-16.3; 17.4] | 0.4% | 0.292 | NO-GO |
