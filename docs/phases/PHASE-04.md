# Phase 4 — User Profiles, evaluator và ba Baseline

[← PLAN tổng](../PLAN.md) · [Phase 3](PHASE-03.md) · [Phase 5](PHASE-05.md)

- Phiên bản bộ kế hoạch: **0.12**; cập nhật 26/10/2026.
- **Trạng thái:** Chưa bắt đầu. G2 đã duyệt ngày 09/11/2026, Gate PASS và dataset/protocol đã khóa; đủ điều kiện bắt đầu P07/P08. Consumers thật phải tích hợp guarded runner; chưa mở Test.
- **Cơ sở:** [PRD](../PRD.md), [Architecture](../ARCHITECTURE.md), [References](../REFERENCES.md). Đọc cùng [AGENTS.md](../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## 1. Mục tiêu và điều kiện bắt đầu

**Mục tiêu:** Có bộ đo đúng và pipeline Validation dùng chung để đánh giá mô hình.

**Điều kiện bắt đầu:** G2 đã khóa dữ liệu/protocol và gate còn hiệu lực. Fixture có thể được viết trước mốc này.

**Công việc:** P07 → P08. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p07"></a>

### P07 — Reference profiles, challenge policy và evaluator

**Thời điểm/phụ thuộc:** Phase 4, tuần 3; G2. Có thể viết fixture sớm hơn, chưa chạy thực nghiệm chính trước gate.

**Files:** `profiles.py`, `evaluation/metrics.py`, `tests/evaluation/test_profiles_evaluation.py`, `configs/profiles.yaml`.

**Giao diện:** `build_profile(as_of: AsOfDataset, user_id: str, config_path: Path) -> UserProfile`; `evaluate(recommendations: list[RecommendationResult], labels: LabelSet, reference_profiles: dict[str, UserProfile], config_path: Path) -> EvaluationReport`.

- [ ] Viết/chạy fixture kiểm tra quantile trên các bài AC khác nhau có rating hợp lệ, AC lặp không tăng bằng chứng; skill làm trơn, bài nhiều tags chia đều, tag mới lùi về global kèm uncertainty; thiếu bằng chứng trả unknown. Chốt method quantile trong artifact, chưa thêm attempts/success rate.
- [ ] Hiện thực preferences từ bài đã tương tác, tách với skills từ bài AC. Estimator/band ứng viên lấy từ Train/Validation; dùng chung reference estimator/band cho mọi mô hình trong một so sánh, không fit lại theo từng danh sách Test.
- [ ] Viết/chạy `test_ranking_metrics_match_hand_calculation`: ranking tổng hợp `[irrelevant, relevant]` với một nhãn có `Recall@10 = 1`, `NDCG@10 = 1/log2(3)`; user không có nhãn bị loại khỏi macro ranking và đếm riêng.
- [ ] Viết/chạy `test_gap_preserves_sign_and_band_ratio_uses_valid_items`: Gap âm/dương được giữ ở per-item output, mean không thay báo cáo phân vị; band ratio chia số item đủ dữ liệu, mẫu rỗng N/A và không lấp danh sách dưới 10.
- [ ] Kiểm chứng bằng `python -m pytest tests/evaluation/test_profiles_evaluation.py -q`; ghi công thức, evidence coverage, missing counts và macro denominators trong output mẫu. Tham số cuối được chọn ở P09, không tự nhận proxy đã được xác thực.

**Đầu ra:** profiles/evaluator đã kiểm chứng tính toán, có per-user outputs và policy candidates; chưa có kết luận về xác suất giải đúng hoặc tiến bộ.

<a id="p08"></a>

### P08 — Ba Baseline và shared recommendation service

**Thời điểm/phụ thuộc:** Phase 4, tuần 3; P07.

**Files:** `models/base.py`, `models/popularity.py`, `models/content.py`, `models/bpr.py`, `recommendation/service.py`, `experiments.py`, `tests/integration/test_models_experiments.py`.

**Giao diện:** `train_model(as_of: AsOfDataset, profiles: dict[str, UserProfile], config_path: Path) -> ModelBundle`; scorer `score(user_id: str, candidate_ids: list[str]) -> dict[str, tuple[float | None, str]]` trả đúng mỗi candidate ID, gồm điểm hoặc trạng thái thiếu điểm và score source; `recommend(request: RecommendationRequest, bundle: ModelBundle, as_of: AsOfDataset) -> RecommendationResult`. Trainer/scorer không nhận `LabelSet` và không tự đổi tập ứng viên; ranking service áp fallback theo policy đã khóa.

- [ ] Viết/chạy `test_popularity_counts_distinct_train_users`, `test_bpr_binary_input_ignores_repeated_ac` và `test_future_labels_do_not_filter_training_negatives`: không dùng solvedCount cuối kỳ, không giả định weighted BPR, không nhìn positives tương lai để loại negative train.
- [ ] Hiện thực Popularity theo unique AC users, Content theo Topics/Difficulty của Architecture và BPR CPU qua adapter/mappings/seed. Cả ba dùng chung snapshot/split/policy theo protocol và cùng tập candidates hợp lệ tại cutoff. **Trainer/scorer chỉ nhận lịch sử/feature khả dụng trước cutoff, không nhận hoặc đọc future labels. Chỉ evaluator sử dụng nhãn Validation hoặc Test tương ứng để đánh giá theo protocol**; nhãn Test chỉ được mở theo P10 sau G3. Score theo lô, không bắt buộc giữ ma trận điểm đặc trong RAM.
- [ ] Viết/chạy `test_cold_item_uses_declared_popularity_not_random_factors`, `test_known_user_without_embedding_uses_flagged_content_fallback` và `test_top_k_has_no_duplicates_and_respects_filters`: item/user mới không dùng factor chưa học; fallback có nguồn rõ, vẫn loại bài đã AC ở cutoff.
- [ ] Hiện thực shared ranking, tie-break problem ID, thiếu năng lực không tạo Difficulty giả. Chạy các Baseline trên Validation với cấu hình/budget được ghi; đo train/score time, RAM và tỷ lệ fallback.
- [ ] Kiểm chứng bằng `python -m pytest tests/integration/test_models_experiments.py -q` và `python -m pers.cli validate --config configs/experiments.yaml`; xác nhận manifest chỉ đọc labels Validation, không xuất metric Test.

**Đầu ra:** ba Baseline và pipeline Validation tái lập; BPR/CF là cùng một cấu hình, không đếm đôi như hai mô hình độc lập.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 4:** P07 xác minh quantile/skills/preferences và metric trên ví dụ tính tay; P08 chạy Popularity, Content-based và BPR-MF trên cùng Validation/candidates/labels, ghi missing/fallback/tài nguyên. Đây là điều kiện kỹ thuật, không thêm gate phê duyệt.

**Nếu chưa đạt:** Sửa lỗi tính toán/đầu vào và chạy lại phần Validation bị ảnh hưởng trước Hybrid; không mở Test để gỡ lỗi hoặc chọn estimator.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `configs/archive/smoke/pilot.yaml`, `configs/protocol.yaml`, `configs/profiles.yaml`, `configs/experiments.yaml` | Sampling, evidence policy/cutoffs/gate, estimator và ngân sách thực nghiệm | P01–P09; giá trị nghiên cứu chỉ khóa sau pilot/Validation |
| `src/pers/profiles.py`, `src/pers/evaluation/metrics.py`, `tests/evaluation/test_profiles_evaluation.py` | Estimator/reference band, metrics, per-user outputs và bootstrap | P07/P10 |
| `src/pers/models/base.py`, `popularity.py`, `content.py`, `bpr.py`, `hybrid.py` trong cùng `src/pers/models/` | Scoring interface, ba Baseline và tổ hợp ablation | P08/P09 |
| `src/pers/recommendation/service.py`, `src/pers/experiments.py`, `tests/integration/test_models_experiments.py` | Shared ranking/fallback, điều phối runs và khóa trước Test | P08–P10 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

Sau G2, triển khai P07 rồi P08; giữ future labels chỉ ở evaluator và audit nhãn.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.
