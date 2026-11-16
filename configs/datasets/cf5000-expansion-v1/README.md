# Chuẩn hóa raw mở rộng — bước 1

[← Cấu hình](../../README.md) · [Dữ liệu](../../../data/README.md) · [Phase 3](../../../docs/phases/PHASE-03.md#cf5000-normalization)

Tám config `b01.yaml`–`b08.yaml` trỏ chính xác đến tám manifest complete được queue summary cuối công bố. Mỗi config tạo một snapshot riêng cho 500 handle mới. Dùng lại snapshot `p06-external1000-normalized-v1` của bộ 1.000 cũ; chưa gộp thành dataset 5.000 user hoặc thay frozen bundle.

Recipes giữ evidence policy và ba metadata snapshots từ config normalize bộ cũ, reference cutoff 01/07/2025. Đây là chuẩn hóa toàn bộ observations, **không phải view tại cutoff**. Không cấp trực tiếp các Parquet này cho trainer/profile/scorer. Không xây hoặc đọc nhãn Test.

**Đã hoàn tất và tiếp nhận ngày 15/11/2026:** cả tám batch có manifest complete, mỗi batch 500 user và đủ sáu bảng Parquet/quality/manifest. Không chạy lại vòng lặp dưới đây vì output đã tồn tại. Bước tiếp theo là audit/gộp, không train trực tiếp trên các bảng này. Số đếm và phạm vi kiểm tra tại [Phase 3](../../../docs/phases/PHASE-03.md#cf5000-normalization).

## Chạy từ gốc repository bằng PowerShell

Đây là lệnh dữ liệu thật, người dùng chạy theo [quy định lệnh nặng](../../../.claude/rules/heavy-commands.md). Agent chỉ chạy fixture tests và kiểm tra config/CLI.

```powershell
$batchConfigs = @(Get-ChildItem -LiteralPath 'configs/datasets/cf5000-expansion-v1' -File -Filter 'b??.yaml' | Sort-Object Name)
if ($batchConfigs.Count -ne 8) { throw 'Expected exactly 8 batch configs' }
foreach ($batchConfig in $batchConfigs) {
    Write-Host "Normalizing $($batchConfig.Name)"
    & .\.venv\Scripts\python.exe -B -m pers.cli prepare --config $batchConfig.FullName
    if ($LASTEXITCODE -ne 0) { throw "Normalization failed: $($batchConfig.Name). Stop and inspect the error." }
}
```

Chạy tuần tự để giới hạn RAM/đĩa. Chưa có số đo runtime hoặc dung lượng cho tám batch; normalizer dùng DuckDB tối đa 512 MB/2 threads, ngoài RAM Python và file JSONL tạm trên ổ TEMP. Chuẩn bị đủ dung lượng cho cả staging và Parquet mới. Console báo tên batch trước khi chạy; trong một batch có thể im lặng cho đến khi chuẩn hóa xong.

## Kết quả mong đợi

- Tám thư mục `data/processed/p06-cf5000-b01-normalized-v1/` đến `p06-cf5000-b08-normalized-v1/`.
- Mỗi thư mục có sáu bảng Parquet, `quality.json` và `manifest.json` với `status: complete`, `artifact_kind: normalized_observations_not_as_of`. Manifest được ghi cuối; chỉ thư mục có manifest hoàn chỉnh mới được tiếp nhận.
- Console in `Normalized snapshot: ...; research Gate remains PENDING` cho từng batch. Không có kết quả mô hình hoặc Gate PASS mới.

Normalizer xác minh compressed/body checksums từng raw response, đối chiếu submission IDs toàn batch và từng handle với manifest, giữ versions/observations và bằng chứng nguồn. Việc này chưa thay thế audit danh tính/case/alias giữa chín nguồn, thay đổi verdict, tính đủ lịch sử và temporal feasibility.

Không chạy lại trên output đã tồn tại. Nếu bị ngắt, giữ output dở và báo batch/lỗi để xử lý có kiểm chứng; không xóa hoặc ghi đè snapshot để tiếp tục mù. Nếu một số batch đã complete, chỉ chạy những config còn lại sau khi kiểm tra trạng thái, không chạy lại cả vòng lặp.

Sau khi hoàn tất: tiếp nhận quality/manifests, chuẩn bị audit/gộp có provenance giữa snapshot cũ và tám snapshot mới, rồi dựng/audit Train và Validation theo protocol được review. Không chọn lại cohort/cutoff bằng nhãn Test; tham số của bộ 1.000 không tự trở thành cấu hình đã duyệt cho bộ mở rộng.

<a id="cf5000-merge"></a>

## Bước 2 — audit và gộp chín snapshot

Đã chuẩn bị [merge.yaml](merge.yaml): ghim manifest/checksum của bộ 1.000 và tám batch mới, tổng cohort kỳ vọng 5.000 handle. Chạy từ gốc repository:

```powershell
.\.venv\Scripts\python.exe -B -m pers.data.merge --config configs/datasets/cf5000-expansion-v1/merge.yaml
```

Đây là [lệnh nặng người dùng chạy](../../../.claude/rules/heavy-commands.md); agent chưa chạy trên dữ liệu thật. Bản hiện tại dùng DuckDB tối đa 512 MB, **1 thread**, tắt giữ insertion order. Mỗi bảng được hash-partition một lượt sang tối đa 32 bucket Parquet tạm, rồi `DISTINCT` đầy đủ từng bucket và ghép lại; hash collision không làm mất dòng vì vẫn so toàn bộ cột, gồm null/list. Giới hạn RAM Python/raw manifests nằm ngoài DuckDB. Cần chỗ cho database/spill, một bảng bucket tạm, expected-history JSONL và Parquet mới trên ổ TEMP/repository; chưa đo runtime/peak disk thực tế. Có tiến độ từng nguồn, bảng và mỗi 8 bucket; không gọi mạng.

**Khắc phục lần chạy OOM:** lần đầu đã xác minh 9/9 nguồn, sau union `user_aliases` thì `DISTINCT` toàn bảng lớn hết giới hạn ~488 MiB. Bản sửa thay cách tổ chức I/O, không đổi cohort/ground truth/equality và không nâng giới hạn RAM. Tài liệu DuckDB 1.5: [OOM](https://duckdb.org/docs/1.5/guides/troubleshooting/oom_errors), [partitioned writes](https://duckdb.org/docs/1.5/data/partitioning/partitioned_writes). Fixture 120.000 dòng rộng/list dưới 64 MB đã qua cách mới; điều đó không thay cho kiểm chứng toàn bộ dữ liệu thật. Hai phép EXCEPT kiểm lịch sử cũng chạy tuần tự để giảm số blocking operators cùng lúc. Cần chạy lại và kiểm tra kết quả thực tế; không bảo đảm mọi dữ liệu/bucket hoặc truy vấn audit đều vừa RAM chỉ từ fixture.

Kiểm tra chính: checksum/schema/policy nguồn; raw cohort complete; mapping handle→internal ID/casefold; mỗi cặp user–submission đúng nguồn phải khớp `raw.users[*].observed_ids`; liên kết observation/version, version ID và immutable problem/event identity; shared individual submission giữa user khác nhau. Shared team submissions và nhiều verdict version được giữ. Missing identity/attribution được thống kê, không tự xóa hoặc coi thiếu lịch sử là user yếu.

Output audit: `output/data-preparation/cf5000-merge-audit-v1/{report.md,summary.json,per_user.json,manifest.json}`. Report dùng internal IDs; aliases và raw references vẫn là dữ liệu cục bộ, không chia sẻ mặc định.

- `merge_status: staged`, exit 0: không có blocker trong tập kiểm tra đã hiện thực, có thêm sáu Parquet và manifest tại `data/processed/p06-cf5000-merged-v1/`.
- `merge_status: blocked`, exit 2: audit hoàn tất nhưng phát hiện xung đột cần review; không có manifest dataset gộp. Đọc `blockers` trong summary; không tự sửa alias, bỏ user hoặc nới rule để chạy tiếp.
- Exception trước manifest audit: input integrity/schema/publication lỗi hoặc run dở; giữ output và báo lỗi, không xóa/ghi đè để tiếp tục mù.

Snapshot gộp có kiểu riêng `merged_normalized_observations_not_as_of`, **chưa phải input tương thích với consumer một raw manifest hiện tại**. Tám batch/bộ cũ giữ nguyên. Sau khi xem audit thật mới làm adapter provenance đa nguồn và temporal views/review dataset; chưa tạo nhãn Test, train hoặc cấp Gate PASS. `staged` không chứng minh đã giải quyết mọi alias/đổi tên.

<a id="cf5000-source-reader"></a>

## Bước 3 — kiểm chứng reader provenance đa nguồn

Merge thực tế đã complete/staged, 5.000 users từ 9 nguồn, không có blocker trong audit hiện có. Không chạy lại merge vào cùng ID. Reader `pers.data.sources.read_normalized_sources` kiểm tra tất cả parent normalized/raw, checksum Parquet, raw responses nén và snapshot metadata; đối chiếu backlink audit, số nguồn/user, trạng thái complete, ID submission hợp lệ và cohort không trùng. Membership user–submission của bảng gộp dựa trên audit bất biến đã ghim, không suy từ tổng số dòng.

Lệnh dưới đây **người dùng chạy** vì kiểm checksum dữ liệu thật; chỉ kiểm chứng đầu vào, không tạo nhãn, temporal views hoặc train:

```powershell
.\.venv\Scripts\python.exe -B -m pers.data.sources --manifest data/processed/p06-cf5000-merged-v1/manifest.json --observed-through 2026-11-16T00:00:00Z
```

Kỳ vọng JSON `status: verified`, `sources: 9`, `raw_sources: 9`, `users: 5000`, `labels_loaded: false`, Gate vẫn `PENDING`. `users_with_request_by_boundary` báo riêng user có request `user.status` thành công trước/đúng observation boundary; đây là mốc quan sát, không phải cutoff Train hay kết thúc Validation. Chưa đo runtime thực tế; đọc toàn bộ file ghim bằng streaming checksum, không giải nén raw hoặc giữ toàn bộ Parquet trong RAM. Không ghi output mới.

API trả đường dẫn bảng, toàn bộ parent/raw manifests, `complete`, `observed_until`, `collection_observed_until` và `inputs` (path/checksum). Consumers phải kiểm lịch sử hoàn tất không vượt boundary và gọi `verify_unchanged()` trước công bố đầu ra, ghi `inputs` vào manifest riêng. Đây là lịch sử mọi thời điểm, không truyền trực tiếp cho trainer/scorer. Temporal/labels đã tích hợp ở bước 4 bên dưới.

<a id="cf5000-temporal-validation"></a>

## Bước 4 — dựng cutoff Train và audit hai ground truth Validation

Người dùng đã xác nhận reader thật trả đúng 9 nguồn/5.000 user. Temporal và nhánh nhãn hiện đã tích hợp reader đa nguồn, kiểm lại provenance trước publication. Chạy **lần lượt từ gốc repo**, không chạy bước hai nếu bước một lỗi:

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli prepare --as-of --config configs/datasets/cf5000-expansion-v1/train-asof.yaml
if ($LASTEXITCODE -ne 0) { throw 'Train as-of failed; stop and inspect the error.' }
.\.venv\Scripts\python.exe -B -m pers.data.validation_preparation --config configs/datasets/cf5000-expansion-v1/validation.yaml
```

Đây là lệnh nặng người dùng chạy theo [quy định](../../../.claude/rules/heavy-commands.md), agent chỉ chạy fixture. Chưa đo runtime/đĩa thực tế trên bộ 5.000; cần dung lượng TEMP cho DuckDB/spill và Parquet/candidate/label mới. Candidate-history và label DB giới hạn 512 MB, 1 thread; temporal event DB vẫn 512 MB/2 threads. RAM Python nằm ngoài cap DuckDB. Runner nhãn ghi mỗi user một lần vào file nén, báo tiến độ mỗi 100 user; bước temporal có thể im lặng khi xử lý.

Đầu ra mới:

- `data/processed/p06-cf5000-train-asof-v1/`: `events.parquet`, `problems.parquet`, `contests.parquet`, temporal audit và manifest complete. Cutoff `2025-05-01T00:00:00Z`; chỉ event trước cutoff, catalog historical đã ghim.
- `output/data-preparation/p06-cf5000-validation-v1/`: `report.md`, `summary.json`, `per_user.json`, `manifest.json`, ba thư mục `candidates/`, `solved/`, `attempted/` chứa JSON nén theo internal user ID. Cửa sổ `[2025-05-01, 2025-07-01)` UTC; observation boundary `2026-11-16T00:00:00Z`.

Report/summary tách Solved và Attempted, số user có/không nhãn, positive pairs/sensitivity, candidate coverage/pairs, catalog và số user/problem/cặp AC cá nhân có rating trước cutoff. Số AC này là thống kê dữ liệu trước cutoff, chưa phải artifact train BPR. Candidate builder chỉ nhận cutoff views, không nhận nhãn tương lai. Solved giữ first AC mọi hoạt động phải là Practice; Attempted giữ policy đã duyệt, không train bằng attempts.

Nếu một phần collection có request user.status thành công sau observation boundary, reader từ chối thay vì coi lịch sử bị cắt là complete. Calendar cùng thời điểm có nội dung feature tương đương được chọn provenance đại diện xác định; giá trị mâu thuẫn vẫn lỗi. Các nguồn gốc đầy đủ vẫn trong manifest inputs và parent staging.

Manifest được ghi cuối, Gate `PENDING`, không train/metrics/Test. Không ghi đè output đã tồn tại; khi lỗi giữ output dở để xem nguyên nhân, không tự xóa và chạy lại vào cùng ID. Sau chạy gửi report/summary để review tính khả dụng bộ 5.000 và G2, chưa chuyển sang thực nghiệm chính.

Nếu bản trước báo `missing or duplicate historical problem ID`: consumer hiện phân biệt ID thiếu, metadata xung đột và dòng trùng chỉ khác provenance. Với staging đa nguồn, chỉ gộp thành một entry catalog khi mọi trường ngoài `source_reference` giống nhau; audit ghi số dòng tương đương đã collapse. Source/staging không bị sửa. Lần lỗi người dùng báo chưa tạo `p06-cf5000-train-asof-v1/`, nên có thể chạy lại riêng lệnh Train as-of sau cập nhật code. Nếu xuất hiện lỗi mới `missing historical problem ID` hoặc `conflicting historical metadata for ...`, dừng và review; không loại dòng hoặc chọn metadata tùy ý.
