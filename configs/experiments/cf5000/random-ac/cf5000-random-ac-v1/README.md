# Random A bộ 5.000 — chỉ Validation trước

[← Thực nghiệm](../../../README.md) · [Random bộ 1.000](../../../cf1000/random-ac/cf1000-random-ac-v1/README.md) · [G2 bộ 5.000](../../../../protocols/cf5000-historical-v1/README.md)

Lượt Random Validation ban đầu hoàn tất ngày 22/11/2026 trong **1 giờ 23 phút 35 giây**, với tám lượt scoring và ba lượt fit BPR. Gói Validation cũ đã dọn sau khi đối chiếu với báo cáo tám cấu hình. Recipe mặc định dùng `stages: [validation]`. Random Test Top 10 có output riêng.

## Kết quả Validation đã tiếp nhận

Có **4.856/5.000user có nhãn**, 144user không nhãn, **155.843nhãn**; 49.742.696cặp candidates, không user có candidates rỗng. Trần macro Recall@10=0,60109846. BPR mean3seed Recall0,16952190/NDCG0,24962852/HR0,79427512/MRR0,42446365; Hybrid0,14552980/0,21433046/0,74485173/0,37425889. Band ratio BPR27,10%, Hybrid51,22%; Gap−90,11/+15,13. [Report đầy đủ](../../../../../output/cf5000/random-ac/validation/cf5000-random-ablations-v1/top-k-report.md) có Precision/SD và các mẫu số.

Đối chiếu **cùng stage random Validation** bộ1.000: BPR Recall0,14614623→0,16952190 (+16,00% tương đối), NDCG0,22781852→0,24962852 (+9,57%). Đây là mô tả trên cohort khác nhau, chưa bootstrap hoặc chứng minh tăng dữ liệu gây ra cải thiện. Không đối chiếu trực tiếp với random Test1.000 hoặc temporal như cùng task.

Đã kiểm checksum ba report/summary nhỏ, prepared manifest, sáu config refs và47source files; mean/SD bảy metrics khớp per-seed records. Không quét/hash lại raw/Parquet, assignments, labels, factors hoặc JSON rankings/per-user lớn khi tiếp nhận. Receipt `artifacts/maintenance/cf5000-random-validation-v1/real-run-receipt.json`. Manifest ghi `executed_stages=[validation]`, hai cờ Test=false.

## Dữ liệu và tham số cố định

- Nguồn `cf5000-historical-v1`, cohort đầy đủ 5.000. Lịch sử chỉ trước **01/07/2025 UTC**, catalog/rating/tags và bằng chứng Practice Availability tại **01/05/2025 UTC**.
- Giữ random A như bộ 1.000: chia cặp AC cá nhân Contest + Practice thuộc catalog hợp lệ theo từng user khoảng70/15/15, split seed42. Toàn bộ submissions của cặp holdout bị loại khỏi Train; failed-only pairs và cặp ngoài catalog giữ làm ngữ cảnh. Không lọc candidates hoặc BPR negatives bằng nhãn holdout.
- Cùng quy tắc làm tròn/user ít cặp và giữ user không nhãn như [recipe1.000](../../../cf1000/random-ac/cf1000-random-ac-v1/README.md). Preparation ghi1.033.327cặp chia: Train723.246, Validation155.843, Test154.238. Split audit ghi0event của cặp holdout trong Validation features; đây là số liệu preparation, không quét lại độc lập khi tiếp nhận.
- Giữ cấu hình để đối chiếu random1.000: q=0,9/all/min5, linear, smoothing5/tag evidence2, band[0,400]; Content0,5/0,5/tau100; BPR128/reg0,01/lr0,05/20epochs/1thread, model seeds0/1/2; Hybrid0,8/0,1/0,1/minmax/tau200. BPR và Hybrid chia sẻ raw factors mỗi seed, không train thêm Hybrid CF.
- Không đổi sang metadata lúc crawl sau audit. Reference q0,9/band[0,400] khác baseline temporal5.000 ban đầu q0,8/band[0,200]; không so challenge metrics như cùng reference hoặc quy chênh lệch task cho model improvement.

`models.yaml` chỉ là nguồn tham số bốn phương pháp cho runner random, có checksum references tới configs đã công bố. Dùng **benchmark.yaml với `pers.experiments.random_ac.runner`**, không chạy `models.yaml` bằng runner temporal `pers.cli validate`.

## Hai lệnh đã dùng — không chạy lại cùng ID

Từ gốc repo bằng PowerShell, tuần tự; không chạy lệnh thứ hai nếu preparation lỗi:

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.random_ac.runner prepare --config configs/experiments/cf5000/random-ac/cf5000-random-ac-v1/benchmark.yaml
if ($LASTEXITCODE -ne 0) { throw 'Random preparation failed; stop and inspect the error.' }
.\.venv\Scripts\python.exe -B -m pers.experiments.random_ac.runner run --config configs/experiments/cf5000/random-ac/cf5000-random-ac-v1/benchmark.yaml --stage validation
```

Đây là [lệnh nặng người dùng chạy](../../../../../.claude/rules/heavy-commands.md). Runtime Validation đã đo phía trên, peak RAM chưa đo; không suy tuyến tính từ bộ1.000. Có ba fit BPR và tám lượt scoring full candidates (Popularity/Content một lượt, BPR/Hybrid ba seed). DuckDB giới hạn512MB/1thread ở preparation nhưng RAM Python/candidates/factors ngoài cap; source events, assignments, hai masked views và file tạm cần thêm đĩa. Không cài dependency hoặc crawl trong lệnh này. Chuẩn bị dữ liệu có thể im lặng; runner báo stage/model/seed khi train và scoring. Lượt preparation đầu bị người dùng hủy, thư mục dở đã xóa theo yêu cầu trước khi chạy lại; run hiện tại có manifest complete.

## Output và Test còn giữ lại

| Bước | Artifact |
| --- | --- |
| Prepare | `data/benchmarks/random/cf5000-ac-pair-v1/manifest.json`, assignments, catalog/users, masked views và labels riêng |
| Validation run | `output/cf5000/random-ac/validation/cf5000-random-ac-v1-validation/manifest.json` |
| Báo cáo | `report.md`, `summary.json`; thư mục `validation/` có per-user/rankings và ba bộ factors |

Preparation tạo và ghim cả ba phần Train/Validation/Test để cố định split. **Lượt chạy hiện tại không refit Train + Validation, không mở random Test labels/features/assignments và không tạo report Test.** Manifest ghi `executed_stages: [validation]`, `random_test_labels_loaded: false`, `original_temporal_test_labels_loaded: false`. Verification cuối chỉ đọc common inputs và files thuộc stage đã chạy; `verified_dataset_outputs` ghi phạm vi đó. Test temporal tháng7–8/2025 luôn nằm ngoài nguồn lịch sử của benchmark random.

Report Validation đủ Precision/Recall/NDCG/HR/MRR@10, Gap/quantiles, Band ratio/coverage, trade-off tại cấu hình cố định, mean/sample SD và counts/fallback. Macro ranking loại user không nhãn; SD seed không phải CI theo user. Đọc Validation rồi mới quyết định bước tiếp theo; không mặc định mở Test hoặc tuning bằng Test.

CLI in `Complete: ...manifest.json` khi thành công. Thư mục tồn tại sẽ bị từ chối; giữ partial output để chẩn đoán, không tự ghi đè hoặc đổi checksum của nguồn cũ. Output/data/IDs/factors giữ cục bộ, không đưa Git. Recipe1.000 cũ không có `stages` vẫn giữ hành vi hai-stage cũ; không chạy lại run đã công bố.

Kiểm chứng trước dữ liệu thật: regression57fixture pass trong131,22giây, CLI help và chín metadata/config reference hashes đúng, YAML mới CRLF, review độc lập không có blocker. Guard fixture cấm mở mọi random Test file/assignments trong Validation, cả recipe default và CLI override; vẫn kiểm chứng hành vi hai-stage legacy. Sau đó người dùng đã chạy thật như phần tiếp nhận phía trên. [Bằng chứng Phase5](../../../../../docs/superpowers/plans/phases/phase05-hybrid-and-ablation.md#cf5000-random-validation).
