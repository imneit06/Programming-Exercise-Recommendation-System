# Biến động theo thời gian: lặp lại Cổng 0 trên ALS

Chỉ dùng lịch sử trước cutoff 2024-12-01; mốc giả 2024-05-01. Không mở nhãn Validation/Test. Phân tích bổ sung, chạy sau khi Test đã mở. Cùng user, candidates, nhãn và cách chia hồ sơ với Cổng 0 (ItemKNN); ALS được fit trước mốc giả, mỗi hồ sơ được fold-in trên cùng vector bài; trung bình seed [0, 1, 2].

Tiêu chí chính (chốt trước khi chạy): `fixed_size`, nhóm `all`, gần − ngẫu nhiên có CI 95% > 0. Kết quả: **đạt**.

## Hồ sơ `fixed_size` (NDCG@10)

| Nhóm | Phương pháp | User | Gần | Ngẫu nhiên | Cũ | Đủ lịch sử | Gần − ngẫu nhiên (CI 95%) | Gần − cũ (CI 95%) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| all | ItemKNN | 1515 | 0.1507 | 0.1159 | 0.0986 | 0.1219 | +0.0348 [+0.0250; +0.0442] | +0.0521 [+0.0400; +0.0645] |
| all | ALS | 1515 | 0.1581 | 0.1151 | 0.0921 | 0.1236 | +0.0430 [+0.0347; +0.0509] | +0.0660 [+0.0547; +0.0766] |
| not_in_earlier_cohort | ItemKNN | 1213 | 0.1524 | 0.1157 | 0.0983 | 0.1219 | +0.0366 [+0.0260; +0.0481] | +0.0541 [+0.0409; +0.0672] |
| not_in_earlier_cohort | ALS | 1213 | 0.1583 | 0.1140 | 0.0915 | 0.1225 | +0.0442 [+0.0347; +0.0537] | +0.0668 [+0.0548; +0.0794] |

## Hồ sơ `half_history` (NDCG@10)

| Nhóm | Phương pháp | User | Gần | Ngẫu nhiên | Cũ | Đủ lịch sử | Gần − ngẫu nhiên (CI 95%) | Gần − cũ (CI 95%) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| all | ItemKNN | 2110 | 0.1405 | 0.1321 | 0.1255 | 0.1334 | +0.0084 [+0.0021; +0.0143] | +0.0150 [+0.0067; +0.0232] |
| all | ALS | 2110 | 0.1434 | 0.1368 | 0.1182 | 0.1374 | +0.0067 [+0.0019; +0.0114] | +0.0252 [+0.0174; +0.0330] |
| not_in_earlier_cohort | ItemKNN | 1692 | 0.1385 | 0.1295 | 0.1226 | 0.1311 | +0.0089 [+0.0025; +0.0162] | +0.0159 [+0.0072; +0.0250] |
| not_in_earlier_cohort | ALS | 1692 | 0.1405 | 0.1333 | 0.1149 | 0.1336 | +0.0072 [+0.0021; +0.0126] | +0.0257 [+0.0176; +0.0341] |

## Giới hạn

Vector bài học từ toàn bộ lịch sử trước mốc giả. "Gần tốt hơn" cũng có thể do trình độ tăng hoặc do bài ra cùng thời kỳ, nên không riêng chứng minh sở thích thay đổi.
