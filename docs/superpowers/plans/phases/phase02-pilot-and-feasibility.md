# Phase 2 — Pilot Data Collection và Feasibility Gate

[← PLAN tổng](../../../PLAN.md) · [Phase 1](phase01-foundation.md) · [Phase 3](phase03-dataset-and-protocol.md)

## Các task

<a id="p02"></a>

### P02 — Thu dữ liệu thử và pilot

**Trạng thái.** Hoàn thành. Collector có checkpoint. Đã chạy smoke test trước khi thu pilot 50 user.

[Recipe thu thập](../../../../configs/collection/README.md) · [Checklist gốc](#p02-checklist)

<a id="p03"></a>

### P03 — Chuẩn hóa dữ liệu và dựng view tại cutoff

**Trạng thái.** Hoàn thành trong phạm vi pilot. Đã chuẩn hóa submissions và tạo view lịch sử với mốc thời gian và nguồn bằng chứng.

[Recipe xử lý](../../../../configs/preparation/README.md) · [Checklist gốc](#p03-checklist)

<a id="p04"></a>

### P04 — Dựng ứng viên và nhãn Practice

**Trạng thái.** Hoàn thành trong phạm vi pilot. Đã kiểm tra lọc bài từng AC và xác định first-AC Practice theo cutoff.

[Kiểm thử ứng viên và nhãn](../../../../tests/integration/test_candidates_labels.py) · [Checklist gốc](#p04-checklist)

<a id="p05"></a>

### P05 — Phân tích tính khả thi và review G1

**Trạng thái.** G1 đã duyệt bước thu tiếp có điều kiện. Đã có phân tích pilot và Candidate Coverage. Khảo sát thêm metadata tại đúng cutoff pilot còn mở.

[Hồ sơ G1](#pilot-50-proposal) · [Checklist gốc](#p05-checklist)

## Để tiếp nhận

Việc freeze và đánh giá Gate của dataset chính được ghi ở [Phase 03](phase03-dataset-and-protocol.md#p06).

## Checklist và bằng chứng

<details>
<summary>Mở kế hoạch, checklist và ghi chép gốc</summary>

Các trạng thái trong phần này phản ánh thời điểm ghi nhận.

- Phiên bản bộ kế hoạch: **0.12**. Bằng chứng và quyết định của các lượt smoke/pilot nằm trong checklist bên dưới.
- **Hiện trạng P02–P05.** Đã thu pilot 50 user, kiểm chứng P03–P05 và review G1 để duyệt bước thu thập tiếp có điều kiện. Mục khảo sát bổ sung metadata tại đúng cutoff pilot còn mở.
- **Trạng thái sau pilot.** Dataset chính đã được duyệt riêng ở Phase 3. Hai protocol Temporal v2 hiện có Gate PASS. Các dòng `PENDING` trong ghi chép cũ phản ánh trạng thái tại thời điểm chạy pilot. [Protocol 1.000](../../../../configs/protocols/cf1000-historical-v2/protocol.yaml) · [Protocol 5.000](../../../../configs/protocols/cf5000-historical-v2/protocol.yaml)
- **Cơ sở:** [PRD](../../../PRD.md), [Architecture](../../../ARCHITECTURE.md), [References](../../../REFERENCES.md). Đọc cùng [AGENTS.md](../../../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## 1. Mục tiêu và điều kiện bắt đầu

**Mục tiêu:** Kiểm tra sớm dữ liệu quá khứ có đủ bằng chứng và đủ mẫu cho Historical Temporal Split hay không.

**Điều kiện bắt đầu:** Phase 1 đạt kiểm chứng tối thiểu; sampling/config pilot có nguồn gốc và seed.

**Công việc:** P02/Smoke Test → kiểm tra temporal trên mẫu nhỏ bằng phần tối thiểu của P03/P04 → P02/pilot → hoàn thiện P03/P04 → P05/G1. Đây là thứ tự thực hiện trong các gói hiện có, không thêm Pxx hoặc G mới. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p02-checklist"></a>

### P02 — Collector batch tối thiểu cho pilot

**Thời điểm/phụ thuộc:** Phase 2, bắt đầu tuần 1 và điều chỉnh trong tuần 1–2 theo kết quả Smoke Test/pilot; P01.

**Files:** `data/ingestion.py`, `tests/data/test_ingestion.py`, `configs/archive/smoke/pilot.yaml`, bổ sung subcommand `collect` trong `cli.py`.

**Giao diện:** `collect(config_path: Path) -> RawManifest`. Input gồm phạm vi endpoint/handles, seed và checkpoint; output chứa raw paths, request params, received time, checksum, số trang, lỗi và trạng thái `running/complete/partial/failed`.

- [x] Viết/chạy fixture HTTP cho `test_failed_payload_retries_through_shared_limiter`, `test_resume_overlap_deduplicates_ids` và `test_shifted_offsets_require_boundary_check`: retry hữu hạn qua cùng limiter, JSON FAILED không là thành công, overlap không làm tăng số submission duy nhất, trang dịch không được đánh dấu đủ chỉ bằng offset cũ.
- [x] Hiện thực collector đồng bộ dùng chung limiter, cache/checkpoint, backoff và raw response bất biến; giữ Contest, Practice, loại khác và dữ liệu đội. Đối chiếu lại giới hạn request chính thức trước khi cấu hình, kế thừa mức tối thiểu 2 giây trong Architecture nếu chưa có thay đổi được xác minh.
- [x] Thực hiện **Smoke Test thu thập khoảng 10–20 user** trước pilot để kiểm tra phản hồi API, raw manifest, phân trang/biên trang, rate limit, lỗi và checkpoint/resume. Kiểm tra collector đạt chưa đủ để tăng quy mô: phải thực hiện bước temporal ngay sau đây. Smoke Test này khác smoke test BPR bằng ma trận tổng hợp ở P01 và không xác nhận Feasibility Gate PASS.
- [x] **Ngay sau Smoke Test, kiểm tra temporal feasibility trên mẫu nhỏ trước khi mở rộng crawl:** chọn một số bài/submissions từ dữ liệu đã thu và cutoff quá khứ thuộc phần phát triển, không dùng cửa sổ Test dự kiến. Dùng phần tối thiểu của P03/P04 để đối chiếu nguồn bằng chứng theo bảng dưới; chưa cần hoàn thiện toàn bộ pipeline hoặc train mô hình.
- [x] Chỉ tăng lên pilot 50–100 user khi collector đạt và kiểm tra temporal sơ bộ có cơ sở để tiếp tục: có nguồn/quy tắc tái dựng trên mẫu cho dữ liệu bắt buộc, trường hợp thiếu bằng chứng được loại bảo thủ và còn dữ liệu/candidates có thể dùng để kiểm chứng tiếp. Loại hết dữ liệu cần thiết không được coi là đã chứng minh khả thi. Nếu còn trở ngại chặn protocol chưa có hướng xử lý có cơ sở, dừng tăng quy mô, ghi nguyên nhân và đề xuất thu bổ sung có mục tiêu để kiểm chứng/review; không crawl rộng hơn chỉ với hy vọng dữ liệu nhiều sẽ giải quyết được thiếu evidence.
- [x] Sau bước kiểm tra temporal sơ bộ, thu pilot 50–100 user theo sampling policy/seed; ghi tỷ lệ hoàn tất, thời gian/request/trang, lỗi và độ đầy đủ quan sát được. User của Smoke Test có thể được tính trong pilot nếu cùng sampling/policy và dữ liệu đạt kiểm tra; báo số user duy nhất, không cộng trùng. Không tải source code/toàn văn đề. Đợt 29/10: 50/50 complete, kết quả ở §5.
- [x] Kiểm chứng bằng `python -m pytest tests/data/test_ingestion.py -q` và `python -m pers.cli collect --config configs/archive/smoke/pilot.yaml`; thử gián đoạn/tiếp tục trên cùng crawl để đối chiếu checkpoint và raw manifest.

**Bàn giao P02 và evidence policy — cập nhật 26/10/2026:**

| Bằng chứng | Kết luận / trạng thái | Nơi tra cứu cục bộ (ngoài Git) |
| --- | --- | --- |
| Smoke `p02-smoke-02` (24/10) | 10 users, 54 requests, 7.076 submission IDs; ngắt/resume và checksum đã kiểm chứng. Mẫu tiện lợi seed 42 từ 27.828 handles của contest 2000, có selection bias | `data/raw/p02-smoke-02/manifest-b5866ffc88d444c6a97f7e25ac5fb4d1.json`; `artifacts/runs/p02-smoke-02/interrupt.json`, `verification.json` |
| Kiểm tra temporal đầu tiên (24/10) | Cutoff phát triển 01/01/2025; 4.747 submission IDs trước cutoff, 1.352 bài; 16/20 bài mẫu có Practice event trước cutoff. Coverage khi đó N/A, chưa phải strict eligibility hoặc Gate PASS | `artifacts/runs/p02-smoke-02/temporal-check.json` |
| Vòng tìm nguồn lịch sử 1 (25/10) | 20 truy vấn tìm kiếm, 11 requests trực tiếp; tìm thấy archive Denk nhưng thiếu tags/participantType/submission ID; viewer lỗi 500 hai lần, chưa đo coverage ở vòng này. Open R1 được tạo sau cutoff minh họa | `artifacts/runs/p02-temporal-evidence-01/report.md`, `verification.json` |
| Vòng archive A1 + A3 (25/10) | 4 requests; Wayback 16/11/2024 có 9.939 bài. So với catalog 24/10/2026: 0/9.920 bài chung đổi giá trị rating; 75 bài đổi tags, còn 6 bài đổi tag chủ đề nếu bỏ `*special`. Khoảng trống 46 ngày tới cutoff không được quan sát; bài mới bị mất có hệ thống | `artifacts/runs/p02-temporal-evidence-02/report.md`, `drift-report.json`, `gap-check.json`, `verification.json` |
| Audit smoke (25/10) | 0/1.504 bài có Practice trước contest end; 50 `SKIPPED`; 235 team submissions. Là căn cứ policy trên mẫu 10 user, không suy cho toàn nền tảng | `artifacts/runs/p02-smoke-audit-01/README.md`, `verification.json` |
| Quyết định review (25/10) | Người dùng đã duyệt `temporal-evidence-v1`; chưa duyệt Gate PASS, cutoffs/ngưỡng hoặc mở crawl pilot. Review ảnh hưởng lịch còn chờ | [Architecture §7.5](../../../ARCHITECTURE.md#evidence-policy-v1) |

Nội dung policy đã duyệt chỉ có một nguồn tại Architecture §7.5; bảng trên tóm tắt bằng chứng, không thay policy. Báo cáo cũ được giữ nguyên theo run và có thể chứa kết luận trước review; khi thực hiện dùng quyết định mới nhất. Các giới hạn về verdict/rejudge, participantType, team và khoảng trống snapshot phải tiếp tục công bố/audit. Các nguồn được ghim và số liệu chi tiết tra trong artifacts; không tải lại hoặc sửa raw chỉ để đồng bộ tài liệu.

Collector và 24 ingestion tests đã được kiểm chứng trong suite 62 tests tại P02. Hai lỗi review (trang tiếp rỗng phải kiểm tra overlap, raw đã complete phải kiểm tra checksum khi resume) đã được sửa bằng regression tests RED→GREEN. `complete` chỉ là phạm vi quan sát ổn định, không chứng minh lịch sử nền tảng chưa từng thay đổi.

**Checklist bàn giao — P03/P04 tối thiểu theo policy v1:**

Đọc trước: Architecture §7 (đặc biệt §7.5), §8; AGENTS.md; `artifacts/runs/p02-temporal-evidence-02/report.md` và `p02_drift_analysis.py` (cách đọc snapshot/catalog); `artifacts/runs/p02-smoke-audit-01/README.md` (cơ sở số liệu P2–P4); raw smoke tại `data/raw/p02-smoke-02/`. Dữ liệu và artifacts không nằm trong Git và chứa handle thật; cách chia sẻ bản sao cục bộ do chủ dự án quyết định theo AGENTS §6.

- [x] **Nạp snapshot metadata:** đọc `artifacts/runs/p02-temporal-evidence-02/wayback-snapshot.gz` (gzip hai lớp: lớp lưu trữ và Content-Encoding gốc). Kiểm tra SHA-256 body đã giải mã = `e2d27a57c070df673c37184f5ac9c9361b30dab84aadbefaed5f2fb1bda7850b`; ghi snapshot ID, timestamp `20241116133254`, digest CDX `L45FXBJKMAZ74GPMG5X2SJV5VZWJ5H4Y` vào provenance. Không tải lại Wayback khi chưa cần snapshot khác.
- [x] **Policy file:** thêm khai báo `temporal-evidence-v1` (YAML) để `normalize/build_as_of/build_candidates/build_labels` áp dụng cùng policy; candidates lấy policy đã ghim trong `AsOfDataset`, nhánh labels nhận `policy_path`. Không tự điền cutoffs hay ngưỡng Gate vào `configs/protocols/cf1000-historical-v1/protocol.yaml`; file đó giữ `draft`.

  Config normalize/as-of nằm ở `configs/archive/smoke/normalization.yaml`, `configs/archive/smoke/temporal.yaml`; audit candidates/labels dùng `configs/archive/smoke/candidates_labels.yaml`. Không chạy lại các snapshot đã công bố chỉ để thay đường dẫn.
- [x] **P03 theo TDD**, ngoài ba test đã có tên ở P03: viết thêm `test_metadata_comes_from_latest_snapshot_before_cutoff` (bài không có trong snapshot không có metadata tại `t`; catalog hiện tại không được đọc cho `t`) và `test_snapshot_after_cutoff_is_rejected`. Xác nhận test thất bại đúng lý do trước khi hiện thực.
- [x] **P04 theo TDD**, ngoài sáu test đã có tên ở P04: `test_practice_confirmed_requires_contest_end_and_snapshot_membership`, `test_unfinished_contest_is_excluded_and_gym_is_unknown`, `test_team_ac_blocks_candidate_but_is_not_positive` và `test_skipped_is_not_accepted`. Lý do loại dùng tên cố định: `metadata_unverified_at_cutoff`, `practice_unknown`, `practice_excluded`, `ambiguous_team_first_ac`.
- [x] **Chạy trên mẫu smoke** với cutoff minh họa `2025-01-01T00:00:00Z` (cutoff phát triển, không phải `t_train/t_test/t_end`) và cửa sổ phát triển 2025-01-01 → 2025-07-01. Xuất: `N_catalog`, ba nhóm Practice, `N_global_candidates`, Candidate Coverage, số bài loại theo từng lý do, candidates mỗi user, số nhãn Practice và user có nhãn; kèm bản phân tích độ nhạy P3 (loại cặp có `SKIPPED`). Run đầu giữ nguyên ở `artifacts/runs/p04-smoke-policy-v1/`; bản bàn giao sau review ở `artifacts/runs/p04-smoke-policy-v1-03/`. Kết quả chỉ dùng cho phát triển: tại G2, cửa sổ Test phải nằm ngoài cửa sổ trên hoặc loại 10 user smoke khỏi Test (mục P06), và không chọn `t_test` dựa trên số nhãn ở đây.
- [x] **Báo cáo để review mở pilot:** còn candidates và nhãn dùng được trên mẫu, đã đối chiếu raw độc lập và ghi bằng chứng P04 bên dưới. Checkbox "Chỉ tăng lên pilot 50–100 user" chỉ xác nhận cơ sở kỹ thuật; **việc crawl pilot** vẫn chưa thực hiện, còn chờ review lịch theo Phase 2 §6.2 và chủ dự án duyệt `configs/archive/smoke/pilot.yaml`, gồm contest chọn cohort kết thúc trước `t_train` dự kiến (P5). Contest 2000 (2024-08-13) chỉ hợp lệ khi `t_train` sau mốc đó; không suy thành G1/G2 hoặc Gate PASS.

**Nội dung kiểm tra temporal sơ bộ trên mẫu Smoke Test:**

| Nhóm bằng chứng | Điều cần đối chiếu trước khi tăng quy mô |
| --- | --- |
| Catalog và metadata | Có cơ sở xác định bài đã thuộc catalog, rating/tags cần thiết đã khả dụng tại cutoff hay chưa; lưu nguồn, event/observed/available time. Không gán metadata ngày crawl cho quá khứ |
| Verdict và lịch sử Accepted | Kiểm tra độ đầy đủ lịch sử, first AC trên mọi participant type và khả năng biết verdict tại cutoff; ghi trường hợp rejudge/attribution không xác minh được, không tự lùi verdict hiện tại về quá khứ |
| Practice Availability | Áp dụng policy đã duyệt [Architecture §7.5, P2](../../../ARCHITECTURE.md#evidence-policy-v1): contest thường đã kết thúc trước cutoff và bài có trong snapshot catalog; contest start/end đơn lẻ hoặc lượt Practice sau cutoff không đủ để xác nhận |
| Tác động thiếu bằng chứng | Ghi số bài/sự kiện/user được khảo sát, số có/thiếu evidence và nguyên nhân mất ứng viên/nhãn trên mẫu. Không suy coverage toàn catalog từ mẫu nhỏ; nếu chưa có mẫu số catalog đáng tin thì Candidate Coverage là N/A |

**Đầu ra:** manifest/kết quả Smoke Test, bảng evidence và kết luận temporal sơ bộ có nguồn/cutoff/giới hạn, sau đó mới có pilot raw snapshot nếu đủ cơ sở tăng quy mô. Lưu ghi nhận trong artifacts/run hiện có, không yêu cầu tài liệu thiết kế mới. Bước sơ bộ không đánh giá đủ quy mô mẫu dataset chính, không thay EDA/Candidate Coverage đầy đủ tại P05 hoặc G1/G2, không tự xác nhận Feasibility Gate PASS và không cho phép chạy thực nghiệm chính.

<a id="p03-checklist"></a>

### P03 — Chuẩn hóa, provenance và views theo cutoff

**Thời điểm/phụ thuộc:** Phase 2, tuần 1–2; bắt đầu phần tối thiểu ngay khi P02 có raw Smoke Test để kiểm tra temporal trước khi tăng crawl, rồi hoàn thiện trên pilot. Không yêu cầu P02 đã thu đủ 50–100 user mới bắt đầu P03. Hoàn thiện độ bền pipeline tại P06 trong Phase 3.

**Files:** `data/datasets.py`, `data/temporal.py`, `tests/data/test_temporal.py`; subcommand `prepare`.

**Giao diện:** `normalize(raw: RawManifest, policy_path: Path) -> SnapshotManifest`; `build_as_of(snapshot: SnapshotManifest, cutoff: datetime, policy_path: Path) -> tuple[AsOfDataset, TemporalAudit]`.

- [x] Viết/chạy `test_future_metadata_is_not_backdated`, `test_rejudged_verdict_does_not_rewrite_history` và `test_appending_future_events_preserves_as_of_view`: metadata hiện tại không backdate; verdict đã quan sát trước cutoff không bị ghi đè bằng rejudge muộn; verdict chỉ có lúc crawl được đánh dấu proxy theo policy v1 và giới hạn observation boundary. Thêm sự kiện tương lai không đổi view tại cutoff.
- [x] Chuẩn hóa submission ID, `(contestId, index)`, user aliases có bằng chứng, participant/team flags và versioned metadata/verdict; trường thiếu giữ missing flag. Không xóa loại submission ngoài phạm vi train khỏi raw/nhánh kiểm tra Accepted.
- [x] Tạo view UTC phân biệt event/available/observed time; xuất audit trường được giữ/loại, uncertainty và source references. Việc đọc timestamp lịch sử để tái dựng phải theo evidence policy đã kiểm chứng, không sửa observed time.
- [x] Kiểm chứng bằng `python -m pytest tests/data/test_temporal.py -q`, `python -m pers.cli prepare --config configs/archive/smoke/normalization.yaml` (chuẩn hóa đã chạy) và `python -m pers.cli prepare --as-of --config configs/archive/smoke/temporal.yaml`; đối chiếu raw/processed counts, trùng khóa, missing fields và dữ liệu bị loại theo lý do. Không dùng `pilot.yaml` của collector cho hai bước prepare.

**Đầu ra:** processed pilot và as-of views/audit có thể truy vết. Consumer chỉ đọc snapshot đã công bố hoàn tất, một pipeline writer quản lý dữ liệu làm việc.

**Bằng chứng phần chuẩn hóa — 26/10/2026:**

- Phạm vi người dùng giao: chỉ bước chuẩn hóa trước khi xây views/candidates/labels. `src/pers/data/datasets.py` cung cấp `normalize(raw, policy_path)` và `prepare`; chạy `python -m pers.cli prepare --config configs/archive/smoke/normalization.yaml`. Dùng config riêng thay vì mở rộng `pilot.yaml` (cấu hình collector được khóa theo run); không sửa `configs/protocols/cf1000-historical-v1/protocol.yaml`.
- Snapshot `data/processed/p03-smoke-policy-v1-02/`: 10 user, đủ 7.076 submission IDs; 15.161 phiên bản/lần quan sát submission từ các trang/lượt quét khác nhau. Khử trùng trong cùng quan sát, kiểm tra tập ID theo từng user và toàn run. Không cộng các phiên bản thành số tương tác; consumer temporal sau này phải chọn phiên bản theo policy.
- Sáu bảng Parquet: `user_aliases`, `submission_versions`, `submission_observations`, `problem_versions`, `contest_versions`, `rating_changes`. Bảng alias có handle thật và chỉ lưu cục bộ; không suy gộp alias đổi tên. Có 11.474 dòng catalog hiện tại và 9.939 dòng Wayback; phân biệt rõ nguồn và available/observed time. Verdict hiện tại giữ uncertainty về availability; team/loại hoạt động ngoài phạm vi vẫn được giữ.
- Kiểm tra độc lập offline tại `artifacts/runs/p03-normalization-01/verify.py`; kết quả `verification-p03-smoke-policy-v1-02.json`: raw/output checksums và liên kết bảng PASS, 235 team submissions và 50 `SKIPPED` theo ID duy nhất khớp audit P02. Không backdate available time của metadata hiện tại/verdict. Snapshot lần chạy đầu giữ nguyên ở `p03-smoke-policy-v1/`, không ghi đè.
- `tests/data/test_datasets.py` kiểm tra version/dedup, nguồn metadata, hai lớp gzip, team attribution theo request user, missing fields, integrity/path containment, completeness từng user, snapshot tương lai, policy chưa hỗ trợ, tính bất biến và CLI. Tại thời điểm bàn giao riêng phần chuẩn hóa chưa có tests temporal/as-of; phần đó đã được bổ sung ở bàn giao tiếp theo bên dưới. Không tạo candidates/labels, tính Candidate Coverage, chọn tham số hay mở Gate.
- Lần kiểm chứng phần chuẩn hóa: `python -m pytest -q` **77 passed**, gồm 15 tests chuẩn hóa mới và 62 tests trước đó; `git diff --check` đạt. Review độc lập không có lỗi Important/Critical trong phạm vi này. Hai lưu ý để hoàn thiện sau: `train_eligible_type` chỉ là cờ theo loại/team (consumer còn phải kiểm tra attribution); thống kê missing metadata và phân tầng loại hoạt động đầy đủ thuộc phần audit/EDA còn lại.

**Bàn giao P03 as-of/audit — 26/10/2026:**

- `build_as_of(snapshot, cutoff, policy_path)` và CLI `prepare --as-of` đọc snapshot chuẩn hóa đã công bố, kiểm tra contract/checksums, rồi xuất `events.parquet`, `problems.parquet`, `contests.parquet`, `temporal-audit.json` và manifest công bố cuối. `AsOfDataset` chỉ nhận ba viewpaths; không chứa labels hoặc đường dẫn snapshot không lọc.
- Config phát triển `configs/archive/smoke/temporal.yaml` giữ cutoff minh họa 01/01/2025 và observation boundary cố định 25/10/2026 23:59:59 UTC để không tự dùng crawl mới hơn. Metadata chọn **một catalog Wayback gần nhất trước cutoff**, không fallback từng bài sang snapshot cũ hoặc catalog hiện tại. Ngày observed của metadata giữ nguyên.
- Verdict có phiên bản đã quan sát trước cutoff dùng phiên bản đó; nếu không có, dùng bản quan sát mới nhất trong boundary làm proxy theo P3 đã duyệt, giữ `available_time` chưa biết và uncertainty. Events được khử trùng theo user–submission; team/mọi participant type vẫn giữ cho nhánh lịch sử. `train_activity_eligible` cần attribution xác minh, cá nhân, không ghost và loại CONTESTANT/PRACTICE; đây không phải nhãn Accepted hoặc bằng chứng đủ metadata.
- View cuối `data/splits/p03-asof-smoke-v1-02/` giữ **4.747 events**; gộp 5.553 lần quan sát lặp, loại 4.861 observation rows có event tại/sau cutoff, đối chiếu tổng 15.161 rows. Mọi events giữ lại đều dùng verdict proxy. Có 18 team events và 42 `SKIPPED` trước cutoff; không nhầm với 235 team/50 `SKIPPED` của toàn lịch sử smoke. Bản đầu `p03-asof-smoke-v1` giữ nguyên để truy vết, không dùng làm bàn giao sau sửa lỗi biên.
- Metadata gồm **9.939 bài**, 246 bài thiếu rating và 205 bài tags rỗng; 11.474 dòng catalog hiện tại không được dùng. Calendar giữ 1.801 contest có trong snapshot và bắt đầu trước cutoff, kèm cờ nguồn calendar; **chưa xác nhận Practice Availability hoặc tạo candidates**. User aliases, current rating history và contest name không đưa vào views. Nguồn calendar hiện tại là bằng chứng hỗ trợ P2, không chứng minh biết chính xác lịch sử lịch contest.
- Audit/checksums độc lập tại `artifacts/runs/p03-asof-smoke-v1/verify.py` và `verification-p03-asof-smoke-v1-02.json`: raw/normalized/output integrity, thời gian, dedup/attribution và đối chiếu counts PASS; không gọi mạng. Đã xử lý khác biệt timezone/precision TIMESTAMPTZ của DuckDB với CPython 3.10 bằng regression tests, không cài thêm dependency.
- Kiểm chứng cuối: **95 tests pass**, gồm 18 tests temporal và 77 tests trước đó. Review độc lập phát hiện lỗi coi observation đúng cutoff là lịch sử đã biết; hai regression tests verdict/calendar đã thất bại trước sửa, sau đó chuyển sang điều kiện `< cutoff` và toàn suite pass. Không còn lỗi Important/Critical chưa xử lý trong vòng review này.
- P03 đạt **phần tối thiểu trên mẫu smoke**, phải kiểm chứng lại khi mở pilot và hoàn thiện ở P06. P04/P05, sensitivity loại cặp có `SKIPPED`, Candidate Coverage và review G1/G2 còn lại; không có labels, model metrics hoặc Gate PASS.

<a id="p04-checklist"></a>

### P04 — Candidates và Accepted đầu tiên/nhãn Practice

**Thời điểm/phụ thuộc:** Phase 2, tuần 1–2; sau phần tối thiểu của P03, kiểm tra candidate/first AC/Practice trên mẫu Smoke Test trước khi tăng crawl, rồi hoàn thiện trên pilot.

**Files:** `recommendation/candidates.py`, `evaluation/labels.py`, `tests/integration/test_candidates_labels.py`; khai báo `CandidateSet`/`LabelSet` trong `core/contracts.py`.

**Giao diện:** `build_candidates(as_of: AsOfDataset, user_id: str, filters: RecommendationRequest | None) -> CandidateSet`; `build_labels(snapshot: SnapshotManifest, cutoff: datetime, window_end: datetime, candidates: CandidateSet, policy_path: Path) -> LabelSet`. Nhánh labels được quyền đọc lịch sử mọi loại đến hết cửa sổ; quyền đó không truyền sang candidate/profile/scorer.

- [x] Viết/chạy `test_contest_ac_before_cutoff_excludes_problem`, `test_future_contest_ac_blocks_practice_label_not_candidate` và `test_first_practice_ac_is_positive`: kiểm tra đúng ba trường hợp đầu bảng Architecture §8.2.
- [x] Viết/chạy `test_unknown_practice_availability_is_ineligible`, `test_nontraining_type_ac_still_counts` và `test_ambiguous_team_or_first_ac_is_not_assumed_practice`: bài chưa có bằng chứng Practice không vào candidates; first AC mọi loại vẫn được xét dù loại đó không dùng train.
- [x] Hiện thực history index trước cutoff và label index riêng; lặp AC không tạo nhiều positives. Giữ bài thử thất bại nhưng chưa AC; không loại candidate bằng một AC trong tương lai.
- [x] Kiểm chứng bằng `python -m pytest tests/integration/test_candidates_labels.py -q`; xuất candidate/label IDs và exclusion reasons cho cửa sổ phát triển smoke, đối chiếu độc lập trực tiếp với raw. Kiểm chứng lại trên pilot sau khi phạm vi thu thập được duyệt.

**Đầu ra:** candidate/label policy tối thiểu đủ kiểm tra gate; chưa tự quyết định mapping team/loại hoạt động còn mở.

**Bàn giao P04 tối thiểu — 26/10/2026:**

- `recommendation/candidates.py` chỉ đọc ba views giới hạn theo cutoff, xác minh manifest/checksums, áp Practice policy P2 và yêu cầu rating; tags rỗng vẫn được giữ theo fallback đã thiết kế. Mọi Accepted trước cutoff, kể cả team/VIRTUAL/OUT_OF_COMPETITION/MANAGER, đều loại bài đã giải. Thử thất bại chưa AC vẫn có thể là candidate. Filters tạm nhận mapping tags/rating; adapter `RecommendationRequest` đầy đủ thuộc P11, không thêm giao diện hoặc mô hình.
- `evaluation/labels.py` là nhánh riêng đọc normalized history trong window, xét first AC trên mọi loại, giao candidates rồi mới xác nhận Practice; team/ghost hoặc first-time tie mơ hồ không thành nhãn. Cửa sổ `[01/01/2025, 01/07/2025)` chỉ là phát triển. Kiểm tra window end không vượt frozen observation boundary **và** thời điểm user.status thành công của từng user trong boundary; thiếu lịch sử quan sát không được báo là cửa sổ đủ dữ liệu.
- CLI `python -m pers.cli audit-practice --config configs/archive/smoke/candidates_labels.yaml`. Output cuối `artifacts/runs/p04-smoke-policy-v1-03/`: thư mục `candidates/` tách khỏi `labels/`, `report.json` và manifest công bố cuối; từ chối ghi đè run đã tồn tại. Không đưa đường dẫn nhãn cho trainer/profile/scorer/service.
- Catalog theo P1: `N_catalog=9.939`; Practice confirmed/unknown/excluded = **9.939/0/0** theo rule P2; 246 bài confirmed thiếu rating. `N_global_candidates=9.693`; **Candidate Coverage = 9.693 / 9.939 ≈ 97,52%**. Mẫu số là toàn catalog snapshot trước lọc Practice/rating/user, **không** là catalog thực tế đầy đủ ngày 01/01/2025. Các bài xuất hiện giữa snapshot 16/11/2024 và cutoff không nằm trong mẫu số; phải công bố giới hạn này, không dùng tỷ lệ trên để khẳng định đã bao phủ toàn nền tảng.
- Tổng 94.955 cặp user–candidate, mỗi user 9.077–9.693 bài; **178 nhãn dương ở 6/10 user**. Nhãn dùng verdict/participantType proxy trong boundary theo policy v1; "first AC" có điều kiện trên phạm vi lịch sử thu được, không chứng minh nền tảng chưa từng xóa hoặc rejudge submission. Label exclusion counts là **cặp user–problem**, không cộng với số bài global: 377 `metadata_unverified_at_cutoff`, 1.978 `not_candidate_at_cutoff`, 262 `no_accepted_in_observed_window`.
- Sensitivity `SKIPPED`: candidates chỉ loại cặp có SKIPPED **trước cutoff**, còn 94.942 cặp; nhánh evaluator loại nhãn nếu cặp có SKIPPED trước window end, còn 177 positives. Không dùng SKIPPED tương lai để lọc candidates/negative samples ở quá khứ. Đây là sensitivity counts, chưa phải kết quả ranking.
- Verifier độc lập từ raw (không import builder) tại `artifacts/runs/p04-verification/verify.py`; `verification-p04-smoke-policy-v1-03.json` ghi PASS cho checksums, toàn bộ candidate sets, first-AC labels và sensitivity boundaries; có sample submission IDs đối chiếu. Không gọi mạng. **118 tests pass**, gồm 23 cases P04 và 95 trước đó. Review phát hiện lỗi window vượt lịch sử quan sát; 2 regression cases RED→GREEN. Rà soát provenance bổ sung regression case chống tráo normalized manifest cùng snapshot ID nhưng khác checksum nguồn của view, RED→GREEN; toàn suite pass sau sửa.
- Lưu ý nhỏ còn lại: khi tự tạo `LabelSet`, validator chưa chặn sensitivity IDs trùng; builder hiện tạo tập duy nhất và output không bị ảnh hưởng. P05/EDA đầy đủ, review lịch/config pilot và G1/G2 còn chờ; có dữ liệu dùng tiếp trên smoke không làm Gate PASS.

<a id="p05-checklist"></a>

### P05 — EDA pilot, Candidate Coverage và review Feasibility Gate

**Thời điểm/phụ thuộc:** Phase 2, mục tiêu review trong tuần 1–2 sau P02–P04. Kế thừa bảng evidence temporal sơ bộ sau Smoke Test và kiểm tra lại ở quy mô pilot, không coi bước nhỏ đã thay cho audit/gate đầy đủ. Nếu thiếu bằng chứng, đề xuất thu thập bổ sung để kiểm chứng và báo ảnh hưởng tới lịch; không ép kết luận Gate để kịp mốc.

**Files:** `evaluation/pilot.py`, `tests/evaluation/test_pilot.py`, các policy/ngưỡng ứng viên trong config; subcommand `pilot`.

**Giao diện:** `analyze_pilot(snapshot: SnapshotManifest, config_path: Path) -> PilotReport`; `check_gate(report: PilotReport, config_path: Path) -> GateDecision`. Hàm gate kiểm tra bằng chứng/ngưỡng/review record, không tự cấp phê duyệt khoa học.

- [x] Viết/chạy `test_problem_acceptance_rate_counts_distinct_problems`: fixture một user thử 2 bài, AC 1 bài với 5 submissions cho tỷ lệ theo bài `1/2`, submissions/bài `5/2`; tập chưa thử bài trả N/A. Đây là fixture tổng hợp, không là số liệu pilot.
- [x] Xuất EDA Architecture §6.4 trên **smoke 10 user**: phân bố bài thử/AC theo user, submissions/cặp user–problem và trung bình theo user, tỷ lệ AC theo bài, phân tầng rating/tags/participant type, mật độ/đầy đủ lịch sử và user thiếu bằng chứng năng lực. Ghi mẫu số và tags chồng lặp; phải chạy lại trên pilot sau duyệt thu thập, chưa gọi đây là EDA pilot 50–100 user đã hoàn tất.
- [x] Xuất `N_catalog`, confirmed/unknown/excluded, `N_global_candidates`, membership chưa rõ, nguyên nhân loại và ảnh hưởng lên ứng viên/user/nhãn trong scope snapshot đã ghim. Dùng `CandidateCoverage = N_global_candidates / N_catalog`; mẫu số không đáng tin hoặc bằng 0 thì N/A. Không đổi thành tỷ lệ trên tập Practice đã xác minh; chưa chứng minh catalog thực tế tại cutoff đầy đủ.
- [ ] Khảo sát thêm nguồn chính thức theo Architecture §7.3 để cải thiện bằng chứng trên cùng cutoff/catalog; ghi số bài xác minh thêm và chi phí. Không nới Practice Availability hoặc dùng sự kiện sau cutoff làm bằng chứng cho trước cutoff.
- [x] Viết/chạy `test_coverage_partition_and_primary_reasons_reconcile`, `test_gate_missing_review_is_pending` và `test_failed_gate_never_changes_protocol`: ba nhóm Practice phân hoạch catalog xác minh được, nguyên nhân chính không đếm trùng, thiếu ngưỡng/review không PASS, gate lỗi không bật Prospective hay dùng metadata hiện tại. Regression test giữ REVIEW_REQUIRED có sẵn, không tự hạ về PENDING.
- [x] Kiểm chứng bằng `python -m pytest tests/evaluation/test_pilot.py -q` và `python -m pers.cli pilot --config configs/archive/smoke/pilot_analysis.yaml` (config riêng, không thay `pilot.yaml` của collector). Đã chuẩn bị **gói review sơ bộ từ smoke**, chưa phải G1 đã review hoặc kết luận đủ pilot. Các giá trị/đơn vị/phạm vi ngưỡng còn để mở; không chọn ngưỡng theo trực giác.

**Bàn giao P05 trên smoke — 26/10/2026:**

- `evaluation/pilot.py`/CLI `pilot` chỉ đọc artifacts đã công bố; đầu ra cuối ở `artifacts/runs/p05-smoke-analysis-v1-02/` gồm `report.json`, `review.md`, manifest; run đầu giữ nguyên, không ghi đè. Đây là scope `smoke_development_review`, không hỗ trợ tự khai Gate PASS hay mở main experiment. `configs/protocols/cf1000-historical-v1/protocol.yaml` giữ nguyên draft, các cutoff/ngưỡng null.
- Cohort kế thừa 10 handles được lấy mẫu có seed từ contest 2000 trong P02, chuyển sang internal IDs; đây là convenience sample tại thời điểm crawl, có selection bias. Giữ cả 10 user trong EDA, không chọn cohort theo nhãn tương lai. Lịch sử EDA chỉ lấy events trước cutoff 01/01/2025 và metadata Wayback như P03; nhãn 01/01–01/07 chỉ là audit phát triển riêng của P04.
- EDA mọi loại hoạt động: **4.747 submissions**, **2.273 cặp user–problem đã thử**, **2.058 cặp đã Accepted**. Micro problem-level acceptance = 2.058/2.273 ≈ **90,54%**; macro theo user ≈ **78,41%**. Số submissions trung bình theo cặp ≈ **2,0884**, macro trung bình theo user ≈ **2,0129**. Đây là mô tả lịch sử đã chọn, gồm cả lượt nộp sau Accepted; không phải xác suất giải một bài khuyến nghị hoặc số lần cần để giải thành công.
- Phạm vi cá nhân CONTESTANT + PRACTICE hợp lệ có 4.637 submissions, 2.220 cặp đã thử và 2.022 cặp AC; team/loại khác báo riêng. Một bài xuất hiện ở Contest và Practice chỉ đếm một lần trong union. Rating thiếu, metadata không có trong snapshot, tags null/rỗng được tách; tag nhiều chủ đề dùng full membership nên nhóm tags chồng lặp, không cộng thành tổng cặp duy nhất.
- Có **201 events không có metadata trong catalog snapshot**. Có 1/10 user không có AC cá nhân kèm rating lịch sử; 9 user còn lại chỉ được xác nhận có ít nhất một bằng chứng, **chưa khẳng định đủ để ước lượng năng lực**. Đã xuất counts theo tag và survival curve ở các mức số bài thực sự quan sát; không chọn minimum evidence, q, cửa sổ estimator hoặc challenge band. Attempts/success rates không trở thành feature/scoring.
- Coverage kế thừa và đối chiếu lại P04: 9.693/9.939 trong catalog proxy theo P1; Practice confirmed/unknown/excluded = 9.939/0/0, 246 bài thiếu rating; khoảng trống snapshot và các bài mới không thuộc mẫu số được công bố. Nhãn phát triển vẫn 178/6 users, sensitivity 177; không có ranking metrics.
- Độ đầy đủ thu thập: 10 user trạng thái complete trong **phạm vi API quan sát**, không chứng minh không bị xóa/rejudge. Chi phí smoke: 54 requests, tổng request elapsed ≈73,003 giây, wall span run ≈253,8 giây, raw gzip 1.359.078 bytes; không suy thành cam kết tốc độ cho cohort lớn hơn. Các gap theo thời gian và source exclusions nằm trong report.
- **130 tests pass**, gồm 12 P05 cases; verifier SQL độc lập `artifacts/runs/p05-verification/verify.py` đối chiếu units, per-user/participant counts, evidence counts và hashes, kết quả `verification-p05-smoke-analysis-v1-02.json` PASS. Verifier cũng đối chiếu `uv.lock` hiện tại qua checksum trong manifest P04 cha. Review độc lập không có lỗi Critical/Important trong scope này.
- Hai điểm Minor để hoàn thiện sau: `check_gate` chưa đối chiếu riêng report ID/snapshot ID của object khi path/checksums đã đúng; manifest P05 chưa lặp checksum lockfile trực tiếp, hiện truy vết qua manifest P04 cha. Đầu ra hiện tại đúng IDs, lockfile chain đã kiểm tra; quyết định Gate luôn fail closed trong scope smoke.
- Gói `review.md` ghi các quyết định cần chốt: nguồn lực/deadline và lịch, cohort/config/run ID/ngân sách crawl pilot, nhu cầu nguồn bổ sung, scope/đơn vị/ngưỡng Gate sau pilot và ranh giới Test tại G2. Nguồn chính thức đã dùng ở P02 được dẫn chiếu, **chưa khảo sát/tải nguồn mới trong run P05**; checkbox follow-up nguồn ở trên còn mở. Không tự sửa policy/Practice Availability hoặc tự phê duyệt G1/G2.

**Đầu ra/G1 — Pilot Review:** `PilotReport`, đánh giá tính khả thi và quyết định có nên mở rộng dữ liệu hay cần thu thập bổ sung để kiểm chứng. Review evidence/catalog/participant/verdict policy, coverage/mất mẫu và đề xuất các ngưỡng `coverage_min`, `candidates_per_user_min`, `users_min`, `practice_labels_min` với giá trị/đơn vị/phạm vi dataset, cohort và cửa sổ áp dụng rõ ràng. Tiêu chí đủ bằng chứng riêng cho pilot, nếu có, được ghi tách với yêu cầu dataset chính; ngưỡng đủ ứng viên không mặc định là đúng 10 bài.

Pilot 50–100 user phục vụ kiểm chứng dữ liệu và ước lượng nhu cầu mở rộng, **không mặc định phải đạt quy mô mẫu hoặc số nhãn yêu cầu cho dataset chính**. G1 phải phân biệt bằng chứng đủ để quyết định bước thu thập tiếp với điều kiện đủ để thực nghiệm chính. Thiếu dữ liệu thì nêu rõ cần kiểm chứng gì, đề xuất phạm vi/chi phí thu thêm và đưa ra review; không tự đặt ngưỡng thấp hơn hoặc gọi Gate PASS để mở rộng.

Ghi riêng quyết định review G1 và trạng thái Feasibility Gate `PENDING`/`PASS`/`REVIEW_REQUIRED` theo bằng chứng, ngưỡng/phạm vi đã duyệt. **Cho phép thu thập thêm không đồng nghĩa Gate PASS**; thiếu bằng chứng, ngưỡng hoặc review thì Gate chưa đạt. Không suy PASS cho dataset chính từ kết luận khả thi của pilot.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 2:** Raw/processed pilot, EDA, coverage/temporal audit và kết luận G1 đã được review, với quyết định rõ về kế hoạch thu thập tiếp. Nếu còn thiếu bằng chứng, tiếp tục kiểm chứng trong Phase 2; chỉ chuyển sang phần thu thập của Phase 3 theo phạm vi được G1 cho phép. Hoàn tất Pilot Review hoặc cho phép thu thêm không tự xác nhận Gate PASS và không cho phép chạy thực nghiệm chính.

**Nếu chưa đạt:** PENDING thì bổ sung audit/ngưỡng/review còn thiếu; có thể đề xuất thu thêm dữ liệu kiểm chứng trong phạm vi được review. REVIEW_REQUIRED thì nêu nguyên nhân và dừng phần thực nghiệm chính liên quan; mọi bước thu tiếp phải đúng phạm vi được cho phép, không tự chuyển prospective, backdate metadata hoặc nới Practice Availability. Thực hiện đường xử lý và review ảnh hưởng lịch theo [quy trình Gate](../../../PLAN.md#gate-recovery), kể cả trở ngại phát hiện ngay sau Smoke Test.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `configs/archive/smoke/pilot.yaml`, `configs/protocols/cf1000-historical-v1/protocol.yaml`, `configs/templates/profiles.yaml`, `configs/templates/experiments.yaml` | Sampling, evidence policy/cutoffs/gate, estimator và ngân sách thực nghiệm | P01–P09; giá trị nghiên cứu chỉ khóa sau pilot/Validation |
| `src/pers/data/ingestion.py`, `tests/data/test_ingestion.py` | Client batch, limiter, retry/checkpoint và phân trang | P02 |
| `src/pers/data/datasets.py`, `src/pers/data/temporal.py`, `tests/data/test_temporal.py` | Raw → versioned snapshot → views as-of và temporal audit | P03/P06 |
| `configs/archive/smoke/normalization.yaml`, `configs/archive/smoke/temporal.yaml`, `tests/data/test_datasets.py` | Config chuẩn hóa/evidence và as-of đã hiện thực; configs pilot dùng hậu tố `_pilot50` để không sửa runs smoke | P03 |
| `src/pers/recommendation/candidates.py`, `src/pers/evaluation/labels.py`, `tests/integration/test_candidates_labels.py` | Candidate policy và hai chỉ mục Accepted tách theo mục đích | P04 |
| `src/pers/evaluation/pilot.py`, `tests/evaluation/test_pilot.py` | EDA, coverage và kiểm tra gate theo cấu hình đã review | P05/P06 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../../../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../../../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

Sau review G1, ngày 29/10 người dùng duyệt metadata audit rồi đợt thu 300 có giới hạn; đợt đó gián đoạn do checkpoint Windows và được giữ nguyên. Cập nhật 05/11: người dùng cung cấp bộ 1.000 users và duyệt tích hợp; đã normalize/audit/EDA phát triển tại [Phase 3/P06](phase03-dataset-and-protocol.md#external1000), không resume 300. Đây chưa là phê duyệt dataset chính/G2 hoặc Gate PASS. Các báo cáo smoke/pilot cũ giữ nguyên trạng thái tại thời điểm công bố.

<a id="pilot-50-proposal"></a>

### Đợt pilot 50 users — đề xuất 28/10, duyệt và chạy 29/10/2026

Người dùng cho biết còn khoảng **6 tuần**; chưa xác nhận ngày nộp cụ thể hoặc giờ/tuần. Đề xuất dưới đây giới hạn một đợt thu thập để sớm đo chất lượng/quy mô dữ liệu, không cam kết toàn bộ lịch khi nguồn lực còn chưa rõ.

| Hạng mục | Đề xuất cụ thể | Cơ sở / giới hạn |
| --- | --- | --- |
| Config và run | `configs/archive/pilot50/pilot_50.yaml`, run mới `p02-pilot50-v1` | **Đã được người dùng duyệt 29/10**; giữ nguyên smoke và các artifacts đã công bố |
| Quy mô | 50 handles từ pool `contest.ratingChanges` của contest 2000, seed 42 | Cùng sampling policy với smoke, là convenience sample có thiên lệch contest/current visibility; không coi đại diện toàn nền tảng |
| Cohort và thời gian | Chưa khóa cohort/cutoffs chính; contest lấy mẫu phải kết thúc trước `t_train` khi chốt ở G2 | Không chọn cutoff theo nhãn đã xem; Jan–Jul/2025 và users smoke tiếp tục là dữ liệu phát triển |
| Ngân sách request | Tối đa **500 requests cho cả run**, tính cả retry | Là cap đã duyệt, không phải ngưỡng Gate hoặc cam kết đủ dữ liệu; không tự tăng khi hết |
| Ngân sách thời gian | **1 invocation**, `max_elapsed_seconds=1800` (30 phút) | Collector kiểm tra giữa các thao tác; request/backoff đang chạy có thể làm thời gian thực vượt mốc. Không tự resume để cấp lại 30 phút |
| Giới hạn mỗi user | Page size 500, overlap 50, tối đa 100 pages/scan và 3 scans; cần 2 full scans liên tiếp khớp IDs/biên | Giữ cơ chế đã kiểm chứng; user chưa ổn định được ghi partial, không tự bỏ qua để báo đủ 50 |
| Rate limit / lỗi | 2,1 giây, 3 attempts/request, timeout 30 giây | Một collector tại một thời điểm, không source code hoặc toàn văn đề |
| Điểm dừng | Hết cap, API lỗi kéo dài, không đạt stable history hoặc integrity lỗi | Lưu manifest/checkpoint và số user thực sự complete; review trước lần chạy bổ sung hoặc đổi config |
| Đầu ra phải review | Raw manifest, complete/partial counts, chi phí thực tế và phân tích P03–P05 theo policy v1 | Thu đủ handles không đồng nghĩa G1 đã duyệt hoặc Gate PASS |

**Cơ sở chi phí:** smoke 10 users đã dùng 54 requests và wall span khoảng 253,8 giây, nhưng có chi phí cố định, retry/resume và độ dài lịch sử rất khác nhau. Cap 500/30 phút đã được duyệt cho một invocation, không phải cam kết tốc độ hoặc ngân sách cho đợt thu tiếp.

**Đã thực hiện sau phê duyệt:** kiểm tra [rate limit chính thức](https://codeforces.com/apiHelp) trước request đầu tiên (một request/2 giây) → chạy collector đúng một invocation → kiểm tra raw/complete counts. Không resume hoặc tăng cap. Complete chỉ xác nhận lịch sử API quan sát ổn định.

**Phân tích pilot:** dùng configs/snapshot/view/run IDs mới, metadata Wayback đã ghim và observation boundary `2026-10-29T02:05:05.964409Z` từ manifest pilot; không sửa artifacts cũ. Analyzer đã bổ sung `pilot_development_review` bằng TDD, giữ scope smoke tương thích và Gate fail-closed. Collector/P04 còn chuỗi scope lịch sử `development_smoke_only`/`development_smoke_not_test`. Config/raw đã ghim checksum nên giữ nguyên bytes, kể cả comment DRAFT trước phê duyệt; ghi phê duyệt tại đây và `artifacts/runs/pilot50-verification/approval-and-scope.json`. Run ID/sample size/config xác định đây là pilot 50 users, không phải dataset chính; nhãn chỉ phục vụ audit phát triển.

**Bàn giao đã kiểm chứng — 29/10/2026:**

| Nội dung | Kết quả |
| --- | --- |
| P02/raw | `data/raw/p02-pilot50-v1/manifest-62bb811b463c44d5bf3f66a09225cd9a.json`; **50/50 complete**, 297 requests (295 OK, 2 HTTP errors retry thành công), 632,343 giây, 4.250.169 bytes gzip; **42.393 submission IDs duy nhất** |
| Cohort | Có đủ 10 users smoke; tổng **50 users duy nhất**, gồm 40 users mới. Seed/pool và hai stable scans đã đối chiếu; không suy mẫu đại diện Codeforces |
| P03 | `data/processed/p03-pilot50-policy-v1/manifest.json`; `data/splits/p03-asof-pilot50-v1/manifest.json`; **29.686 events** trước cutoff phát triển 01/01/2025, toàn bộ dùng current-verdict proxy được ghi rõ |
| P04/candidates | `artifacts/runs/p04-pilot50-policy-v1/`; catalog 9.939, Practice confirmed/unknown/excluded = 9.939/0/0 theo P2; 246 bài thiếu rating; **9.693/9.939 ≈97,52%** trong catalog snapshot, không là coverage toàn catalog thực tại cutoff. 474.702 user–candidate pairs; 8.165–9.693 candidates/user |
| P04/nhãn | Cửa sổ phát triển 01/01–01/07/2025: **1.155 nhãn/23 users**, 27 users không có nhãn; sensitivity 474.645 candidate pairs/1.154 nhãn. First AC trên mọi loại submission được đối chiếu từ raw độc lập |
| P05/EDA | `artifacts/runs/p05-pilot50-analysis-v1/{report.json,review.md,manifest.json}`; 11.858 cặp đã thử, 10.765 cặp AC; problem-level AC micro ≈90,78%, macro theo user ≈82,95%; submissions/cặp ≈2,5035. Đây là mô tả lịch sử gồm lượt sau AC, không phải Predicted Solvability |
| Bằng chứng năng lực | Cá nhân hợp lệ: 28.083 submissions, 11.213 cặp đã thử, 10.203 cặp AC. 1/50 user không có AC cá nhân kèm rating; 49 users có ít nhất một bằng chứng, chưa kết luận đủ Proficiency. 2.368 events thiếu metadata trong catalog lịch sử; chưa chọn q/minimum evidence/band |
| Kiểm chứng | **132 tests pass**; verifier độc lập cho raw/stable scans, normalization, as-of, candidates/first AC/sensitivity và SQL EDA đều PASS tại `artifacts/runs/pilot50-verification/`. Review code độc lập không có Critical/Important |

**Kết luận G1 và giới hạn:** Người dùng đã đồng ý hướng tiếp tục có điều kiện sau review các giới hạn: khoảng trống snapshot 46 ngày, verdict proxy, selection bias, nhãn lệch/27 users không có nhãn và bằng chứng Proficiency. Bước được duyệt là metadata audit rồi đợt thu 300 users theo cap, không phải Gate PASS. Không lấy tỷ lệ 23/50 làm ngưỡng hoặc coi 49 users đủ Proficiency. Evidence mới ở P06 phục vụ các mốc khảo sát khác; chưa chứng minh bổ sung được bài tại chính cutoff 01/01/2025, nên checkbox follow-up cùng cutoff phía trên còn mở. G2/ngưỡng/cutoffs và quy mô cuối vẫn chưa chốt; không nới Practice Availability.

Phân tích bổ trợ cho review tại `artifacts/runs/pilot50-verification/g1-review-inputs.json`: trung vị số nhãn/user = 0, tối đa 165; 5 users có nhiều nhãn nhất chiếm 688/1.155 ≈59,57%. Số AC cá nhân có rating có trung vị 94,5; lần lượt 49/46/43/36 users đạt ít nhất 1/5/10/20 bài. Đây chỉ là các mức chẩn đoán, **không phải minimum evidence được chọn**. Độ lệch này cần được cân nhắc khi dự kiến số user đánh giá hữu ích, bootstrap theo user và quy mô dataset chính; không lọc cohort theo nhãn tương lai.

**Bảo vệ Test:** Cả 50 users và cửa sổ 01/01–01/07/2025 đã được audit phát triển. G2 phải giữ Test ngoài cửa sổ đã xem hoặc loại users đã audit khỏi Test tương ứng; không chỉ loại 10 users smoke, không chọn cutoffs/cohort theo số nhãn này. Test chính chưa được xác lập/mở.

**Lịch trong 6 tuần còn lại:** ưu tiên hoàn thành đợt pilot và review G1 trong tuần tiếp theo nếu dữ liệu đạt; tuần sau cho dataset/protocol/G2; các tuần Baselines/Hybrid/Test/demo/báo cáo theo PLAN. Nếu thu thập/audit không đủ điều kiện, review lại lịch ngay, không bỏ Gate để giữ mốc. Chưa tự đặt ngày nộp hoặc đổi cutoffs/ngưỡng/Proficiency.

Lệnh đã chạy **một lần sau phê duyệt**:

```powershell
.\.venv\Scripts\python.exe -m pers.cli collect --config configs/archive/pilot50/pilot_50.yaml
```

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../../../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.

<a id="gate-recovery-detail"></a>

## 6. Quy trình khi Gate chưa đạt (áp dụng toàn dự án)

### 6.1. Dừng đúng phần phụ thuộc và chọn bước kiểm chứng

PENDING và REVIEW_REQUIRED đều chưa cho phép thực nghiệm chính; không dùng trạng thái “đang bổ sung dữ liệu” để mở trainer/evaluator chính trước Gate. Kiểm tra temporal sơ bộ sau Smoke Test cũng áp dụng đường xử lý này khi phát hiện trở ngại chặn protocol, nhưng không phải một Gate hoặc G mới.

| Tình huống | Việc được tiếp tục trong phạm vi đã duyệt | Phần phải dừng / quyết định cần review |
| --- | --- | --- |
| PENDING vì thiếu audit, ngưỡng hoặc review | Hoàn thiện evidence/quality report, đề xuất ngưỡng có đơn vị/phạm vi, chuẩn bị nội dung review | Chưa khóa dataset/protocol như đã đạt Gate; chưa chạy thực nghiệm chính; thiếu phê duyệt không được tự suy thành PASS |
| Evidence lịch sử còn thiếu nhưng có nguồn chính thức khả thi | Thu bổ sung có mục tiêu, đối chiếu raw/provenance, kiểm tra phương án loại bảo thủ và tác động mất mẫu | Không crawl rộng chỉ để tăng số lượng; thay scope/cutoffs/cohort/policy chính phải review trước |
| REVIEW_REQUIRED do vi phạm thời gian, coverage/nhãn/mẫu không đủ theo tiêu chí đã duyệt | Phân tích nguyên nhân và chi phí khắc phục; phân biệt lỗi thu thập với nguồn không thể tái dựng | Dừng các run chính bị ảnh hưởng. G1 cho phép thu thêm không thay G2 hoặc Gate PASS; không hạ ngưỡng/nới Practice/đổi ground truth |
| Không còn phương án tái dựng Historical Temporal Split có cơ sở trong nguồn lực còn lại | Chuẩn bị đề xuất phạm vi/cửa sổ hợp lệ hoặc protocol thay thế/bổ sung, kèm bằng chứng và lịch mới | Chỉ triển khai thay đổi sau review/phê duyệt; không tự chuyển prospective hoặc dùng metadata hiện tại cho quá khứ |
| Gate từng PASS nhưng audit sau đó phát hiện vi phạm | Lưu nguyên run/snapshot cũ, ghi phạm vi kết quả bị ảnh hưởng và kế hoạch kiểm chứng lại | Đưa phần liên quan về REVIEW_REQUIRED, dừng run phụ thuộc; không sửa Test đã xem rồi coi là tập kiểm định chưa dùng |

Trong khi chờ review, được tiếp tục test fixture, sửa lỗi collector/kiểm tra dữ liệu, related work và bản thảo không phụ thuộc kết quả chính, miễn nằm trong phạm vi/nguồn lực đã duyệt. Không gọi kết quả fixture hoặc demo là hoàn tất thực nghiệm/MVP khi điều kiện bắt buộc còn thiếu.

Sau mỗi vòng bổ sung: cập nhật audit/coverage và trạng thái Gate theo cùng tiêu chí đã duyệt → ghi kết quả và quyết định review cần thiết → chỉ mở lại phần phụ thuộc khi Gate PASS có bằng chứng và G2 hoàn tất. Không đặt số ngưỡng mới hoặc chỉnh protocol theo nhãn/metric Test. Quy tắc kỹ thuật chi tiết kế thừa [Architecture §7.4](../../../ARCHITECTURE.md).

### 6.2. Thời điểm bắt buộc review ảnh hưởng tới lịch

- **Ngay khi phát hiện:** phải báo và yêu cầu review ảnh hưởng tới lịch khi kiểm tra temporal sơ bộ phát hiện trở ngại chặn protocol chưa có hướng xử lý có cơ sở, có REVIEW_REQUIRED, một PASS trước đó mất hiệu lực, hoặc PENDING có nguy cơ làm trượt mốc phụ thuộc. Thực hiện trước khi mở rộng thu thập hay tiếp tục công việc phụ thuộc ngoài phạm vi đã duyệt; không chờ đến hết tuần.
- **Cuối tuần 1:** nếu G1 chưa có kết luận về bước thu thập tiếp, hoặc kiểm tra temporal sơ bộ/pilot chưa đủ cơ sở để tăng quy mô, bắt buộc review lại phân bổ tuần 2 và ảnh hưởng tới các mốc sau. Đây là mốc review tiến độ, không ép pilot/Gate phải PASS vào cuối tuần 1.
- **Cuối tuần 2:** nếu G2 chưa review đầy đủ hoặc Gate chưa PASS để bắt đầu Phase 4, bắt buộc review lịch Baselines/Hybrid/Test/demo/báo cáo/paper trước khi cam kết bước sang tuần 3. Không tự coi các mốc tuần 3–6 vẫn giữ nguyên.
- **Khi hết phạm vi hoặc ngân sách kiểm chứng đã duyệt:** nếu vẫn chưa đạt, review lại kết quả và ảnh hưởng lịch trước một vòng thu thập/kiểm chứng bổ sung. Mỗi vòng phải có mục tiêu, giới hạn nguồn lực và mốc review tiếp theo; không tự gia hạn hoặc lặp crawl vô hạn.
- **Trước khi đổi kế hoạch vì Gate:** review trước khi điều chuyển thời gian sang tuần 7 dự phòng, dời hạn/mốc bàn giao, đổi phạm vi/cửa sổ/policy hoặc đề xuất Prospective Evaluation. Phải tính cả thời gian quan sát/Validation/Test của protocol thay thế, không mặc định vẫn vừa lịch cũ.

Các mốc trên là lần cập nhật/follow-up của G1/G2 hoặc review vi phạm phát sinh sau đó, không tạo G5 hay buộc xin duyệt lại thao tác đã nằm trong phạm vi được giao. Lịch được review dựa trên bằng chứng; chờ phản hồi không cho phép tự chuyển protocol hoặc chạy phần còn bị chặn.

### 6.3. Nội dung cần mang ra review

Ghi trong artifacts/manifest hiện có: snapshot/policy IDs; trạng thái và điều kiện chưa đạt; evidence/mất ứng viên/nhãn/user; bước khắc phục hoặc phương án thay thế; phạm vi thu bổ sung, chi phí và mốc review kế tiếp. So sánh lịch cũ với lịch đề xuất cho Phase 3–8, thời gian dự phòng và hạn báo cáo/paper; đánh dấu phần không còn đủ cơ sở cam kết.

Người dùng review quyết định tiếp tục kiểm chứng trong giới hạn nào, phê duyệt thay đổi nếu cần, hoặc giữ phần nghiên cứu bị ảnh hưởng chưa triển khai. Nếu chưa có protocol khả thi được duyệt trong thời gian còn lại, phải báo chưa đủ điều kiện hoàn tất thực nghiệm chính; không tự tuyên bố hoàn thành MVP/điểm cộng.

</details>
