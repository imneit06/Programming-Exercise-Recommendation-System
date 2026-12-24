# Kiểm tra đường train → score BPR

Ngày 14/11/2026. Phạm vi người dùng giao: kiểm tra chiều ma trận, mapping ID, lọc Accepted, thứ tự score và tính hữu hạn. Chỉ dùng fixture tổng hợp, không đọc thêm nhãn thật, train lại dataset chính hoặc mở Test. Đây là kiểm chứng kỹ thuật, không phải kết quả thực nghiệm mới.

## Kết quả kiểm tra

Chưa phát hiện lỗi đường train → score trong phạm vi fixture và mã nguồn được kiểm tra. Không sửa thuật toán, scoring, candidate policy, ground truth hoặc cấu hình nghiên cứu.

| Hạng mục | Bằng chứng |
| --- | --- |
| Chiều ma trận | Fixture không vuông 3 user × 5 item, ID đầu vào không sắp thứ tự. Ma trận và từng tọa độ đối chiếu với bảng nhị phân tính tay |
| Tín hiệu train | AC trùng chỉ có trọng số 1; WRONG_ANSWER và AC không eligible không tạo positive train |
| Mapping và score | Cả ba seed 0/1/2: điểm adapter khớp `backend.recommend(..., filter_already_liked_items=False)` trên mọi warm item của cả ba user; truy vấn item theo thứ tự đảo trộn |
| Bias và hướng xếp hạng | Factors dựng tay, mapping hoán vị: C = 3, E = −2, cold F = −3; thứ tự service là C → E → F. Bias được tính trong tích vô hướng |
| Lọc Accepted | Bài D có AC VIRTUAL và score 100 vẫn bị loại ở candidate builder; các AC train A/B cũng bị loại. WA trên C không loại C |
| Factors hữu hạn | Toàn bộ arrays fixture thực sự train ở ba seed đều hữu hạn và read-only; kích thước user/item phù hợp mapping và số chiều backend |
| NaN/Inf | Tiêm NaN/+Inf/−Inf vào factor được dùng tính điểm: service báo lỗi finite-score, không xuất ranking lỗi |

## Kiểm chứng

Test mới: [test_bpr_train_score_audit.py](../../../../tests/integration/test_bpr_train_score_audit.py). Lệnh riêng đã chạy: **8 tests pass**.

```powershell
.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/integration/test_bpr_train_score_audit.py
```

Lệnh regression liên quan:

```powershell
.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/integration/test_bpr_train_score_audit.py tests/integration/test_models_experiments.py tests/integration/test_candidates_labels.py tests/evaluation/test_profiles_evaluation.py
```

Regression liên quan: **236 tests pass trong 143,64 giây**, exit 0. Kết quả và checksums nguồn ghi tại [summary.json](summary.json). `git diff --check` pass; không có diff trong `src/` hoặc `configs/`.

## Giới hạn và bước tiếp theo

P08 cũ chỉ lưu mappings dạng count/hash và kết quả top 10 trong evaluator; không lưu factor arrays hoặc toàn bộ raw scores. Vì vậy fixture hiện tại không xác minh được tính hữu hạn của mọi factor trong run P08 cũ, mức hội tụ hoặc thứ hạng nhãn ngoài top 10. Service có chặn nonfinite ở các score trả về khi ranking, nhưng đây không phải kiểm tra toàn bộ arrays đã train.

Chưa có căn cứ quy kết lỗi đảo chiều/mapping/thứ tự score là nguyên nhân metrics thấp. Bước tiếp theo phù hợp là tái lập có lưu factors và chẩn đoán rank/convergence trên Validation theo phạm vi được duyệt; chưa thực hiện trong gói này. Không coi test pass là bằng chứng model học tốt hoặc dataset đủ chất lượng; không đánh dấu hoàn thành P09/G3.
