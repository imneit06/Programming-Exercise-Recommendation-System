# Probe thói quen chọn độ khó theo user

Validation only, thăm dò. Đo độ ổn định của độ khó user tự chọn; không đo hiệu quả học tập và không chứng minh xếp lại danh sách sẽ cải thiện gợi ý.

Cutoff 2024-12-01, mốc giả 2024-05-01. Đủ điều kiện: 991/2405 user có nhãn. Quy tắc GO: MAE of M2 at least 10% below the better of M0/M1 and 95% CI above 0.

| Nhóm | User | MAE M0 | MAE M1 | MAE M2 | Mốc − M2 (CI 95%) | Cải thiện | Spearman | GO |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |
| all | 991 | 170.0 | 177.8 | 185.8 | M0: -15.8 [-24.7; -6.6] | -9.3% | 0.232 | NO-GO |
| not_in_earlier_cohort | 793 | 168.4 | 175.7 | 183.8 | M0: -15.4 [-26.3; -5.4] | -9.2% | 0.240 | NO-GO |
