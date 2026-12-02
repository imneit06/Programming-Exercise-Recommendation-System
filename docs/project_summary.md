# Tóm tắt hướng làm — Programming Exercise Recommendation System

Cập nhật **29/11/2026**. Công thức đang dùng nằm ở mục 4, tiến độ thực nghiệm ở mục 6, diễn giải và bảng kết quả ở các mục 7–8. Tra yêu cầu, thiết kế và checklist tại [PRD](PRD.md), [Architecture](ARCHITECTURE.md) và [PLAN](PLAN.md).

**Hiện trạng.** Hai bộ đã freeze dữ liệu và khóa G3 cho Temporal v2. Cả Temporal v2 và Random AC đều có đủ tám cấu hình ở Top 10/20/50 trên Validation và Test của hai bộ. [Chỉ mục kết quả](../output/README.md)

## 1. Mình đang làm đồ án gì?

Xây hệ thống đề xuất tối đa **10 bài Codeforces chưa được người dùng Accepted**, dựa trên lịch sử giải bài, chủ đề và độ khó. Mục tiêu là cân bằng **Solvability** với **Appropriate Challenge**: bài có cơ sở phù hợp với người dùng và vẫn tạo thử thách vừa sức.

Đồ án có hai đầu ra chính: pipeline/thực nghiệm có thể tái lập và demo sử dụng model/dataset đã chuẩn bị. Kết quả có thể phát triển thành bản thảo paper; chưa khẳng định tính mới hoặc hiệu quả học tập.

**Câu hỏi nghiên cứu chính.** Trên cùng tập ứng viên hợp lệ tại cutoff, thêm tín hiệu chủ đề và độ khó vào CF thay đổi chất lượng xếp hạng và độ phù hợp thử thách như thế nào? So sánh BPR với Hybrid và các nhánh ablation dùng chung cutoff, nhãn và reference. Hai câu hỏi bổ trợ là kết quả có khác giữa hai cửa sổ Temporal Validation hay không và mức đánh đổi BPR–Hybrid có còn trên nhóm warm-user × warm-item hay không.

```text
Codeforces API → Raw JSON gzip → Chuẩn hóa Parquet
                                      ↓
                         Views tại từng cutoff + audit
                                      ↓
                       Hồ sơ người dùng + candidates
                                      ↓
                       Baselines / Hybrid / Ablation
                                      ↓
                         Evaluation → Demo / Báo cáo
```

## 2. Dữ liệu sẽ thu và sử dụng thế nào?

**Thu cả Contest + Practice**, giữ toàn bộ loại submission mà API trả về cùng `participantType`, thông tin team và verdict. Không bỏ Contest trong ingestion. Không tải source code hoặc toàn văn đề.

| Mục đích | Phạm vi sử dụng |
| --- | --- |
| Train và xây hồ sơ cá nhân | Lịch sử cá nhân hợp lệ thuộc `CONTESTANT` + `PRACTICE` theo policy hiện tại; team không dùng để suy năng lực cá nhân |
| Loại bài đã giải | Kiểm tra Accepted trên mọi loại submission, kể cả team; không bỏ bằng chứng chỉ vì submission không dùng train |
| Nhãn đánh giá | Accepted đầu tiên của cặp user–problem trên mọi loại submission phải thuộc Practice trong cửa sổ tương lai, và bài thuộc candidates tại cutoff |
| EDA | Bài đã thử/AC, submissions mỗi bài, problem-level acceptance rate, rating/tags, loại hoạt động và độ đầy đủ lịch sử |

Ví dụ: một bài đã AC trong Contest rồi được AC lại ở Practice **không trở thành nhãn Practice mới**. Attempts và acceptance rate chỉ phục vụ EDA ở giai đoạn này, chưa thêm vào estimator/scoring.

**Định dạng:** raw là `responses/<request_id>.json.gz`, đi kèm checkpoint và manifest khi công bố. Sau normalization, dữ liệu thành các bảng Parquet như `submission_versions`, `submission_observations`, `problem_versions`, `contest_versions`, `rating_changes`, `user_aliases`. Raw, ánh xạ handle và artifacts cục bộ không đưa vào Git theo mặc định.

**Quy mô.** Bộ **1.000 user** có **685.948 submission IDs**. Bộ mở rộng thêm 4.000 user qua tám batch, sau gộp có **5.000 user và 3.368.187 submission IDs**. Hai bộ có freeze và review G2 riêng. [Chỉ mục dữ liệu](../data/README.md)

**Nguồn lấy mẫu.** Bộ 1.000 lấy ngẫu nhiên với seed `42` từ 27.828 tài khoản có bản ghi `contest.ratingChanges` ở contest `2000` (Codeforces Round 966, Div. 3, ngày 13/08/2024 lúc 21:40 giờ Việt Nam). Contest dùng để chọn tài khoản. Lịch sử submission của họ gồm Contest và Practice qua nhiều thời điểm. Bộ 5.000 giữ cả 1.000 user gốc và lấy thêm 4.000 từ cùng nguồn. Kết quả chủ yếu mô tả nhóm từng thi rated và khả năng suy rộng sang người chỉ luyện Practice còn hạn chế. [Thông báo contest](https://codeforces.com/topic/133223/en3) · [Hồ sơ bộ 1.000](superpowers/plans/phases/phase03-dataset-and-protocol.md#external1000) · [Cấu hình mở rộng](../configs/collection/README.md#cf5000-expansion)

**Đề xuất thử mẫu khác.** Giữ hai bộ hiện tại cho thực nghiệm chính. Để kiểm tra kết quả trên nhóm thí sinh khác, có thể thử contest `2036` (Div. 3, ngày 02/11/2024), loại tài khoản trùng với bộ 5.000, kiểm tra crawl trên 10–20 user rồi pilot 50–100 user. Khi so với bộ 1.000, dùng cùng cutoff Temporal v2, quy tắc ứng viên và nhãn, rồi huấn luyện lại trên lịch sử của mẫu mới. Nếu mục tiêu là nhóm chủ yếu luyện Practice, có thể tuyển trực tiếp từ lớp hoặc CLB. Với đánh giá hồi cứu, xác định mẫu bằng thông tin trước cutoff Train. Với nhóm mới tuyển, chốt mẫu trước khi bắt đầu theo dõi Practice. [Thông báo contest `2036`](https://codeforces.com/blog/entry/135766?locale=en) · [Protocol Temporal v2](../configs/protocols/cf1000-historical-v2/protocol.yaml)

## 3. Historical Temporal Split và chống leakage

Dùng lịch sử quá khứ để mô phỏng khuyến nghị tại các **mốc thời gian chung cho mọi users**:

```text
Trước t_train       [t_train, t_test)        [t_test, t_end)
─────────────────┬─────────────────────┬────────────────────
      Train      │     Validation      │        Test
```

Tại `t_train`, model/profile chỉ dùng lịch sử hợp lệ trước mốc đó; nhãn Validation dùng để evaluator đánh giá và chọn cấu hình. Sau khi khóa lựa chọn, model cuối có thể refit bằng lịch sử trước `t_test` theo policy đã duyệt rồi đánh giá Test. **Future labels không đi vào trainer, profile builder, scorer, service hoặc bộ lọc negative samples BPR.** Test không dùng để chọn tham số, cohort hoặc cutoffs.

Candidates phải có bằng chứng Practice Availability trước cutoff và chưa Accepted theo lịch sử đã biết. Rating/tags lấy từ snapshot Wayback của API gần nhất trước cutoff theo `temporal-evidence-v1`; không dùng metadata ngày crawl để mặc định tái dựng quá khứ. Verdict hiện tại được dùng làm proxy theo policy đã duyệt, kèm công bố giới hạn và sensitivity với `SKIPPED`.

Khi mô tả provenance, phân biệt **event time** (lúc submission xảy ra), **observed time** (lúc pipeline quan sát được bản ghi) và **available time** (lúc một thuộc tính hoặc bằng chứng có thể dùng hợp lệ). Một submission xảy ra trước cutoff vẫn có thể có verdict hoặc metadata được quan sát sau cutoff. Tập ứng viên được chốt từ view tại cutoff và dùng chung cho các mô hình trong cùng lượt. Manifest lưu định danh view, protocol, nguồn, tham số, seed và checksum để tái lập. [Thiết kế temporal và provenance](ARCHITECTURE.md)

Các protocol đã được review ở G2 dùng mốc **00:00 UTC**. Cửa sổ bao gồm ngày bắt đầu và loại ngày kết thúc. Các mốc ở ba dòng đầu thuộc năm 2025.

| Protocol | Train trước | Validation | Temporal Test đã định mốc |
| --- | --- | --- | --- |
| [1.000 user v1](../configs/protocols/cf1000-historical-v1/protocol.yaml) | 01/05 | [01/05, 01/07) | [01/07, 01/09) |
| [1.000 user v2](../configs/protocols/cf1000-historical-v2/protocol.yaml) | 01/02 | [01/02, 01/07) | [01/07, 01/11) |
| [5.000 user v1](../configs/protocols/cf5000-historical-v1/protocol.yaml) | 01/05 | [01/05, 01/07) | [01/07, 01/09) |
| [5.000 user v2](../configs/protocols/cf5000-historical-v2/protocol.yaml) | 01/12/2024 | [01/12/2024, 01/07/2025), 7 tháng | [01/07/2025, 01/01/2026), 6 tháng |

**Random AC** là benchmark bổ trợ. Cặp Accepted cá nhân Contest + Practice được chia ngẫu nhiên khoảng 70/15/15 theo user. Validation dùng Train. Random Test refit với Train + Validation và đo khả năng tìm lại các cặp Accepted giữ lại.

**Hai nhãn Temporal trên cùng rankings.** Solved là bài thuộc tập ứng viên mà lần Accepted đầu tiên của user rơi vào Practice trong cửa sổ. Attempted là bài thuộc cùng tập ứng viên có ít nhất một lần submit Practice cá nhân hợp lệ trong cửa sổ, gồm cả thành công và thất bại. Mỗi cặp user–bài được tính một lần. Attempted có thể gồm bài từng thử trước cutoff và vẫn chưa Accepted. Khi báo cáo, ghi riêng số user có nhãn và số cặp dương cho từng relevance. [Quy tắc nhãn và độ nhạy SKIPPED](ARCHITECTURE.md#attempted-supplement)

Replay `acmsguru` dựa trên bằng chứng identity đã freeze được dùng cho xây dựng và audit nhãn Temporal theo recipe tương ứng. Phạm vi của khóa Test 1.000 v2 gồm cả Solved và Attempted. Candidate, Train, hồ sơ và scoring vẫn lấy từ view tại cutoff. [Khóa G3 và phạm vi replay](../configs/protocols/cf1000-historical-v2/g3-test-lock.yaml)

## 4. Mô hình và cách đánh giá

### Hồ sơ và tín hiệu nội dung

Gọi `u` là user, `i` là bài, `r_i` là rating của bài, `T_i` là tập tag phân biệt và `A_u` là tập bài đã AC cá nhân hợp lệ trong Train. Ma trận dùng cho CF là `X[u,i] = 1` nếu `i ∈ A_u`, bằng 0 ở các cặp còn lại.

| Thành phần | Công thức trong code |
| --- | --- |
| Global Proficiency `P_u` | Lấy quantile tuyến tính `Q_q` trên rating của các bài AC khác nhau trong cửa sổ estimator. Với rating tăng dần `r[0…n−1]`, đặt `h=(n−1)q`, `j=floor(h)`, `a=h−j`. Nội suy `P_u=(1−a)r[j]+a·r[ceil(h)]`. Thiếu số bài có rating thì `P_u` là unknown. |
| Tag skill `S[u,t]` | Mỗi bài AC có rating góp `1/size(T_i)` cho mỗi tag của nó. Gọi `W_t` là tổng trọng số và `R_t` là tổng rating có trọng số. Skill làm trơn `S[u,t]=(R_t+5P_u)/(W_t+5)`, đủ bằng chứng khi `W_t ≥ 2`. |
| Proficiency hiệu dụng `P_eff(u,i)` | Trung bình skill trên các tag của bài. Tag thiếu bằng chứng dùng `P_u` và gắn cờ bất định. Bài không có tag dùng `P_u`. |
| Topic preferences `p[u,t]` | Trên mỗi bài riêng biệt có tương tác Train hợp lệ, kể cả đã thử nhưng chưa AC, cộng `1/size(T_i)` cho từng tag. Chia tổng của từng tag cho tổng khối lượng trên mọi tag của user. |
| Topics `T(u,i)` | Cosine giữa vector `p_u` và vector tag nhị phân của bài. Tử số là tổng `p[u,t]` trên `T_i`, mẫu số là `norm₂(p_u) × sqrt(size(T_i))`. Với user có hồ sơ Topics và bài không có tag, điểm bằng 0. Thiếu hồ sơ Topics thì bỏ thành phần. |
| Difficulty `Dτ(u,i)` | `gap = r_i − P_eff(u,i)`, `distance = max(L − gap, gap − H, 0)`, `Dτ = exp(−distance/τ)`. Điểm bằng 1 trong band `[L,H]`. Thiếu rating hoặc Proficiency thì bỏ thành phần. |

[Hồ sơ người dùng](../src/pers/profiles.py) · [Topics và Difficulty](../src/pers/models/content.py)

### Công thức xếp hạng

| Phương pháp | Điểm và cách xây mô hình |
| --- | --- |
| [Popularity](../src/pers/models/popularity.py) | `score(i) = Σu X[u,i]`, tức số user khác nhau đã AC bài trong Train. Bài chưa có AC Train nhận 0. |
| [Content](../src/pers/models/content.py) | `score = 0,5T + 0,5D₁₀₀` khi đủ hai tín hiệu. Nếu chỉ có một tín hiệu thì dùng điểm của tín hiệu đó. |
| [BPR-MF](../src/pers/models/bpr.py) | Fit factors từ `X` với mục tiêu xếp cặp dương `(u,i)` trên cặp chưa quan sát `(u,j)`. BPR tối ưu log-sigmoid của `score(u,i) − score(u,j)` kèm L2. Điểm thực tế là tích vô hướng factor user và item, gồm cột bias của backend. Cold item nhận `min(score các ứng viên warm) − 1`, hoặc 0 nếu không có ứng viên warm. |
| [ItemKNN](../src/pers/models/itemknn.py) | `sim(j,i) = dot(X[:,j],X[:,i]) / (norm₂(X[:,j]) × norm₂(X[:,i]))`. Với mỗi bài `j`, giữ 100 hàng xóm có cosine dương cao nhất, bỏ chính nó. Điểm bài `i` là tổng `sim(j,i)` từ các bài `j ∈ A_u` mà `i` thuộc danh sách hàng xóm của `j`. |
| [Implicit ALS](../src/pers/models/als.py) | `score(u,i) = dot(x_u,y_i)`. Fit luân phiên factors để giảm tổng `Σ[u,i] c[u,i](X[u,i] − dot(x_u,y_i))² + λ(Σu norm₂(x_u)² + Σi norm₂(y_i)²)`. Confidence thực tế là 20 cho cặp AC và 1 cho cặp chưa quan sát. |
| [Hybrid và ablation](../src/pers/models/hybrid.py) | Dùng lại BPR factors cùng seed. Tính `score = Σ(w_j·s_j) / Σw_j` trên các thành phần khả dụng có trọng số dương. Các tín hiệu là CF đã chuẩn hóa, `T` và `D₂₀₀`. |

Hybrid chuẩn hóa CF riêng cho từng user trên toàn bộ ứng viên warm. Với `n` ứng viên warm, điểm BPR thô `s`, min `a` và max `b`, công thức là `CF = [1+(n−1)(s−a)/(b−a)]/n`. Khi mọi điểm warm bằng nhau thì `CF=1`. Với user có BPR factor, cold item nhận `CF=0` và vẫn có thể lên hạng nhờ Topics hoặc Difficulty. Với user thiếu factor, Hybrid bỏ CF khỏi công thức. Baseline BPR, ItemKNN và ALS dùng Content fallback cho cold user khi recipe gắn fallback. Khi thiếu mọi tín hiệu, điểm ở trạng thái unknown.

| Nhánh ablation cố định | CF | Topics | Difficulty |
| --- | ---: | ---: | ---: |
| CF, tức BPR-MF | 1 | 0 | 0 |
| CF + Topics | 8/9 | 1/9 | 0 |
| CF + Difficulty | 8/9 | 0 | 1/9 |
| CF + Topics + Difficulty, tức Hybrid | 0,8 | 0,1 | 0,1 |

Nhánh CF + Difficulty vẫn đọc tags để tính Proficiency hiệu dụng. BPR và ALS fit factors bằng thuật toán lặp. ItemKNN dựng ma trận láng giềng từ Train. Popularity đếm AC, Content dựng hồ sơ, còn Hybrid và các nhánh ablation dùng lại BPR factors. [Recipe ablation Temporal](../configs/experiments/cf1000/temporal/cf1000-g3-validation-v1/README.md) · [Recipe ablation Random 5.000](../configs/experiments/cf5000/random-ac/cf5000-random-ablations-v1/README.md)

### Cấu hình đã dùng trong Temporal Validation 1.000 v2

| Thành phần | Thiết lập của lượt đã chạy |
| --- | --- |
| Reference Proficiency | Quantile 0,9 với nội suy tuyến tính, toàn lịch sử trước cutoff, ít nhất 5 bài Accepted khác nhau có rating. Làm trơn skill theo tag với hệ số 5, ngưỡng bằng chứng tag là 2. |
| Topic Preferences | Mỗi bài riêng biệt có tương tác hợp lệ đóng góp tổng trọng số 1, chia đều cho các tag của bài. Chuẩn hóa tổng trọng số theo user. |
| Challenge band | `[0, 400]` điểm rating so với Proficiency hiệu dụng. Skill theo tag thiếu bằng chứng dùng global Proficiency và gắn cờ bất định. |
| BPR-MF | 128 factors, regularization 0,01, learning rate 0,05, 20 iterations, CPU 1 thread. |
| Content | Cosine chủ đề và điểm phù hợp độ khó có trọng số 0,5 / 0,5, tau 100. |
| Hybrid | CF min–max theo tập ứng viên, trọng số CF / Topics / Difficulty là 0,8 / 0,1 / 0,1, tau 200. Chuẩn hóa lại trọng số khi thiếu thành phần. |
| ItemKNN và implicit ALS | ItemKNN cosine giữ tối đa 100 hàng xóm mỗi item. ALS dùng 128 factors, regularization 0,01, alpha 20, 20 iterations, 1 thread. |
| Seed | BPR, Hybrid và ALS dùng 0/1/2. Hybrid dùng lại BPR factors cùng seed. Popularity, Content và ItemKNN chạy một lượt mỗi phương pháp. |

Temporal Test 1.000 v2 dùng cấu hình đã khóa ở G3. Temporal Validation 5.000 v2 dùng quantile 0,8 và band `[0, 200]`, nên tỷ lệ trong band giữa hai bộ cần đọc cùng biên tham chiếu. [Recipe 1.000](../configs/experiments/cf1000/temporal/cf1000-historical-v2-six-methods-v1/README.md) · [Khóa G3 1.000](../configs/protocols/cf1000-historical-v2/g3-test-lock.yaml) · [Recipe 5.000](../configs/experiments/cf5000/temporal/cf5000-historical-v2-six-methods-v1/README.md)

### Evaluation

- **NDCG@10, Recall@10:** chất lượng xếp hạng trên toàn bộ candidates hợp lệ. Các lượt báo cáo mới còn có Precision@10, Hit Rate@10 và MRR@10.
- **Difficulty Gap:** độ khó bài trừ năng lực ước lượng, giữ dấu và xem phân bố.
- **Challenge-Band Ratio:** tỷ lệ bài đủ bằng chứng nằm trong khoảng thử thách đã chọn.
- **Ranking–Challenge Trade-off:** phân tích đánh đổi giữa ranking và mức thử thách.

Dùng chung reference estimator/band giữa các mô hình; phân tích Validation về độ ổn định Proficiency, band, warm-user/warm-item và fallback trước khi khóa G3. Mô hình ngẫu nhiên chạy ít nhất 3 seed; báo độ bất định bằng bootstrap theo user theo analysis plan.

Các metric độ khó chỉ là **proxy**, chưa chứng minh xác suất giải đúng được hiệu chuẩn hoặc Actual Learning Improvement. Kết quả không cải thiện cũng phải được báo cáo. Thí nghiệm Practice-only so với Contest + Practice là phần bổ sung, không bắt buộc.

Gọi `Y_u` là tập nhãn dương trong candidates của user, `H_u(K)` là tập các hạng từ 1 đến K có hit và `G_u(K)` là tập các lượt đề xuất có Gap hợp lệ, giữ cả những Gap trùng giá trị.

| Chỉ số | Công thức và cách đọc |
| --- | --- |
| Precision@K | `size(H_u(K))/K` cho từng user, kể cả khi danh sách ngắn hơn K. |
| Recall@K | `size(H_u(K))/size(Y_u)` cho từng user. |
| NDCG@K | `DCG/IDCG`. DCG cộng `1/log₂(r+1)` tại từng hạng hit `r`. IDCG cộng cùng trọng số tại các hạng 1 đến `min(K,size(Y_u))`. |
| Hit Rate@K | Lấy trung bình chỉ báo `I(size(H_u(K)) > 0)`. |
| MRR@K | Lấy trung bình `1/min(H_u(K))`, quy ước 0 khi user không có hit. |
| Challenge-Band Ratio | Với từng user, chia số Gap trong `[L,H]` cho `size(G_u(K))`, rồi lấy trung bình theo user có Gap hợp lệ. |
| Mean Difficulty Gap | Cộng Gap hợp lệ từ mọi user và chia cho tổng số Gap hợp lệ. Giá trị âm cho biết rating trung bình thấp hơn Proficiency tham chiếu theo các lượt đề xuất này. |

Năm metric ranking lấy macro theo **user có ít nhất một nhãn**. User có nhãn mà không có hit đóng góp 0. Mẫu số của metric độ khó có thể lớn hơn mẫu số ranking vì nó phụ thuộc bằng chứng hồ sơ và rating. Mean và SD theo seed mô tả biến động giữa các lượt khởi tạo. Khoảng tin cậy theo user cần paired bootstrap theo kế hoạch khóa trước Test. [Định nghĩa evaluator](ARCHITECTURE.md#12-evaluator-và-ý-nghĩa-metrics)

## 5. MVP và hướng nghiên cứu

Backend Python modular monolith: HTTPX cho collector, JSON gzip/Parquet/DuckDB cho dữ liệu, NumPy/SciPy và BPR CPU qua `implicit` cho mô hình. Demo dùng **React + Vite/TypeScript → FastAPI cục bộ → shared recommendation service**; frontend không tự tính lại scoring.

Demo nạp bundle chuẩn bị trước, chạy không cần Internet nhưng cần API localhost. Handle trong dataset nhận khuyến nghị cá nhân hóa/fallback có cờ. Handle ngoài dataset chỉ nhận trạng thái thiếu dữ liệu offline hoặc danh sách chung; không tuyên bố tài khoản đã được xác minh hay đã lọc lịch sử Accepted. Live synchronization thuộc mở rộng; không thêm microservices, GPU hoặc cloud bắt buộc.

Câu hỏi nghiên cứu dự kiến: **bổ sung Topics và Difficulty vào CF ảnh hưởng thế nào tới Ranking Quality và Difficulty Suitability dưới cùng temporal protocol?** Điểm tập trung là so sánh có kiểm chứng, ablation, phân tích trade-off/fallback và công bố giới hạn dữ liệu. Tính mới cần tiếp tục đối chiếu [Related Work](REFERENCES.md); chưa khẳng định novelty hoặc có bằng chứng submit paper.

## 6. Kết quả đã có và việc còn lại

| Lượt đánh giá | Kết quả chính |
| --- | --- |
| Temporal Validation 1.000, tháng 5–6 | Sáu mô hình. Solved có 255 user và 4.239 cặp dương, Attempted có 267 user và 4.531 cặp dương. Hybrid đạt NDCG@10 Solved 0,06066. [Bốn mô hình](../output/cf1000/temporal/validation/runs/cf1000-four-methods-full-v1/report.md) · [ItemKNN/ALS](../output/cf1000/temporal/validation/runs/cf1000-itemknn-als-temporal-v1/report.md) |
| Temporal Validation 1.000, tháng 2–6 | Sáu mô hình. Solved có 419 user và 13.449 cặp dương, Attempted có 439 user và 14.458 cặp dương. BPR đạt Recall@10 3,748% và NDCG@10 0,07907 trên Solved. Hybrid đạt 3,716% và 0,07773, với Band Ratio 50,10% so với 29,08% của BPR. [Báo cáo v2](../output/cf1000/temporal/validation/runs/cf1000-historical-v2-six-methods-v1/report.md) |
| Temporal Validation 5.000, tháng 5–6 | Popularity, Content và BPR. Solved có 1.312 user và 24.602 cặp dương, Attempted có 1.370 user và 26.306 cặp dương. BPR đạt NDCG@10 Solved 0,04929. Band tham chiếu là [0, 200], còn các lượt đủ sáu mô hình của bộ 1.000 dùng [0, 400]. [Chỉ mục](../output/cf5000/temporal/validation/README.md) |
| Temporal Validation 5.000 v2, 7 tháng | Solved có 2.405 user và 106.743 cặp dương. Attempted có 2.505 user và 114.074 cặp dương. CF + Difficulty dẫn NDCG trong bốn nhánh ablation ở cả ba K và cả hai nhãn. Trên Solved Top 10, CF + Difficulty đạt NDCG 0,08974 và Band Ratio 46,25%, so với 0,08610 và 27,27% của BPR. ALS dẫn Recall@50 Solved với 10,96%. [Sáu mô hình](../output/cf5000/temporal/validation/runs/cf5000-historical-v2-six-methods-top50-v1/top-k-report.md) · [Bốn nhánh ablation](../output/cf5000/temporal/validation/analyses/cf5000-historical-v2-ablations-top50-v1/top-k-report.md) |
| Temporal Test 1.000 v2, 4 tháng | Solved có 328 user và 8.288 cặp dương. Attempted có 346 user và 8.839 cặp dương. Trên Solved, CF + Difficulty đạt NDCG@10 0,06312 và Band Ratio 52,63%, so với BPR 0,05857 và 28,57%. Chênh lệch NDCG chưa đạt ý nghĩa thống kê sau hiệu chỉnh Holm (`p=0,11549`). [Báo cáo Test](../output/cf1000/temporal/test/cf1000-historical-v2-top50-v1/top-k-report.md) |
| Temporal Test 5.000 v2, 6 tháng | Solved có 1.698 user và 52.871 cặp dương. Attempted có 1.789 user và 56.128 cặp dương. Trên Solved@10, CF + Difficulty đạt NDCG 0,06200 và Band Ratio 47,03%, so với 0,06056 và 26,82% của BPR. Chênh lệch NDCG là +0,00145, CI bootstrap 95% [−0,00050; +0,00336], p Holm 0,28477. [Báo cáo Test](../output/cf5000/temporal/test/cf5000-historical-v2-top50-v1/top-k-report.md) |
| Random AC Validation 5.000 | 4.856 user có nhãn và 155.843 cặp dương. Ablation chấm thêm hai nhánh trên ba BPR seed đã lưu. Ở Top 10, CF + Topics có NDCG 0,2430 và Band Ratio 27,55%, CF + Difficulty có 0,2192 và 51,87%, BPR có 0,2496 và 27,10%. ALS dẫn Recall@10/20/50: 23,70%/34,21%/50,31%. [Báo cáo ablation](../output/cf5000/random-ac/validation/cf5000-random-ablations-v1/top-k-report.md) |
| Random AC Test 1.000 và 5.000 | ALS dẫn Recall và NDCG ở cả ba mức K trên hai bộ. Recall@10 là 28,28%/28,93%, NDCG@10 là 0,4393/0,4266 theo thứ tự 1.000/5.000. Trên bộ 5.000, CF + Difficulty đạt Band Ratio@10 52,49% và NDCG@10 0,31202, so với 28,64% và 0,36045 của BPR. [Random Test 1.000](../output/cf1000/random-ac/test/cf1000-random-test-ablations-v1/top-k-report.md) · [Random Test 5.000](../output/cf5000/random-ac/test/cf5000-random-test-ablations-v1/top-k-report.md) |

### Tiến độ theo bộ, split và K

Sáu cấu hình gồm Popularity, Content, BPR, Hybrid, ItemKNN và ALS. Tám cấu hình có thêm CF + Topics và CF + Difficulty. K=10 là mốc chính, K=20/50 là phân tích bổ trợ.

| Bộ và split | Top 10 | Top 20 | Top 50 |
| --- | --- | --- | --- |
| 1.000 Temporal v2 Validation | 8 | 8 | 8 |
| 1.000 Temporal v2 Test | 8 | 8 | 8 |
| 1.000 [Random Validation](../output/cf1000/random-ac/validation/cf1000-random-ablations-v1/top-k-report.md) | 8 | 8 | 8 |
| 1.000 Random Test | 8 | 8 | 8 |
| 5.000 Temporal v2 Validation | 8 | 8 | 8 |
| 5.000 Temporal v2 Test | 8 | 8 | 8 |
| 5.000 Random Validation | 8 | 8 | 8 |
| 5.000 Random Test | 8 | 8 | 8 |

**Đối chiếu hai cửa sổ.** Sau xử lý `acmsguru` cho Solved, NDCG@10 tăng ở cả sáu mô hình trên 268 user chung từ tháng 5–6 sang tháng 2–6. Recall@10 tăng ở năm mô hình và giảm ở ItemKNN. Lịch sử train, catalog và số nhãn thay đổi theo cutoff, nên đây là so sánh mô tả giữa hai thiết lập. [Báo cáo đối chiếu](../output/cf1000/temporal/validation/analyses/p09-cf1000-window-comparison-v1/report.md)

**Bằng chứng cho G3.** Audit v2 tái dùng BPR factors ba seed. Trên warm-user × warm-item có 416 user có nhãn Solved và 13.096 cặp dương, BPR/Hybrid đạt NDCG@10 0,07964/0,07829. Chênh lệch giữ cùng chiều với tập đầy đủ. Estimator phủ 944/1.000 user, mỗi user trong số đó có ít nhất 10 ứng viên trong band [0, 400]. Nhóm thiếu user factor chỉ có một user có nhãn Solved, nên bằng chứng về hiệu quả fallback ở nhóm này còn ít. [Báo cáo audit](../output/cf1000/temporal/validation/analyses/cf1000-g3-validation-v1/report.md)

1. **Bộ 1.000.** G3 và P10 Temporal v2 đã có kết quả, kèm phân tích bootstrap theo user. [Khóa G3](../configs/protocols/cf1000-historical-v2/g3-test-lock.yaml) · [Lượt tái lập](../output/cf1000/temporal/test/cf1000-historical-v2-top50-v1-reproduction/manifest.json)
2. **Bộ 5.000.** Temporal v2 Test và đối chiếu tái lập đã hoàn tất. Lượt tái lập khớp 18 bản ghi theo cấu hình và seed, báo cáo Top 10/20/50 và phân tích bootstrap. [Phân tích Test](../output/cf5000/temporal/test/cf5000-historical-v2-top50-v1/analysis.json) · [Manifest tái lập](../output/cf5000/temporal/test/cf5000-historical-v2-top50-v1-reproduction/manifest.json)
3. **P11–P13/G4.** Có thể chuẩn bị demo bằng fixture trong lúc review. Sau đó tích hợp bundle cuối, kiểm tra offline và hoàn thiện báo cáo, slide, hướng dẫn tái lập. [Demo](superpowers/plans/phases/phase07-api-and-demo.md) · [Bàn giao](superpowers/plans/phases/phase08-report-and-handoff.md)

## 7. Diễn giải kết quả cho báo cáo môn

### Xếp hạng và độ phù hợp thử thách

Trên Temporal Validation v2, Hybrid tăng Challenge-Band Ratio **21,02 điểm phần trăm** so với BPR, từ 29,08% lên 50,10%. Mean Gap chuyển từ **−85,14** sang **+7,58** điểm rating. Cùng lúc, NDCG@10 Solved giảm khoảng **0,00134** và Recall@10 giảm khoảng **0,032 điểm phần trăm**. Nhánh Attempted thể hiện cùng chiều chênh lệch NDCG và Recall. Kết quả tập con warm giữ cùng chiều, nên nhóm thiếu factor không giải thích toàn bộ chênh lệch đã quan sát. Content đạt Band Ratio khoảng **99,22%** trên v2 nhưng NDCG Solved chỉ **0,00802**, minh họa giới hạn của việc chỉ tối đa hóa tỷ lệ nằm trong band. Các chênh lệch hiện là mô tả. [Báo cáo v2](../output/cf1000/temporal/validation/runs/cf1000-historical-v2-six-methods-v1/report.md) · [Audit G3](../output/cf1000/temporal/validation/analyses/cf1000-g3-validation-v1/report.md)

### Ablation và đóng góp từng tín hiệu

Trên cửa sổ tháng 5–6 của bộ 1.000, cấu hình CF + Difficulty có trọng số **0,9 / 0 / 0,1**, tau 200, đạt NDCG **0,06116**, Recall **3,542%** và Band Ratio **49,60%**. CF tương ứng đạt **0,05851**, **3,644%** và **28,92%**. Điểm NDCG cao nhất trong nhánh CF + Topics có trọng số Topics bằng 0. Với trọng số Topics dương tốt nhất trong lưới đó, NDCG là **0,05784**. Hybrid có đủ ba trọng số dương đạt **0,06066 NDCG**, **3,500% Recall** và **51,48% Band Ratio**. Khi viết báo cáo, nêu rõ các điểm này thuộc lưới Validation v1 và tách riêng điểm có trọng số bằng 0 với Hybrid thực sự dùng đủ ba thành phần. [Bảng ablation và cấu hình](../output/cf1000/temporal/validation/selection/p09-validation-comparison-v1/report.md)

### Độ phủ nhãn, cold-start và độ nhạy hồ sơ

- **Đề xuất audit theo nhóm user.** Temporal Test v2 có nhãn Solved ở **328/1.000** và **1.698/5.000** user. Trên Validation, đếm user có Practice, có first AC thuộc Practice, rồi còn nhãn sau khi đối chiếu ứng viên. Phân nhóm theo số bài AC và rating trước cutoff, giữ riêng nhóm thiếu rating. Ngưỡng `rating < 1200` có thể dùng để mô tả một nhóm, nhưng thiếu cơ sở để dùng làm tiêu chí lọc bot. [Audit Test bộ 1.000 và 5.000](superpowers/plans/phases/phase06-test-and-analysis.md)
- **So sánh cửa sổ.** Cùng 268 user có nhãn Solved sau xử lý `acmsguru`, cửa sổ tháng 5–6 có 4.979 cặp dương và tháng 2–6 có 11.511. BPR NDCG@10 đi từ **0,057921 lên 0,101722**. Hybrid Recall đi từ **3,4386% lên 3,7023%**. ItemKNN NDCG tăng nhưng Recall giảm từ **2,8825% xuống 2,3774%**. Bảng chung kiểm soát thành phần user. Lịch sử train, catalog và mật độ nhãn vẫn khác theo cutoff. [Đối chiếu cửa sổ](../output/cf1000/temporal/validation/analyses/p09-cf1000-window-comparison-v1/report.md)
- **Chất lượng dữ liệu.** Replay nhãn tháng 5–6 trên cùng candidates xác minh **434 observations của 193 submissions** nhờ khóa problemset và index cho `acmsguru`. Nhãn Solved tăng từ **4.239 lên 5.007**, user có nhãn tăng từ **255 lên 277**. Một audit khác thêm lựa chọn `CONTESTANT` vào điều kiện nhãn trên cùng dữ liệu và ghi **0 cặp dương mới**. Các số này mô tả riêng lượt audit với cửa sổ và policy đã dùng. [Replay định danh](../output/cf1000/temporal/validation/analyses/p09-acmsguru-label-replay-v1/report.md) · [Audit Contest + Practice](../output/cf1000/temporal/validation/analyses/p09-contest-practice-label-count-v1/report.md)
- **Warm/cold và fallback.** Warm-user và warm-item có tương tác Train hợp lệ và factor đã học. V2 có **990 warm-user**, **8.470 warm-item**. Tập con warm-user × warm-item giữ **416 user / 13.096 nhãn Solved**, so với **419 / 13.449** ở tập đầy đủ. Điểm của tập con lấy từ điểm đã tính trên toàn bộ candidates để giữ chuẩn hóa Hybrid. Mỗi seed có 100/10.000 vị trí BPR dùng Content fallback. Hybrid có 460 vị trí dùng CF + Topics, 90 chỉ dùng Topics và 10 thiếu điểm. [Audit warm/fallback](../output/cf1000/temporal/validation/analyses/cf1000-g3-validation-v1/report.md)
- **Proficiency và band.** Reference phủ **944 user**, đều có ít nhất 10 ứng viên trong band. Dùng lịch sử 12 tháng còn 934 user, ngưỡng 10 bài còn 889 user. Giảm q từ 0,9 xuống 0,8 giữ độ phủ 944 user và thay đổi Proficiency tuyệt đối trung vị 100 điểm. Kiểm tra bỏ một bài AC cho **P90 thay đổi tuyệt đối 20 điểm** trong các trường hợp vẫn tính được, với **12/2.832** lượt tụt dưới ngưỡng bằng chứng. [Summary audit](../output/cf1000/temporal/validation/analyses/cf1000-g3-validation-v1/summary.json)

### Cách đặt Random AC trong báo cáo

Trình bày Random AC như benchmark tìm lại các cặp Accepted giữ lại. Trên Random Test 5.000, ALS có **Recall@10 28,93%, Precision@10 31,95%** và **NDCG@10 0,4266**. Trung bình mỗi user có khoảng **9.917 ứng viên**, tính trên toàn bộ 5.000 user. Recall lại lấy trung bình trên 4.909 user có nhãn, với mẫu số là số nhãn Test của từng user. Trần macro Recall@10 theo số nhãn ở lượt này là **60,99%**. Khi viết kết luận về khả năng dự đoán theo thời gian, dẫn kết quả Temporal riêng. Các lượt ItemKNN/ALS Random Test là đánh giá bổ trợ sau khi đã xem kết quả random của các mô hình trước đó. [Báo cáo Random Test 5.000](../output/cf5000/random-ac/test/cf5000-itemknn-als-random-v1-test/report.md)

### Giới hạn và bố cục báo cáo

1. **Giới thiệu và Related Work.** Nêu câu hỏi về ranking và challenge. Dùng các nguồn trong References theo mức đã đọc và ghi nguồn gốc khi trích dẫn. [Related Work, BPR, NDCG và temporal leakage](REFERENCES.md)
2. **Dữ liệu và phương pháp.** Mô tả quy mô, cutoff, evidence policy, nhãn, lọc candidates, Proficiency và từng scorer. Ghi rõ khi một con số đến từ pilot/audit, Validation hay Test.
3. **Thực nghiệm.** Dùng bảng đầy đủ ở mục 8, kèm mẫu số, band và seed. Phân tích chính dùng toàn bộ candidates. Sau đó trình bày ablation, nhóm warm và đối chiếu hai cửa sổ.
4. **Thảo luận.** Dữ liệu snapshot giới hạn độ phủ lịch sử, nhãn quan sát phụ thuộc bài user chọn thử, và Proficiency là proxy. Thực nghiệm offline chưa có đánh giá tác động học tập. Độ lệch giữa seed khác với khoảng tin cậy của chênh lệch theo user. Temporal Test và bootstrap còn phụ thuộc G3, vì vậy kết luận hiện tại ghi rõ phạm vi Validation.
5. **Demo và tái lập.** Mô tả luồng offline, cutoff và fallback trong phần thiết kế. Khi có bản chạy nghiệm thu, bổ sung ảnh demo, bundle ID, môi trường, lệnh và manifest tương ứng. [Kế hoạch nghiệm thu](superpowers/plans/phases/phase07-api-and-demo.md)

## 8. Bảng số liệu đầy đủ

Các bảng bảy metric theo K mới nhất nằm trong báo cáo của từng lượt. Các bảng bên dưới lưu số liệu Top 10 và các lượt đối chiếu lịch sử.

| Lượt | Bảng metric |
| --- | --- |
| Temporal v2 1.000 Validation | [Tám cấu hình Top 10/20/50](../output/cf1000/temporal/validation/runs/cf1000-historical-v2-eight-models-top50-v1/top-k-report.md) · [Audit ablation và nhóm warm](../output/cf1000/temporal/validation/analyses/cf1000-g3-ablations-v2/report.md) |
| Temporal v2 1.000 Test | [Top 10/20/50, Solved và Attempted](../output/cf1000/temporal/test/cf1000-historical-v2-top50-v1/top-k-report.md) |
| Temporal v2 5.000 Validation | [Sáu mô hình Top 10/20/50](../output/cf5000/temporal/validation/runs/cf5000-historical-v2-six-methods-top50-v1/top-k-report.md) · [Ablation Top 10/20/50, Solved và Attempted](../output/cf5000/temporal/validation/analyses/cf5000-historical-v2-ablations-top50-v1/top-k-report.md) |
| Temporal v2 5.000 Test | [Top 10/20/50, Solved và Attempted](../output/cf5000/temporal/test/cf5000-historical-v2-top50-v1/top-k-report.md) |
| Random 1.000 Validation và Test | [Validation Top 10/20/50](../output/cf1000/random-ac/validation/cf1000-random-ablations-v1/top-k-report.md) · [Test Top 10/20/50](../output/cf1000/random-ac/test/cf1000-random-test-ablations-v1/top-k-report.md) |
| Random 5.000 Validation | [Top 10/20/50](../output/cf5000/random-ac/validation/cf5000-random-ablations-v1/top-k-report.md) |
| Random 5.000 Test | [Tám cấu hình Top 10/20/50](../output/cf5000/random-ac/test/cf5000-random-test-ablations-v1/top-k-report.md) |

Các bảng ghi mean. Với BPR, Hybrid và ALS, phần **±** là sample SD qua ba seed khi có trong nguồn. Các chỉ số ranking và Band Ratio dùng thang 0–1. Mean Gap dùng điểm rating. Dấu **—** nghĩa là report nguồn chưa có độ đo này.

### Temporal Validation 1.000 v1 (05/2025-06/2025)

**Solved** (255 user / 4.239 cặp dương).

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,01961 | 0,01132 | 0,02259 | 0,10196 | 0,04894 | 0,12103 | -228,22 |
| Content | 0,00314 | 0,00349 | 0,00353 | 0,03137 | 0,00681 | 0,99369 | 185,70 |
| BPR | 0,04928 ± 0,00230 | 0,03644 ± 0,00398 | 0,05851 ± 0,00100 | 0,22353 ± 0,00000 | 0,10467 ± 0,00472 | 0,28917 ± 0,00829 | -81,18 ± 3,89 |
| Hybrid | 0,04993 ± 0,00387 | 0,03500 ± 0,00135 | 0,06066 ± 0,00240 | 0,22876 ± 0,00599 | 0,10871 ± 0,00093 | 0,51479 ± 0,01005 | 17,25 ± 4,28 |
| ItemKNN | 0,04627 | 0,02943 | 0,05120 | 0,19608 | 0,08848 | 0,23291 | -126,15 |
| ALS | 0,03268 ± 0,00317 | 0,01969 ± 0,00248 | 0,03783 ± 0,00335 | 0,18039 ± 0,02449 | 0,07304 ± 0,00660 | 0,28163 ± 0,00573 | -110,97 ± 0,17 |

**Attempted** (267 user / 4.531 cặp dương).

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,01910 | 0,01055 | 0,02193 | 0,10112 | 0,04767 | 0,12103 | -228,22 |
| Content | 0,00300 | 0,00206 | 0,00298 | 0,02996 | 0,00650 | 0,99369 | 185,70 |
| BPR | 0,04769 ± 0,00241 | 0,03257 ± 0,00303 | 0,05576 ± 0,00135 | 0,21473 ± 0,00216 | 0,10009 ± 0,00473 | 0,28917 ± 0,00829 | -81,18 ± 3,89 |
| Hybrid | 0,04831 ± 0,00389 | 0,03164 ± 0,00243 | 0,05785 ± 0,00286 | 0,22097 ± 0,00649 | 0,10421 ± 0,00060 | 0,51479 ± 0,01005 | 17,25 ± 4,28 |
| ItemKNN | 0,04419 | 0,02701 | 0,04870 | 0,18727 | 0,08451 | 0,23291 | -126,15 |
| ALS | 0,03184 ± 0,00320 | 0,01835 ± 0,00222 | 0,03670 ± 0,00357 | 0,17603 ± 0,02701 | 0,07144 ± 0,00865 | 0,28163 ± 0,00573 | -110,97 ± 0,17 |

Nguồn: [cf1000-four-methods-full-v1](../output/cf1000/temporal/validation/runs/cf1000-four-methods-full-v1/report.md) / [cf1000-itemknn-als-temporal-v1](../output/cf1000/temporal/validation/runs/cf1000-itemknn-als-temporal-v1/report.md)

### Temporal Validation 1.000 v2 (02/2025-06/2025)

**Solved** (419 user / 13.449 cặp dương).

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,02959 | 0,01495 | 0,03331 | 0,17184 | 0,07511 | 0,13390 | -223,01 |
| Content | 0,00692 | 0,00562 | 0,00802 | 0,05967 | 0,01771 | 0,99216 | 184,17 |
| BPR | 0,06985 ± 0,00162 | 0,03748 ± 0,00200 | 0,07907 ± 0,00235 | 0,28958 ± 0,02085 | 0,13176 ± 0,00513 | 0,29082 ± 0,00098 | -85,14 ± 0,40 |
| Hybrid | 0,06858 ± 0,00155 | 0,03716 ± 0,00244 | 0,07773 ± 0,00023 | 0,29196 ± 0,02745 | 0,13192 ± 0,00549 | 0,50099 ± 0,00172 | 7,58 ± 1,06 |
| ItemKNN | 0,05489 | 0,03018 | 0,06399 | 0,23628 | 0,11225 | 0,23528 | -130,39 |
| ALS | 0,05346 ± 0,00248 | 0,02782 ± 0,00228 | 0,05759 ± 0,00277 | 0,26730 ± 0,00631 | 0,09935 ± 0,00570 | 0,29230 ± 0,00313 | -105,18 ± 1,15 |

**Attempted** (439 user / 14.458 cặp dương).

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,02916 | 0,01388 | 0,03266 | 0,16856 | 0,07336 | 0,13390 | -223,01 |
| Content | 0,00706 | 0,00313 | 0,00736 | 0,05695 | 0,01690 | 0,99216 | 184,17 |
| BPR | 0,06849 ± 0,00171 | 0,03461 ± 0,00223 | 0,07659 ± 0,00220 | 0,28322 ± 0,01990 | 0,12846 ± 0,00395 | 0,29082 ± 0,00098 | -85,14 ± 0,40 |
| Hybrid | 0,06743 ± 0,00139 | 0,03439 ± 0,00218 | 0,07542 ± 0,00014 | 0,28778 ± 0,02746 | 0,12883 ± 0,00551 | 0,50099 ± 0,00172 | 7,58 ± 1,06 |
| ItemKNN | 0,05330 | 0,02752 | 0,06169 | 0,22551 | 0,10877 | 0,23528 | -130,39 |
| ALS | 0,05270 ± 0,00225 | 0,02688 ± 0,00254 | 0,05746 ± 0,00239 | 0,26272 ± 0,01052 | 0,09889 ± 0,00624 | 0,29230 ± 0,00313 | -105,18 ± 1,15 |

Nguồn: [cf1000-historical-v2-six-methods-v1](../output/cf1000/temporal/validation/runs/cf1000-historical-v2-six-methods-v1/report.md)

### Temporal Validation 5.000 v1 (05/2025-06/2025)

**Solved** (1.312 user / 24.602 cặp dương).

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,01280 | 0,00932 | 0,01553 | — | — | 0,12798 | -181,42 |
| Content | 0,00526 | 0,00175 | 0,00579 | — | — | 0,98197 | 102,49 |
| BPR | 0,04210 ± 0,00138 | 0,03067 ± 0,00032 | 0,04929 ± 0,00154 | — | — | 0,26862 ± 0,00165 | -5,31 ± 2,83 |

**Attempted** (1.370 user / 26.306 cặp dương).

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,01285 | 0,00885 | 0,01552 | — | — | 0,12798 | -181,42 |
| Content | 0,00518 | 0,00164 | 0,00574 | — | — | 0,98197 | 102,49 |
| BPR | 0,04180 ± 0,00150 | 0,02832 ± 0,00045 | 0,04811 ± 0,00165 | — | — | 0,26862 ± 0,00165 | -5,31 ± 2,83 |

Nguồn: [popularity-content-v1](../output/cf5000/temporal/validation/runs/popularity-content-v1/report.md) / [bpr-v1](../output/cf5000/temporal/validation/runs/bpr-v1/report.md)

### Random AC 1.000 Validation

967 user / 31.569 cặp dương.

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,14964 | 0,11393 | 0,20393 | 0,74354 | 0,43638 | 0,10946 | -259,67 |
| Content | 0,00796 | 0,00132 | 0,00703 | 0,06722 | 0,01585 | 0,99352 | 184,71 |
| BPR | 0,17852 ± 0,00116 | 0,14615 ± 0,00149 | 0,22782 ± 0,00190 | 0,77973 ± 0,00646 | 0,40935 ± 0,00513 | 0,24467 ± 0,00191 | -116,99 ± 2,55 |
| Hybrid | 0,15529 ± 0,00286 | 0,12417 ± 0,00263 | 0,19530 ± 0,00367 | 0,72768 ± 0,00632 | 0,36242 ± 0,00928 | 0,48356 ± 0,00591 | -4,25 ± 3,75 |
| ItemKNN | 0,20414 | 0,15653 | 0,24912 | 0,80558 | 0,42614 | 0,18395 | -164,39 |
| ALS | 0,23120 ± 0,00182 | 0,20462 ± 0,00206 | 0,29867 ± 0,00147 | 0,88900 ± 0,00215 | 0,49881 ± 0,01079 | 0,18711 ± 0,00176 | -177,80 ± 1,56 |

Nguồn chỉ số: [Báo cáo tổng hợp](../output/cf1000/random-ac/validation/cf1000-random-ablations-v1/top-k-report.md)

### Random AC 1.000 Test

982 user / 31.244 cặp dương.

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,17363 | 0,13793 | 0,24905 | 0,73625 | 0,48148 | 0,11106 | -243,38 |
| Content | 0,00855 | 0,00217 | 0,00771 | 0,07434 | 0,01743 | 0,99484 | 187,55 |
| BPR | 0,25204 ± 0,00372 | 0,20370 ± 0,00378 | 0,33394 ± 0,00392 | 0,83809 ± 0,01426 | 0,53210 ± 0,00223 | 0,25831 ± 0,00222 | -99,98 ± 1,72 |
| Hybrid | 0,21819 ± 0,00306 | 0,17936 ± 0,00233 | 0,28477 ± 0,00413 | 0,78921 ± 0,00102 | 0,45799 ± 0,00528 | 0,49424 ± 0,00727 | 7,01 ± 2,61 |
| ItemKNN | 0,28462 | 0,20058 | 0,36094 | 0,84827 | 0,55414 | 0,19726 | -147,34 |
| ALS | 0,32566 ± 0,00242 | 0,28282 ± 0,00185 | 0,43926 ± 0,00262 | 0,92464 ± 0,00529 | 0,65154 ± 0,00721 | 0,21879 ± 0,00049 | -151,00 ± 1,33 |

Nguồn chỉ số: [Báo cáo tổng hợp](../output/cf1000/random-ac/test/cf1000-random-test-ablations-v1/top-k-report.md)

### Random AC 5.000 Validation

4.856 user / 155.843 cặp dương.

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,14821 | 0,12423 | 0,21143 | 0,73229 | 0,43727 | 0,11842 | -257,07 |
| Content | 0,00914 | 0,00214 | 0,00817 | 0,07764 | 0,01821 | 0,99265 | 184,28 |
| BPR | 0,19063 ± 0,00280 | 0,16952 ± 0,00258 | 0,24963 ± 0,00383 | 0,79428 ± 0,00612 | 0,42446 ± 0,00784 | 0,27099 ± 0,00494 | -90,11 ± 3,12 |
| Hybrid | 0,16614 ± 0,00222 | 0,14553 ± 0,00190 | 0,21433 ± 0,00281 | 0,74485 ± 0,00165 | 0,37426 ± 0,00636 | 0,51221 ± 0,00289 | 15,13 ± 1,06 |
| ItemKNN | 0,23433 | 0,18596 | 0,29835 | 0,85894 | 0,49328 | 0,16999 | -180,85 |
| ALS | 0,25248 ± 0,00193 | 0,23701 ± 0,00104 | 0,32773 ± 0,00210 | 0,90809 ± 0,00206 | 0,51035 ± 0,00253 | 0,20256 ± 0,00231 | -167,90 ± 0,99 |

Nguồn chỉ số: [Báo cáo tổng hợp](../output/cf5000/random-ac/validation/cf5000-random-ablations-v1/top-k-report.md)

### Random AC 5.000 Test

4.909 user / 154.238 cặp dương.

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,17097 | 0,14177 | 0,25031 | 0,72785 | 0,48742 | 0,12333 | -243,22 |
| Content | 0,00856 | 0,00242 | 0,00788 | 0,07252 | 0,01759 | 0,99298 | 185,31 |
| BPR | 0,27071 ± 0,00217 | 0,22306 ± 0,00201 | 0,36045 ± 0,00243 | 0,84023 ± 0,00147 | 0,55182 ± 0,00104 | 0,28638 ± 0,00325 | -75,90 ± 2,55 |
| Hybrid | 0,23341 ± 0,00154 | 0,19208 ± 0,00174 | 0,30753 ± 0,00174 | 0,79704 ± 0,00189 | 0,48539 ± 0,00312 | 0,51765 ± 0,00077 | 22,91 ± 0,95 |
| ItemKNN | 0,31654 | 0,22353 | 0,41154 | 0,86168 | 0,61575 | 0,18057 | -167,66 |
| ALS | 0,31953 ± 0,00070 | 0,28933 ± 0,00107 | 0,42657 ± 0,00064 | 0,92205 ± 0,00227 | 0,61040 ± 0,00117 | 0,23042 ± 0,00022 | -142,97 ± 0,25 |

Nguồn: [cf5000-random-ac-v1-test](../output/cf5000/random-ac/test/cf5000-random-ac-v1-test/report.md) / [cf5000-itemknn-als-random-v1-test](../output/cf5000/random-ac/test/cf5000-itemknn-als-random-v1-test/report.md)

### Temporal Validation 1.000: Solved replay acmsguru

**277 / 419 user** (05-06 → 02-06).

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,02058 → 0,02959 | 0,01118 → 0,01495 | 0,02346 → 0,03331 | 0,10469 → 0,17184 | 0,05087 → 0,07511 |
| Content | 0,00325 → 0,00692 | 0,00327 → 0,00562 | 0,00356 → 0,00802 | 0,03249 → 0,05967 | 0,00699 → 0,01771 |
| BPR | 0,04705 → 0,06985 | 0,03431 → 0,03748 | 0,05604 → 0,07907 | 0,21901 → 0,28958 | 0,10322 → 0,13176 |
| Hybrid | 0,04765 → 0,06858 | 0,03327 → 0,03716 | 0,05785 → 0,07773 | 0,22503 → 0,29196 | 0,10578 → 0,13192 |
| ItemKNN | 0,04585 → 0,05489 | 0,02789 → 0,03018 | 0,05019 → 0,06399 | 0,19856 → 0,23628 | 0,08792 → 0,11225 |
| ALS | 0,03165 → 0,05346 | 0,01865 → 0,02782 | 0,03639 → 0,05759 | 0,17810 → 0,26730 | 0,07129 → 0,09935 |

**268 user** (05-06 → 02-06).

| Mô hình | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,02127 → 0,03731 | 0,01155 → 0,01530 | 0,02425 → 0,04223 | 0,10821 → 0,20149 | 0,05257 → 0,09398 |
| Content | 0,00336 → 0,00933 | 0,00338 → 0,00809 | 0,00368 → 0,01120 | 0,03358 → 0,07836 | 0,00722 → 0,02432 |
| BPR | 0,04863 → 0,09428 | 0,03546 → 0,03671 | 0,05792 → 0,10172 | 0,22637 → 0,36318 | 0,10669 → 0,17008 |
| Hybrid | 0,04925 → 0,09204 | 0,03439 → 0,03702 | 0,05979 → 0,09948 | 0,23259 → 0,36567 | 0,10933 → 0,16917 |
| ItemKNN | 0,04739 → 0,07388 | 0,02883 → 0,02377 | 0,05188 → 0,07956 | 0,20522 → 0,29478 | 0,09088 → 0,14672 |
| ALS | 0,03271 → 0,07177 | 0,01927 → 0,02686 | 0,03761 → 0,07234 | 0,18408 → 0,33085 | 0,07368 → 0,12478 |

Nguồn: [p09-cf1000-window-comparison-v1](../output/cf1000/temporal/validation/analyses/p09-cf1000-window-comparison-v1/summary.json)
