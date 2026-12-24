# Chọn cấu hình BPR trên Validation

Giữ 20 epochs, 1 thread, ba seed; Solved và toàn bộ candidates hợp lệ. Không mở Test hoặc khóa G3.

| Cấu hình | NDCG trung bình | SD NDCG | Recall trung bình |
| --- | ---: | ---: | ---: |
| f128-r0p01-lr0p05 | 0.05851203 | 0.00100462 | 0.03643606 |
| f064-r0p01-lr0p05 | 0.05643929 | 0.00153682 | 0.03614525 |
| f032-r0p001-lr0p05 | 0.05624949 | 0.00270704 | 0.03826904 |
| f032-r0p01-lr0p05 | 0.05533562 | 0.00275553 | 0.03519960 |
| f128-r0p001-lr0p05 | 0.05456642 | 0.00226958 | 0.03562823 |
| f064-r0p001-lr0p05 | 0.05398961 | 0.00049211 | 0.03225769 |
| f064-r0p001-lr0p01 | 0.03296786 | 0.00088694 | 0.02326042 |
| f032-r0p001-lr0p01 | 0.03157519 | 0.00268173 | 0.02128240 |
| f128-r0p001-lr0p01 | 0.03153605 | 0.00090219 | 0.01915486 |
| f064-r0p01-lr0p01 | 0.03138093 | 0.00353651 | 0.01947709 |
| f032-r0p01-lr0p01 | 0.03080386 | 0.00224508 | 0.02005301 |
| f128-r0p01-lr0p01 | 0.03061427 | 0.00046621 | 0.01770530 |

Ứng viên CF được chọn: `f128-r0p01-lr0p05`. Đây là kết quả chọn trên Validation, chưa là khóa G3 hoặc bằng chứng cải thiện trên Test.
SD là độ lệch chuẩn mẫu giữa seed, không phải khoảng tin cậy theo user. Không gộp seed thành ensemble.
Xem scoreboard.json cho từng seed, per_user.json.gz cho số liệu từng user; factors mới lưu một lần, factors tái sử dụng tham chiếu nguồn cũ.
Không đổi estimator/band/fallback hoặc mở rộng lưới trong lượt này. Tất cả cấu hình đã thử đều được lưu, gồm cấu hình không chọn.
