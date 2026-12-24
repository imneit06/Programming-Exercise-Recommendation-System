# Proficiency — so sánh estimator trên Train

Chưa mở nhãn Validation/Test. Contest rating là đối chiếu hồi cứu chỉ cho phân tích.
Không suy hai thang rating trùng nhau; Spearman là mô tả, không kiểm định hay xác suất.

| Estimator | User có global | Spearman mẫu chung | Spearman mẫu riêng | LOO thành unknown |
| --- | ---: | ---: | ---: | ---: |
| q05-all-n5 | 951 | 0.6289097850600203 | 0.6404586936533795 | 9 |
| q05-all-n10 | 911 | 0.6289097850600203 | 0.6391326208853992 | 30 |
| q05-12_months-n5 | 929 | 0.6558516605667875 | 0.6664352443125521 | 30 |
| q05-12_months-n10 | 868 | 0.6558516605667875 | 0.6558516605667875 | 30 |
| q07-all-n5 | 951 | 0.699158580173312 | 0.7175743280302738 | 9 |
| q07-all-n10 | 911 | 0.699158580173312 | 0.714300605682442 | 30 |
| q07-12_months-n5 | 929 | 0.7124062142115596 | 0.7239892860207137 | 30 |
| q07-12_months-n10 | 868 | 0.7124062142115596 | 0.7124062142115596 | 30 |
| q08-all-n5 | 951 | 0.7191310172488856 | 0.739437743460665 | 9 |
| q08-all-n10 | 911 | 0.7191310172488856 | 0.7338392833197889 | 30 |
| q08-12_months-n5 | 929 | 0.7216980204242573 | 0.7339805472230656 | 30 |
| q08-12_months-n10 | 868 | 0.7216980204242573 | 0.7216980204242573 | 30 |
| q09-all-n5 | 951 | 0.7292736017125134 | 0.7497252866554103 | 9 |
| q09-all-n10 | 911 | 0.7292736017125134 | 0.7431610222414543 | 30 |
| q09-12_months-n5 | 929 | 0.7336541557112253 | 0.7440547327796067 | 30 |
| q09-12_months-n10 | 868 | 0.7336541557112253 | 0.7336541557112253 | 30 |

Shortlist theo epsilon khai báo; đây chưa là lựa chọn đã review: q09-12_months-n10, q09-12_months-n5, q09-all-n10, q09-all-n5

Chọn estimator bằng Spearman/độ phủ/độ nhạy trước khi chạy stage band. Không dùng đường cong band để chọn ngược estimator. Xem summary.json và per_user.json.gz.
Chưa khảo sát smoothing/tag evidence ngoài giá trị P08; chưa so mốc thời gian khác; LOO chỉ xét ba vị trí rating thấp/giữa/cao, không phải toàn bộ bài hoặc chứng minh độ chính xác.
