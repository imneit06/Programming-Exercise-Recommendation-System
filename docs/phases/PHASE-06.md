# Phase 6 — Test đã khóa và phân tích thực nghiệm

[← PLAN tổng](../PLAN.md) · [Phase 5](PHASE-05.md) · [Phase 7](PHASE-07.md)

- Phiên bản bộ kế hoạch: **0.12**; cập nhật 26/10/2026.
- **Trạng thái:** Chưa bắt đầu. Chỉ thực hiện sau G3 theo analysis plan đã khóa.
- **Cơ sở:** [PRD](../PRD.md), [Architecture](../ARCHITECTURE.md), [References](../REFERENCES.md). Đọc cùng [AGENTS.md](../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## 1. Mục tiêu và điều kiện bắt đầu

**Mục tiêu:** Tạo kết quả cuối và phân tích độ bất định mà không chọn lại thiết kế từ Test.

**Điều kiện bắt đầu:** G3 hoàn tất, config/hash/snapshot tương thích và Feasibility Gate còn hiệu lực.

**Công việc:** P10. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p10"></a>

### P10 — Test theo kế hoạch đã khóa và báo cáo thực nghiệm

**Thời điểm/phụ thuộc:** Phase 6, tuần 5; G3 và gate có hiệu lực.

**Files:** hoàn thiện `evaluation/metrics.py`, `experiments.py`, test tương ứng; subcommand `test`. Output tại `artifacts/runs/<run_id>/`, không tạo số liệu trong tài liệu kế hoạch.

**Giao diện:** Test runner nhận freeze artifact, refit policy và snapshot/split IDs; từ chối hash/policy không khớp. Đầu ra `EvaluationReport` gồm per-user lists/metrics, aggregates, seed variation, paired-bootstrap intervals, counts và manifests.

- [ ] Audit nhãn Test theo policy/ngưỡng đã khóa: first AC mọi loại, attribution, membership candidates và mất mẫu. Chỉ kiểm tra điều kiện/công bố mẫu, không dùng nhãn hay số lượng Test để chọn lại cutoff/cohort/ngưỡng. Vi phạm hoặc không đủ theo tiêu chí đã duyệt thì REVIEW_REQUIRED; không sửa Test để vượt gate.
- [ ] Refit trên lịch sử hợp lệ trước `t_test` nếu quy trình G3 cho phép, gồm estimator/normalizer theo policy khóa; dự đoán một lần tại `t_test`, không cập nhật profile trong cửa sổ Test.
- [ ] Chạy sáu cấu hình và số seed đã định trên full candidates; xuất NDCG@10, Recall@10, Gap có dấu/phân vị, Challenge-Band Ratio, độ dài danh sách, missing/fallback rates, số user/labels và nhóm ít lịch sử/cold item.
- [ ] Thực hiện analysis plan warm/fallback đã khóa ở G3 theo Architecture §11.5: nhóm warm dựa trên artifact cuối và tương tác hợp lệ trước `t_test`, tách với bằng chứng Proficiency/Topics; báo nhóm user và đối chiếu warm-user × warm-item chung bằng điểm đã tính, không train/tuning lại. Giữ kết quả chính trên full candidates; chỉ evaluator lấy nhãn tập con. Xuất số giữ/loại, mẫu số fallback theo request-user/cặp ứng viên/vị trí top 10, score source và thành phần thực sự hoạt động; diễn giải chênh lệch ablation theo coverage/fallback. Không chọn lại nhóm, estimator/band hoặc lặp khảo sát tham số bằng Test; nhóm thiếu mẫu báo counts/N/A theo policy đã khóa.
- [ ] Tính paired bootstrap theo user trên cùng mẫu của từng phép so sánh; báo biến động seed riêng theo quy tắc đã khóa, không coi user × seed là các quan sát người dùng độc lập. Báo trade-off đúng tập cấu hình định trước, không chọn lại cấu hình thắng bằng Test.
- [ ] Kiểm chứng bằng tests evaluation/experiments và `python -m pers.cli test --config configs/experiments.yaml`; chạy lại từ cùng immutable snapshot/config để đối chiếu IDs/counts/metrics trong độ sai khác đã ghi nhận của backend, không hứa bitwise determinism chưa kiểm chứng.

**Đầu ra:** kết quả thật và giới hạn, kể cả Hybrid không cải thiện. Nếu phát hiện bug sau xem Test, lưu run lỗi và đề xuất sửa/review; không gọi Test đã dùng để quyết định sửa là tập kiểm định chưa từng sử dụng.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 6:** P10 có audit nhãn theo quy tắc khóa, sáu cấu hình/seed đã định, per-user outputs, ranking/challenge/trade-off, bootstrap và phân tích warm/fallback đã định tại G3. Kết quả không tăng metric vẫn là kết quả hợp lệ; không thêm gate chọn mô hình bằng Test.

**Nếu chưa đạt:** Vi phạm dữ liệu hoặc lỗi sau khi xem Test phải được ghi nhận để review; không đổi cutoff/cohort/ngưỡng theo Test hoặc tiếp tục gọi Test đã dùng để quyết định sửa là tập kiểm định chưa dùng. Nếu Gate mất hiệu lực, dừng các run bị ảnh hưởng và review ngay tác động tới demo/báo cáo/paper theo [quy trình Gate](../PLAN.md#gate-recovery).

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `src/pers/profiles.py`, `src/pers/evaluation/metrics.py`, `tests/evaluation/test_profiles_evaluation.py` | Estimator/reference band, metrics, per-user outputs và bootstrap | P07/P10 |
| `src/pers/recommendation/service.py`, `src/pers/experiments.py`, `tests/integration/test_models_experiments.py` | Shared ranking/fallback, điều phối runs và khóa trước Test | P08–P10 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

Sau G3, thực hiện audit/evaluation Test theo đúng plan; phát hiện lỗi sau khi xem Test phải được ghi nhận và review.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.
