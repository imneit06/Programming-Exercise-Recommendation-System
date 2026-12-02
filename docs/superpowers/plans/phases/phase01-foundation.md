# Phase 1 — Chuẩn bị và xác nhận khả năng triển khai

[← PLAN tổng](../../../PLAN.md) · [Phase 2](phase02-pilot-and-feasibility.md)

## Các task

<a id="p01"></a>

### P01 — Chuẩn bị môi trường và kiểm tra stack

**Trạng thái.** Hoàn thành phần kỹ thuật. Khóa môi trường Python, kiểm tra BPR chạy trên CPU và kiểm chứng hợp đồng dữ liệu tối thiểu.

[README dựng môi trường](../../../../README.md) · [Lockfile](../../../../uv.lock) · [Kiểm thử hợp đồng](../../../../tests/core/test_contracts.py) · [Checklist gốc](#p01-checklist)

## Để tiếp nhận

Nếu mới clone repo, bắt đầu ở README gốc. Các quyết định về nguồn lực và điều kiện paper được theo dõi trong [PLAN §4.3](../../../PLAN.md#open-decisions).

## Checklist và bằng chứng

<details>
<summary>Mở kế hoạch, checklist và ghi chép gốc</summary>

Các trạng thái trong phần này phản ánh thời điểm ghi nhận.

- Phiên bản bộ kế hoạch: **0.12**. Checklist được lập trong giai đoạn chuẩn bị.
- **Hiện trạng P01.** Đã hoàn thành kiểm chứng kỹ thuật cho môi trường Python, lockfile, BPR CPU và hợp đồng dữ liệu tối thiểu. Các quyết định về nguồn lực và điều kiện paper được theo dõi tại [PLAN §4.3](../../../PLAN.md#open-decisions).
- **Cơ sở:** [PRD](../../../PRD.md), [Architecture](../../../ARCHITECTURE.md), [References](../../../REFERENCES.md). Đọc cùng [AGENTS.md](../../../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## 1. Mục tiêu và điều kiện bắt đầu

**Mục tiêu:** Có môi trường tối thiểu chạy được và biết rõ các ràng buộc nguồn lực trước khi thu pilot.

**Điều kiện bắt đầu:** PRD/Architecture là cơ sở; chưa cần có dataset hoặc kết quả thực nghiệm.

**Công việc:** P01. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p01-checklist"></a>

### P01 — Chuẩn bị dự án và kiểm tra stack tối thiểu

**Thời điểm/phụ thuộc:** Phase 1, đầu tuần 1; dùng PRD/Architecture đã review.

**Files:** `AGENTS.md` ở thư mục gốc đã được chuẩn bị; các file package/contracts/CLI/config ở mục 4 và `tests/core/test_contracts.py` được tạo khi triển khai. Chưa scaffold frontend hoặc xây UI ở gói này.

**Hợp đồng:** định nghĩa các ID/version/cutoff và manifest tối thiểu; config chưa có giá trị gate/estimator được duyệt phải giữ trạng thái chưa khóa và chặn main experiment.

- [x] Trước khi viết code, đọc [AGENTS.md](../../../../AGENTS.md), đối chiếu PRD/Architecture/PLAN và xác định Pxx/phạm vi đã được giao. Việc tạo hướng dẫn agent không tự hoàn thành các kiểm chứng kỹ thuật P01.
- [x] Ghi nhận số thành viên, giờ/tuần, hạn nộp/rubric; xác nhận quy định điểm cộng paper. Nếu chưa có câu trả lời, ghi rõ phần lịch/paper còn phụ thuộc, không tự suy diễn. **Đã gửi câu hỏi và ghi trạng thái chưa xác nhận bên dưới; checkbox này không xác nhận đã chốt nguồn lực hoặc quy định paper.**
- [x] Kiểm tra tài liệu chính thức theo References, khả năng cài/chạy stack trên Windows và BPR CPU với ma trận tổng hợp nhỏ; khóa môi trường có thể tái tạo. Không đổi thuật toán nếu `implicit` gặp lỗi; ghi trở ngại để review.
- [x] Tạo package/config/contracts tối thiểu; kiểm tra `test_manifest_requires_versions_and_utc_cutoff`: thiếu version/cutoff bị từ chối, manifest hợp lệ round-trip giữ nguyên ID/hash. Không đưa nhãn tương lai vào hợp đồng as-of.
- [x] Kiểm chứng bằng `python -m pytest tests/core/test_contracts.py -q` và `python -m pers.cli --help`; đạt khi test thành công, CLI nêu đúng các bước đã hiện thực và ghi được environment manifest.
- [x] Bắt đầu đọc nguồn M01–M03, E03–E05 và nhóm Related Work chính trong References; ghi nhiệm vụ, dữ liệu, protocol và giới hạn so sánh. Ghi rõ các chi tiết protocol chưa xác minh, chưa coi là bằng chứng tính mới.

**Đầu ra:** môi trường Python đã kiểm chứng, hợp đồng/config khởi đầu, ghi chú related work và các ràng buộc tổ chức còn mở. Smoke test tổng hợp không phải kết quả trên dữ liệu Codeforces.

**Bằng chứng P01 — 24/10/2026:**

- CPython 3.10.11 x64 trên Windows; runtime/dev dependencies khóa bằng `uv.lock`, build backend pin trong `pyproject.toml`. `implicit` CPU 0.7.2, NumPy 2.2.6, SciPy 1.15.3, DuckDB 1.5.6 đã chạy smoke tổng hợp; frontend chưa scaffold/kiểm chứng.
- `.venv/Scripts/python.exe -m pytest -q`: **38 passed**; môi trường mới `.cache/p01-repro` dựng bằng `uv sync --locked` cũng **38 passed**. CLI `--help` chỉ có `check-environment`; không quảng bá lệnh pipeline chưa hiện thực.
- Đây là kết quả lịch sử tại P01. Ngày 08/11/2026 đã dọn môi trường kiểm chứng phụ `.cache/p01-repro` và cache sinh tự động; giữ `.venv` đang dùng, `uv.lock` và environment manifest. Có thể dựng lại môi trường phụ theo lockfile khi cần kiểm chứng tái lập; không coi thư mục cache đã dọn là artifact nghiên cứu bị mất.
- `artifacts/runs/p01-foundation/environment.json`: evidence tổng hợp, phiên bản, code/lockfile checksums, UTC và nguồn BPR CPU; artifact được bỏ qua trong Git, có thể tạo lại theo [README](../../../../README.md). Kết quả này không chứng minh temporal feasibility hoặc Gate PASS.
- `SnapshotManifest` và `configs/protocols/cf1000-historical-v1/protocol.yaml` là hợp đồng/config khởi đầu; các đối tượng dữ liệu khác được bổ sung tại Pxx sử dụng chúng. Config vẫn draft/PENDING, cutoff/ngưỡng null. Readiness guard kiểm tra khai báo, không thay bước đánh giá bằng chứng Gate hoặc review G2.
- Đã bắt đầu/đối chiếu các nguồn tại [References](../../../REFERENCES.md), ghi rõ phần đọc được và protocol còn mở. Số thành viên, giờ/tuần, deadline/rubric và quy định venue/tác giả/chi phí paper **chưa xác nhận**; lịch/paper tiếp tục là mục tiêu có điều kiện.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 1:** P01 có environment manifest, smoke test BPR CPU và kiểm chứng contracts/CLI. Câu trả lời còn thiếu về nguồn lực/điểm cộng được ghi rõ; không ngăn công việc độc lập nhưng chưa được coi lịch/paper là cam kết.

**Nếu chưa đạt:** Nếu stack BPR chưa chạy được, xử lý tương thích hoặc đưa trở ngại kỹ thuật ra review; không tự thay Baseline.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `AGENTS.md` | Hướng dẫn agent đọc tài liệu, thực hiện Pxx, kiểm chứng và tuân thủ Gate; đã chuẩn bị, đọc lại trước khi viết code | P01 |
| `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore`, `src/pers/__init__.py` | Package Python, khóa môi trường, dependency/test config và loại dữ liệu/artifact khỏi Git | P01 |
| `src/pers/core/config.py`, `src/pers/environment.py`, `tests/core/test_contracts.py`, `tests/integration/test_environment_cli.py` | Đọc config draft, chặn khai báo chưa đủ điều kiện, smoke tổng hợp và ghi environment evidence | P01 |
| `src/pers/core/contracts.py`, `src/pers/cli.py` | Hợp đồng domain và CLI điều phối tuần tự | P01, bổ sung tại gói dùng hợp đồng |
| `configs/archive/smoke/pilot.yaml`, `configs/protocols/cf1000-historical-v1/protocol.yaml`, `configs/templates/profiles.yaml`, `configs/templates/experiments.yaml` | Sampling, evidence policy/cutoffs/gate, estimator và ngân sách thực nghiệm | P01–P09; giá trị nghiên cứu chỉ khóa sau pilot/Validation |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../../../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../../../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

Tiếp tục công việc độc lập ở Phase 2; xác nhận giờ/tuần, deadline/rubric và quy định paper trước khi cam kết lịch.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../../../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.

</details>
