# Programming Exercise Recommendation System

[Tóm tắt đồ án](docs/project_summary.md)

Đồ án môn **Hệ khuyến nghị**, đề xuất tối đa **10 bài Codeforces chưa Accepted** theo lịch sử đã biết của user. Hệ thống kết hợp tín hiệu cộng tác, chủ đề và độ khó để cân bằng **Solvability** và **Appropriate Challenge**.

Ưu tiên hiện tại là pipeline offline, thực nghiệm và khả năng tái lập. Proficiency và độ phù hợp về độ khó là các proxy; kết quả offline không chứng minh xác suất giải đúng đã hiệu chuẩn hoặc tiến bộ học tập thực tế.

## Mở demo trên Windows

Nhấp đúp vào [demo.cmd](demo.cmd) ở thư mục gốc của repo. Launcher mở [demo trên máy này](http://127.0.0.1:8000/) khi máy chủ đã sẵn sàng. Nếu demo đang chạy, launcher mở lại trang. Để dừng demo, nhấn `Ctrl+C` trong cửa sổ đã khởi động máy chủ.

Lần đầu, launcher tự chuẩn bị phần còn thiếu. Nếu chưa có môi trường Python hoặc bản build giao diện, cần `uv` với Python theo `.python-version` hoặc Node.js từ 22.12 có npm tương ứng. Cài dependency có thể cần Internet. Nếu chưa có bundle `cf5000-demo-v1`, launcher đóng gói từ các file dữ liệu và model cục bộ được ghim trong [cấu hình demo](configs/demo/cf5000-demo-v1.yaml). Khi môi trường, bundle và bản build đã sẵn sàng, các lần mở sau chạy được offline.

## Trạng thái hiện tại

Cập nhật **29/12/2026**. Thực nghiệm chính đã hoàn tất: G3 đã khóa và **Temporal Test đã chạy** trên cả hai bộ; demo đã có. Việc còn lại là P13 (báo cáo, slide, hướng dẫn chạy) và review G4.

| Phạm vi | Đã hoàn tất | Còn lại / giới hạn |
| --- | --- | --- |
| Bộ 1.000 user | 685.948 submission IDs; G2/Gate PASS; G3 khóa; Temporal v2 và Random AC đủ Validation và Test, tám cấu hình ở Top 10/20/50 | — |
| Bộ 5.000 user | 3.368.187 submission IDs; G2/Gate PASS; G3 khóa; Temporal v2 và Random AC đủ Validation và Test, tám cấu hình ở Top 10/20/50 | — |
| Tái lập | Hai lượt Temporal Test đã chạy lại và đối chiếu | Kết quả và artifacts lớn chỉ có trên máy nghiên cứu |
| API và demo | FastAPI + React/Vite và bundle `cf5000-demo-v1` chạy được (03/12/2026) | Biên bản diễn tập offline cho G4 |
| EDA | [Notebook EDA](notebook/eda/README.md) hai bộ, 15 hình mỗi bộ | [Nhận xét](output/eda-v3/comments.md) đưa vào báo cáo |
| Bàn giao (P13) | Đang làm | Báo cáo, slide, hướng dẫn chạy, review G4 |

Hai dataset có freeze/config riêng; phê duyệt bộ 5.000 không ghi đè bộ 1.000. Tiến độ, quyết định và bằng chứng chi tiết nằm trong [PLAN](docs/PLAN.md) và các file Phase. Vì Test đã mở, mọi phân tích thêm sau đó mang tính thăm dò; phần chạy lại trên Test được ghi rõ là **hậu kiểm**.

## Nghiên cứu bổ sung: Time-aware BPR

Thực hiện sau khi Test đã mở. Time-aware BPR lấy mẫu train với trọng số `2^(−tuổi/180 ngày)` cho mỗi lần AC, nên hoạt động gần đây được học nhiều hơn. Bản kết hợp cộng thêm điểm độ khó với trọng số của CF + Difficulty đã công bố (0,889 và 0,111). Candidates, nhãn và seeds giữ nguyên; tiêu chí được chốt trước mỗi lượt.

Temporal Test, Top 10 (**hậu kiểm**, không thay kết quả chính):

| Phương pháp | NDCG@10, bộ 1.000 (328 user có nhãn) | Challenge-Band Ratio, bộ 1.000 | NDCG@10, bộ 5.000 (1.698 user có nhãn) |
| --- | ---: | ---: | ---: |
| Time-aware BPR + Difficulty | 0,0688 | 55,3% | 0,0766 |
| Time-aware BPR | 0,0634 | 33,2% | 0,0764 |
| CF + Difficulty | 0,0631 | 52,6% | 0,0620 |
| BPR-MF | 0,0586 | 28,6% | 0,0606 |
| Hybrid | 0,0609 | 52,3% | 0,0595 |

- **Time-aware BPR, bộ 5.000:** NDCG@10 hơn BPR-MF 0,0158 (CI 95% [0,0113; 0,0203]). Riêng user không nằm trong bộ 1.000 cũng hơn rõ. Trên bộ 1.000, chênh lệch so với BPR-MF chưa rõ (CI chứa 0).
- **Bản kết hợp, bộ 1.000:** so với Time-aware BPR, NDCG@10 tăng 0,0054 (CI [0,0009; 0,0100]) và Challenge-Band Ratio cao hơn rõ; đạt tiêu chí trên cả Validation và Test. So với CF + Difficulty và Hybrid trên Test, chênh lệch NDCG@10 chưa đủ kết luận.
- **Bản kết hợp, bộ 5.000:** đạt tiêu chí trên cả Validation và Test, Challenge-Band Ratio tăng từ 27,7% lên 47,2% trên Test. NDCG@10 so với Time-aware BPR tăng 4,2% trên Validation nhưng trên Test gần như bằng nhau (chênh 0,0003; CI [−0,0016; 0,0020]). Vì vậy kết luận chắc chắn là thêm Difficulty làm độ khó phù hợp hơn mà không giảm ranking đáng kể, không phải làm ranking tốt hơn.
- **Giới hạn:** bản kết hợp được chọn sau khi đã thấy số Test của hai thành phần (hậu kiểm lần hai). Challenge-Band Ratio tăng là điều dự đoán được, vì điểm độ khó dùng cùng dải với metric. Bộ 5.000 bao gồm user của bộ 1.000 nên hai cột không độc lập.
Recipes nằm trong `configs/experiments/<bộ>/temporal/<bộ>-time-bpr-v1/`.

## Kết quả Temporal Test, bộ 5.000 user

Trung bình trên 1.698 user có nhãn Solved; phương pháp ngẫu nhiên lấy trung bình 3 seed. **In đậm** là giá trị trung bình cao nhất mỗi cột, không đồng nghĩa hơn có ý nghĩa thống kê. ★ là nhánh bổ sung được đề xuất sau khi Test đã mở (**hậu kiểm**), không thay kết quả chính.

**Top 10**

| Phương pháp | Precision | Recall | NDCG | HitRate | MRR | Challenge-Band Ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,0163 | 0,0097 | 0,0192 | 0,0954 | 0,0389 | 0,1257 |
| Content | 0,0073 | 0,0031 | 0,0090 | 0,0612 | 0,0251 | **0,9813** |
| ItemKNN | 0,0462 | 0,0250 | 0,0523 | 0,1885 | 0,0881 | 0,2248 |
| ALS | 0,0462 | 0,0263 | 0,0533 | 0,2436 | 0,1026 | 0,2470 |
| BPR-MF | 0,0551 | 0,0298 | 0,0606 | 0,2578 | 0,1059 | 0,2682 |
| BPR + Topics | 0,0523 | 0,0282 | 0,0582 | 0,2513 | 0,1038 | 0,2572 |
| BPR + Difficulty | 0,0562 | 0,0295 | 0,0620 | 0,2623 | 0,1112 | 0,4703 |
| Hybrid (BPR + Topics + Difficulty) | 0,0537 | 0,0289 | 0,0595 | 0,2511 | 0,1057 | 0,4514 |
| ALS + Difficulty ★ | 0,0521 | 0,0288 | 0,0593 | 0,2680 | 0,1124 | 0,4343 |
| ALS + Topics + Difficulty ★ | 0,0492 | 0,0268 | 0,0559 | 0,2562 | 0,1071 | 0,4177 |
| Time-aware ALS ★ | 0,0534 | 0,0311 | 0,0596 | 0,2660 | 0,1082 | 0,2687 |
| Time-aware BPR ★ | 0,0671 | **0,0373** | 0,0764 | **0,2898** | **0,1346** | 0,2768 |
| Time-aware BPR + Difficulty ★ | **0,0675** | 0,0372 | **0,0766** | 0,2882 | 0,1336 | 0,4721 |

**Top 50**

| Phương pháp | Precision | Recall | NDCG | HitRate | MRR | Challenge-Band Ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,0144 | 0,0327 | 0,0242 | 0,2391 | 0,0449 | 0,1463 |
| Content | 0,0082 | 0,0147 | 0,0119 | 0,1996 | 0,0313 | **0,9544** |
| ItemKNN | 0,0371 | 0,0773 | 0,0633 | 0,3834 | 0,0968 | 0,2342 |
| ALS | 0,0399 | 0,0979 | 0,0706 | 0,4831 | 0,1138 | 0,2492 |
| BPR-MF | 0,0440 | 0,0995 | 0,0755 | 0,4961 | 0,1173 | 0,2706 |
| BPR + Topics | 0,0423 | 0,0971 | 0,0730 | 0,4833 | 0,1147 | 0,2628 |
| BPR + Difficulty | 0,0448 | 0,1029 | 0,0775 | 0,4939 | 0,1224 | 0,4301 |
| Hybrid (BPR + Topics + Difficulty) | 0,0431 | 0,0992 | 0,0745 | 0,4810 | 0,1169 | 0,4163 |
| ALS + Difficulty ★ | 0,0436 | 0,1043 | 0,0766 | 0,5039 | 0,1237 | 0,3742 |
| ALS + Topics + Difficulty ★ | 0,0422 | 0,1018 | 0,0740 | 0,4910 | 0,1183 | 0,3646 |
| Time-aware ALS ★ | 0,0464 | 0,1115 | 0,0807 | **0,5251** | 0,1205 | 0,2586 |
| Time-aware BPR ★ | **0,0519** | **0,1188** | **0,0921** | 0,5226 | **0,1457** | 0,2740 |
| Time-aware BPR + Difficulty ★ | 0,0512 | 0,1174 | 0,0918 | 0,5167 | 0,1447 | 0,4374 |

- Content có Challenge-Band Ratio cao nhất nhưng NDCG thấp nhất, nên không đọc chỉ số này tách khỏi ranking.
- **Các nhánh ALS:** so với ALS, trên 1.340 user không nằm trong bộ 1.000, NDCG@10 của ALS + Difficulty tăng 10,3% và của Time-aware ALS tăng 12,4% (CI 95% của chênh lệch [0,0023; 0,0107]). ALS + Topics + Difficulty chỉ tăng 3,2%, CI chứa 0. Cả ba đạt tiêu chí đã chốt trên Validation; chênh lệch NDCG@10 với BPR-MF hoặc BPR + Difficulty đã kiểm định đều có CI chứa 0.
- Time-aware ALS giảm confidence của AC cũ nên tổng confidence thấp hơn ALS; chưa tách được tác dụng thời gian khỏi việc giảm confidence.
- Mã và recipes của ba nhánh ALS chưa có trong Git.

## Dữ liệu và cách đánh giá

Pipeline chung: **raw JSON nén → Parquet chuẩn hóa → audit/gộp nguồn → feature views → candidates và nhãn riêng → train/ranking → evaluation**. Giữ raw Contest, Practice và các loại hoạt động khác; train cá nhân chỉ dùng hoạt động đủ điều kiện theo policy. [Data README](data/README.md) giải thích các bước và đường dẫn.

| | Temporal v2 (chính) | Random A (bổ trợ) |
| --- | --- | --- |
| Dataset đã chạy | 1.000 và 5.000 user | 1.000 và 5.000 user |
| Chia dữ liệu, bộ 1.000 (00:00 UTC) | Train trước 01/02/2025; Validation `[01/02/2025, 01/07/2025)`; Test `[01/07/2025, 01/11/2025)` | Lịch sử trước 01/07/2025, chia cặp AC theo từng user khoảng 70/15/15, split seed 42 |
| Chia dữ liệu, bộ 5.000 (00:00 UTC) | Train trước 01/12/2024; Validation `[01/12/2024, 01/07/2025)`; Test `[01/07/2025, 01/01/2026)` | Như trên |
| Nhãn chính | AC đầu tiên trên mọi hoạt động phải thuộc Practice trong cửa sổ đánh giá và bài hợp lệ tại cutoff | Cặp AC cá nhân Contest + Practice bị giữ lại; loại mọi submission của cặp holdout khỏi Train |
| Nhãn bổ sung | Practice Attempted theo policy riêng, báo tách Solved | Không dùng Attempted làm relevance thứ hai |
| Trạng thái Test | Đã đánh giá cả hai bộ | Đã đánh giá cả hai bộ |

Trainer, profile builder và scorer không nhận nhãn holdout. Kết quả chính dùng toàn bộ candidates hợp lệ. Không so điểm random với temporal như cùng task/cohort hoặc coi mức tăng là bằng chứng xử lý temporal sai.

Bốn phương pháp chính là **Popularity, Content, BPR-MF và Difficulty-aware Hybrid**; **ItemKNN** và **implicit ALS** là hai mô hình bổ trợ. Các nhánh ablation gồm CF, CF + Topics, CF + Difficulty, CF + Topics + Difficulty (BPR-MF chính là CF, nhánh đủ ba là Hybrid), tổng cộng tám cấu hình được báo cáo.

Evaluator hiện hỗ trợ **Precision@10, Recall@10, NDCG@10, Hit Rate@10, MRR@10, Difficulty Gap và Challenge-Band Ratio**; Ranking–Challenge Trade-off được đọc cùng các chỉ số ranking/challenge. HR/MRR được bổ sung ngày 21/11; các report cũ không tự có thêm metric. Macro ranking loại user không nhãn, không gán họ điểm 0. SD giữa seed không phải CI theo user.

## Đọc kết quả

| Cần xem | Đường dẫn |
| --- | --- |
| Tổng hợp hướng làm và bảng kết quả | [Tóm tắt đồ án](docs/project_summary.md) |
| Báo cáo Temporal v2 và Random AC, Validation và Test | [Output README](output/README.md) |
| Recipes theo dataset và run | [Chỉ mục thực nghiệm](configs/experiments/README.md) |
| Khóa cấu hình G3 và protocol | [Protocol](configs/protocols/README.md) |
| EDA hai bộ dữ liệu | [Notebook và hướng dẫn](notebook/eda/README.md) |

Các đường dẫn report/data trong README mô tả workspace nghiên cứu cục bộ. **Clone Git không kèm dataset, model hoặc rankings của các run** (trong `output/` chỉ có file báo cáo, bảng số liệu tổng hợp và hình EDA); các README và recipes được theo dõi trong Git để hướng dẫn.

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
.\.venv\Scripts\python.exe -m pers.cli check-run-inputs --config configs/protocols/cf1000-historical-v2/validation-run.yaml
.\.venv\Scripts\python.exe -m pers.cli check-run-inputs --config configs/protocols/cf5000-historical-v2/validation-run.yaml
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
