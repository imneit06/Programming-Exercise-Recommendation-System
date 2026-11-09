# Programming Exercise Recommendation System

Đồ án cuối kỳ môn **Hệ khuyến nghị**, xây dựng hệ thống đề xuất tối đa **10 bài Codeforces chưa Accepted** theo lịch sử đã biết của người dùng. Mục tiêu là cân bằng **khả năng giải thành công (Solvability)** và **mức thử thách phù hợp (Appropriate Challenge)**, dựa trên năng lực ước lượng, chủ đề và độ khó bài tập.

Ưu tiên pipeline nghiên cứu offline, đánh giá tái lập và demo từ model/dataset chuẩn bị trước. Kết quả offline không được dùng để khẳng định người học đã tiến bộ thực tế.

## Tiến độ hiện tại

Cập nhật **10/11/2026** — **Phase 3 / P06 đã hoàn tất** sau phê duyệt G2 và freeze dữ liệu; repository đã chạy được ở thư mục bất kỳ sau bàn giao.

| Hạng mục | Trạng thái |
| --- | --- |
| Môi trường và pilot | Đã kiểm chứng stack Python/BPR CPU, hoàn thành pilot 50 users; G1 cho phép thu tiếp có điều kiện |
| Dataset | Đã tích hợp bộ **1.000 users / 685.948 submission IDs**, normalize, dựng views tại cutoff và audit dữ liệu |
| Kiểm chứng G2 | Validation có **4.239 nhãn trên 255 users**, đạt các ngưỡng định lượng đề xuất; G2 đã được người dùng phê duyệt ngày 09/11/2026 |
| Khóa dữ liệu và chống leakage | Đã triển khai `freeze-data`, consumer guards và runner tách nhãn khỏi đầu vào mô hình; kiểm chứng bằng fixtures và đã freeze dataset thật |
| Mô hình và demo | Chưa train Baselines/Hybrid, chưa mở nhãn Test, chưa triển khai API/demo |

**G2 đã duyệt, Gate `PASS`, protocol chính đã khóa.** Dataset được ghim tại `data/frozen/cf1000-historical-v1/`; nhãn Test vẫn giữ kín đến G3/P10. Quyết định và bằng chứng tại [G2 đã khóa](docs/phases/PHASE-03.md#g2-approved). Kết quả kiểm chứng gần nhất: **198 tests pass** (10/11/2026, sau khi manifest dùng đường dẫn tương đối); chi tiết tại [Phase 3 — bảo trì sau bàn giao](docs/phases/PHASE-03.md#post-handoff-paths).

**Bước tiếp theo:** P07–P08: profiles, evaluator và ba Baseline, dùng feature context/guarded runner đã kiểm chứng. Phase 4 chưa bắt đầu.

## Hướng nghiên cứu

| Thành phần | Thiết kế đã thống nhất |
| --- | --- |
| Lịch sử tương tác | Thu cả **Contest + Practice**, giữ raw submissions và `participantType` |
| Temporal protocol | **Historical Temporal Split** với các mốc thời gian chung; feature và candidates chỉ dùng thông tin hợp lệ tại cutoff |
| Ground truth | Accepted đầu tiên của user–problem trên mọi loại submission phải thuộc **Practice** trong cửa sổ tương lai, và bài phải hợp lệ tại cutoff |
| Baselines | Popularity-based, Content-based và BPR-MF |
| Phương pháp đề xuất | **Difficulty-aware Hybrid** kết hợp CF, Topics và Difficulty; có ablation, không đặt điều kiện Hybrid phải thắng |
| Đánh giá | NDCG@10, Recall@10, Difficulty Gap, Challenge-Band Ratio và Ranking–Challenge Trade-off |
| Demo dự kiến | React + Vite/TypeScript gọi FastAPI cục bộ, nạp model/dataset chuẩn bị trước; live synchronization là mở rộng |

Protocol đã duyệt tại G2: Train trước **01/05/2025**, Validation **[01/05, 01/07/2025)** và Test **[01/07, 01/09/2025)**, các mốc lúc 00:00 UTC. Nhãn tương lai chỉ đi vào nhánh xây/audit nhãn và evaluator; trainer, profile builder và scorer không nhận chúng.

Thiết kế chi tiết và giới hạn dữ liệu nằm trong [Architecture](docs/ARCHITECTURE.md). Các chỉ số độ phù hợp về độ khó là **proxy**, không chứng minh xác suất giải đúng đã hiệu chuẩn hoặc Actual Learning Improvement.

## Bắt đầu trên máy cục bộ

Môi trường đã kiểm chứng: **Windows, CPython 3.10.11 x64, uv 0.12.20**. Dependencies được khóa trong `uv.lock`; BPR dùng `implicit` CPU.

Từ thư mục gốc repository, khi đã có Python và `uv`:

```powershell
# Tạo/cập nhật môi trường theo lockfile; có thể cần Internet
uv sync --locked --no-managed-python

# Chạy tests và xem các lệnh hiện có
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pers.cli --help
```

Các tests dùng fixtures tổng hợp, không cần crawl Codeforces hoặc có bộ dữ liệu nghiên cứu cục bộ. Hiện chưa có lệnh khởi chạy demo; môi trường frontend và bản cài wheel độc lập chưa được kiểm chứng.

**Dữ liệu nghiên cứu không đi kèm clone.** Nhận gói bàn giao (ví dụ `pers-g2-d98ce36-v1.zip`), chạy `verify_handoff.py` trong gói, rồi chép `data/`, `artifacts/runs/`, `artifacts/reviews/` từ `workspace/` vào gốc repository. Repository có thể nằm ở thư mục bất kỳ: manifest mới ghi đường dẫn tương đối như `data/...`, `configs/...`; manifest cũ ghi đường dẫn tuyệt đối của máy khác được quy về gốc checkout hiện tại khi đọc, checksum vẫn được kiểm như cũ. Mục runtime "exact-root-only" trong `HANDOFF.md` của gói không còn áp dụng từ commit bổ sung tính năng này. Sau khi chép, kiểm tra bằng `.\.venv\Scripts\python.exe -m pers.cli check-run-inputs --config configs/g2/validation_run.yaml` (mong đợi 1.000 users, context `ef434367…`).

Các config YAML được ghim checksum dưới dạng CRLF; `.gitattributes` giữ `eol=crlf` cho `configs/**/*.yaml`. Không lưu lại các file này bằng editor đổi xuống dòng sang LF. File ZIP bàn giao ở gốc repository được `.gitignore` bỏ qua để tránh commit dữ liệu riêng tư.

## Các lệnh pipeline đã triển khai

| Lệnh sau `python -m pers.cli` | Mục đích |
| --- | --- |
| `check-environment --output <file.json>` | Kiểm tra stack bằng fixture tổng hợp, không gọi Codeforces |
| `collect --config <file.yaml>` | Thu raw qua Codeforces API theo ngân sách/checkpoint đã duyệt; đây là lệnh cần mạng |
| `prepare --config <file.yaml>` | Normalize dữ liệu raw thành snapshot có provenance |
| `prepare --as-of --config <file.yaml>` | Dựng lịch sử và metadata hợp lệ tại cutoff |
| `audit-practice --config <file.yaml>` | Audit candidates và nhãn phát triển/Validation theo config |
| `pilot --config <file.yaml>` | EDA offline và chuẩn bị gói review |
| `freeze-data --config <protocol.yaml> --inputs <recipe.yaml>` | Ghim dữ liệu/protocol sau phê duyệt Gate/G2; từ chối khi chưa đủ điều kiện |
| `check-run-inputs --config <file.yaml>` | Kiểm tra feature context Validation; không nạp nhãn hoặc chạy mô hình |

Chọn config theo [chỉ mục configs](configs/README.md). Các recipes đã công bố ghim output IDs và không ghi đè kết quả cũ; tái chạy cần config/run ID mới. Config trong `configs/archive/` chỉ dùng tra cứu/khôi phục lịch sử, CLI không cho chạy trực tiếp. Config Validation đã ghim frozen manifest được duyệt; `check-run-inputs` đã chạy thành công. Thay đổi protocol/review/input không khớp vẫn bị chặn; chưa có lệnh train mô hình hoặc mở Test.

## Tài liệu nên đọc

| Nhu cầu | Tài liệu |
| --- | --- |
| Nắm hướng làm và hiện trạng | [PROJECT_SUMMARY](docs/PROJECT_SUMMARY.md) |
| Hiểu mục tiêu, phạm vi MVP và nghiệm thu | [PRD](docs/PRD.md) |
| Hiểu dữ liệu, temporal protocol, mô hình và evaluation | [ARCHITECTURE](docs/ARCHITECTURE.md) |
| Theo dõi tiến độ, phụ thuộc và G1–G4 | [PLAN](docs/PLAN.md), [checklist từng Phase](docs/PLAN.md#phase-index) |
| Tiếp tục công việc hiện tại | [Phase 4 / P07–P08](docs/phases/PHASE-04.md) |
| Đọc Related Work và nguồn tham khảo | [REFERENCES](docs/REFERENCES.md) |
| Tìm config, dữ liệu hoặc bằng chứng chạy | [configs](configs/README.md), [data](data/README.md), [artifacts](artifacts/README.md) |
| Làm việc với agent trong repository | [AGENTS.md](AGENTS.md) |

## Cấu trúc repository

```text
configs/                 # Protocol, recipes hiện hành, templates và archive
docs/                    # PRD, Architecture, References, PLAN và bản tóm tắt
  phases/                # Checklist 8 Phase, P01–P13 và bằng chứng bàn giao
src/pers/
  core/                  # Contracts, config và guarded Validation dispatch
  data/                  # Thu thập, normalize, as-of, freeze và feature inputs
  recommendation/        # Candidate policy; scoring/service triển khai ở Phase sau
  evaluation/            # Nhãn, EDA/Gate review và evaluator-only inputs
  cli.py                 # Điểm vào CLI
  environment.py         # Kiểm tra stack bằng fixture
tests/                   # Fixtures chung và tests theo core/data/evaluation/integration
data/                    # Dataset cục bộ; xem data/README.md
artifacts/               # Run outputs, review và bằng chứng kiểm chứng cục bộ
AGENTS.md                # Quy tắc triển khai và ràng buộc nghiên cứu
pyproject.toml           # Package, dependencies và cấu hình pytest
uv.lock                  # Dependency lockfile
```

## Dữ liệu và tái lập

Raw, handle mappings, ZIP, Parquet, model và run outputs không được đưa vào Git theo mặc định; trong `data/` và `artifacts/` chỉ README được theo dõi. **Clone repository không kèm dataset nghiên cứu.** Các đường dẫn dataset/run trong tài liệu mô tả dữ liệu cục bộ của dự án.

Giữ nguyên bytes/checksums của snapshot và artifact đã công bố. Dữ liệu/bằng chứng lịch sử được lưu trong archive có mapping khôi phục; khi tái lập run cũ cần đúng source version, config và layout đã ghim. Tra [data index](data/README.md) và [artifact index](artifacts/README.md) thay vì sửa manifest lịch sử cho khớp checkout mới.

Chi tiết tham số, kết quả và nhật ký bàn giao được giữ tại các file Phase/artifacts tương ứng.
