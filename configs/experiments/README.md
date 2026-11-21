# Chỉ mục thực nghiệm

[← Cấu hình](../README.md) · [Kết quả](../../output/README.md) · [P09/G3](../../docs/phases/PHASE-05.md)

Cập nhật **21/11/2026**. Các run trong bảng đã hoàn tất trừ hai recipe replay được ghi riêng. **Không chạy lại vào output hiện có.** Các lệnh lịch sử bên dưới chỉ dùng tra cứu; tái chạy cần ID mới, đúng phiên bản và inputs đã ghim. G3 chưa hoàn tất, Test temporal chưa mở.

## Chọn recipe theo dataset và task

| Dataset / task | Recipe | Kết quả / trạng thái |
| --- | --- | --- |
| 1.000, temporal: bốn phương pháp, full metrics | [cf1000-four-methods-full-v1](cf1000-four-methods-full-v1/README.md) | Đã train/score mới; Solved/Attempted, đủ HR/MRR |
| 1.000, random A: AC Contest + Practice | [cf1000-random-ac-v1](cf1000-random-ac-v1/README.md) | Đã chạy Validation và random Test; cấu hình cố định |
| 5.000, temporal: Popularity/Content | [cf5000-popularity-content-v1](cf5000-popularity-content-v1/README.md) | Đã chạy Validation hai relevance |
| 5.000, temporal: BPR cố định, ba seed | [cf5000-bpr-fixed-v1](cf5000-bpr-fixed-v1/README.md) | Đã train factors mới; không dò lại BPR grid |
| 5.000, temporal: tách 1.000 gốc / 4.000 mới | [cf5000-cohort-analysis-v1](cf5000-cohort-analysis-v1/README.md) | Đã phân tích từ per-user có sẵn, không train/rescore |
| 1.000, replay rankings Hybrid-grid với Solved/Attempted | [p09-main-models-dual-v1](p09-main-models-dual-v1/README.md) | Recipe evaluator-only; không phải run train mới |
| 1.000, replay thêm HR/MRR trên nguồn cũ | [p09-main-models-dual-v2](p09-main-models-dual-v2/README.md) | Chưa có run hoàn tất tại output recipe; không cần chạy để đọc kết quả full-metrics mới |

Các run bộ 5.000 dùng reference ban đầu q=0,8/band [0,200]; full-metrics và random bộ 1.000 dùng q=0,9/band [0,400]. Không so challenge metrics của hai reference như cùng phép đo. HR/MRR được thêm ngày 21/11; report cũ giữ nguyên, không mặc định có các field mới.

## Metric và đầu vào chung

- Solved temporal là first-AC Practice hợp lệ; Attempted là relevance bổ sung, báo riêng mẫu số/user có nhãn. Random A có định nghĩa nhãn riêng, không phải một bảng Solved temporal khác.
- Precision@10 chia cố định cho 10; Recall/NDCG/HR/MRR lấy macro trên user có nhãn. User không nhãn là N/A; user có nhãn nhưng không hit nhận 0. MRR chỉ dùng hit đầu tiên trong top 10.
- Gap/Band ratio dùng reference profile của run và mọi top-k item đủ bằng chứng, không chỉ item hit. NDCG vẫn là tiêu chí ranking; không tạo composite metric mới.
- BPR/Hybrid báo từng seed và mean/sample SD, không chọn seed tốt nhất hoặc ghép thành ensemble. SD giữa seed không phải CI theo user; bootstrap/analysis plan theo G3/P10.
- Trainer/profile/scorer chỉ nhận feature views. Rankings của stage hoàn tất trước khi evaluator nạp nhãn. Không dùng AC tương lai để lọc candidates/BPR negatives.

## Các run P08/P09 bộ 1.000 đã hoàn tất

<a id="bpr-selection"></a>

### BPR grid

[selection.yaml](p09-bpr-grid-v1/selection.yaml) khảo sát 12 điểm factors {32,64,128} × regularization {0,001;0,01} × learning rate {0,01;0,05}, seeds 0/1/2; 33 fit mới và 3 reuse. Run đã hoàn tất; ứng viên chọn theo mean NDCG@10 là **128/0,01/0,05**, giữ 20 epochs/1 thread. Đây là ứng viên Validation, chưa khóa G3.

[Report](../../output/validation/cf1000/bpr-selection/p09-bpr-grid-v1/report.md) và `selection.json`, factors, rankings, per-user, generated configs nằm nguyên gói tại `output/validation/cf1000/bpr-selection/p09-bpr-grid-v1/`. `run-plan.json` là bằng chứng chuẩn bị, không phải completion marker.

```powershell
# Lệnh lịch sử; output đã tồn tại, không chạy lại cùng recipe.
.\.venv\Scripts\python.exe -B -m pers.bpr_selection --config configs/experiments/p09-bpr-grid-v1/selection.yaml
```

<a id="bpr-diagnostics"></a>

### Chẩn đoán/tái lập BPR

[diagnostics.yaml](p08-bpr-diagnostics-v1/diagnostics.yaml) đã chạy, `reproduction_matches=true`. [Report](../../output/validation/cf1000/analyses/p08-bpr-reproduction-v1/report.md) đối chiếu top 10 và metrics P08; gói run còn giữ factors, candidates và scores để chẩn đoán. Dùng `diagnostics-manifest.json` cùng kết quả reproduction, không suy hoàn tất từ factors riêng lẻ.

```powershell
# Lệnh lịch sử; không chạy lại cùng ID.
.\.venv\Scripts\python.exe -B -m pers.bpr_diagnostics --config configs/experiments/p08-bpr-diagnostics-v1/diagnostics.yaml
```

<a id="proficiency-band"></a>

### Proficiency và challenge band

[analysis.yaml](p09-proficiency-band-v1/analysis.yaml) đã chạy hai stage profiles/band sau review tương ứng. Các run nằm tại `output/validation/cf1000/proficiency-band/`. Cấu hình đại diện dùng trong full-metrics/random là **q09-all-n5**, quantile linear, smoothing=5, tag evidence=2, band **[0,400]**. Đây không phải tuyên bố G3 đã hoàn tất.

Lịch sử ngưỡng, coverage/sensitivity và review estimator/band nằm ở [Phase 5](../../docs/phases/PHASE-05.md). Không chạy lại stage profiles/band hoặc tự đổi estimator trong recipe cũ; các stage có parent/source/config hashes ràng buộc nhau.

<a id="hybrid-grid"></a>

### Hybrid và ablation

[selection.yaml](p09-hybrid-grid-v1/selection.yaml) đã chạy full Hybrid **288 cấu hình / 818 lượt**, sau đó ablation dùng transform minmax đã review **35 cấu hình / 103 lượt**. [So sánh sáu nhánh](../../output/validation/cf1000/hybrid-selection/p09-validation-comparison-v1/report.md) là mô tả các điểm Validation, không phải khóa mô hình cuối.

Full-metrics/random dùng điểm Hybrid đại diện **CF/Topics/Difficulty = 0,8/0,1/0,1; minmax; tau200**. Điểm cực đại có Topics weight0 không được diễn giải thành đủ ba thành phần đóng góp hoặc thành bằng chứng novelty. Giữ cả cấu hình không cải thiện; không yêu cầu Hybrid phải thắng BPR.

## Completion và tái lập

Tham khảo README từng recipe để biết publication marker: runner baseline cũ công bố `manifest.json` cuối nhưng không nhất thiết có field `status`; runner mới có `status=complete` phải kiểm đúng schema. `prepared.json`, `run-plan.json` hoặc thư mục factors riêng không chứng minh run đã hoàn tất.

Không sửa source report để thêm metrics hoặc đổi layout. [Artifact registry](../artifact-relocations.json) ánh xạ các đường dẫn cũ; giữ các input/factors còn được run khác tham chiếu. Chạy dữ liệu thật theo [quy định workspace](../../.claude/rules/heavy-commands.md), không chạy pipeline chỉ để kiểm README.
