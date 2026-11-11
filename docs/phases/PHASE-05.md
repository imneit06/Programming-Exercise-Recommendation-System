# Phase 5 — Difficulty-aware Hybrid, ablation và khóa trước Test

[← PLAN tổng](../PLAN.md) · [Phase 4](PHASE-04.md) · [Phase 6](PHASE-06.md)

- Phiên bản bộ kế hoạch: **0.12**; cập nhật 26/10/2026.
- **Trạng thái:** Chưa bắt đầu. Phụ thuộc P07/P08; chưa review G3 hoặc mở Test.
- **Cơ sở:** [PRD](../PRD.md), [Architecture](../ARCHITECTURE.md), [References](../REFERENCES.md). Đọc cùng [AGENTS.md](../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## 1. Mục tiêu và điều kiện bắt đầu

**Mục tiêu:** Kiểm tra đóng góp từng thành phần và chọn cấu hình cân bằng ranking/challenge bằng Train/Validation.

**Điều kiện bắt đầu:** Ba Baseline/evaluator ở Phase 4 chạy đúng; ngân sách tìm kiếm và các lựa chọn kỹ thuật được ghi rõ.

**Công việc:** P09. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p09"></a>

### P09 — Hybrid, ablation, lựa chọn Validation và khóa trước Test

**Thời điểm/phụ thuộc:** Phase 5, tuần 4; P08.

**Files:** `models/hybrid.py`, `experiments.py`, `tests/integration/test_models_experiments.py`; bổ sung đầu ra chẩn đoán trong `profiles.py`/`evaluation/metrics.py` và kiểm chứng tương ứng ở `tests/evaluation/test_profiles_evaluation.py`; hoàn thiện `configs/profiles.yaml`, `configs/experiments.yaml`; subcommand `freeze-experiment`.

**Giao diện:** Hybrid dùng cùng scoring contract P08; cấu hình ghi component toggles, estimator/band/normalizer IDs, `alpha/beta/gamma`, `tau`, budget và seed. Freeze artifact chứa config hash, tham chiếu báo cáo Validation, định nghĩa nhóm/policy fallback và danh sách run/so sánh Test được định trước.

- [ ] Viết/chạy `test_difficulty_score_peaks_inside_band`, `test_fusion_weights_and_disabled_components` và `test_normalizer_never_fits_test_scores`: trọng số không âm/tổng 1, thành phần tắt không góp điểm, normalizer chỉ fit trên lịch sử train phù hợp.
- [ ] Hiện thực fusion trên toàn bộ candidates, không chỉ rerank top 10 CF. Xác minh ma trận đúng sáu cấu hình: Popularity, Content, CF, CF+Topics, CF+Difficulty, CF+Topics+Difficulty.
- [ ] Thực hiện đúng [kế hoạch chọn cấu hình khai báo trước](../ARCHITECTURE.md#validation-selection-plan) (duyệt hướng 11/11/2026): lưới/ngân sách và thứ tự chọn, đường cong Gap → tỷ lệ Practice Accepted làm căn cứ chọn band với ngưỡng ghi trước, hai transform CF ứng viên, bốn phép so sánh chính với Holm trên NDCG@10. Ghi mọi cấu hình đã thử; mở rộng lưới sau khi xem Validation phải đưa ra review. Đối chiếu Proficiency với contest rating trước cutoff bằng Spearman làm căn cứ chính chọn `q`/cửa sổ (duyệt 11/11/2026, chỉ ở nhánh phân tích; ghi trước mức chênh lệch coi là không đáng kể và công bố giới hạn).
- [ ] Chọn trên Train/Validation: q/cửa sổ/ngưỡng bằng chứng/smoothing, challenge band và tau, transform CF, trọng số Content/Hybrid, BPR hyperparameters và quy tắc fallback. Giữ band/reference estimator chung khi so sánh trọng số; không mở band để làm đẹp Challenge-Band Ratio.
- [ ] Phân tích Proficiency trên Train/Validation theo Architecture §11.4: lượng bằng chứng/độ phủ global và effective proficiency, unknown/tag fallback; độ nhạy với q/cửa sổ/ngưỡng bằng chứng trên cùng user/cutoff. Kiểm tra bỏ một bài AC trên mẫu/quy tắc đã ghi và đối chiếu các mốc lịch sử nếu đủ bằng chứng as-of. Ghi ngân sách, phân bố thay đổi và trạng thái đủ/thiếu bằng chứng; khi so estimator giữ band cố định. Không thêm attempts/success rate hoặc coi ổn định là bằng chứng chính xác.
- [ ] Phân tích challenge band theo Architecture §11.4: báo Gap dưới/trong/trên band, số/tỷ lệ ứng viên và bài khuyến nghị đủ rating/năng lực, user không có hoặc ít ứng viên trong band. Giữ estimator cố định khi khảo sát biên band; đối chiếu độ nhạy/trade-off bằng các metrics đã thống nhất và ghi lý do chọn policy. Thiếu bằng chứng hoặc cấu hình quá nhạy phải đưa ra G3 review; không nới Practice Availability, tối đa hóa riêng Band Ratio hoặc dùng Test để chọn lại.
- [ ] Ghi rõ budget và việc dùng chung BPR factors/config/seed giữa các biến thể để so sánh công bằng. Mô tả ablation thành phần scoring: bỏ Topics không loại hết tags vì Difficulty còn dùng skill theo tag; Content cũng chứa thông tin độ khó.
- [ ] Định nghĩa và kiểm chứng nhóm warm-user/warm-item theo tương tác dương hợp lệ và factor đã học trong artifact tại cutoff, độc lập với nhãn tương lai và mức đủ bằng chứng Proficiency/Topics. Trên Validation, báo kết quả đầy đủ, nhóm user theo CF và đối chiếu bổ trợ warm-user × warm-item dùng chung theo Architecture §11.5. Đối chiếu warm dùng lại điểm trên tập con ứng viên, không train/tuning lại; chỉ evaluator lọc nhãn tương ứng, kèm số user/candidates/labels giữ hoặc loại. Kết quả tập con không thay kết quả chính.
- [ ] Báo fallback theo từng biến thể trên Validation: số/tỷ lệ request-user, cặp user–candidate và vị trí top 10 theo score source, thành phần khả dụng và trọng số sau điều chỉnh. Ghi mẫu số riêng/lý do chồng lặp; so sánh ablation ghép cặp trên cùng user/candidates/reference estimator/band, phân biệt đóng góp scorer với coverage hoặc đổi đường fallback. Khóa định nghĩa nhóm, cách tổng hợp và phép đối chiếu trước Test; generic fallback ngoài dataset không vào metrics cá nhân hóa.
- [ ] Chốt quy tắc chọn Ranking–Challenge Trade-off bằng Validation, tập cấu hình được báo Test, nhóm theo lịch sử trước cutoff, ít nhất 3 seed cho nhánh ngẫu nhiên, cách tổng hợp seed và paired bootstrap theo user. Không mặc định tạo composite metric mới.
- [ ] Kiểm chứng bằng test P07–P09, `python -m pers.cli validate --config configs/experiments.yaml` và `python -m pers.cli freeze-experiment --config configs/experiments.yaml`; đối chiếu artifact, số đếm/mẫu số và nhóm warm/fallback với đầu ra chẩn đoán trên cùng input/config. Nhãn Validation chỉ tới evaluator, không tới trainer/profile builder/scorer; `test_frozen_config_change_invalidates_test_run` phải phát hiện thay config sau freeze.

**Đầu ra/G3:** bảng/đồ thị trade-off và báo cáo Validation về bằng chứng/độ nhạy Proficiency, tính khả dụng/độ nhạy challenge band, nhóm warm và fallback theo Architecture §11.4–11.5; lý do chọn policy, giới hạn và cấu hình/analysis plan đã khóa; quyết định review trước mở Test. Những lựa chọn nghiên cứu còn thiếu không được điền bằng kết quả Test.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 5:** G3 review đầy đủ phân tích Validation ở Architecture §11.4–11.5 và xác nhận sáu cấu hình scoring, estimator/band/normalizer, hyperparameters, fallback, nhóm warm/user, seed/bootstrap và quy tắc chọn trade-off đã khóa trước Test. Phạm vi khảo sát, số đếm/mẫu số và các giới hạn còn lại phải truy vết được; không tự coi proxy đã được xác thực.

**Nếu chưa đạt:** Tham số hoặc quy tắc còn thiếu thì hoàn tất bằng Train/Validation. Gate dữ liệu mất hiệu lực thì quay lại review phần dữ liệu, không tiếp tục Test.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `configs/archive/smoke/pilot.yaml`, `configs/protocol.yaml`, `configs/profiles.yaml`, `configs/experiments.yaml` | Sampling, evidence policy/cutoffs/gate, estimator và ngân sách thực nghiệm | P01–P09; giá trị nghiên cứu chỉ khóa sau pilot/Validation |
| `src/pers/models/base.py`, `popularity.py`, `content.py`, `bpr.py`, `hybrid.py` trong cùng `src/pers/models/` | Scoring interface, ba Baseline và tổ hợp ablation | P08/P09 |
| `src/pers/recommendation/service.py`, `src/pers/experiments.py`, `tests/integration/test_models_experiments.py` | Shared ranking/fallback, điều phối runs và khóa trước Test | P08–P10 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

Sau P08, thực hiện Validation/ablation, phân tích Proficiency/band và warm/fallback, rồi review G3.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.
