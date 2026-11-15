# Chuẩn hóa raw mở rộng — bước 1

[← Cấu hình](../../README.md) · [Dữ liệu](../../../data/README.md) · [Phase 3](../../../docs/phases/PHASE-03.md#cf5000-normalization)

Tám config `b01.yaml`–`b08.yaml` trỏ chính xác đến tám manifest complete được queue summary cuối công bố. Mỗi config tạo một snapshot riêng cho 500 handle mới. Dùng lại snapshot `p06-external1000-normalized-v1` của bộ 1.000 cũ; chưa gộp thành dataset 5.000 user hoặc thay frozen bundle.

Recipes giữ evidence policy và ba metadata snapshots từ config normalize bộ cũ, reference cutoff 01/07/2025. Đây là chuẩn hóa toàn bộ observations, **không phải view tại cutoff**. Không cấp trực tiếp các Parquet này cho trainer/profile/scorer. Không xây hoặc đọc nhãn Test.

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
