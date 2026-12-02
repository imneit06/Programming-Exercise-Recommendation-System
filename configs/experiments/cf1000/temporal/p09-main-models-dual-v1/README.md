# Đánh giá song song Solved / Attempted

Precision@10 bổ sung được người dùng chốt ngày 16/11/2026: hits top 10 chia cố định 10, kể cả danh sách ngắn/rỗng; macro trên cùng user có nhãn của từng ground truth như Recall/NDCG. User không nhãn là N/A trong macro có điều kiện này, không được thêm điểm 0. Không đổi NDCG@10 làm tiêu chí chọn cấu hình.

Recipe xuất Precision mean ± SD cho Solved/Attempted, bảng user chung, sensitivity/per-user và `precision_policy`. Nguồn cũ thiếu Precision vẫn replay các metric/count gốc rồi tính từ rankings; nguồn đã có Precision phải replay đúng. Không sửa report nguồn, train/score lại hoặc dựng lại nhãn chỉ vì thêm metric. Nếu output đã tồn tại, dùng recipe/run ID mới. Phạm vi recipe là bộ **1.000**; bộ 5.000 hiện đã có G2/rankings riêng, không tự áp dụng recipe này lên context đó.

[← Thực nghiệm](../../../README.md) · [Phạm vi P09](../../../../../docs/superpowers/plans/phases/phase05-hybrid-and-ablation.md#dual-ground-truth-report)

Đây là bước đánh giá cuối sau khi có rankings: dùng **cùng top-10 của mô hình train AC**, báo cả Solved và Attempted. Không train hoặc score lại, không tối ưu trọng số/siêu tham số và không sửa report cũ. Solved vẫn là tiêu chí lựa chọn đã khai báo; Attempted là relevance bổ sung theo policy đã duyệt.

Recipe [evaluation.yaml](evaluation.yaml) chỉ đánh giá **bốn phương pháp chính** trên dataset 1.000 user, dùng cùng profile q09-all-n5 và band [0,400] từ run Hybrid đã hoàn tất:

| Phương pháp | Cấu hình đại diện | Lượt |
| --- | --- | ---: |
| Popularity | Control của run Hybrid | 1 |
| Content | Topics/Difficulty = 0,5/0,5; tau100 | 1 |
| BPR-MF | CF control 128/0,01/0,05 | 3 seed |
| Hybrid | CF/Topics/Difficulty = 0,8/0,1/0,1; minmax; tau200 | 3 seed |
| Tổng | 4 phương pháp | 8 |

Hybrid là **điểm đại diện Validation có đủ ba trọng số dương** đã được báo trước đây, chưa phải lựa chọn cuối hoặc khóa G3. Các điểm cực đại có Topics weight0 không được đổi tên thành Hybrid đủ ba thành phần. Content giữ cấu hình cân bằng đã có, không chọn Difficulty-only endpoint làm full Content. Việc đánh giá này không chọn lại tham số. Trước báo cáo Test cần review/khóa config cuối riêng.

`config_ids` là bắt buộc cho từng nguồn; chỉ các ID được chỉ định mới được đánh giá, mọi seed sẵn có của ID đó được giữ. Thiếu, trùng hoặc ID không tồn tại sẽ bị chặn. Không tự đánh giá toàn bộ grid hoặc thêm ablation vào báo cáo chính. Grid tuning/ablation giữ riêng ở run gốc.

## Chạy bằng PowerShell từ gốc repository

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.temporal.dual_evaluation --config configs/experiments/cf1000/temporal/p09-main-models-dual-v1/evaluation.yaml
```

Đây là [lệnh nặng do người dùng chạy](../../../../../.claude/rules/heavy-commands.md): đọc normalized Parquet để xây/audit nhãn Validation và đánh giá 8 lượt cố định. Chưa có số đo runtime/peak RAM thật. Rankings nguồn vẫn nằm trong NPZ của grid cũ, nhưng chỉ 8 trial được chấm relevance. Loader chỉ giải nén mảng indices (khoảng 31 MiB cho file nguồn), không đọc per-user gzip 130 MB hoặc nạp scores/factors. Còn RAM cho Python/candidates/DuckDB. DuckDB dùng tối đa 512 MB, 2 threads và có spill trên ổ TEMP. Tiến độ nhãn mỗi 100 user; với 8 lượt, sau bước nhãn có thể chờ đến khi xuất report. Không gọi mạng.

Mong đợi `output/cf1000/temporal/validation/runs/p09-main-models-dual-v1/`:

- `report.md`: hai bảng **Solved** và **Attempted**, mỗi bảng có số user có/không nhãn, nhãn, NDCG/Recall mean ± SD giữa seed, hits và challenge metrics; thêm đối chiếu trên user có nhãn ở cả hai relevance.
- `summary.json`: từng seed, mọi cấu hình, hai ground truth và hai nhánh sensitivity. SD giữa seed không phải confidence interval theo user.
- `labels.json`: nhãn, SKIPPED/retry và exclusion audit; internal IDs, giữ cục bộ.
- `per_user.json.gz`: metric theo user cho mỗi relevance/config/seed, ghi tuần tự để không giữ tất cả trials trong RAM.
- `prepared.json`: checksum nguồn đã kiểm tra, nhãn chưa tải tại thời điểm ghi; **không phải dấu hoàn tất**.
- `manifest.json`: ghi cuối, `status: complete`, `new_training_runs: 0`, `new_scoring_runs: 0`, `test_labels_loaded: false`.

Input hashes được kiểm tra; nhãn Solved phải tái dựng đúng frozen labels và NDCG/Recall/Solved counts phải khớp report nguồn trước khi công bố. Attempted gồm Practice cá nhân hợp lệ trong cửa sổ cho bài thuộc candidates tại cutoff; AC hoặc thất bại đều tính, retry được phép, không yêu cầu first attempt. SKIPPED tính là Attempted và có sensitivity loại cặp liên quan trên cùng rankings. User không nhãn không vào macro ranking; không gán điểm 0.

Challenge metrics được giữ từ source report, giống nhau giữa hai relevance khi cùng rankings/profile/band. P08 và P09 dùng reference khác nhau nên không so trực tiếp challenge giữa các nhóm mà bỏ qua estimator/band. Không dùng chênh lệch giữa hai relevance để tuyên bố model cải thiện.

Output bất biến: nếu đã tồn tại, dùng recipe/run ID mới sau kiểm tra; không ghi đè hoặc xóa partial run để chạy lại mù. Bộ 5.000 đã freeze riêng nhưng recipe này **không** tự đánh giá context đó. Lượt mới cần recipe trỏ đúng run config/frozen context và manifest rankings tương ứng. Không áp dụng cho Test temporal trước G3/P10.

Reader chỉ nhận ranking export của run có chung reference; các adapter riêng cho Baselines P08/BPR grid đã được gỡ. Recipe hiện tại không đọc lại các nguồn đó.
