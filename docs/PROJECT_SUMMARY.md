# Tóm tắt hướng làm — Programming Exercise Recommendation System

Cập nhật: **15/11/2026**, theo tài liệu và trạng thái workspace hiện tại. Đây là bản đọc nhanh; yêu cầu theo [PRD](PRD.md), thiết kế theo [Architecture](ARCHITECTURE.md), tiến độ/checklist theo [PLAN](PLAN.md). Bản tóm tắt không chốt thêm tham số, protocol hoặc phạm vi.

**Đọc nhanh hiện trạng:** dataset G2 vẫn là bộ 1.000 user. P08 và các lượt Validation P09 BPR/Proficiency/band/Hybrid/ablation đã chạy; [kết quả](../output/README.md). Raw bổ sung lên tổng 5.000 handle đã thu xong 8 batch, chưa audit/tích hợp vào dataset chính. Hướng dẫn đã tách thành [thu thập](../configs/collection/README.md) và [thực nghiệm](../configs/experiments/README.md); G3 và nhãn Test chưa mở.

## 1. Mình đang làm đồ án gì?

Xây hệ thống đề xuất tối đa **10 bài Codeforces chưa được người dùng Accepted**, dựa trên lịch sử giải bài, chủ đề và độ khó. Mục tiêu là cân bằng **Solvability** với **Appropriate Challenge**: bài có cơ sở phù hợp với người dùng và vẫn tạo thử thách vừa sức.

Đồ án có hai đầu ra chính: pipeline/thực nghiệm có thể tái lập và demo sử dụng model/dataset đã chuẩn bị. Kết quả có thể phát triển thành bản thảo paper; chưa khẳng định tính mới hoặc hiệu quả học tập.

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

**Quy mô:** người dùng đã cung cấp bộ **1.000 users/685.948 submission IDs**, được kiểm tra và tích hợp vào pipeline phát triển. Cohort bao gồm pilot 50 và toàn bộ cohort chọn 300, không cộng trùng. Quy mô này đã được duyệt làm dataset chính tại G2 ngày 09/11/2026 (`cf1000-historical-v1`); mục tiêu ban đầu 1.000–3.000 users không phải quota tự động và không cần crawl thêm chỉ để tăng số handles.

## 3. Historical Temporal Split và chống leakage

Dùng lịch sử quá khứ để mô phỏng khuyến nghị tại các **mốc thời gian chung cho mọi users**:

```text
Trước t_train       [t_train, t_test)        [t_test, t_end)
─────────────────┬─────────────────────┬────────────────────
      Train      │     Validation      │        Test
```

Tại `t_train`, model/profile chỉ dùng lịch sử hợp lệ trước mốc đó; nhãn Validation dùng để evaluator đánh giá và chọn cấu hình. Sau khi khóa lựa chọn, model cuối có thể refit bằng lịch sử trước `t_test` theo policy đã duyệt rồi đánh giá Test. **Future labels không đi vào trainer, profile builder, scorer, service hoặc bộ lọc negative samples BPR.** Test không dùng để chọn tham số, cohort hoặc cutoffs.

Candidates phải có bằng chứng Practice Availability trước cutoff và chưa Accepted theo lịch sử đã biết. Rating/tags lấy từ snapshot Wayback của API gần nhất trước cutoff theo `temporal-evidence-v1`; không dùng metadata ngày crawl để mặc định tái dựng quá khứ. Verdict hiện tại được dùng làm proxy theo policy đã duyệt, kèm công bố giới hạn và sensitivity với `SKIPPED`.

Protocol người dùng duyệt tại G2 ngày 09/11/2026: Train trước **01/05/2025**, Validation **[01/05,01/07/2025)**, Test **[01/07,01/09/2025)**, các mốc 00:00 UTC. Dùng metadata snapshot 28/04 tại cutoff Train và 20/06 tại cutoff Test. Protocol chính **đã khóa tại G2 ngày 09/11/2026**, chưa mở nhãn Test. Các cửa sổ đã audit pilot là dữ liệu phát triển; ranh giới Test đã được bảo vệ khi khóa protocol và vẫn giữ kín đến G3/P10. Chia theo thời gian không bảo đảm tỷ lệ tags/độ khó/tương tác giống nhau giữa các tập; cần báo cáo thay đổi phân bố và cold-start.

## 4. Mô hình và cách đánh giá

### Hồ sơ người dùng

- **Global Proficiency:** công thức ứng viên Quantile-based Proficiency từ độ khó các bài Accepted khác nhau có rating hợp lệ trước cutoff. Quantile, cửa sổ và minimum evidence chọn bằng Train/Validation.
- **Skill Profiles:** kỹ năng theo tag từ các bài Accepted, làm trơn về global proficiency.
- **Topic Preferences:** phân bố tương tác với các chủ đề; có thể dùng cả bài đã thử nhưng chưa AC như bằng chứng quan tâm.

Thiếu bằng chứng thì trả unknown/fallback, không gán năng lực bằng 0. Proficiency là proxy từ thành tích quan sát; Accepted-only có thiên lệch chọn bài và không thể hiện đầy đủ số lần thử hoặc mức trợ giúp.

### Các mô hình phải có

| Mô hình | Ý tưởng |
| --- | --- |
| Popularity-based | Đề xuất bài có nhiều người dùng khác nhau AC trong lịch sử Train hợp lệ |
| Content-based | Kết hợp chủ đề quan tâm với mức phù hợp độ khó |
| BPR-MF | Collaborative Filtering từ tương tác user–problem Accepted nhị phân |
| Difficulty-aware Hybrid | Kết hợp CF, Topics và Difficulty; trọng số/challenge band chọn bằng Train/Validation |

Ablation gồm **CF**, **CF + Topics**, **CF + Difficulty**, **CF + Topics + Difficulty**. CF chính là BPR-MF Baseline: tổng cộng **6 cấu hình scoring**, không phải 7. Bỏ Topics scorer vẫn có thể còn tags trong Difficulty qua skill theo tag. Không đặt điều kiện Hybrid phải thắng.

### Evaluation

- **NDCG@10, Recall@10:** chất lượng xếp hạng trên toàn bộ candidates hợp lệ.
- **Difficulty Gap:** độ khó bài trừ năng lực ước lượng, giữ dấu và xem phân bố.
- **Challenge-Band Ratio:** tỷ lệ bài đủ bằng chứng nằm trong khoảng thử thách đã chọn.
- **Ranking–Challenge Trade-off:** phân tích đánh đổi giữa ranking và mức thử thách.

Dùng chung reference estimator/band giữa các mô hình; phân tích Validation về độ ổn định Proficiency, band, warm-user/warm-item và fallback trước khi khóa G3. Mô hình ngẫu nhiên chạy ít nhất 3 seed; báo độ bất định bằng bootstrap theo user theo analysis plan.

Các metric độ khó chỉ là **proxy**, chưa chứng minh xác suất giải đúng được hiệu chuẩn hoặc Actual Learning Improvement. Kết quả không cải thiện cũng phải được báo cáo. Thí nghiệm Practice-only so với Contest + Practice là phần bổ sung, không bắt buộc.

## 5. MVP và hướng nghiên cứu

Backend Python modular monolith: HTTPX cho collector, JSON gzip/Parquet/DuckDB cho dữ liệu, NumPy/SciPy và BPR CPU qua `implicit` cho mô hình. Demo dùng **React + Vite/TypeScript → FastAPI cục bộ → shared recommendation service**; frontend không tự tính lại scoring.

Demo nạp bundle chuẩn bị trước, chạy không cần Internet nhưng cần API localhost. Handle trong dataset nhận khuyến nghị cá nhân hóa/fallback có cờ. Handle ngoài dataset chỉ nhận trạng thái thiếu dữ liệu offline hoặc danh sách chung; không tuyên bố tài khoản đã được xác minh hay đã lọc lịch sử Accepted. Live synchronization thuộc mở rộng; không thêm microservices, GPU hoặc cloud bắt buộc.

Câu hỏi nghiên cứu dự kiến: **bổ sung Topics và Difficulty vào CF ảnh hưởng thế nào tới Ranking Quality và Difficulty Suitability dưới cùng temporal protocol?** Điểm tập trung là so sánh có kiểm chứng, ablation, phân tích trade-off/fallback và công bố giới hạn dữ liệu. Tính mới cần tiếp tục đối chiếu [Related Work](REFERENCES.md); chưa khẳng định novelty hoặc có bằng chứng submit paper.

## 6. Hiện trạng và thứ tự làm tiếp

| Phần việc | Hiện trạng đã ghi nhận |
| --- | --- |
| Phase 1/P01 | Nền tảng Python/BPR CPU và môi trường đã kiểm chứng |
| Phase 2/P02–P05 | Pilot 50 users đã thu, chuẩn hóa, audit candidates/nhãn và EDA; G1 cho phép thu tiếp có điều kiện |
| Metadata lịch sử | Đã kiểm chứng snapshot 16/11/2024, 28/04/2025 và 20/06/2025; cutoffs chính 01/05 và 01/07/2025 đã khóa tại G2 |
| Phase 3/P06 | Đã kiểm tra ZIP/raw bộ 1.000 users, nhập nguyên gói vào `data/external/cf1000-handoff-v1/`, normalize lại, dựng as-of/candidates/nhãn và EDA phát triển. Đợt 300 gián đoạn giữ nguyên, không resume/crawl thêm |
| Kiểm chứng | **183 tests pass** sau triển khai `freeze-data` và consumer guards/Validation runner; **198 tests pass** ngày 10/11 sau khi manifest dùng đường dẫn tương đối (repo chạy được ở thư mục bất kỳ); 7.173 tham chiếu/checksum dữ liệu hiện hành giữ nguyên. Dữ liệu lịch sử được lưu lossless; không thay kết quả G2/raw/SQL đã công bố |
| Gate và thực nghiệm | Validation tháng 5–6 có **4.239 nhãn/255 users**. G2 đã duyệt cho `cf1000-historical-v1`; Baselines và các grid P09 đã chạy. Còn chọn cấu hình cuối, phân tích warm/fallback và khóa analysis plan/G3; chưa mở nhãn Test |
| Raw mở rộng | 4.000 handle mới complete trong 8 batch, cộng bộ cũ là 5.000 handle raw; chưa normalize/audit hoặc duyệt G2 cho dataset mở rộng |

Pilot có **1.155 nhãn Practice trên 23/50 users** trong cửa sổ phát triển; 27 users không có nhãn, 5 users chiếm khoảng 59,57% số nhãn. Đây là mô tả pilot, không phải kết quả mô hình và không bảo đảm tỷ lệ tương tự khi mở rộng. Coverage ≈97,52% chỉ trong catalog snapshot ghim, không đại diện toàn catalog thực tại cutoff.

Bộ 1.000 users đã audit cùng cửa sổ phát triển `[01/01,01/07/2025)`: **15.207 nhãn trên 436 users**, sensitivity còn 15.201 nhãn. Có 35 users có lịch sử thiếu problem ID trước hết cửa sổ, nhánh nhãn xử lý bảo thủ; 10 users không có AC cá nhân kèm rating lịch sử. Không tự loại cohort theo nhãn tương lai hoặc khẳng định những người còn lại đều đủ Proficiency. Toàn bộ cửa sổ này đã là dữ liệu phát triển, không thể gọi lại là Test giữ lại.

Thứ tự tiếp theo:

1. Audit/chuẩn hóa raw mở rộng trong namespace riêng trước khi review dataset mới; giữ bộ 1.000 user hiện tại để đối chiếu.
2. Hoàn tất phần P09 còn thiếu trên bộ 1.000: cấu hình/trade-off cuối, phân tích warm/fallback, các sensitivity còn mở và analysis plan, rồi review **G3**. Không tự chuyển kết quả hiện có thành kết quả 5.000 user.
3. P10: Test theo analysis plan đã khóa; P11–P12: bundle và demo; P13/**G4**: báo cáo, slides, tái lập và trạng thái paper.

Quyết định và bằng chứng khóa dữ liệu tại [G2 đã phê duyệt](phases/PHASE-03.md#g2-approved). Chưa cần crawl thêm chỉ để tăng số handles; việc chấp thuận G2 không cho phép mở Test trước G3.

Khung ban đầu là 6–7 tuần có điều kiện. Ngày nộp/giờ mỗi tuần chưa xác nhận. G2 đã xong ngày 09/11; cần cập nhật lịch theo tiến độ thực tế từ Phase 4, không mặc định còn nguyên 6 tuần tính từ ngày viết bản tóm tắt.
