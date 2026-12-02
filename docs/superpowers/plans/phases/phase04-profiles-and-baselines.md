# Phase 4 — User Profiles, evaluator và ba Baseline

[← PLAN tổng](../../../PLAN.md) · [Phase 3](phase03-dataset-and-protocol.md) · [Phase 5](phase05-hybrid-and-ablation.md)

## Các task

<a id="p07"></a>

### P07 — Xây hồ sơ năng lực và evaluator

**Trạng thái.** Hoàn thành. Đã có Proficiency theo cutoff, challenge band và bộ tính metric dùng chung.

[Profiles](../../../../src/pers/profiles.py) · [Metrics](../../../../src/pers/evaluation/metrics.py) · [Checklist gốc](#p07-checklist)

<a id="p08"></a>

### P08 — Xây baseline và luồng xếp hạng

**Trạng thái.** Hoàn thành. Đã triển khai Popularity, Content, BPR-MF và dịch vụ chung để lọc, xếp hạng ứng viên.

[Mô hình](../../../../src/pers/models) · [Recommendation service](../../../../src/pers/recommendation/service.py) · [Checklist gốc](#p08-checklist)

## Để tiếp nhận

Nếu làm API demo, bắt đầu từ recommendation service. Dùng [Phase 05](phase05-hybrid-and-ablation.md#p09) để tra cấu hình đã khóa nếu cần đối chiếu thực nghiệm.

## Checklist và bằng chứng

<details>
<summary>Mở kế hoạch, checklist và ghi chép gốc</summary>

Các trạng thái trong phần này phản ánh thời điểm ghi nhận.

- Phiên bản bộ kế hoạch: **0.12**; cập nhật 26/10/2026; trạng thái và ghi chú tiếp nhận 10/11/2026.
- **Trạng thái:** Hoàn thành (người dùng xác nhận ngày 13/11/2026). P07 và P08 đã hiện thực và kiểm chứng bằng fixture (407 test pass tại commit `5e8d160`); lần chạy Validation đầu tiên của ba Baseline với một cấu hình ứng viên đã xong ngày 13/11/2026 ([kết quả](#handoff-p08)). Hoàn thành ở đây là điều kiện kỹ thuật của mục 3: estimator, band và các tham số trong lần chạy chỉ là cấu hình ứng viên, việc chọn và khóa vẫn thuộc P09/G3; chưa có kết luận khoa học. G2 đã duyệt ngày 09/11/2026, Gate PASS và dataset/protocol đã khóa; đủ điều kiện bắt đầu P07/P08. Consumers thật phải tích hợp guarded runner; chưa mở Test. Từ 10/11 repository chạy được ở thư mục bất kỳ ([Phase 3](phase03-dataset-and-protocol.md#post-handoff-paths)); xem [vấn đề cần chốt trước P08](#open-before-p08).
- **Cơ sở:** [PRD](../../../PRD.md), [Architecture](../../../ARCHITECTURE.md), [References](../../../REFERENCES.md). Đọc cùng [AGENTS.md](../../../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## 1. Mục tiêu và điều kiện bắt đầu

**Yêu cầu chạy mới bốn phương pháp — 21/11/2026:** người dùng muốn dựng/train/score lại toàn bộ trên bộ 1.000 với các metrics hiện hành, thay vì chỉ replay rankings. [Recipe riêng](../../../../configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/README.md) dùng reference q09-all-n5/band [0,400], Content 0,5/0,5/tau100, BPR 128/0,01/0,05/20 epochs/seeds 0–2, Hybrid minmax/tau200/0,8–0,1–0,1. Đây là các điểm đại diện đã dùng, không grid hoặc khóa G3. Runner nhận opt-in `hybrid_config`; ba BPR fit mới tạo factors dùng chung với Hybrid qua raw CF, baseline giữ Content fallback. Cả tám rankings hoàn tất trước evaluator-only labels. Loader bổ sung nhánh Attempted cho frozen legacy bộ 1.000, dùng lại dual label reader và đối chiếu Solved/pins; không sửa artifacts/freeze. Output mới tại `output/cf1000/temporal/validation/runs/cf1000-four-methods-full-v1/`. Chưa chạy dữ liệu thật theo heavy-commands, chưa có kết quả mới hoặc mở Test.

Kiểm chứng: fixture mới RED đúng lỗi schema và thiếu legacy Attempted, sau hiện thực hai case pass. Regression `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/integration/test_models_experiments.py tests/evaluation/test_hybrid.py tests/integration/test_validation_boundary.py tests/data/test_multi_source_freeze.py -q` — **212 pass (477,85 giây)**. Kiểm arrays dùng chung/đúng ba fits/tám rankings trước labels, source/output checksums và mismatch band trước train; review độc lập không có vấn đề cần sửa. Schema/bốn reference hashes/profile reviewed/band/CLI help và `git diff --check` đã kiểm, output chưa tồn tại. Bằng chứng tại `artifacts/maintenance/cf1000-four-methods-full-v1/`; lệnh chạy thật và output trong README recipe.

**Tiếp nhận lượt chạy thật — 21/11/2026:** `cf1000-four-methods-full-v1` đã có manifest cuối, started `2026-11-21T01:34:57.245682Z`/finished `2026-11-21T02:08:10.152339Z`, tám models records và tám outputs khai báo hiện hữu. Context `ef434367…`, freeze `cf1000-historical-v1`, 1.000 user, seeds 0/1/2; ba BPR factors mới và provenance Hybrid chia sẻ đúng seed nguồn. Solved 255 user/4.239 nhãn, Attempted 267/4.531; band metrics có 951 user đủ bằng chứng, không có short lists/candidates rỗng. Agent kiểm checksum hai output nhỏ report/summary, sáu configs và 44 source files khớp, replay toàn bộ mean/SD từ model reports; không hash lại JSON lớn/NPZ hoặc raw/Parquet. Mean Solved BPR/Hybrid: Precision 0,04928105/0,04993464; Recall 0,03643606/0,03499968; NDCG 0,05851203/0,06065734; Hit Rate 0,22352941/0,22875817; MRR 0,10467372/0,10870682; Band Ratio 0,28916930/0,51479145; Gap −81,18/+17,25. Đây là mô tả Validation, không kiểm định ý nghĩa hoặc khóa G3. [Report](../../../../output/cf1000/temporal/validation/runs/cf1000-four-methods-full-v1/report.md), [summary](../../../../output/cf1000/temporal/validation/runs/cf1000-four-methods-full-v1/summary.json); cả hai ground truth và từng seed có đủ metrics. `test_labels_loaded=false`, `future_labels_used_by_trainers=false`. Giữ nguyên các đoạn chuẩn bị trước theo thời điểm; không chạy lại hoặc sửa report công bố.

**Gom đầu ra Baselines — 17/11/2026:** theo yêu cầu người dùng, đã chuyển `manifest.json` (15.419 bytes) và `per_user.json` (6.941.460 bytes) từ `output/cf1000/temporal/validation/runs/p08-validation-baselines-v1/` sang `output/cf1000/temporal/validation/runs/p08-validation-baselines-v1/`, cùng report/summary sẵn có. Move giữ kích thước/mtime; manifest SHA trước/sau đều `22b9e2a44b49a366d7e29cf510cb657c2b0eb8b210b6c0128addad610ed8924c`; không đọc/hash lại nội dung per-user. Thư mục nguồn rỗng đã gỡ. Registry artifact riêng ánh xạ config lịch sử, không sửa registry data đã được các snapshot ghim. Fixture kiểm đường dẫn tương đối/Windows rebase và chặn tái tạo run ở đường cũ; config diagnostics resolve đủ hai file mới, `check-run-inputs` bộ 1.000/5.000 pass. Đã chờ tiến trình BPR kết thúc trước sửa code; không dừng lượt train. Không thay kết quả thực nghiệm.

Kiểm chứng gom thư mục: `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/core/test_paths.py tests/integration/test_relative_paths.py tests/integration/test_models_experiments.py -q -k 'path or relocated_run or validation_run_writes_manifest or two_baselines_dual_report or bpr_only_saves'` — **37 pass (30,96 giây)**; năm fixture alias và một fixture chặn tái tạo đường cũ đều đã RED trước hiện thực. Registry data giữ SHA `57258923da23348ef279614dbee143a1aada6b6c5dc781d2e04d1d804abcb998`. Report/summary giữ nguyên; chỉ sửa source.md dẫn tới file hiện hành và checksum mục tương ứng trong export index.

**Mục tiêu:** Có bộ đo đúng và pipeline Validation dùng chung để đánh giá mô hình.

**Điều kiện bắt đầu:** G2 đã khóa dữ liệu/protocol và gate còn hiệu lực. Fixture có thể được viết trước mốc này.

<a id="training-inputs"></a>

### Chuẩn bị chạy lại Popularity/Content trên bộ 5.000 — 16/11/2026

**Tiếp nhận kết quả thật — 17/11/2026:** người dùng đã chạy; manifest `output/cf5000/temporal/validation/runs/popularity-content-v1/manifest.json` xuất cuối, finished_at `2026-11-16T16:08:55.262861Z`, SHA `e8aeff92c2f1d29f082615b08fa160a1faef8b4cc8082e302e564a582eec6c6a`; report.md khớp checksum. Đúng context bộ 5.000 và hai cấu hình/profile hashes đã ghim; không có BPR hoặc Test. Solved có 1.312 user/24.602 cặp, Attempted 1.370 user/26.306 cặp. Solved: Popularity NDCG 0,01552766/Recall 0,00931692/Precision 0,01280488; Content 0,00579102/0,00175299/0,00525915. Attempted: Popularity 0,01552193/0,00884954/0,01284672; Content 0,00574479/0,00164301/0,00518248. Band Ratio chung hai ground truth: Popularity 0,12797644, Content 0,98197308, reference band [0,200]. Đây là kết quả Validation của điểm ứng viên; không suy thay đổi do riêng quy mô khi cohort/history khác bộ 1.000. Agent chỉ đọc metadata/report nhỏ, không chạy lại hoặc sửa output. Các đoạn chuẩn bị dưới ghi trạng thái trước lượt chạy.

Sau freeze G2 mới, người dùng yêu cầu hai baseline trước BPR. [Recipe riêng](../../../../configs/experiments/cf5000/temporal/cf5000-popularity-content-v1/README.md) chỉ chọn Popularity/Content, dùng cấu hình ứng viên P08 q=0,8/band [0,200]/Content 0,5–0,5/tau100; không tự coi là estimator/band đã chọn trên bộ mới. Runner `experiments` nhận thêm `models` và `relevances` tùy chọn, mặc định giữ ba baseline/Solved như cũ; opt-in hai ground truth xuất report.md, rankings và per-user riêng. Trainer/profile/candidates vẫn hoàn tất trước evaluator; BPR không chạy trong recipe này. Input/source pins được kiểm lại trước publication, output manifest xuất cuối, không ghi đè. Kế hoạch kiểm chứng: fixture RED vì schema chưa hỗ trợ → fixture chặn BPR/labels trước scoring và kiểm hai bảng/mẫu số/checksum → fixture merged với AC/WA tổng hợp → regression legacy và boundary. Chưa chạy dữ liệu thật hoặc mở Test.

Bằng chứng: fixture mới RED đúng lỗi schema chưa nhận lựa chọn mô hình; sau hiện thực, sáu tests scope/report pass. Regression `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/integration/test_models_experiments.py tests/evaluation/test_experiment_config.py tests/integration/test_validation_boundary.py -q` — **176 pass (233,30 giây)**. Fixture end-to-end `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/data/test_multi_source_freeze.py -q -k two_baselines` — **1 pass (8,43 giây)**: hai user, Solved một user, Attempted hai user, BPR bị chặn. Schema/ba config checksums/output chưa tồn tại, CLI validate help và `git diff --check` đã kiểm thành công. Đây là kiểm chứng code/fixture, không phải kết quả bộ 5.000.

**Đầu vào train/profile theo study policy đã khóa** (`data/frozen/cf1000-historical-v1/study-policy.json`, không phải quyết định mới): hoạt động dùng cho profile, Popularity và BPR là các event trong view Train có `train_activity_eligible = true` (CONTESTANT/PRACTICE, cá nhân, không explicit ghost); tín hiệu dương là Accepted (`verdict = OK`). VIRTUAL/OUT_OF_COMPETITION/team vẫn được giữ để loại bài đã giải trước cutoff (`recommendation/candidates.py` đã áp dụng mọi loại), không dùng làm hoạt động train cá nhân.

<a id="open-before-p08"></a>

**Vấn đề cần chốt trước khi chạy Validation thật ở P08** (ghi nhận từ review 10/11/2026; chưa có quyết định, không tự điền giá trị):

1. Giao diện ở §2 chưa khớp guarded runner: `execute_validation(config, train_and_score, evaluator)` truyền `ValidationFeatures` cho nhánh train và `(rankings, ValidationLabels)` cho evaluator, trong khi `build_profile`/`evaluate` dưới đây nhận `AsOfDataset`, một `LabelSet` và `reference_profiles`. Cần thiết kế adapter và đường đưa reference profiles vào evaluator.
2. `configs/protocols/cf1000-historical-v1/validation-run.yaml` chỉ chấp nhận đúng bốn khóa và là file duy nhất được kiểm hash trong lúc ranking; chưa định nghĩa cách `configs/templates/profiles.yaml`/`configs/templates/experiments.yaml` gắn vào run config đã ghim.
3. Evaluator nên kiểm tra candidate set của ranking khớp `LabelSet.candidate_set_id`; hiện chưa có kiểm tra này.
4. Content-based và Gap/Challenge-Band Ratio cần q/cửa sổ/band/tau, nhưng các giá trị này khóa ở P09/G3. **Hướng đã duyệt 11/11/2026:** P08 dùng lưới ứng viên khai báo trước tại [Architecture §11.6](../../../ARCHITECTURE.md#validation-selection-plan), không dùng band tạm; mọi cấu hình đã thử tính vào ngân sách và được ghi trong artifact. **Người dùng duyệt 13/11/2026:** cold-item (bài không có factor train) nhận mức sàn cố định trong thang CF, luôn dưới mọi bài warm, cờ `cold_item`, không dùng popularity vì popularity của bài chưa có Accepted train bằng 0; số vòng lặp BPR = 20 (giá trị tạm, khóa config bắt buộc `iterations`). **Cấu hình lần chạy P08 đầu tiên, người dùng duyệt 13/11/2026** tại `configs/experiments/cf1000/temporal/p08-baselines-v1/` (một cấu hình ứng viên, tính vào ngân sách §11.6; giá trị cuối vẫn chọn ở P09 và khóa tại G3): q = 0,8, cửa sổ toàn bộ, ngưỡng bằng chứng 5, quantile `linear`, làm trơn skill 5, ngưỡng tag 2,0; band ứng viên khai báo trước khi xem đường cong Gap là [0; 200], chưa phải band được chọn; Content 0,5/0,5 với tau = 100; BPR factors 64, regularization 0,01, learning rate 0,05, 1 thread, seeds 0/1/2. `configs/templates/experiments.yaml` vẫn là template chờ duyệt.
5. Vị trí module mới (`profiles`, `models/`, `experiments`) so với bố trí package ở [Architecture §4](../../../ARCHITECTURE.md#source-layout).
6. `UserProfile`, `ModelBundle`, `RecommendationRequest`, `RecommendationResult`, `EvaluationReport` chưa có trong `core/contracts.py`; `build_candidates` đọc lại toàn bộ events mỗi lần gọi, nên service/Validation nên dùng `build_candidate_sets` hoặc CandidateSet đã tính.
7. Đối chiếu Proficiency với contest rating tại cutoff: **người dùng duyệt 11/11/2026, chỉ dùng cho phân tích** theo cuối [Architecture §11.6](../../../ARCHITECTURE.md#validation-selection-plan). Rating không vào feature/profile/scorer; view as-of không đổi, nên phân tích đọc `rating_changes` đã ghim ở nhánh phân tích/audit, lọc `event_time` trước cutoff. Thực hiện ở P09, không chặn P07/P08.

**Công việc:** P07 → P08. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p07-checklist"></a>

### P07 — Reference profiles, challenge policy và evaluator

**Thời điểm/phụ thuộc:** Phase 4, tuần 3; G2. Có thể viết fixture sớm hơn, chưa chạy thực nghiệm chính trước gate.

**Files:** `profiles.py`, `evaluation/metrics.py`, `tests/evaluation/test_profiles_evaluation.py`, `configs/templates/profiles.yaml`.

**Giao diện:** `build_profile(as_of: AsOfDataset, user_id: str, config_path: Path) -> UserProfile`; `evaluate(recommendations: list[RecommendationResult], labels: LabelSet, reference_profiles: dict[str, UserProfile], config_path: Path) -> EvaluationReport`.

- [x] Viết/chạy fixture kiểm tra quantile trên các bài AC khác nhau có rating hợp lệ, AC lặp không tăng bằng chứng; skill làm trơn, bài nhiều tags chia đều, tag mới lùi về global kèm uncertainty; thiếu bằng chứng trả unknown. Chốt method quantile trong artifact, chưa thêm attempts/success rate.
- [x] Hiện thực preferences từ bài đã tương tác, tách với skills từ bài AC. Estimator/band ứng viên lấy từ Train/Validation; dùng chung reference estimator/band cho mọi mô hình trong một so sánh, không fit lại theo từng danh sách Test.
- [x] Viết/chạy `test_ranking_metrics_match_hand_calculation`: ranking tổng hợp `[irrelevant, relevant]` với một nhãn có `Recall@10 = 1`, `NDCG@10 = 1/log2(3)`; user không có nhãn bị loại khỏi macro ranking và đếm riêng.
- [x] Viết/chạy `test_gap_preserves_sign_and_band_ratio_uses_valid_items`: Gap âm/dương được giữ ở per-item output, mean không thay báo cáo phân vị; band ratio chia số item đủ dữ liệu, mẫu rỗng N/A và không lấp danh sách dưới 10.
- [x] Kiểm chứng bằng `python -m pytest tests/evaluation/test_profiles_evaluation.py -q`; ghi công thức, evidence coverage, missing counts và macro denominators trong output mẫu. Tham số cuối được chọn ở P09, không tự nhận proxy đã được xác thực.

**Đầu ra:** profiles/evaluator đã kiểm chứng tính toán, có per-user outputs và policy candidates; chưa có kết luận về xác suất giải đúng hoặc tiến bộ.

<a id="p08-checklist"></a>

### P08 — Ba Baseline và shared recommendation service

**Thời điểm/phụ thuộc:** Phase 4, tuần 3; P07.

**Files:** `models/base.py`, `models/popularity.py`, `models/content.py`, `models/bpr.py`, `recommendation/service.py`, `experiments.py`, `tests/integration/test_models_experiments.py`.

**Giao diện:** `train_model(as_of: AsOfDataset, profiles: dict[str, UserProfile], config_path: Path) -> ModelBundle`; scorer `score(user_id: str, candidate_ids: list[str]) -> dict[str, tuple[float | None, str]]` trả đúng mỗi candidate ID, gồm điểm hoặc trạng thái thiếu điểm và score source; `recommend(request: RecommendationRequest, bundle: ModelBundle, as_of: AsOfDataset) -> RecommendationResult`. Trainer/scorer không nhận `LabelSet` và không tự đổi tập ứng viên; ranking service áp fallback theo policy đã khóa.

- [x] Viết/chạy `test_popularity_counts_distinct_train_users`, `test_bpr_binary_input_ignores_repeated_ac` và `test_future_labels_do_not_filter_training_negatives`: không dùng solvedCount cuối kỳ, không giả định weighted BPR, không nhìn positives tương lai để loại negative train.
- [x] Hiện thực Popularity theo unique AC users, Content theo Topics/Difficulty của Architecture và BPR CPU qua adapter/mappings/seed. Cả ba dùng chung snapshot/split/policy theo protocol và cùng tập candidates hợp lệ tại cutoff. **Trainer/scorer chỉ nhận lịch sử/feature khả dụng trước cutoff, không nhận hoặc đọc future labels. Chỉ evaluator sử dụng nhãn Validation hoặc Test tương ứng để đánh giá theo protocol**; nhãn Test chỉ được mở theo P10 sau G3. Score theo lô, không bắt buộc giữ ma trận điểm đặc trong RAM.
- [x] Viết/chạy `test_cold_item_uses_declared_floor_not_random_factors`, `test_known_user_without_embedding_uses_flagged_content_fallback` và `test_top_k_has_no_duplicates_and_respects_filters`: item/user mới không dùng factor chưa học; fallback có nguồn rõ, vẫn loại bài đã AC ở cutoff.
- [x] Hiện thực shared ranking, tie-break problem ID, thiếu năng lực không tạo Difficulty giả. Chạy các Baseline trên Validation với cấu hình/budget được ghi; đo train/score time, RAM và tỷ lệ fallback.
- [x] Kiểm chứng bằng `python -m pytest tests/integration/test_models_experiments.py -q` và `python -m pers.cli validate --config configs/experiments/cf1000/temporal/p08-baselines-v1/experiments.yaml` (`configs/templates/experiments.yaml` là template chờ duyệt, bị từ chối); xác nhận manifest chỉ đọc labels Validation, không xuất metric Test.

**Đầu ra:** ba Baseline và pipeline Validation tái lập; BPR/CF là cùng một cấu hình, không đếm đôi như hai mô hình độc lập.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 4:** P07 xác minh quantile/skills/preferences và metric trên ví dụ tính tay; P08 chạy Popularity, Content-based và BPR-MF trên cùng Validation/candidates/labels, ghi missing/fallback/tài nguyên. Đây là điều kiện kỹ thuật, không thêm gate phê duyệt.

**Nếu chưa đạt:** Sửa lỗi tính toán/đầu vào và chạy lại phần Validation bị ảnh hưởng trước Hybrid; không mở Test để gỡ lỗi hoặc chọn estimator.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `configs/protocols/cf1000-historical-v1/protocol.yaml`, `configs/protocols/cf1000-historical-v1/validation-run.yaml`, `configs/templates/profiles.yaml`, `configs/templates/experiments.yaml` | Protocol/cutoffs/gate đã khóa tại G2, run config Validation đã ghim, estimator và ngân sách thực nghiệm | P06–P09; tham số estimator/band/thực nghiệm chỉ khóa bằng Train/Validation tại G3 |
| `src/pers/profiles.py`, `src/pers/evaluation/metrics.py`, `tests/evaluation/test_profiles_evaluation.py` | Estimator/reference band, metrics, per-user outputs và bootstrap | P07/P10 |
| `src/pers/models/base.py`, `popularity.py`, `content.py`, `bpr.py`, `hybrid.py` trong cùng `src/pers/models/` | Scoring interface, ba Baseline và tổ hợp ablation | P08/P09 |
| `src/pers/recommendation/service.py`, `src/pers/experiments/temporal/runner.py`, `tests/integration/test_models_experiments.py` | Shared ranking/fallback, điều phối runs và khóa trước Test | P08–P10 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../../../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../../../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

<a id="handoff-p08"></a>

**Đã làm (13/11/2026):** P07 và P08 hiện thực trong 10 commit (từ `9f73af9` đến `4d468b1`) trên nhánh `feat/phase-04-profiles-baselines`, báo cáo cục bộ (không đưa vào Git) tại `docs/reports/PHASE-04-REPORT.md`. Future labels chỉ đi qua guarded runner và evaluator; `configs/protocols/cf1000-historical-v1/validation-run.yaml` và các module đã ghim hash không bị sửa.

**Lần chạy Validation đầu tiên** (run `p08-validation-baselines-v1`, commit `4d468b1`, cây làm việc sạch; chạy khoảng 5 phút, RAM đỉnh khoảng 383–408 MB): cấu hình ứng viên do người dùng duyệt tại `configs/experiments/cf1000/temporal/p08-baselines-v1/` (q = 0,8; band ứng viên [0; 200] khai báo trước khi xem đường cong Gap; Content 0,5/0,5, tau 100; BPR 64/0,01/0,05, 20 vòng lặp, 1 thread, seeds 0/1/2). Bằng chứng ở `output/cf1000/temporal/validation/runs/p08-validation-baselines-v1/` (`manifest.json`, `per_user.json`; không có metric Test, `test_labels_loaded = false`). Trên 255 user có nhãn (4.239 nhãn dương, khoảng 10.000 candidate mỗi user): Popularity Recall@10 = 0,0113, NDCG@10 = 0,0226; Content 0,0032 và 0,0052; BPR-MF (3 seed) 0,034–0,037 và 0,055–0,058. Xếp ngẫu nhiên kỳ vọng Recall@10 khoảng 0,001 (tính từ số candidate thực). Challenge-Band Ratio của Content (0,98) là hệ quả của việc xếp theo chính band đó, không phải bằng chứng chất lượng. Đây là kết quả mô tả của một cấu hình ứng viên: chưa có khoảng tin cậy, bootstrap hay so sánh có hiệu chỉnh (P10), và proxy Proficiency/band chưa được xác thực.

**Quyết định đã áp dụng:** chính sách cold-item (mức sàn cố định) và 20 vòng lặp BPR ở mục 4 phần vấn đề cần chốt; các mục 1, 2, 3, 5, 6 đã giải quyết bằng adapter `src/pers/experiments/temporal/runner.py` (không sửa run config đã ghim; `configs/templates/experiments.yaml` là template, bản đã giải quyết nằm ở thư mục cấu hình ứng viên), `evaluate` kiểm `candidate_set_id`, và các contract mới (`RankedList`, `EvaluationReport`, `RecommendationRequest/Result`, `ModelBundle` ở `models/base.py`). Mục 7 (Proficiency so với contest rating) vẫn thuộc P09.

**Bước tiếp theo:** P09 (Hybrid, ablation, chọn tham số trên Validation theo [Architecture §11.6](../../../ARCHITECTURE.md#validation-selection-plan), phân tích độ nhạy/độ phủ và đường cong Gap). Đã chốt (13/11/2026): user không có điểm dùng được giữ danh sách xếp theo problem ID kèm cờ `missing_score` ([Architecture §10.3](../../../ARCHITECTURE.md)). Cần chốt trước P09: cách chuẩn hóa CF giữ cold-item dưới mọi bài warm.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../../../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.

</details>
