# Thực nghiệm Validation

[← Chỉ mục cấu hình](../README.md) · [Kết quả](../../output/validation/README.md) · [P09/G3](../../docs/phases/PHASE-05.md)

Các run dưới đây dùng dataset **1.000 user đã khóa**; raw bổ sung lên 5.000 handle chưa được tích hợp. BPR grid, Proficiency/band, Hybrid và ablation đã hoàn tất. Giữ lệnh để tra cứu, không chạy lại vào output đã tồn tại. Cấu hình cuối, phân tích còn thiếu và G3 vẫn cần hoàn tất trước Test.

| Nhu cầu | Mục |
| --- | --- |
| Baselines ban đầu | [Recipe P08](p08-baselines-v1/experiments.yaml) |
| Chọn tham số CF | [BPR grid](#bpr-selection) |
| Kiểm tra factors và thứ hạng | [BPR diagnostics](#bpr-diagnostics) |
| Hồ sơ và challenge band | [Proficiency/band](#proficiency-band) |
| Trọng số, transform và ablation | [Hybrid](#hybrid-grid) |
| Đánh giá cả Solved / Attempted trên rankings đã lưu | [Bước dual evaluation](p09-main-models-dual-v1/README.md) — báo cáo mới gồm hai ground truth, không train lại |

Chạy các lệnh PowerShell từ **gốc repository**, không phải thư mục chứa README này.

**Đánh giá từ yêu cầu 15/11/2026:** sau khi có ranking export hoàn chỉnh, chạy bước [Solved + Attempted](p09-main-models-dual-v1/README.md) để xuất `report.md` song song. Các runners P08/P09 gốc vẫn giữ kết quả Solved và selection rule cũ; không tự thay nhãn tuning hoặc ghi lại báo cáo đã công bố. Report kép mới là đầu ra tổng hợp để xem hai relevance.

<a id="bpr-selection"></a>

### Chọn cấu hình BPR P09 — lưới Validation (chuẩn bị 14/11/2026)

[selection.yaml](p09-bpr-grid-v1/selection.yaml) ghim config P08 và manifest tái lập đã khớp. Lưới đúng Architecture §11.6: factors {32, 64, 128} × regularization {0,001, 0,01} × learning rate {0,01, 0,05}. Giữ 20 epochs, 1 thread, seeds 0/1/2, profile/band/candidates/Solved và Content fallback hiện tại. Một điểm dùng lại ba factors đã lưu; 11 điểm còn lại train mới, tổng 33 lượt train. Cả 36 lượt vẫn được score/evaluate trên cùng candidates.

Chạy từ gốc repository bằng PowerShell:

```powershell
.\.venv\Scripts\python.exe -B -m pers.bpr_selection --config configs/experiments/p09-bpr-grid-v1/selection.yaml
```

Theo `.claude/rules/heavy-commands.md`, người dùng chạy lượt dữ liệu thật; **chưa chạy tại thời điểm chuẩn bị**. Ước tính khoảng 25–45 phút dựa vào thời gian scoring 35–49 giây/seed của run tái lập; factors 32/128 và tải máy có thể làm thời gian khác đáng kể. Chưa đo RAM/đĩa thực tế cho grid. BPR train dùng 1 thread theo cấu hình; không đồng nghĩa mọi phép NumPy/BLAS trong scoring chỉ dùng 1 thread. Có progress theo cấu hình/seed. Không tự chạy nền, cài thêm dependency hoặc mở Test.

**Tiếp nhận 15/11/2026, run hoàn tất 14/11:** run complete, đủ 12 điểm/33 train mới/3 reuse, thời gian khoảng 17 phút 53 giây. Chọn 128/0,01/0,05 theo mean NDCG 0,05851203; giữ 20 epochs, chưa khóa G3. Xem [báo cáo](../../output/validation/bpr-selection/p09-bpr-grid-v1/report.md). Không chạy lại config này vì output đã tồn tại; các ước tính trước chạy ở trên giữ như lịch sử chuẩn bị.

Output dự kiến: `output/validation/bpr-selection/p09-bpr-grid-v1/`:

- `report.md`, `scoreboard.json`: toàn bộ 12 cấu hình, mean/SD NDCG và Recall, reports/fallback/provenance từng seed; giữ cả cấu hình không chọn.
- `selection.json`: chọn mean NDCG@10 của ba seed cao nhất; hòa đúng giá trị thì config ID tăng dần, không dùng Recall hay Test để phá hòa. Có tham chiếu ba bộ factors theo seed và chênh lệch NDCG với cấu hình mốc. Đây là ứng viên CF trên Validation, `g3_locked: false`; chưa khóa Hybrid/estimator/band/analysis plan.
- `factors/`: factors mới; factors tái sử dụng giữ ở run cũ với path/checksum, không chép trùng. Không xóa run tái lập khi grid hoặc ablation còn tham chiếu nó.
- `configs/`, `rankings/*.json.gz`, `per_user.json.gz`: config từng điểm, top 10 cutoff-only và kết quả từng user. Không lưu full candidate scores cho mọi điểm để giữ output gọn.
- `run-plan.json`: nguồn/config/environment và lưới ghi trước khi train; giữ bằng chứng khi run gián đoạn, không phải dấu hiệu hoàn tất.
- `manifest.json`: ghi cuối cùng; `status: complete`, `configs: 12`, `newly_trained_runs: 33`, `reused_runs: 3`, cùng inputs/code/environment/context và output checksums.

Tất cả rankings hoàn tất trước khi guarded dispatcher nạp nhãn; số liệu cũ theo user cũng chỉ được parse ở evaluator để xác nhận reuse. Script chặn sai context, matrix/mappings, config, code/dependency phiên bản và checksum; giữ output cũ. Dataset/feature guard G2 vẫn áp dụng.

Thành công khi exit 0 và in đường dẫn manifest có các số đếm trên. Run gián đoạn không có manifest hoàn tất; **chưa hỗ trợ resume**. Giữ thư mục lỗi để kiểm tra; lần chạy mới dùng run ID/config mới, không ghi đè hoặc xóa tự động. Kết quả Validation đã dùng để chọn cấu hình không phải bằng chứng cải thiện trên Test; SD giữa seed không phải confidence interval theo user.

<a id="bpr-diagnostics"></a>

### Chẩn đoán tái lập BPR P08 — bước 2–3 (14/11/2026)

Config [diagnostics.yaml](p08-bpr-diagnostics-v1/diagnostics.yaml) ghim checksum [experiments.yaml](p08-bpr-diagnostics-v1/experiments.yaml), manifest và per-user P08 gốc. Giữ nguyên ba Baseline, cấu hình P08, 20 vòng lặp, seeds 0/1/2 và fallback. Đây là tái lập/chẩn đoán, không thêm điểm lưới hoặc chọn tham số.

Chạy từ gốc repository bằng PowerShell, sau khi đóng các ứng dụng đang ghi dataset/config:

```powershell
.\.venv\Scripts\python.exe -B -m pers.bpr_diagnostics --config configs/experiments/p08-bpr-diagnostics-v1/diagnostics.yaml
```

Theo `.claude/rules/heavy-commands.md`, **người dùng chạy lệnh dữ liệu thật**. Chưa chạy tại thời điểm chuẩn bị config. P08 gốc mất khoảng 5 phút theo manifest; lượt này thêm ghi/nén toàn bộ điểm nên chưa có thời lượng đáng tin cậy. Riêng scores float64 chưa nén cho ba seed khoảng 226 MiB, chưa tính candidates/factors; file NPZ thực tế nén được bao nhiêu cần đo sau chạy. Buffer scores mỗi seed khoảng 75 MiB, chưa kể bộ nhớ pipeline.

**Kết quả đã tiếp nhận 14/11/2026:** người dùng chạy xong run này, `status=complete`, `reproduction_matches=true`. Thời gian khoảng 7 phút 16 giây, output khoảng 118 MiB; đây là số đo của lượt này, không phải cam kết cho máy khác. Xem [báo cáo](../../output/validation/analyses/p08-bpr-reproduction-v1/report.md). Không chạy lại config này vì output đã tồn tại.

Kết quả dự kiến `output/validation/analyses/p08-bpr-reproduction-v1/`:

- `seed-<seed>-factors.npz`: user/item factors và ID theo đúng thứ tự hàng; đọc bằng `numpy.load(..., allow_pickle=False)`.
- `candidates.npz`: users, problems, offsets và indices để khôi phục candidates của từng user; `seed-<seed>-scores.npz` lưu scores theo cùng offsets. NaN chỉ là missing score (None), không cho phép nonfinite trong factors.
- `diagnostics-summary.json`, `label-ranks.json`, `report.md`: đối chiếu top 10/metric từng user và macro với P08; bins thứ hạng của nhãn đúng trên toàn bộ candidates. Đây là chẩn đoán bổ sung; metrics chính vẫn @10 và Solved.
- `manifest.json`, `per_user.json`: output chuẩn của runner; `diagnostics-manifest.json` ghi cuối cùng với hashes và `reproduction_matches`.

Lệnh thành công khi exit 0, in đường dẫn `diagnostics-manifest.json` và file có `status: complete`. Kiểm tra thêm `reproduction_matches: true` để xác nhận tái lập; `false` vẫn là chẩn đoán đã ghi xong nhưng phải điều tra sai khác trước diễn giải rank. Không kết luận hội tụ từ một số vòng lặp cố định. Không mở Test.

Nếu run hoặc staging `.p08-bpr-reproduction-v1-diagnostics-incomplete` đã tồn tại, script dừng để tránh ghi đè. Giữ output lỗi để kiểm tra; lần chạy mới dùng run ID/config mới và ghim lại checksum. Chưa thêm run chưa chạy vào chỉ mục kết quả. Không tự xóa hoặc sửa run P08 gốc.

## 4. Phân tích Proficiency và challenge band P09

<a id="proficiency-band"></a>

Config: [`experiments/p09-proficiency-band-v1/analysis.yaml`](p09-proficiency-band-v1/analysis.yaml). **Người dùng đã duyệt 15/11/2026:** epsilon Spearman 0,01 và tỷ lệ so đỉnh 0,5 trước khi chạy dữ liệu thật; [quyết định](../../docs/phases/PHASE-05.md#proficiency-thresholds-approved). Config đã `approved`, chưa có kết quả hoặc estimator/band được chọn. Giữ linear/smoothing=5/tag evidence=2 và band reference [0,200] của P08 trong gói khảo sát q/window/min-evidence; chưa chọn smoothing/tag policy cuối cùng cho G3.

Chạy stage đầu **từ gốc repo bằng PowerShell**:

```powershell
.\.venv\Scripts\python.exe -B -m pers.proficiency_analysis --config configs/experiments/p09-proficiency-band-v1/analysis.yaml profiles
```

Đây là lệnh dữ liệu thật, người dùng chạy theo [quy định lệnh nặng](../../.claude/rules/heavy-commands.md). Không train BPR; chạy 16 cấu hình estimator đã khai báo, thêm profile P08 làm mốc, cùng candidates. LOO tối đa 3 bài/user/config = 48.000 phép bỏ bài; chọn rating thấp/giữa/cao, tie theo problem ID. Có một buffer Gap reference khoảng 79 MB cho ~9,89 triệu cặp hiện tại, ngoài RAM của Python/DuckDB/profiles. Chưa đo runtime/peak RAM thật nên chưa có ước lượng đáng tin cậy; progress in ra sau mỗi cấu hình (`Profiles n/16 ...`). Không cần gọi mạng, không đụng collector đang chạy.

Output thành công: `output/validation/proficiency-band/p09-proficiency-band-v1-profiles/manifest.json`, `status=complete`, `validation_labels_loaded=false`, `test_labels_loaded=false`; `report.md`, `summary.json`, `per_user.json.gz`, 16 YAML đã dùng và `run-plan.json`. Không ghi đè run/partial output có sẵn. `manifest.json` là dấu hoàn tất; `run-plan.json` không phải kết quả. Summary có Spearman trên **cùng mẫu đủ bằng chứng của cả 16 cấu hình** và trên mẫu riêng, số thiếu rating/Proficiency, độ phủ, chuyển known↔unknown, thay đổi global/effective và LOO. Contest rating lấy event gần nhất trước cutoff từ bảng đã pin, chỉ ở nhánh phân tích; quan sát hồi cứu không được tuyên bố là feature historically available. MAE/bias chỉ mô tả, không dùng để chọn. Không dùng p-value xấp xỉ làm tiêu chí ([SciPy `spearmanr`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.spearmanr.html)).

Đọc kết quả rồi review estimator trong shortlist **trước khi mở curve**. Không tự chọn ID để điền vào lệnh band trước khi có output; sẽ bàn giao lệnh đầy đủ với `--profiles-manifest`, `--estimator-id`, `--review-reference` sau review đó. Stage band kiểm tra mọi output/input/source checksum của stage profiles, cùng context và policy; insufficient shortlist bị chặn, không tự giảm ngưỡng bằng chứng.

**Tiếp nhận 15/11/2026:** stage profiles complete, 14 phút 32 giây, đủ 16 cấu hình và 1.000 user. Không chạy lại command profiles vì run đã tồn tại. Đề xuất `q09-all-n5` dựa trên shortlist/coverage/LOO, [lý do và giới hạn](../../docs/phases/PHASE-05.md#proficiency-estimator-candidate); người dùng chưa duyệt riêng tại lúc ghi đề xuất. **Chỉ chạy lệnh tiếp theo nếu đồng ý estimator này**; việc chạy xác nhận lựa chọn để mở curve. Giữ nguyên config và outputs đã pin:

```powershell
.\.venv\Scripts\python.exe -B -m pers.proficiency_analysis --config configs/experiments/p09-proficiency-band-v1/analysis.yaml band --profiles-manifest output/validation/proficiency-band/p09-proficiency-band-v1-profiles/manifest.json --estimator-id q09-all-n5 --review-reference 'docs/phases/PHASE-05.md#proficiency-estimator-candidate'
```

Stage band chưa đo runtime thật; không train BPR, nhưng vẫn xử lý ~9,89 triệu cặp ứng viên và nhãn Validation ở evaluator. Người dùng chạy theo quy định lệnh nặng. Thành công hiện `Complete:` và có `p09-proficiency-band-v1-band/manifest.json` (`status=complete`), `report.md`, `summary.json`, `per_user.json.gz`; band trong báo cáo là proposal cần review, không khóa G3. Lỗi checksum/shortlist/input thì dừng và giữ bằng chứng, không sửa nguồn đã công bố để vượt guard.

**Tiếp nhận stage band 15/11/2026:** complete, runtime **2 phút 13 giây**, người dùng đã chọn q09-all-n5. Không chạy lại hai command trên vì cả hai output đều tồn tại. Proposal [0,400] đang chờ review trước áp dụng vào Hybrid; [curve, coverage và độ nhạy](../../docs/phases/PHASE-05.md#proficiency-band-candidate). Test vẫn đóng, G3 chưa hoàn tất; không sửa config đã pin để thay kết quả cũ.

Stage band tạo thư mục riêng `p09-proficiency-band-v1-band/`. Profiles/candidates sẵn sàng trước evaluator-only Validation labels; curve bins [low,high) rộng 100, bao gồm user không nhãn và tất cả candidates hợp lệ có Gap. Macro bin chia đều các user có ít nhất một candidate hợp lệ trong bin, báo số user/candidates/nhãn từng bin; pooled rate dùng tổng nhãn/tổng candidates, không phải acceptance rate trên attempts. Báo nhãn/candidates thiếu Gap. Band đề xuất dùng vùng không âm liên thông chứa đỉnh macro theo tỷ lệ đã review; nếu không có tần suất dương thì insufficient. Biên band evaluator đóng cả hai đầu, nên tính lại coverage chính xác và khảo sát dịch cả band ±100. Import rankings CF 128/0,01/0,05 × 3 seed đã công bố để báo metrics/Gap/band trên danh sách cố định, không train/rescore; vì ranking không đổi, NDCG/Recall không phải tiêu chí phân biệt band ở lượt này. Giữ per-user metrics, tỷ lệ Gap>0 trong top-10 positives chỉ bổ trợ; không biến tần suất relevance thành xác suất giải đúng.

Band vẫn là **proposal cần review**, nhất là khi peak có ít user/candidates. Gói này không mở Test/khóa G3, không đổi ground truth, không tự thêm grid/smoothing/time points. Trade-off khi scorer thực sự thay đổi, warm/fallback và phần còn lại P09 được thực hiện ở gói Hybrid/ablation; không đánh dấu P09 hoàn tất từ báo cáo này.

## 5. Hybrid và ablation Validation

<a id="hybrid-grid"></a>

Config [`experiments/p09-hybrid-grid-v1/selection.yaml`](p09-hybrid-grid-v1/selection.yaml) pin recipe G2, profile q09-all-n5 + band [0,400] đã review, manifest CF đã chọn và manifest band. [Phạm vi/quyết định](../../docs/phases/PHASE-05.md#hybrid-grid-preparation). Không sửa các run/config cũ. Cả hai stage dùng chung factors CF 128/0,01/0,05 × seeds 0/1/2; kiểm tra hash, dependency versions, mappings và feature context, **không train lại BPR**.

Chạy lượt đầu từ gốc repo, PowerShell:

```powershell
.\.venv\Scripts\python.exe -B -m pers.hybrid_selection --config configs/experiments/p09-hybrid-grid-v1/selection.yaml hybrid
```

Lượt này gồm **264 cấu hình full Hybrid × 3 seed = 792 lượt**, Content 11 trọng số × 2 tau = 22 lượt deterministic, CF 3 seed và Popularity 1 lượt: **288 cấu hình / 818 lượt**. Chỉ Hybrid có cả hai transform; mọi danh sách dùng toàn bộ candidates gốc. Grid simplex bước 0,1 (66), tau100/200; weights 0 vẫn được giữ/báo như các endpoint đã khai báo. Chỉ CF được chuẩn hóa fit-free: percentile average-rank/n trên warm items; min–max warm vào [1/n,1] (all-tie=1); cold CF=0, missing CF vẫn missing. Topics/Difficulty giữ nguyên thang; band/estimator chung cố định. Bỏ Topics không bỏ tags khỏi Difficulty.

Đây là lệnh nặng do người dùng chạy theo [quy định repo](../../.claude/rules/heavy-commands.md). Chưa đo runtime/peak RAM thật: số lượt ranking lớn hơn các run trước, dù không train. Các arrays kết quả cho 1.000 user cần khoảng **201 MiB RAM chưa nén**, ngoài candidates/factors/profiles/DuckDB và buffers; output giữ top 10 và audit, không giữ toàn scores grid. Progress scoring sau mỗi 25 user cho toàn grid, rồi evaluator sau mỗi 25 lượt. Chưa có resume grid; Ctrl+C để lại partial output, giữ bằng chứng và dùng run ID mới sau kiểm tra, không tự xóa/ghi đè.

Output: `output/validation/hybrid-selection/p09-hybrid-grid-v1-hybrid/`. `Complete:` cùng `manifest.json` có `status=complete` là dấu thành công. `run-plan.json`/`prepared.json` không phải kết quả cuối. `scoreboard.json` báo từng seed, mean/SD seed; `tradeoff.json` là Pareto NDCG–Band Ratio của full Hybrid, `selected_config=null`, **không tự chọn winner** hoặc composite mới. Report còn yêu cầu xem Gap/coverage/fallback, không chỉ Band Ratio. CF vertex dùng Content fallback cố định 0,5/0,5/tau100 theo P08 với profile/band mới; các mixtures còn lại renormalize thành phần bật khả dụng, không có thì None/xếp ID. Policy này là ứng viên cho review G3, không gọi fallback là full Hybrid.

`rankings.npz` ghi trước loader nhãn: top-10 catalog indices, scores, used-component masks, candidate-mask counts. `cohort.json` ánh xạ user/catalog/candidate IDs/counts; indices=-1 là padding nội bộ, không phải item trả về. `per_user.json.gz` giữ metrics và candidate/top-10 masks từng lượt. Masks CF1/Topics2/Difficulty4/CF-user Content fallback8/cold-item CF16; `effective_weights_by_mask` ghi trọng số thực dùng. `users_top_with_fallback` đếm thiếu thành phần hoặc Content fallback, tách `users_top_with_cold_item`; `users_top_nonprimary_source` đếm mọi nguồn khác primary, tương thích cách đếm nguồn của shared service. Các lý do có thể chồng lặp. Popularity có mã riêng mask0, không suy từ đó là thiếu evidence cho ba components.

Sau kết quả full Hybrid, review **một transform chung** từ full Hybrid rồi mới chạy stage `ablations` với `--hybrid-manifest`, `--transform`, `--review-reference` cụ thể. Chưa điền transform trước khi có kết quả. Stage hai gồm CF+Topics 11×3, CF+Difficulty 11×2tau×3, CF3 và Popularity1: **35 cấu hình / 103 lượt**, output suffix `-ablations`. Parent grid phải khớp mọi reference hash, code/context và original inputs, transform phải đã được khảo sát; không ghép transform review của estimator/factors khác. Không tự chạy cả hai transform ở ablation để tăng budget.

Lệnh/runner không mở Test hoặc khóa G3; bootstrap/Holm, warm-only comparison trên các cấu hình cuối, smoothing/time sensitivity còn mở và analysis plan tiếp tục theo Phase 5. Sau khi xem grid cần review chọn trọng số/tau/transform và trade-off, giữ cả cấu hình không chọn. Không hứa Hybrid thắng CF.

**Tiếp nhận grid thật 15/11/2026:** `-hybrid` complete, 288 config/818 lượt, **18 phút 31 giây**, khoảng 192,44 MiB output. Không chạy lại command stage hybrid vì run đã tồn tại. Đề xuất **minmax** cho stage tiếp theo; [bằng chứng và giới hạn](../../docs/phases/PHASE-05.md#hybrid-transform-candidate). Điểm NDCG cao nhất 0,06115786 có Topics weight0, Recall giảm so CF; chưa chọn weights/tau hay tuyên bố cải thiện thống kê.

**Nếu đồng ý chọn minmax chung cho ablation**, chạy từ gốc repo bằng PowerShell (việc chạy xác nhận review transform):

```powershell
.\.venv\Scripts\python.exe -B -m pers.hybrid_selection --config configs/experiments/p09-hybrid-grid-v1/selection.yaml ablations --hybrid-manifest output/validation/hybrid-selection/p09-hybrid-grid-v1-hybrid/manifest.json --transform minmax --review-reference 'docs/phases/PHASE-05.md#hybrid-transform-candidate'
```

Lượt này có **103 lượt**, dùng cùng profile/band/factors, chỉ một transform đã review. Chưa đo runtime riêng (ít lượt hơn 818); vẫn là lệnh nặng người dùng chạy. Thành công hiện `Complete:` và có `output/validation/hybrid-selection/p09-hybrid-grid-v1-ablations/manifest.json`, `report.md`, `scoreboard.json`, `per_user.json.gz`; Test chưa mở và G3 chưa khóa. Chỉ nhận kết quả thật rồi mới lựa chọn trọng số/đối chiếu đủ sáu cấu hình. Không đổi code hoặc config đã pin để vượt parent guard.

**Tiếp nhận ablation 15/11/2026:** complete đủ 35 config/103 lượt trong **6 phút 32 giây**, không train mới BPR hoặc mở Test. Hai stage đã hoàn tất, **không chạy lại command**. [Bảng tổng hợp sáu nhánh](../../output/validation/hybrid-selection/p09-validation-comparison-v1/report.md) là mô tả theo các điểm NDCG cao nhất, không chọn config cuối: CF+Topics cực đại ở beta0; CF+Difficulty/Hybrid-grid cùng cực đại 0,9/0/0,1/tau200, còn điểm Hybrid đủ ba trọng số dương được báo riêng. [Bằng chứng/giới hạn và phần P09 còn thiếu](../../docs/phases/PHASE-05.md#validation-comparison-review).
