# Programming-Exercise-Recommendation-System

Đồ án cuối kỳ môn Hệ khuyến nghị: gợi ý bài tập lập trình từ dữ liệu Codeforces.

- [AGENTS — hướng dẫn agent triển khai và kiểm chứng](AGENTS.md)
- [PRD — yêu cầu, phạm vi MVP và lộ trình 6–7 tuần](docs/PRD.md)
- [Architecture — thiết kế hệ thống và thực nghiệm](docs/ARCHITECTURE.md)
- [PLAN — kế hoạch triển khai theo 8 Phase](docs/PLAN.md)
- [Phase 2 — checklist đang triển khai P02–P05](docs/phases/PHASE-02.md)
- [References — Related Work và tài liệu tham khảo](docs/REFERENCES.md)

## Trạng thái triển khai

Đã hoàn thành phần kỹ thuật Phase 1/P01. P02–P04 tối thiểu và P05 EDA/gói review đã chạy trên smoke 10 users theo evidence policy v1. Còn review lịch/config/ngân sách và nhu cầu nguồn bổ sung trước mở rộng pilot; chưa thu pilot 50–100 user hoặc review G1, chưa chạy mô hình khuyến nghị. Feasibility Gate vẫn `PENDING`; cutoffs và ngưỡng trong `configs/protocol.yaml` để `null` có chủ đích.

## Chạy P01 trên Windows PowerShell

Môi trường đã kiểm chứng: CPython **3.10.11 x64**, `uv` **0.12.20**; BPR CPU `implicit` **0.7.2**, NumPy **2.2.6**, SciPy **1.15.3** và DuckDB **1.5.6**. Toàn bộ runtime/test dependencies được khóa trong `uv.lock`; build backend được pin trong `pyproject.toml`.

Từ thư mục gốc, với Python/uv đã được cài:

```powershell
uv sync --locked --no-managed-python
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pers.cli --help
.\.venv\Scripts\python.exe -m pers.cli check-environment --output artifacts/runs/p01-local-01/environment.json
```

`uv sync --locked` cài package theo kiểu editable và từ chối cập nhật lockfile ngoài ý muốn, theo [tài liệu uv](https://docs.astral.sh/uv/concepts/projects/sync/). CLI P01 hiện hỗ trợ cách chạy từ checkout/editable install này; chưa hỗ trợ bản cài wheel độc lập. Chưa kiểm chứng Python/OS khác hoặc môi trường frontend Node/React/Vite.

Lệnh `check-environment` dùng ma trận tổng hợp **3 user × 4 item**, kiểm tra BPR CPU trả điểm hữu hạn, đọc/ghi Parquet và HTTPX MockTransport/YAML. Lệnh không gọi Codeforces và không đo chất lượng khuyến nghị; tham số smoke không phải hyperparameters thực nghiệm đã chọn. Backend BPR sử dụng CSR và tương tác nhị phân theo [API chính thức của implicit](https://benfred.github.io/implicit/api/models/cpu/bpr.html).

Manifest lưu timestamp UTC, phiên bản dependency, Git revision/trạng thái dirty, checksum lockfile/source và kết quả smoke. File đã tồn tại sẽ bị từ chối ghi đè; đổi run ID `p01-local-01` khi chạy lần tiếp theo. Bằng chứng P01 của phiên triển khai hiện tại nằm ở `artifacts/runs/p01-foundation/environment.json`; dữ liệu/artifacts và môi trường ảo được bỏ qua trong Git.

Test hiện kiểm tra manifest thiếu version/cutoff, UTC, ID/hash round-trip, input mutable, config chưa đủ điều kiện và CLI/evidence. Đã xác nhận **38 tests pass** trong `.venv` và môi trường mới `.cache/p01-repro` dựng bằng cùng lockfile. `require_main_experiment_ready()` chỉ kiểm tra khai báo config; việc đánh giá bằng chứng Gate và review G2 thuộc P05/P06.

## Collector P02

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_ingestion.py -q
.\.venv\Scripts\python.exe -m pers.cli collect --config configs/pilot.yaml
```

`configs/pilot.yaml` hiện chỉ dành cho Smoke Test **10 users**, seed 42 từ `contest.ratingChanges` của contest 2000; đây là mẫu thuận tiện có thiên lệch người tham gia contest, chưa phải cohort nghiên cứu chính. Collector thu catalog, contest, rating history và submission history; giữ Contest/Practice, các loại khác, team/ghost và toàn bộ trường submission gốc. Không tải source code hoặc toàn văn đề. Giới hạn: 200 requests cả run, tối đa 900 giây mỗi lần gọi, 3 attempts/request, 2,1 giây giữa các request; retry đi qua cùng limiter. Chỉ chạy một collector tại một thời điểm. Các endpoint/giới hạn được đối chiếu lại theo [API Codeforces](https://codeforces.com/apiHelp) và [API methods](https://codeforces.com/apiHelp/methods) ngày 24/10/2026.

Raw response được nén bất biến trong `data/raw/<run_id>/responses/`, kèm timestamp UTC/checksum/request params. `checkpoint.json` là trạng thái làm việc có thể cập nhật; mỗi lần dừng/hoàn tất công bố một `manifest-<id>.json` mới. Có cache theo run cho catalog/contest/rating; trang submissions luôn được tải lại khi đối chiếu. Checksum được kiểm tra khi resume và trước công bố manifest.

Chạy lại cùng lệnh/config để resume run `partial`/`failed`. User chưa hoàn tất được quét lại từ đầu với overlap và khử trùng ID; cần hai lượt quét đầy đủ liên tiếp khớp ID/biên trang mới có trạng thái `complete`. Giới hạn request tính cả attempts cũ; hết ngân sách không tự gia hạn hoặc đổi config khi resume. Run đã `complete` bị từ chối ghi đè; dùng run ID mới cho lần thu độc lập. Nếu process bị tắt cưỡng bức để lại `writer.lock`, chỉ gỡ lock sau khi xác nhận không còn collector hoạt động. Với ngắt Ctrl+C thông thường, collector lưu manifest `partial` và giải phóng lock; run chưa complete trả exit code 1.

`complete` chỉ xác nhận phạm vi thu đã định và lịch sử ID quan sát ổn định; không chứng minh nền tảng chưa từng xóa submission, thay verdict hoặc sửa metadata. Mở rộng lên 50–100 users cần kiểm tra temporal mẫu nhỏ theo PLAN; Smoke Test thành công không xác nhận Feasibility Gate PASS. Không dùng metadata/verdict hiện tại làm feature quá khứ khi thiếu bằng chứng.

Kiểm chứng hiện tại: **62 tests pass**, trong đó 24 ingestion tests. Run `p02-smoke-02` hoàn tất 10 users, 54 requests, 7.076 submission IDs duy nhất; đã ngắt sau 5 requests rồi resume cùng run và đối chiếu checksum cũ không đổi. Artifacts: `data/raw/p02-smoke-02/manifest-b5866ffc88d444c6a97f7e25ac5fb4d1.json`, `artifacts/runs/p02-smoke-02/interrupt.json` và `temporal-check.json`.

Kiểm tra 20 bài tại cutoff minh họa `2025-01-01` tìm thấy sự kiện Practice trước cutoff ở 16 bài, nhưng chưa xác minh được nguồn metadata/verdict quá khứ trong phạm vi khảo sát; không coi các sự kiện này tự đủ strict eligibility. Candidate Coverage là N/A vì chưa có mẫu số catalog quá khứ đáng tin. **Dừng trước pilot 50–100 users**; cần review nguồn evidence và ảnh hưởng lịch theo [Phase 2 — P02](docs/phases/PHASE-02.md#p02). P02/Phase 2 chưa hoàn thành; không thay Historical Temporal Split hoặc tự chuyển prospective.

Ngày 25/10 đã thực hiện vòng tìm nguồn lịch sử bổ sung được người dùng cho phép; báo cáo cục bộ tại `artifacts/runs/p02-temporal-evidence-01/report.md` (artifacts không được đưa lên Git). Tìm thấy ZIP của Denk upload trước cutoff và giữ cùng checksum ở revision cũ/main; nguồn này thiếu tags, participantType và submission ID gốc. Truy vấn thử hàng dữ liệu lỗi HTTP 500 cả hai lần, nên chưa đo độ phủ rating archive trên mẫu. Chưa có nguồn khép toàn bộ khoảng trống; Gate không PASS, chưa crawl thêm users hoặc thay protocol. Raw nguồn, hashes và scripts kiểm tra được giữ cục bộ cùng run.

## Chuẩn hóa offline P03 (phần đã triển khai)

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_datasets.py -q
.\.venv\Scripts\python.exe -m pers.cli prepare --config configs/normalization.yaml
```

Lệnh `prepare` chỉ đọc dữ liệu cục bộ: manifest smoke hoàn tất và snapshot Wayback đã kiểm chứng. Config dùng policy `temporal-evidence-v1`, ghim timestamp/CDX digest/checksums; giữ `reference_cutoff` minh họa 01/01/2025, không thay các cutoff nghiên cứu trong `protocol.yaml`. Config `pilot.yaml` tiếp tục dành riêng cho collector.

Snapshot đã tạo ở `data/processed/p03-smoke-policy-v1-02/`: sáu bảng Parquet, `quality.json` và `manifest.json` công bố cuối cùng. Giữ đủ 7.076 submission IDs của 10 users; 15.161 phiên bản/lần quan sát không phải 15.161 tương tác độc lập. Catalog hiện tại (11.474 dòng) và Wayback (9.939 dòng) giữ nguồn riêng. Team, các participant type và phiên bản verdict đều được giữ; không suy metadata hiện tại thành lịch sử. Bảng alias và raw references chỉ lưu cục bộ.

Snapshot chuẩn hóa này **chứa cả các sự kiện sau reference cutoff**, không phải view as-of và không được cấp trực tiếp cho profile builder/trainer/scorer; dùng bước as-of bên dưới để tạo input giới hạn theo cutoff, candidates và labels dùng hai nhánh P04 riêng. Bằng chứng integrity/đối chiếu counts: `artifacts/runs/p03-normalization-01/verification-p03-smoke-policy-v1-02.json`. Không gọi mạng hoặc thay Gate. Lệnh từ chối thư mục output đã tồn tại; khi cần chạy lại, dùng snapshot ID mới và giữ nguyên output cũ, kể cả lần chạy chưa công bố manifest.

Kiểm chứng sau P03 normalization: **77 tests pass**, gồm 15 tests mới. Cờ `train_eligible_type` chỉ mô tả loại hoạt động/team; consumer sau này còn phải áp kiểm tra attribution, thời gian và chất lượng dữ liệu. Thống kê missing metadata đầy đủ và EDA phân tầng chưa thuộc phần đã hoàn thành.

## Views as-of và temporal audit P03

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_temporal.py -q
.\.venv\Scripts\python.exe -m pers.cli prepare --as-of --config configs/temporal.yaml
```

Config này chỉ đọc snapshot chuẩn hóa đã chuẩn bị. Cutoff phát triển 01/01/2025 và observation boundary 25/10/2026 23:59:59 UTC không phải các mốc Train/Validation/Test đã khóa. Output có ba bảng `events`, `problems`, `contests`, `temporal-audit.json` và manifest; không có nhãn tương lai. Thư mục view đã tồn tại bị từ chối ghi đè.

Metadata lấy từ **một snapshot Wayback gần nhất trước cutoff**, không bổ sung từng bài từ catalog hiện tại/snapshot cũ. Verdict đã có bản quan sát trước cutoff giữ bản đó; nếu chỉ có quan sát lúc crawl, dùng proxy trong observation boundary theo policy v1, giữ uncertainty và không backdate available time. History giữ team/mọi participant type; cờ `train_activity_eligible` chỉ là điều kiện hoạt động cá nhân, chưa phải nhãn hoặc bảo đảm metadata đầy đủ. Rating history/handle aliases hiện tại không đưa vào views.

Kết quả trên mẫu: 4.747 events trước cutoff; 9.939 bài metadata lịch sử (246 thiếu rating, 205 tags rỗng). **Toàn bộ 4.747 verdict là proxy**, không phải verdict lịch sử đã xác minh. Audit tách số observation rows bị loại và số events duy nhất, giữ nguồn và giới hạn khoảng trống snapshot. Bản thân P03 không tính Candidate Coverage hoặc nhãn; xem bước P04 bên dưới cho Practice Availability/candidates/labels và sensitivity `SKIPPED`. Chưa chạy mô hình hoặc mở Gate. Bàn giao/bằng chứng chi tiết tại [Phase 2 — P03](docs/phases/PHASE-02.md#p03).

View bàn giao: `data/splits/p03-asof-smoke-v1-02/`; xác minh offline tại `artifacts/runs/p03-asof-smoke-v1/verification-p03-asof-smoke-v1-02.json`. Kiểm chứng toàn suite **95 tests pass**, gồm 18 tests temporal. Quan sát đúng cutoff không được coi là đã biết trước cutoff; regression tests verdict/calendar đã kiểm chứng ranh giới này.

## Candidates và nhãn Practice P04

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_candidates_labels.py -q
.\.venv\Scripts\python.exe -m pers.cli audit-practice --config configs/candidates_labels.yaml
```

Config ghim views/normalized snapshot của P03 và window phát triển `[01/01/2025, 01/07/2025)`, không mở Test. Candidates chỉ đọc as-of; labels đọc lịch sử riêng, tìm Accepted đầu tiên trên mọi loại rồi mới chọn Practice và giao candidates. Team/ties mơ hồ không thành nhãn; window không được vượt observation boundary hoặc thời điểm lịch sử của từng user đã được thu.

Run cuối `artifacts/runs/p04-smoke-policy-v1-03/` giữ riêng `candidates/`, `labels/`, `report.json` và manifest; từ chối ghi đè. Có 9.693 global candidates trên 9.939 bài catalog snapshot, **coverage ≈97,52% trong catalog đã ghim**, không khẳng định bao phủ catalog thực tế tại cutoff. Sau lọc Accepted từng user còn tổng 94.955 cặp user–candidate; **178 nhãn ở 6/10 users**. SKIPPED sensitivity còn 94.942 cặp candidate và 177 nhãn: candidates chỉ dùng SKIPPED trước cutoff, tương lai chỉ dùng ở nhánh evaluator labels.

Verifier độc lập từ raw tại `artifacts/runs/p04-verification/verify.py`; kết quả `verification-p04-smoke-policy-v1-03.json` khớp toàn bộ sets và counts. **118 tests pass**, gồm 23 cases P04. Các nhãn vẫn phụ thuộc current-verdict proxy và phạm vi lịch sử thu được; chưa có model metrics hoặc Gate PASS. Checklist/giới hạn chi tiết tại [Phase 2 — P04](docs/phases/PHASE-02.md#p04). Cần review lịch/config trước crawl pilot; G1/G2 chưa hoàn tất.

## EDA và gói review P05 trên smoke

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_pilot.py -q
.\.venv\Scripts\python.exe -m pers.cli pilot --config configs/pilot_analysis.yaml
```

CLI `pilot` là **phân tích offline**, không gọi collector. Config riêng đọc artifacts P03/P04 đã công bố và protocol draft; tạo run mới, từ chối ghi đè. Output cuối: `artifacts/runs/p05-smoke-analysis-v1-02/report.json`, `review.md`, manifest. Gói này chưa phải EDA pilot 50–100 user hoặc G1 đã duyệt; source follow-up mới chưa được thực hiện trong run.

Trước cutoff, phạm vi mọi hoạt động có 4.747 submissions, 2.273 cặp user–problem đã thử và 2.058 cặp AC. Tỷ lệ AC theo bài micro ≈90,54%, macro theo user ≈78,41%; đây là mô tả lịch sử, không phải xác suất giải đúng khuyến nghị. EDA tách rating/tags/participant type/team, missing metadata, mật độ thời gian, macro/micro và user thiếu bằng chứng. Có 1/10 user chưa có AC cá nhân kèm rating; chưa chọn ngưỡng đủ bằng chứng cho 9 user còn lại, chưa tính Proficiency hoặc chỉnh challenge band.

**130 tests pass**, gồm 12 cases P05. Verifier SQL độc lập tại `artifacts/runs/p05-verification/verify.py` đối chiếu counts, evidence, checksum và lockfile chain qua manifest P04 cha. Gate vẫn `PENDING`; protocol không bị ghi lại, không có model metrics. Cần review nguồn lực/deadline, lịch/cohort/config và ngân sách crawl trước pilot theo [PLAN §4.4](docs/PLAN.md#gate-recovery); chi tiết tại [Phase 2 — P05](docs/phases/PHASE-02.md#p05).

## Những thông tin còn cần xác nhận

Số thành viên, giờ/tuần, deadline/rubric và điều kiện venue/tác giả/chi phí paper chưa được xác nhận. Thông tin submit paper được cộng 0.5 điểm hiện theo mô tả của người học. Các mục này chưa phải cam kết tiến độ hoặc xác nhận đã đáp ứng điều kiện điểm cộng.
