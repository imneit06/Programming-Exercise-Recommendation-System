# Programming Exercise Recommendation System

[Tóm tắt đồ án](docs/project_summary.md)

Đồ án môn **Hệ khuyến nghị**, đề xuất tối đa **10 bài Codeforces chưa Accepted** theo lịch sử đã biết của user. Hệ thống kết hợp tín hiệu cộng tác, chủ đề và độ khó để cân bằng **Solvability** và **Appropriate Challenge**.

Ưu tiên hiện tại là pipeline offline, thực nghiệm và khả năng tái lập. Proficiency và độ phù hợp về độ khó là các proxy; kết quả offline không chứng minh xác suất giải đúng đã hiệu chuẩn hoặc tiến bộ học tập thực tế.

## Mở demo trên Windows

Nhấp đúp vào [demo.cmd](demo.cmd) ở thư mục gốc của repo. Launcher mở [demo trên máy này](http://127.0.0.1:8000/) khi máy chủ đã sẵn sàng. Nếu demo đang chạy, launcher mở lại trang. Để dừng demo, nhấn `Ctrl+C` trong cửa sổ đã khởi động máy chủ.

Lần đầu, launcher tự chuẩn bị phần còn thiếu. Nếu chưa có môi trường Python hoặc bản build giao diện, cần `uv` với Python theo `.python-version` hoặc Node.js từ 22.12 có npm tương ứng. Cài dependency có thể cần Internet. Nếu chưa có bundle `cf5000-demo-v1`, launcher đóng gói từ các file dữ liệu và model cục bộ được ghim trong [cấu hình demo](configs/demo/cf5000-demo-v1.yaml). Khi môi trường, bundle và bản build đã sẵn sàng, các lần mở sau chạy được offline.

## Trạng thái hiện tại

Cập nhật **22/11/2026**. P07–P08 đã hoàn tất; đang thực hiện P09. G3 chưa hoàn tất, **Test temporal chưa mở**.

| Phạm vi | Đã hoàn tất | Còn lại / giới hạn |
| --- | --- | --- |
| Bộ 1.000 user | 685.948 submission IDs; G2/Gate PASS; freeze `cf1000-historical-v1`; Baselines, BPR grid, Proficiency/band, Hybrid và ablation | Khóa cấu hình cuối, warm/fallback và analysis plan ở G3 |
| Bộ 5.000 user, temporal | Gộp bộ cũ và 4.000 user mới: 3.368.187 submission IDs; G2/Gate PASS; freeze `cf5000-historical-v1`; Popularity, Content, BPR ba seed và phân tích cohort | Chưa hoàn tất Hybrid/ablation temporal và G3 trên bộ mở rộng |
| Bốn phương pháp, full metrics — 1.000 user | Đã train/score mới và đánh giá Solved/Attempted ngày 21/11 | Cấu hình đại diện Validation, chưa phải lựa chọn cuối trên Test |
| Random A — 1.000 user | Đã chạy Validation và random Test, bốn phương pháp, model seeds 0/1/2 | Thí nghiệm bổ trợ với nhãn AC Contest + Practice; không thay temporal |
| Random A — 5.000 user | Đã chạy bốn phương pháp trên Validation, 4.856user/155.843nhãn; BPR Recall@10=16,95%, NDCG@10=0,2496 | Random Test chưa đánh giá; không thay G3 hoặc mở Test temporal |
| API và demo | FastAPI + React/Vite và bundle offline đã chạy từ 03/12/2026 | Biên bản diễn tập offline cho G4 |

Hai dataset có freeze/config riêng; phê duyệt bộ 5.000 không ghi đè bộ 1.000. Tiến độ, quyết định và bằng chứng chi tiết nằm trong [PLAN](docs/PLAN.md) và [Phase 5](docs/superpowers/plans/phases/phase05-hybrid-and-ablation.md).

## Dữ liệu và cách đánh giá

Pipeline chung: **raw JSON nén → Parquet chuẩn hóa → audit/gộp nguồn → feature views → candidates và nhãn riêng → train/ranking → evaluation**. Giữ raw Contest, Practice và các loại hoạt động khác; train cá nhân chỉ dùng hoạt động đủ điều kiện theo policy. [Data README](data/README.md) giải thích các bước và đường dẫn.

| | Temporal chính | Random A bổ trợ |
| --- | --- | --- |
| Dataset đã chạy | 1.000 và 5.000 user | 1.000 và 5.000 user (bộ5.000 mới Validation) |
| Chia dữ liệu | Train trước 01/05/2025; Validation `[01/05,01/07)`; Test `[01/07,01/09)` — 00:00 UTC | Lịch sử trước 01/07/2025, chia cặp AC theo từng user khoảng 70/15/15, split seed 42 |
| Nhãn chính | AC đầu tiên trên mọi hoạt động phải thuộc Practice trong cửa sổ đánh giá và bài hợp lệ tại cutoff | Cặp AC cá nhân Contest + Practice bị giữ lại; loại mọi submission của cặp holdout khỏi Train |
| Nhãn bổ sung | Practice Attempted theo policy riêng, báo tách Solved | Không dùng Attempted làm relevance thứ hai |
| Trạng thái Test | Chưa mở | Bộ1.000 đã đánh giá sau refit Train + Validation; bộ5.000 chưa đánh giá Test |

Trainer, profile builder và scorer không nhận nhãn holdout. Kết quả chính dùng toàn bộ candidates hợp lệ. Không so điểm random với temporal như cùng task/cohort hoặc coi mức tăng là bằng chứng xử lý temporal sai.

Bốn phương pháp là **Popularity, Content, BPR-MF và Difficulty-aware Hybrid**. Các nhánh ablation gồm CF, CF + Topics, CF + Difficulty, CF + Topics + Difficulty; BPR-MF chính là CF.

Evaluator hiện hỗ trợ **Precision@10, Recall@10, NDCG@10, Hit Rate@10, MRR@10, Difficulty Gap và Challenge-Band Ratio**; Ranking–Challenge Trade-off được đọc cùng các chỉ số ranking/challenge. HR/MRR được bổ sung ngày 21/11; các report cũ không tự có thêm metric. Macro ranking loại user không nhãn, không gán họ điểm 0. SD giữa seed không phải CI theo user.

## Đọc kết quả

| Cần xem | Đường dẫn |
| --- | --- |
| ItemKNN và implicit ALS, bộ 1.000 temporal/random | [Recipe bổ trợ mới — chưa chạy thật](configs/experiments/cf1000/temporal/cf1000-itemknn-als-v1/README.md) |
| Bốn phương pháp temporal, full metrics bộ 1.000 | [Recipe và kết quả](configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/README.md) |
| Random A, Validation và random Test | [Recipe và kết quả](configs/experiments/cf1000/random-ac/cf1000-random-ac-v1/README.md) |
| Random A bộ5.000, chỉ Validation | [Recipe và kết quả](configs/experiments/cf5000/random-ac/cf5000-random-ac-v1/README.md) |
| Popularity/Content và BPR bộ 5.000 | [Chỉ mục thực nghiệm](configs/experiments/README.md) |
| Baselines, grids, ablation và audit lịch sử | [Output README](output/README.md) |

Các đường dẫn report/data trong README mô tả workspace nghiên cứu cục bộ. **Clone Git không kèm dataset, model hoặc run outputs**; các README và recipes được theo dõi trong Git để hướng dẫn.

## Bắt đầu trên máy cục bộ

Môi trường đã kiểm chứng: Windows, CPython 3.10.11 x64, `uv` 0.12.20; dependencies khóa trong `uv.lock`, BPR dùng `implicit` CPU. Chạy PowerShell từ gốc repo:

```powershell
uv sync --locked --no-managed-python
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pers.cli --help
```

`uv sync` có thể cần Internet. Tests dùng fixture tổng hợp, không cần dữ liệu nghiên cứu hoặc crawl Codeforces.

Nếu đã nhận đúng dữ liệu và bằng chứng được ghim, kiểm tra đầu vào Validation bằng một trong hai config tương ứng:

```powershell
.\.venv\Scripts\python.exe -m pers.cli check-run-inputs --config configs/protocols/cf1000-historical-v1/validation-run.yaml
.\.venv\Scripts\python.exe -m pers.cli check-run-inputs --config configs/protocols/cf5000-historical-v1/validation-run.yaml
```

Đây là kiểm tra context feature, không train hoặc nạp nhãn. Checkout mới cần được bàn giao các nguồn, reviews và artifacts mà freeze tham chiếu; riêng `frozen/` chỉ có metadata/checksums. Một số gói bàn giao/lưu trữ cũ đã được dọn theo xác nhận, không mặc định chúng còn trên máy. Xem [data](data/README.md) và [artifacts](artifacts/README.md) trước khi khôi phục.

Các lệnh crawl, prepare, train và evaluate dữ liệu thật theo [quy định lệnh nặng](.claude/rules/heavy-commands.md) của workspace. Recipes đã hoàn tất có ID cố định: **không chạy lại vào output hiện có**. Không sửa YAML hoặc manifest đã ghim để vượt kiểm tra; một lượt mới cần config/run ID mới trong phạm vi được duyệt. Giữ nguyên bytes xuống dòng của config: mặc định CRLF, các recipe đã công bố với LF/CRLF gốc có ngoại lệ `-text` trong `.gitattributes` để clone/checkout không làm lệch checksum.

## Cấu trúc và tài liệu

```text
configs/       # Protocol, recipes theo dataset/run, templates và archive
src/pers/      # Data, profiles, models, recommendation, evaluation và runners
tests/         # Fixture tests theo core/data/evaluation/integration
docs/          # Yêu cầu, kiến trúc, kế hoạch và bằng chứng theo Phase
data/          # Raw/processed/splits/frozen/benchmarks cục bộ
artifacts/     # Reviews, audit scripts, provenance và bằng chứng bảo trì
output/        # Gói kết quả temporal, random và chuẩn bị dữ liệu
```

| Tài liệu | Vai trò |
| --- | --- |
| [PRD](docs/PRD.md) | Mục tiêu, phạm vi MVP và nghiệm thu |
| [Architecture](docs/ARCHITECTURE.md) | Thiết kế dữ liệu, mô hình và evaluation |
| [PLAN](docs/PLAN.md), [8 Phase](docs/PLAN.md#phase-index) | P01–P13, G1–G4, tiến độ và bằng chứng |
| [References](docs/REFERENCES.md) | Nguồn tham khảo và giới hạn nhận định |
| [Configs](configs/README.md) | Chọn đúng recipe/dataset và tra lệnh |
| [AGENTS.md](AGENTS.md) | Ràng buộc nghiên cứu và quy trình làm việc |

Raw, handle mappings, Parquet, factors và outputs lớn không được đưa vào Git theo mặc định. Giữ nguyên bytes của snapshot/run đã công bố; layout mới được xử lý bằng registry đường dẫn, không sửa lịch sử manifest.
