# Phase 3 — Dataset chính và khóa Historical Temporal Split

[← PLAN tổng](../PLAN.md) · [Phase 2](PHASE-02.md) · [Phase 4](PHASE-04.md)

- Phiên bản bộ kế hoạch: **0.12**; cập nhật 26/10/2026.
- **Trạng thái:** Chưa bắt đầu. Phụ thuộc G1 và review phạm vi thu thập; G2 chưa hoàn tất.
- **Cơ sở:** [PRD](../PRD.md), [Architecture](../ARCHITECTURE.md), [References](../REFERENCES.md). Đọc cùng [AGENTS.md](../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## 1. Mục tiêu và điều kiện bắt đầu

**Mục tiêu:** Đóng băng dữ liệu/protocol đủ tin cậy cho so sánh mô hình, đồng thời giữ Test ngoài quá trình chọn thiết kế.

**Điều kiện bắt đầu:** G1 đã review tính khả thi và cho phép kế hoạch thu thập tiếp với quy mô/nguồn evidence có cơ sở từ pilot. Nếu Gate chưa PASS, chỉ thực hiện phần thu thập bổ sung/audit để kiểm chứng trong phạm vi được duyệt; chưa khóa dataset/protocol như đã đạt Gate và chưa chạy thực nghiệm chính.

**Công việc:** P06. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p06"></a>

### P06 — Dataset chính, khóa protocol và bảo vệ Test

**Thời điểm/phụ thuộc:** Phase 3, mục tiêu tuần 2 và điều chỉnh theo G1; phần thu thập tiếp cần kế hoạch được G1 review. Chỉ hoàn tất khóa dataset/protocol và sang thực nghiệm chính sau khi điều kiện Gate được đáp ứng và G2 review đầy đủ.

**Files:** hoàn thiện `ingestion.py`, `datasets.py`, `temporal.py`, `pilot.py` và `tests/test_pilot.py`; `configs/protocol.yaml`; subcommand `freeze-data`.

**Giao diện:** `freeze_protocol(snapshot: SnapshotManifest, config_path: Path, gate: GateDecision) -> SnapshotManifest`. Manifest tham chiếu split IDs, policy versions, evidence/gate review và phạm vi nhãn được niêm phong.

- [ ] Quyết định quy mô chính từ tốc độ/request/RAM và độ đầy đủ đã đo; lấy mẫu reproducible, thu bổ sung/mở rộng theo kế hoạch được G1 review. Mốc 1.000–3.000 user là mục tiêu có điều kiện, không là dữ liệu sẵn có, quota bắt buộc hoặc ngưỡng áp lên pilot 50–100 user.
- [ ] Khóa nguồn dữ liệu, scope catalog, mapping participant/team, verdict/rejudge/alias policy, quy tắc loại, cohort theo lịch sử trước cutoff và các mốc `t_train < t_test < t_end`. Ghi thiên lệch chọn mẫu/mất mẫu và review G2 trước main experiment.
- [ ] Dùng các cửa sổ phát triển thuộc Train/Validation cho EDA/tuning/gate. Phần sẽ là Test không được dùng để chọn cutoff/cohort/ngưỡng; nếu dữ liệu pilot đã được dùng để quyết định, không gọi phần đó là Test giữ lại. Đợt pilot 29/10 đã audit cả 50 users trong cửa sổ 01/01–01/07/2025: giữ Test ngoài cửa sổ đã xem hoặc loại users đã audit khỏi Test tương ứng; không chỉ áp dụng cho 10 users smoke. Không chọn ranh giới từ lượng nhãn đã thấy.
- [ ] Tách đường dẫn/đối tượng nhãn Test khỏi training/profile/scoring; không log nội dung nhãn hoặc metric Test trong lệnh Validation. Kiểm tra catalog/metadata/Practice tại cutoff không đồng nghĩa được đọc tương tác tương lai để chọn cấu hình.
- [ ] Chạy lại audit/coverage/gate trên snapshot chính theo policy/ngưỡng đã duyệt, không suy PASS từ pilot sang mọi dữ liệu mới. Kiểm tra quy mô nhãn trên cửa sổ phát triển; audit nhãn Test theo quy tắc cố định chỉ thực hiện sau khóa cấu hình ở P10, không dùng nó điều chỉnh gate/protocol.
- [ ] Kiểm chứng bằng các test P02–P05 và `python -m pers.cli freeze-data --config configs/protocol.yaml`; `test_unreviewed_gate_blocks_main_run` và `test_validation_inputs_exclude_test_label_paths` trong `tests/test_pilot.py` phải thành công. Kiểm tra hợp đồng input/config của nhánh Validation không nhận đường dẫn nhãn Test; đây là ranh giới pipeline, không phải yêu cầu dựng hệ thống phân quyền mới.

**Đầu ra/G2 — Main Dataset/Protocol Review:** review snapshot/split/cohort/cutoffs/policy, lượng mẫu/nhãn hợp lệ và audit/coverage của dataset chính theo các ngưỡng có phạm vi đã duyệt. Chỉ công bố snapshot/split/policy đã khóa và phê duyệt thực nghiệm chính khi điều kiện Feasibility Gate được đáp ứng, trạng thái PASS có bằng chứng và review đầy đủ. Nếu chưa đạt, tiếp tục thu thập/kiểm chứng trong phạm vi được duyệt hoặc đề xuất để review; không âm thầm đổi mốc, hạ ngưỡng hay bỏ user dựa trên Test.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 3:** G2 xác nhận dataset/protocol và Feasibility Gate PASS trên bằng chứng/phạm vi được duyệt trước thực nghiệm chính; quyết định cho phép thu thêm ở G1 không thay điều kiện này. Train/Validation truy cập đúng input, nhãn Test được tách và chưa dùng chọn protocol.

**Nếu chưa đạt:** Audit dữ liệu mở rộng không đạt thì quay lại kiểm chứng phần dữ liệu/policy bị ảnh hưởng. Nếu cần đổi phạm vi/cửa sổ/protocol, đề xuất review; không lấy PASS pilot thay cho kiểm tra dataset chính. Trước khi kéo dài thu thập hoặc cam kết lịch Baselines từ tuần 3, áp dụng review tại [quy trình Gate](../PLAN.md#gate-recovery); chưa đạt Gate/G2 thì Phase 4 chưa được chạy thực nghiệm chính.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `configs/pilot.yaml`, `configs/protocol.yaml`, `configs/profiles.yaml`, `configs/experiments.yaml` | Sampling, evidence policy/cutoffs/gate, estimator và ngân sách thực nghiệm | P01–P09; giá trị nghiên cứu chỉ khóa sau pilot/Validation |
| `src/pers/datasets.py`, `src/pers/temporal.py`, `tests/test_temporal.py` | Raw → versioned snapshot → views as-of và temporal audit | P03/P06 |
| `src/pers/pilot.py`, `tests/test_pilot.py` | EDA, coverage và kiểm tra gate theo cấu hình đã review | P05/P06 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

Chỉ mở thu thập chính theo phạm vi được review; khóa dataset/protocol và xác minh Gate tại G2 trước Phase 4.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.
