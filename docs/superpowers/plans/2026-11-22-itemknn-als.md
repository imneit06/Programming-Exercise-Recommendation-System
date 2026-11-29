# ItemKNN và implicit ALS cho cf1000

## Bàn giao ItemKNN và ALS

Hai baseline đã được tích hợp vào runner Temporal và Random AC. Các lượt hiện hành trên cả hai bộ có kết quả của cả hai mô hình. Phạm vi ban đầu của kế hoạch này là tích hợp và kiểm thử cho bộ 1.000 user.

| Mô hình | Cách tính và cấu hình đang dùng | Code |
| --- | --- | --- |
| ItemKNN | Cosine trên ma trận AC nhị phân, giữ tối đa 100 hàng xóm mỗi bài | [itemknn.py](../../../src/pers/models/itemknn.py) |
| Implicit ALS | 128 factors, regularization 0,01, alpha 20, 20 iterations, seed 0/1/2 | [als.py](../../../src/pers/models/als.py) |

Các runner dùng chung candidate và evaluator của split tương ứng. Với user thiếu factor hoặc dữ liệu train, các lượt hiện hành dùng Content fallback theo recipe. Xem [config mô hình](../../../configs/experiments/cf1000/temporal/cf1000-itemknn-als-v1/models.yaml), [báo cáo hiện hành](../../../output/README.md) và [kiểm thử tích hợp](../../../tests/integration/test_additional_cf_runners.py).

<details>
<summary>Kế hoạch và checklist lúc triển khai</summary>

> Thực hiện trực tiếp bằng skill executing-plans; người dùng đã yêu cầu hai baseline trên cả random và temporal. Không commit/push trong gói này.

**Mục tiêu:** thêm hai baseline bổ trợ, dùng lại split, candidates, reference profile và evaluator hiện tại. Không thay bốn phương pháp chính hoặc G3.

**Thiết kế:** ItemKNN cosine trên các cột của ma trận binary eligible AC, bỏ self-neighbor, giữ tối đa K=100 hàng xóm/item, hòa điểm theo ID; score là tổng similarity từ các bài đã AC. Tính từng hàng sparse để tránh materialize ma trận dense item×item. ALS dùng implicit CPU 0.7.2, 128 factors, regularization=0.01, 20 iterations, alpha=20, 1 thread, seeds 0/1/2. Trong backend này binary positive có confidence=20, missing=1, không phải 1+20; không dùng số lần submit hoặc nhãn tương lai. Cả hai dùng Content fallback cho user không có train AC, cold item có điểm dưới warm items như BPR. Cấu hình khởi đầu do agent chọn, không phải cấu hình tối ưu được review.

**Cách tích hợp:** mở rộng hai runner hiện có thay vì tạo evaluator/CLI riêng; recipe mới chỉ chọn itemknn/als. Random dùng lại manifest split đã chuẩn bị, pin checksum; không prepare lại hoặc sửa artifact cũ. Temporal chỉ Validation; random Validation mặc định, Test là lựa chọn tường minh. Ghi phát triển sau khi đã xem random Test cf1000, không tuyên bố tham số có trước Test.

**Tổ chức code theo yêu cầu tiếp theo:** tách `additional_cf.py` thành `models/itemknn.py`, `models/als.py` và tiện ích `models/_cf_common.py`; cập nhật import của runners/tests, giữ nguyên thuật toán, schema config và lệnh chạy.

**Kiểm chứng trọng tâm:** matrix binary/loại hoạt động, cosine và chiều phép nhân tính tay, top-K/self/tie, backend ALS parity/non-square mapping, fallback/cold item, invalid config/future view, bốn scoring runs trước khi load labels, Validation không mở random Test, cấu hình pinned và source không đổi giữa run.

- [x] Viết fixture mô hình, chạy RED, hiện thực hai adapter và chạy GREEN.
- [x] Viết fixture hai runner/label boundaries, chạy RED, mở rộng runner và chạy GREEN cùng regression: 243 pass/443,55 giây.
- [x] Tạo recipe pinned, README tiếng Việt và bằng chứng Phase 5; sáu checksum reference nhỏ, ba YAML CRLF và181links đạt.
- [x] Review không có blocker; bàn giao lệnh thật trong recipe. Theo `.claude/rules/heavy-commands.md`, agent không train hoặc quét dữ liệu thật; thực nghiệm thật đang chờ người dùng chạy.

</details>
