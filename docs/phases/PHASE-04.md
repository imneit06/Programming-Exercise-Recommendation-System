# Phase 4 — User Profiles, evaluator và ba Baseline

[← PLAN tổng](../PLAN.md) · [Phase 3](PHASE-03.md) · [Phase 5](PHASE-05.md)

- Phiên bản bộ kế hoạch: **0.12**; cập nhật 26/10/2026; trạng thái và ghi chú tiếp nhận 10/11/2026.
- **Trạng thái:** Chưa bắt đầu. G2 đã duyệt ngày 09/11/2026, Gate PASS và dataset/protocol đã khóa; đủ điều kiện bắt đầu P07/P08. Consumers thật phải tích hợp guarded runner; chưa mở Test. Từ 10/11 repository chạy được ở thư mục bất kỳ ([Phase 3](PHASE-03.md#post-handoff-paths)); xem [vấn đề cần chốt trước P08](#open-before-p08).
- **Cơ sở:** [PRD](../PRD.md), [Architecture](../ARCHITECTURE.md), [References](../REFERENCES.md). Đọc cùng [AGENTS.md](../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## 1. Mục tiêu và điều kiện bắt đầu

**Mục tiêu:** Có bộ đo đúng và pipeline Validation dùng chung để đánh giá mô hình.

**Điều kiện bắt đầu:** G2 đã khóa dữ liệu/protocol và gate còn hiệu lực. Fixture có thể được viết trước mốc này.

<a id="training-inputs"></a>

**Đầu vào train/profile theo study policy đã khóa** (`data/frozen/cf1000-historical-v1/study-policy.json`, không phải quyết định mới): hoạt động dùng cho profile, Popularity và BPR là các event trong view Train có `train_activity_eligible = true` (CONTESTANT/PRACTICE, cá nhân, không explicit ghost); tín hiệu dương là Accepted (`verdict = OK`). VIRTUAL/OUT_OF_COMPETITION/team vẫn được giữ để loại bài đã giải trước cutoff (`recommendation/candidates.py` đã áp dụng mọi loại), không dùng làm hoạt động train cá nhân.

<a id="open-before-p08"></a>

**Vấn đề cần chốt trước khi chạy Validation thật ở P08** (ghi nhận từ review 10/11/2026; chưa có quyết định, không tự điền giá trị):

1. Giao diện ở §2 chưa khớp guarded runner: `execute_validation(config, train_and_score, evaluator)` truyền `ValidationFeatures` cho nhánh train và `(rankings, ValidationLabels)` cho evaluator, trong khi `build_profile`/`evaluate` dưới đây nhận `AsOfDataset`, một `LabelSet` và `reference_profiles`. Cần thiết kế adapter và đường đưa reference profiles vào evaluator.
2. `configs/g2/validation_run.yaml` chỉ chấp nhận đúng bốn khóa và là file duy nhất được kiểm hash trong lúc ranking; chưa định nghĩa cách `configs/profiles.yaml`/`configs/experiments.yaml` gắn vào run config đã ghim.
3. Evaluator nên kiểm tra candidate set của ranking khớp `LabelSet.candidate_set_id`; hiện chưa có kiểm tra này.
4. Content-based và Gap/Challenge-Band Ratio cần q/cửa sổ/band/tau, nhưng các giá trị này khóa ở P09/G3. **Hướng đã duyệt 11/11/2026:** P08 dùng lưới ứng viên khai báo trước tại [Architecture §11.6](../ARCHITECTURE.md#validation-selection-plan), không dùng band tạm; mọi cấu hình đã thử tính vào ngân sách và được ghi trong artifact. **Người dùng duyệt 13/11/2026:** cold-item (bài không có factor train) nhận mức sàn cố định trong thang CF, luôn dưới mọi bài warm, cờ `cold_item`, không dùng popularity vì popularity của bài chưa có Accepted train bằng 0; số vòng lặp BPR = 20 (giá trị tạm, khóa config bắt buộc `iterations`). **Cấu hình lần chạy P08 đầu tiên, người dùng duyệt 13/11/2026** tại `configs/experiments/p08-baselines-v1/` (một cấu hình ứng viên, tính vào ngân sách §11.6; giá trị cuối vẫn chọn ở P09 và khóa tại G3): q = 0,8, cửa sổ toàn bộ, ngưỡng bằng chứng 5, quantile `linear`, làm trơn skill 5, ngưỡng tag 2,0; band ứng viên khai báo trước khi xem đường cong Gap là [0; 200], chưa phải band được chọn; Content 0,5/0,5 với tau = 100; BPR factors 64, regularization 0,01, learning rate 0,05, 1 thread, seeds 0/1/2. `configs/experiments.yaml` vẫn là template chờ duyệt.
5. Vị trí module mới (`profiles`, `models/`, `experiments`) so với bố trí package ở [Architecture §4](../ARCHITECTURE.md#source-layout).
6. `UserProfile`, `ModelBundle`, `RecommendationRequest`, `RecommendationResult`, `EvaluationReport` chưa có trong `core/contracts.py`; `build_candidates` đọc lại toàn bộ events mỗi lần gọi, nên service/Validation nên dùng `build_candidate_sets` hoặc CandidateSet đã tính.
7. Đối chiếu Proficiency với contest rating tại cutoff: **người dùng duyệt 11/11/2026, chỉ dùng cho phân tích** theo cuối [Architecture §11.6](../ARCHITECTURE.md#validation-selection-plan). Rating không vào feature/profile/scorer; view as-of không đổi, nên phân tích đọc `rating_changes` đã ghim ở nhánh phân tích/audit, lọc `event_time` trước cutoff. Thực hiện ở P09, không chặn P07/P08.

**Công việc:** P07 → P08. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p07"></a>

### P07 — Reference profiles, challenge policy và evaluator

**Thời điểm/phụ thuộc:** Phase 4, tuần 3; G2. Có thể viết fixture sớm hơn, chưa chạy thực nghiệm chính trước gate.

**Files:** `profiles.py`, `evaluation/metrics.py`, `tests/evaluation/test_profiles_evaluation.py`, `configs/profiles.yaml`.

**Giao diện:** `build_profile(as_of: AsOfDataset, user_id: str, config_path: Path) -> UserProfile`; `evaluate(recommendations: list[RecommendationResult], labels: LabelSet, reference_profiles: dict[str, UserProfile], config_path: Path) -> EvaluationReport`.

- [ ] Viết/chạy fixture kiểm tra quantile trên các bài AC khác nhau có rating hợp lệ, AC lặp không tăng bằng chứng; skill làm trơn, bài nhiều tags chia đều, tag mới lùi về global kèm uncertainty; thiếu bằng chứng trả unknown. Chốt method quantile trong artifact, chưa thêm attempts/success rate.
- [ ] Hiện thực preferences từ bài đã tương tác, tách với skills từ bài AC. Estimator/band ứng viên lấy từ Train/Validation; dùng chung reference estimator/band cho mọi mô hình trong một so sánh, không fit lại theo từng danh sách Test.
- [x] Viết/chạy `test_ranking_metrics_match_hand_calculation`: ranking tổng hợp `[irrelevant, relevant]` với một nhãn có `Recall@10 = 1`, `NDCG@10 = 1/log2(3)`; user không có nhãn bị loại khỏi macro ranking và đếm riêng.
- [x] Viết/chạy `test_gap_preserves_sign_and_band_ratio_uses_valid_items`: Gap âm/dương được giữ ở per-item output, mean không thay báo cáo phân vị; band ratio chia số item đủ dữ liệu, mẫu rỗng N/A và không lấp danh sách dưới 10.
- [ ] Kiểm chứng bằng `python -m pytest tests/evaluation/test_profiles_evaluation.py -q`; ghi công thức, evidence coverage, missing counts và macro denominators trong output mẫu. Tham số cuối được chọn ở P09, không tự nhận proxy đã được xác thực.

**Đầu ra:** profiles/evaluator đã kiểm chứng tính toán, có per-user outputs và policy candidates; chưa có kết luận về xác suất giải đúng hoặc tiến bộ.

<a id="p08"></a>

### P08 — Ba Baseline và shared recommendation service

**Thời điểm/phụ thuộc:** Phase 4, tuần 3; P07.

**Files:** `models/base.py`, `models/popularity.py`, `models/content.py`, `models/bpr.py`, `recommendation/service.py`, `experiments.py`, `tests/integration/test_models_experiments.py`.

**Giao diện:** `train_model(as_of: AsOfDataset, profiles: dict[str, UserProfile], config_path: Path) -> ModelBundle`; scorer `score(user_id: str, candidate_ids: list[str]) -> dict[str, tuple[float | None, str]]` trả đúng mỗi candidate ID, gồm điểm hoặc trạng thái thiếu điểm và score source; `recommend(request: RecommendationRequest, bundle: ModelBundle, as_of: AsOfDataset) -> RecommendationResult`. Trainer/scorer không nhận `LabelSet` và không tự đổi tập ứng viên; ranking service áp fallback theo policy đã khóa.

- [x] Viết/chạy `test_popularity_counts_distinct_train_users`, `test_bpr_binary_input_ignores_repeated_ac` và `test_future_labels_do_not_filter_training_negatives`: không dùng solvedCount cuối kỳ, không giả định weighted BPR, không nhìn positives tương lai để loại negative train.
- [ ] Hiện thực Popularity theo unique AC users, Content theo Topics/Difficulty của Architecture và BPR CPU qua adapter/mappings/seed. Cả ba dùng chung snapshot/split/policy theo protocol và cùng tập candidates hợp lệ tại cutoff. **Trainer/scorer chỉ nhận lịch sử/feature khả dụng trước cutoff, không nhận hoặc đọc future labels. Chỉ evaluator sử dụng nhãn Validation hoặc Test tương ứng để đánh giá theo protocol**; nhãn Test chỉ được mở theo P10 sau G3. Score theo lô, không bắt buộc giữ ma trận điểm đặc trong RAM.
- [x] Viết/chạy `test_cold_item_uses_declared_floor_not_random_factors`, `test_known_user_without_embedding_uses_flagged_content_fallback` và `test_top_k_has_no_duplicates_and_respects_filters`: item/user mới không dùng factor chưa học; fallback có nguồn rõ, vẫn loại bài đã AC ở cutoff.
- [ ] Hiện thực shared ranking, tie-break problem ID, thiếu năng lực không tạo Difficulty giả. Chạy các Baseline trên Validation với cấu hình/budget được ghi; đo train/score time, RAM và tỷ lệ fallback.
- [ ] Kiểm chứng bằng `python -m pytest tests/integration/test_models_experiments.py -q` và `python -m pers.cli validate --config configs/experiments/p08-baselines-v1/experiments.yaml` (`configs/experiments.yaml` là template chờ duyệt, bị từ chối); xác nhận manifest chỉ đọc labels Validation, không xuất metric Test.

**Đầu ra:** ba Baseline và pipeline Validation tái lập; BPR/CF là cùng một cấu hình, không đếm đôi như hai mô hình độc lập.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 4:** P07 xác minh quantile/skills/preferences và metric trên ví dụ tính tay; P08 chạy Popularity, Content-based và BPR-MF trên cùng Validation/candidates/labels, ghi missing/fallback/tài nguyên. Đây là điều kiện kỹ thuật, không thêm gate phê duyệt.

**Nếu chưa đạt:** Sửa lỗi tính toán/đầu vào và chạy lại phần Validation bị ảnh hưởng trước Hybrid; không mở Test để gỡ lỗi hoặc chọn estimator.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `configs/protocol.yaml`, `configs/g2/validation_run.yaml`, `configs/profiles.yaml`, `configs/experiments.yaml` | Protocol/cutoffs/gate đã khóa tại G2, run config Validation đã ghim, estimator và ngân sách thực nghiệm | P06–P09; tham số estimator/band/thực nghiệm chỉ khóa bằng Train/Validation tại G3 |
| `src/pers/profiles.py`, `src/pers/evaluation/metrics.py`, `tests/evaluation/test_profiles_evaluation.py` | Estimator/reference band, metrics, per-user outputs và bootstrap | P07/P10 |
| `src/pers/models/base.py`, `popularity.py`, `content.py`, `bpr.py`, `hybrid.py` trong cùng `src/pers/models/` | Scoring interface, ba Baseline và tổ hợp ablation | P08/P09 |
| `src/pers/recommendation/service.py`, `src/pers/experiments.py`, `tests/integration/test_models_experiments.py` | Shared ranking/fallback, điều phối runs và khóa trước Test | P08–P10 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

Sau G2, triển khai P07 rồi P08; giữ future labels chỉ ở evaluator và audit nhãn.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.
