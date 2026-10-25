# Programming-Exercise-Recommendation-System

Đồ án cuối kỳ môn Hệ khuyến nghị: gợi ý bài tập lập trình từ dữ liệu Codeforces.

- [AGENTS — hướng dẫn agent triển khai và kiểm chứng](AGENTS.md)
- [PRD — yêu cầu, phạm vi MVP và lộ trình 6–7 tuần](docs/PRD.md)
- [Architecture — thiết kế hệ thống và thực nghiệm](docs/ARCHITECTURE.md)
- [PLAN — kế hoạch triển khai theo 8 Phase](docs/PLAN.md)
- [References — Related Work và tài liệu tham khảo](docs/REFERENCES.md)

## Trạng thái triển khai

Đã hoàn thành phần kỹ thuật Phase 1/P01. P02 có collector, Smoke Test thật 10 users và vòng kiểm chứng nguồn lịch sử theo hướng 1; vẫn thiếu evidence bắt buộc, cần review trước bước tiếp theo. Chưa mở rộng pilot hoặc chạy mô hình khuyến nghị. Feasibility Gate vẫn `PENDING`; cutoffs và ngưỡng trong `configs/protocol.yaml` để `null` có chủ đích.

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

Kiểm tra 20 bài tại cutoff minh họa `2025-01-01` tìm thấy sự kiện Practice trước cutoff ở 16 bài, nhưng chưa xác minh được nguồn metadata/verdict quá khứ trong phạm vi khảo sát; không coi các sự kiện này tự đủ strict eligibility. Candidate Coverage là N/A vì chưa có mẫu số catalog quá khứ đáng tin. **Dừng trước pilot 50–100 users**; cần review nguồn evidence và ảnh hưởng lịch theo [PLAN — P02](docs/PLAN.md#phase-2). P02/Phase 2 chưa hoàn thành; không thay Historical Temporal Split hoặc tự chuyển prospective.

Ngày 25/10 đã thực hiện vòng tìm nguồn lịch sử bổ sung được người dùng cho phép; báo cáo cục bộ tại `artifacts/runs/p02-temporal-evidence-01/report.md` (artifacts không được đưa lên Git). Tìm thấy ZIP của Denk upload trước cutoff và giữ cùng checksum ở revision cũ/main; nguồn này thiếu tags, participantType và submission ID gốc. Truy vấn thử hàng dữ liệu lỗi HTTP 500 cả hai lần, nên chưa đo độ phủ rating archive trên mẫu. Chưa có nguồn khép toàn bộ khoảng trống; Gate không PASS, chưa crawl thêm users hoặc thay protocol. Raw nguồn, hashes và scripts kiểm tra được giữ cục bộ cùng run.

## Những thông tin còn cần xác nhận

Số thành viên, giờ/tuần, deadline/rubric và điều kiện venue/tác giả/chi phí paper chưa được xác nhận. Thông tin submit paper được cộng 0.5 điểm hiện theo mô tả của người học. Các mục này chưa phải cam kết tiến độ hoặc xác nhận đã đáp ứng điều kiện điểm cộng.
