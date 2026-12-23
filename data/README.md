# Dữ liệu nghiên cứu cục bộ

[← Repository](../README.md) · [Recipes dữ liệu](../configs/README.md) · [Kết quả](../output/README.md)

Cập nhật **23/12/2026**. Hai bộ temporal đã được phê duyệt G2/Gate PASS và freeze riêng; G3 đã khóa và Temporal Test đã chạy theo khóa đó. Raw, Parquet, aliases và các generated artifacts không đi kèm Git; chỉ README này được theo dõi trong `data/`.

## Hai dataset hiện có

| | Bộ 1.000 | Bộ 5.000 |
| --- | --- | --- |
| User trong cohort | 1.000 | 5.000 = 1.000 gốc + 4.000 bổ sung |
| Submission IDs duy nhất | 685.948 | 3.368.187 sau union 9 nguồn |
| Normalized snapshot | `processed/cf1000/normalized-v1/` | `processed/cf5000/normalized-v1/` |
| Frozen metadata | `frozen/cf1000-historical-v1/`, `frozen/cf1000-historical-v2/` | `frozen/cf5000-historical-v1/`, `frozen/cf5000-historical-v2/` |
| Solved Validation v1 | 4.239 nhãn / 255 user | 24.602 nhãn / 1.312 user |
| Attempted Validation v1 | 4.531 nhãn / 267 user | 26.306 nhãn / 1.370 user |

Số observations/version không phải số submission duy nhất: một submission có thể được quan sát nhiều lần, có provenance khác nhau hoặc liên quan nhiều thành viên đội. Snapshot gộp có kind `merged_normalized_observations_not_as_of`; **normalized không phải đầu vào trực tiếp cho trainer**.

Protocol v1 của hai bộ cùng các mốc UTC: Train trước **01/05/2025**, Validation **[01/05,01/07/2025)**, Test **[01/07,01/09/2025)**. Protocol v2 đổi cửa sổ: bộ 1.000 Train trước 01/02/2025, Validation [01/02,01/07/2025), Test [01/07,01/11/2025); bộ 5.000 Train trước 01/12/2024, Validation [01/12/2024,01/07/2025), Test [01/07/2025,01/01/2026). Views tại cutoff Test chỉ là lịch sử trước 01/07, không chứa nhãn Test. G3 đã khóa estimator/band/cấu hình cho từng bộ trước khi mở Test; kết quả và đường dẫn tái lập ở [Tóm tắt dự án](../docs/project_summary.md) và [Kết quả](../output/README.md). Các view và bảng đường dẫn bên dưới là của protocol v1; view của v2 theo `configs/protocols/*-historical-v2/`.

## Các bước tiền xử lý hiện tại

1. **Kiểm tra raw/provenance:** xác minh manifests, checksums, responses và lịch sử thu thập; giữ raw Contest, Practice, team và các loại hoạt động khác.
2. **Chuẩn hóa:** tạo internal user IDs/problem IDs, thời gian UTC, submission versions/observations, problem/contest metadata và rating history trong Parquet. Thiếu dữ liệu được báo bằng cờ/số đếm; không tự điền rating hoặc suy rằng thiếu lịch sử là chưa giải bài.
3. **Audit/gộp nguồn:** bộ 5.000 dùng normalized bộ cũ và tám batch mới. Loại dòng trùng hoàn toàn, giữ versions/observations và shared team submissions; audit mapping, nguồn, identity và tính đầy đủ quan sát được.
4. **Dựng feature views:** giới hạn lịch sử trước cutoff và metadata lịch sử đã ghim; gộp các lần quan sát cùng submission theo policy. Train cá nhân chỉ dùng Contest + Practice đủ điều kiện, không dùng team/ghost. Bằng chứng AC ngoài train vẫn được giữ cho việc xác định bài đã giải.
5. **Tách candidates/labels:** candidates dùng lịch sử được phép biết, Practice Availability và rating hợp lệ. Nhãn tương lai chỉ đi vào nhánh xây/audit nhãn và evaluator; không truyền cho trainer/profile/scorer hoặc dùng để lọc BPR negatives.
6. **Audit và freeze:** lưu counts, limitations, cutoffs, configs, nguồn/checksums và review bindings trước thực nghiệm chính. G2 không thay cho khóa mô hình/analysis plan ở G3.
7. **Tạo model inputs từ features đã ghim:** BPR dùng distinct eligible AC user–problem pairs dạng nhị phân; profile dùng lịch sử Train và cấu hình từng run. Các lần nộp sai không tự trở thành BPR negative labels. Không áp dụng mặc định một cửa sổ chỉ giữ vài năm gần nhất.

Rating/tags lịch sử lấy từ snapshot đã ghim, không mặc định dùng snapshot hiện tại để tái dựng quá khứ. Verdict/participant proxy và giới hạn thu thập được ghi trong audit; không coi dữ liệu quan sát được là toàn bộ lịch sử nền tảng đã được chứng minh.

## Tra đúng đường dẫn

Các đường dẫn trong bảng tính từ `data/`:

| Đường dẫn | Vai trò |
| --- | --- |
| `raw/cf1000-handoff-v1/` | Raw bộ 1.000 và provenance gốc |
| `raw/cf5000-expansion-v1/` | Tám batch raw bổ sung, responses/checkpoints/manifests/logs |
| `processed/cf1000/normalized-v1/` | Toàn bộ lịch sử quan sát đã chuẩn hóa của 1.000 user, dùng cho EDA tổng quan |
| `processed/cf5000/normalized-v1/` | Toàn bộ lịch sử quan sát đã chuẩn hóa của 5.000 user, sau khi gộp 9 nguồn |
| `processed/cf5000/normalized-batches-v1/b01/` … `b08/` | Tám batch đã chuẩn hóa, giữ để truy nguồn bộ 5.000 |
| `splits/cf1000/temporal/as-of-2025-02-01/` | Train Temporal v2 bộ 1.000 |
| `splits/cf1000/temporal/as-of-2025-03-01/` | View khảo sát cửa sổ tháng 3 của bộ 1.000 |
| `splits/cf1000/temporal/as-of-2025-05-01/` | Train Temporal v1 bộ 1.000 |
| `splits/cf1000/temporal/as-of-2025-07-01/` | Lịch sử trước cutoff Test của bộ 1.000 |
| `splits/cf5000/temporal/as-of-2024-12-01/` | Train Temporal v2 bộ 5.000 |
| `splits/cf5000/temporal/as-of-2025-05-01/` | Train Temporal v1 bộ 5.000 |
| `splits/cf5000/temporal/as-of-2025-07-01/` | Lịch sử trước cutoff Test của bộ 5.000 |
| `frozen/cf1000-historical-v1/`, `frozen/cf1000-historical-v2/`, `frozen/cf5000-historical-v1/`, `frozen/cf5000-historical-v2/` | Metadata, checksum, config và review của từng freeze |
| `benchmarks/random/cf1000-ac-pair-v1/` | Random assignments, catalog, masked feature views và nhãn riêng |
| `benchmarks/random/cf5000-ac-pair-v1/` | Bộ chia random5.000 đã complete; đã đánh giá Validation và random Test |
| `collection-plans/`, `protocol-drafts/` | Private cohort plans và nguồn policy/cohort đã ghim |
| `archive/` | Dữ liệu lịch sử được lưu riêng theo các đợt dọn |

`processed/` nhóm dữ liệu chuẩn hóa theo bộ user. `splits/` nhóm view Temporal theo bộ user và ngày cutoff UTC. Khi đọc recipe hoặc manifest đã công bố, pipeline phân giải đường dẫn cũ qua [registry vị trí artifact](../configs/artifact-relocations.json). Các ID và checksum đã công bố tiếp tục nhận diện cùng artifact.

Candidates/nhãn temporal bộ 1.000 nằm tại `artifacts/runs/p06-g2-validation-practice-v1/`; bộ 5.000 nằm tại `output/preparation/cf5000/p06-cf5000-validation-v1/`. Giữ các nguồn này vì freeze/runner còn tham chiếu.

## Nhánh random A bổ trợ

[Recipe random](../configs/experiments/cf1000/random-ac/cf1000-random-ac-v1/README.md) đã chạy hoàn tất trên bộ 1.000 ngày 21/11/2026. Chỉ dùng lịch sử trước 01/07/2025, giữ catalog temporal tại 01/05/2025, chia cặp AC cá nhân Contest + Practice theo từng user khoảng 70/15/15, split seed 42.

Mọi submission của một cặp holdout đều bị loại khỏi feature view. Failed-only pairs và các cặp ngoài catalog được giữ làm ngữ cảnh Train. Validation dùng Train; random Test refit Train + Validation với cùng cấu hình cố định. Có 967 user mang nhãn Validation và 982 user mang nhãn random Test. Đây là masked-pair completion, không phải first-AC Practice tương lai; random Test không mở hoặc thay Test temporal.

[Bộ chia random5.000](../configs/experiments/cf5000/random-ac/cf5000-random-ac-v1/README.md) đã prepare/run Validation complete, tiếp nhận22/11/2026, cùng seed/cutoff/catalog và cấu hình random1.000. Train723.246/Validation155.843/Test154.238cặp được chia; 4.856user có nhãn Validation,144không nhãn. Đã đánh giá Validation và random Test (kết quả tại [Tóm tắt dự án](../docs/project_summary.md)). Các con số dung lượng phía dưới là số đo21/11 trước khi thêm bộ chia random5.000, không phải tổng hiện tại của toàn bộ `data/`.

## Dung lượng tham khảo

Đo metadata kích thước file tại workspace ngày **21/11/2026**, không phải kích thước gói tải xuống hay RAM cần để chạy. MiB/GiB dùng đơn vị nhị phân.

| Phần | Dung lượng |
| --- | ---: |
| Raw bộ 1.000 | 87,80 MiB |
| Normalized bộ 1.000 | 327,53 MiB |
| Hai temporal views + frozen metadata bộ 1.000 | 87,58 MiB |
| Bộ chia random 1.000 | 95,66 MiB |
| Raw của cả 5.000 | 550,15 MiB |
| Normalized 9 nguồn của cả 5.000 | 1,55 GiB |
| Snapshot gộp 5.000 | 1,64 GiB |
| Hai temporal views + frozen metadata bộ 5.000 | 435,70 MiB |

Các phần chính của bộ 5.000 cộng lại khoảng **4,16 GiB**; con số gồm các bước lưu trung gian, đã tính nguồn 1.000 nên không cộng lại các dòng bộ 1.000. Chưa tính models, run outputs, archives và dữ liệu tạm khi xử lý. Không dùng kích thước đĩa để suy lượng RAM.

## Tái lập và lưu giữ

`frozen/` không chứa bản sao toàn bộ dataset. Bàn giao cần giữ các nguồn mà manifest tham chiếu, cùng reviews và artifacts cần thiết. Recipes hoàn tất có ID cố định; không chạy lại để ghi đè output hoặc tự xóa partial run.

[Registry đường dẫn raw](../configs/path-relocations.json) ghi vị trí raw bộ 1.000. [Registry vị trí artifact](../configs/artifact-relocations.json) ghi vị trí của các snapshot chuẩn hóa, view Temporal và run đã di chuyển. Khi bàn giao để tái lập, dùng code kèm các registry này. Code lịch sử có thể cần layout tương ứng trong workspace tái lập riêng.

Theo xác nhận ngày 15/11, ZIP bàn giao gốc và bảy Parquet export lịch sử trùng đã bị xóa; không cam kết khôi phục đầy đủ packet đó. Raw, normalized, views và freeze đang dùng vẫn được giữ. Lịch sử dọn/khôi phục tra tại [artifacts](../artifacts/README.md); không coi tất cả archive là nguồn có thể xóa.
