# PLAN — Kế hoạch triển khai Programming Exercise Recommendation System

> **Dành cho agent triển khai:** dùng skill `superpowers:executing-plans` để thực hiện từng gói việc sau khi kế hoạch được review. Các bước dùng checkbox `- [ ]` để theo dõi. Việc tạo PLAN không đồng nghĩa đã được yêu cầu bắt đầu viết code, crawl dữ liệu hoặc chạy thực nghiệm.

**Mục tiêu:** hoàn thành pipeline offline, ba Baseline, Difficulty-aware Hybrid/ablation, đánh giá tái lập và demo React + Vite từ model/dataset chuẩn bị trước trong 6 tuần, với tuần 7 dự phòng.

**Kiến trúc:** một repository, backend Python modular monolith cho dữ liệu, mô hình, evaluation và shared recommendation service. Frontend React + Vite (TypeScript) gọi FastAPI cục bộ; khi demo, backend phục vụ cả frontend build và API, nạp bundle read-only.

**Stack theo Architecture:** Python, HTTPX, JSON nén, Parquet, DuckDB, NumPy/SciPy sparse, BPR CPU qua adapter `implicit`, YAML/JSON, pytest, React + Vite, TypeScript và FastAPI. Phiên bản và khả năng chạy trên Windows cần kiểm chứng khi triển khai; PLAN không thêm thư viện hoặc backend mô hình mới.

**Tài liệu cơ sở:** [PRD v0.5](PRD.md), [Architecture v0.7](ARCHITECTURE.md), [References v0.13](REFERENCES.md). Khi có khác biệt, đối chiếu yêu cầu PRD và thiết kế Architecture; đề xuất thay đổi để review, không tự coi PLAN là quyết định thay thế.

- Phiên bản: **0.10 — ghi quyết định evidence policy v1 và bàn giao P03/P04 tối thiểu**.
- Ngày soạn: 21/10/2026; cập nhật: 25/10/2026.
- Lịch sử v0.1: phân rã công việc, quan hệ phụ thuộc, lịch 6–7 tuần, kiểm chứng và các điểm review; chưa có mã nguồn, dữ liệu pilot hoặc kết quả thực nghiệm.
- Giả định nguồn lực: một người; chưa xác nhận số giờ/tuần, hạn nộp và rubric. Các tuần tính từ lúc bắt đầu triển khai, không ấn định ngày hoàn thành từ ngày soạn tài liệu.

### Ghi chú thay đổi v0.10

- Ghi vòng đo độ lệch metadata bằng archive (A1 + A3, run `p02-temporal-evidence-02`) và quyết định review ngày 25/10/2026: người dùng duyệt **evidence policy v1** tại [Architecture §7.5](ARCHITECTURE.md#evidence-policy-v1).
- Thêm checklist bàn giao cho người thực hiện P03/P04 tối thiểu; sửa bảng evidence P02 và §4.3 theo policy đã duyệt. Chưa có code mới, chưa khóa cutoffs/ngưỡng; Gate vẫn PENDING, hai checkbox mở rộng P02 chưa đạt.

### Ghi chú thay đổi v0.9 (lịch sử)

- Ghi nhận người dùng đồng ý hướng 1 ngày 25/10: kiểm chứng bổ sung nguồn lịch sử trên 20 bài đã có. Vòng giới hạn đã hoàn tất; tìm được archive trước cutoff của Denk nhưng thiếu các trường bắt buộc, tra rating theo bài chưa thành công vì lỗi dịch vụ.
- Ghi nguồn/provenance, giới hạn của Practice evidence và tác động lịch; giữ hai checklist mở rộng P02 chưa hoàn thành, Gate PENDING và review temporal bắt buộc. Chưa crawl thêm users, khóa cutoffs hoặc thay protocol/mô hình/metrics/MVP.

### Ghi chú thay đổi v0.8 (lịch sử)

- P02 có collector/CLI/config/tests và Smoke Test thật 10 users; đã kiểm chứng ngắt/resume, raw checksum, overlap và phân trang bằng hai lượt quét ổn định.
- Kiểm tra temporal mẫu nhỏ chưa xác minh được metadata/verdict quá khứ; giữ Gate PENDING, yêu cầu review trở ngại và ảnh hưởng lịch trước mở rộng pilot. Chưa hoàn thành P02/Phase 2, chưa làm P05/G1 hoặc thực nghiệm chính; không thay protocol, mô hình, metrics hay ngưỡng.

### Ghi chú thay đổi v0.7 (lịch sử)

- Ghi nhận P01 đã có môi trường Python/lockfile, smoke BPR CPU, contracts/config tối thiểu và CLI kiểm chứng; cập nhật checklist/bằng chứng và các thông tin tổ chức chưa xác nhận.
- Giữ nguyên P02–P13, G1–G4, stack/mô hình/metrics và phạm vi MVP. Chưa crawl Codeforces, chưa chạy thực nghiệm chính hoặc xác nhận Feasibility Gate PASS.

### Ghi chú thay đổi v0.6 (lịch sử)

- Đưa phân tích Proficiency/challenge band và warm-user/warm-item/fallback ở Architecture §11.4–11.5 vào P09, điều kiện G3 và báo cáo P10; chốt analysis plan bằng Train/Validation trước Test.
- Làm rõ phạm vi ngưỡng Gate giữa pilot và dataset chính, đồng bộ phiên bản/trạng thái tài liệu. Giữ nguyên 8 Phase, P01–P13, G1–G4, stack, mô hình, metrics và MVP; chưa bắt đầu triển khai.
- Bổ sung [AGENTS.md](../AGENTS.md) ở thư mục gốc và bước đọc/đối chiếu hướng dẫn tại P01 trước khi viết code; đây là phần chuẩn bị agent, không thêm Phase hoặc Gate.

### Ghi chú thay đổi v0.5 (lịch sử)

- Bổ sung đường xử lý PENDING/REVIEW_REQUIRED và PASS mất hiệu lực: dừng phần phụ thuộc, giới hạn kiểm chứng bổ sung, điều kiện mở lại và phương án phải review nếu Historical Temporal Split chưa khả thi.
- Bắt buộc review ảnh hưởng lịch ngay khi phát hiện trở ngại, tại cuối tuần 1/cuối tuần 2 và trước khi gia hạn kiểm chứng hoặc đổi kế hoạch vì Gate; đồng bộ với Architecture v0.4. Giữ nguyên 8 Phase, P01–P13, G1–G4, mô hình/metrics và điều kiện chống leakage.

### Ghi chú thay đổi v0.4 (lịch sử)

- Thêm kiểm tra temporal feasibility trên dữ liệu Smoke Test trước khi tăng lên pilot hoặc mở rộng crawl; dùng phần tối thiểu của P03/P04 để kiểm tra evidence metadata/verdict/Practice tại cutoff quá khứ. Giữ nguyên 8 Phase, P01–P13, G1–G4 và các quyết định nghiên cứu; bước sơ bộ không thay Feasibility Gate hoặc tự cho phép thực nghiệm chính.

### Ghi chú thay đổi v0.3 (lịch sử)

- Phân biệt G1 (Pilot Review: tính khả thi và kế hoạch thu thập tiếp) với G2 (Main Dataset/Protocol Review: dữ liệu chính, protocol và điều kiện Gate trước thực nghiệm chính). Không áp quy mô mẫu dataset chính lên pilot hoặc coi cho phép thu thêm là Gate PASS.
- Bổ sung Smoke Test thu thập khoảng 10–20 user trước pilot 50–100 user; lịch tuần 1–2 điều chỉnh theo kết quả thực tế, giữ nguyên Gate và chống Data Leakage.
- Làm rõ ở P08: trainer/scorer không nhận future labels; chỉ evaluator dùng nhãn Validation/Test tương ứng để đánh giá theo protocol. Giữ nguyên 8 Phase, P01–P13, G1–G4, stack, mô hình, metrics và phạm vi MVP.

### Ghi chú thay đổi v0.2 (lịch sử)

- Gom P01–P13 thành 8 Phase theo đầu ra; thêm mục tiêu, điều kiện vào/ra và hành động khi chưa đạt cho từng Phase.
- Đưa bảng theo dõi/lịch và sơ đồ phụ thuộc lên đầu; làm rõ demo có thể chuẩn bị bằng fixture sau Baselines, còn nghiệm thu dùng artifacts cuối.
- Làm rõ pilot tối thiểu ở tuần 1 và hoàn thiện pipeline ở tuần 2; tách công việc viết báo cáo/related work xuyên suốt khỏi mốc bàn giao cuối.
- Giữ checklist, hợp đồng, kiểm chứng, G1–G4 và truy vết FR/NFR; chuyển danh mục file/hợp đồng vào phụ lục để tra cứu. Không thay mô hình, dữ liệu đánh giá, User Proficiency, metrics hoặc điều kiện chống leakage.

## 1. Cách theo dõi và tổng quan các Phase

### 1.1. Cách sử dụng

Đọc bảng tổng quan để biết đầu ra cần đạt, sau đó mở Phase đang làm và theo checklist Pxx. Mỗi Phase có mục tiêu, điều kiện bắt đầu và điều kiện hoàn thành; phần file/hợp đồng kỹ thuật nằm ở Phụ lục A để tra cứu khi triển khai. Giữ nguyên mã P01–P13 của v0.1; mỗi gói việc chỉ xuất hiện một lần trong Phase sở hữu.

- Trạng thái Phase dùng: **Chưa bắt đầu → Đang làm → Chờ review (nếu có) → Hoàn thành**. Nếu bị vướng, ghi nguyên nhân và hành động tiếp theo; không tự đánh dấu hoàn thành chỉ vì hết tuần.
- Chỉ đánh dấu checkbox sau khi có bằng chứng đầu ra/kiểm chứng. Phase có G1–G4 cần cả quyết định review tương ứng; các Phase còn lại hoàn thành bằng kiểm chứng kỹ thuật, không thêm vòng phê duyệt ngoài kế hoạch.
- Ghi run ID/đường dẫn artifact và quyết định review trong manifest hoặc hồ sơ run hiện có. Bảng dưới là bảng theo dõi, không yêu cầu tạo hệ thống quản lý công việc mới.
- **Trạng thái hiện tại:** P01 hoàn thành; P02 có collector, Smoke Test, kiểm tra temporal và một vòng tìm nguồn lịch sử bổ sung đã được người dùng cho phép. Vòng này hoàn tất nhưng chưa giải quyết đủ metadata/verdict/attribution, đang chờ review trước bước tiếp theo; chưa mở rộng pilot. P03/P04 mới kiểm tra mẫu phục vụ P02, chưa có pipeline đầy đủ; P05 và Phase 3–8 chưa bắt đầu. Gate nghiên cứu vẫn PENDING, không cho phép thực nghiệm chính.

### 1.2. Bảng tổng quan và tiến độ

| Phase | Trọng tâm / gói việc | Thời gian mục tiêu | Đầu ra / điều kiện kết thúc | Trạng thái |
| --- | --- | --- | --- | --- |
| [1](#phase-1) | Chuẩn bị và kiểm tra stack — P01 | Đầu tuần 1 | Môi trường Python/BPR CPU và hợp đồng tối thiểu đã kiểm chứng | Hoàn thành P01; thông tin tổ chức còn mở |
| [2](#phase-2) | Pilot và tính khả thi — P02–P05 | Bắt đầu tuần 1, có thể tiếp sang tuần 2 | Smoke Test 10–20 user → kiểm tra temporal trên mẫu nhỏ → pilot 50–100 user, EDA/audit/coverage; G1 review bước thu thập tiếp, không mặc định Gate PASS | P02: evidence policy v1 đã duyệt; chờ P03/P04 tối thiểu trên mẫu trước mở rộng; chưa G1 |
| [3](#phase-3) | Dataset chính và protocol — P06 | Mục tiêu tuần 2, theo kết quả G1 | Thu thập theo phạm vi được duyệt; G2 review dataset/protocol và Gate PASS trước khi sang thực nghiệm chính | Chưa bắt đầu |
| [4](#phase-4) | Profiles, evaluator và Baselines — P07–P08 | Tuần 3 | Metrics đúng trên fixture; ba Baseline chạy Validation cùng protocol | Chưa bắt đầu |
| [5](#phase-5) | Hybrid, ablation và khóa cấu hình — P09 | Tuần 4 | Sáu cấu hình scoring, phân tích Validation Proficiency/band và warm/fallback, trade-off và cấu hình/analysis plan đã khóa; G3 | Chưa bắt đầu |
| [6](#phase-6) | Test và phân tích kết quả — P10 | Tuần 5 | Kết quả Test theo plan đã khóa, phân tích warm/fallback, seed/bootstrap, giới hạn và artifacts tái lập | Chưa bắt đầu |
| [7](#phase-7) | Bundle, API và demo React + Vite — P11–P12 | Chuẩn bị sau Phase 4; nghiệm thu tuần 5 | Demo đã build dùng bundle thật, API localhost và fallback đúng khi ngắt Internet | Chưa bắt đầu |
| [8](#phase-8) | Hoàn thiện và bàn giao — P13 | Viết dần từ tuần 1; hoàn tất tuần 6 | Báo cáo, slide, hướng dẫn tái lập/demo; G4. Paper theo điều kiện đã xác nhận | Chưa bắt đầu |

**Tuần 1–2 được phân bổ linh hoạt:** bắt đầu bằng Smoke Test, kiểm tra temporal feasibility trên mẫu nhỏ ngay sau đó, chỉ tăng lên pilot khi kiểm tra thu thập đạt và có cơ sở tái dựng dữ liệu quá khứ để kiểm chứng tiếp. Thời điểm G1/G2 phụ thuộc kết quả phân trang, chất lượng dữ liệu và bằng chứng thời gian thực tế. Pilot có thể tiếp sang tuần 2; nếu cần thêm dữ liệu, đề xuất phạm vi/mục tiêu kiểm chứng và chi phí để review. Ghi lại ảnh hưởng tới các Phase sau, không chạy thực nghiệm chính để bù lịch khi Gate chưa đạt.

**Tuần 7 là dự phòng** cho trễ dữ liệu, sửa lỗi, review hoặc submission theo lịch; không phải một Phase tính năng mới. Giữ khung 6–7 tuần là mục tiêu có điều kiện, chưa phải cam kết khi chưa biết số giờ thực tế; nếu vượt khung thì báo để review kế hoạch. Không bỏ Gate hoặc ràng buộc chống Data Leakage để giữ lịch.

**Mốc review bắt buộc khi Gate chưa đạt:** báo ngay khi phát hiện trở ngại chặn protocol hoặc ảnh hưởng mốc phụ thuộc; cuối tuần 1 review khả năng tiếp tục pilot/thu thập, cuối tuần 2 review điều kiện G2/Phase 4. Không chờ tới tuần 7; điều kiện, đường xử lý và nội dung review tại [mục 4.4](#gate-recovery).

### 1.3. Phụ thuộc và phần có thể chuẩn bị sớm

```mermaid
flowchart TD
    F1["Phase 1: Chuẩn bị"] --> F2["Phase 2: Pilot"]
    F2 -->|G1: duyệt bước thu thập tiếp| F3["Phase 3: Dataset và protocol"]
    F3 -->|G2: Gate PASS và protocol đã review| F4["Phase 4: Profiles, evaluator, Baselines"]
    F4 --> F5["Phase 5: Hybrid và Validation"]
    F5 -->|G3| F6["Phase 6: Test"]
    F4 -. Fixture và hợp đồng API .-> F7["Phase 7: Demo"]
    F6 -->|Artifacts cuối đã kiểm chứng| F7
    F6 --> F8["Phase 8: Bàn giao"]
    F7 --> F8
```

Luồng nghiên cứu chính đi từ Phase 1 đến Phase 6. Phase 7 được chuẩn bị bằng fixture khi shared recommendation contract của P08 đã ổn định, rồi tích hợp bundle cuối sau P10; không cần chờ xem kết quả Test mới viết form/API. Chuẩn bị sớm không được làm chậm pilot, evaluator hoặc mở nhãn Test. Với một người, đây là các việc có thể làm xen kẽ khi batch đang chạy, không phải giả định có thêm nhân lực.

P03/P04/P07 có thể kiểm chứng bằng dữ liệu tổng hợp trước gate. Chạy fixture để xác minh phần mềm không được gọi là thực nghiệm chính trên Codeforces. Phase 8 là mốc hoàn tất; related work, ghi chú phương pháp và báo cáo được cập nhật trong mọi Phase như mục 4.1.

## 2. Ràng buộc nghiên cứu và phạm vi

### 2.1. Các quyết định phải giữ nguyên

1. Mục tiêu cân bằng Solvability và Appropriate Challenge; không đặt điều kiện Hybrid phải thắng Baseline.
2. Giữ Contest + Practice ở raw và mô hình chính; giữ `participantType`. Train cá nhân `CONTESTANT` + `PRACTICE` là mapping ứng viên trong Architecture; xử lý loại khác, team/ghost và rejudge cần review trong pilot. Accepted mọi loại vẫn được kiểm tra.
3. Ground truth là Accepted đầu tiên trên mọi loại submission, thuộc Practice trong cửa sổ tương lai tương đối với cutoff; bài phải thuộc candidates hợp lệ tại cutoff.
4. Historical Temporal Split dùng các mốc chung `t_train < t_test < t_end`. Dữ liệu trước cutoff dùng cho feature; dữ liệu sau cutoff chỉ đi vào nhánh labels/evaluator theo protocol.
5. Bài chỉ vào strict candidates khi có bằng chứng đã mở Practice trước cutoff; metadata/verdict phải có cơ sở thời gian phù hợp. Snapshot ngày crawl không tự chứng minh trạng thái quá khứ.
6. Feasibility Gate phải PASS theo bằng chứng/ngưỡng đã review trước thực nghiệm chính. Không tự chuyển sang Prospective Evaluation, nới Practice Availability hoặc chấp nhận leakage để giữ lịch.
7. Giữ Quantile-based Proficiency là công thức ứng viên ban đầu; giữ skill làm trơn theo tag và topic preferences như Architecture §9. Attempts và problem-level acceptance rate chỉ dùng EDA, chưa thêm vào Proficiency/Hybrid.
8. Giữ Popularity, Content-based, BPR-MF; Hybrid gồm CF + Topics + Difficulty và bốn biến thể ablation. BPR-MF Baseline chính là cấu hình CF trong ablation.
9. Giữ NDCG@10, Recall@10, Difficulty Gap, Challenge-Band Ratio và Ranking–Challenge Trade-off; đánh giá trên toàn bộ candidates hợp lệ. Không dùng sampled ranking metrics làm kết quả chính.
10. Chọn estimator, challenge band, normalizer, trọng số, nhóm người dùng và quy tắc tổng hợp bằng Train/Validation rồi khóa trước Test; mô hình ngẫu nhiên chạy ít nhất 3 seed, có phân tích bootstrap theo user.
11. Difficulty Suitability và Challenge-Band Ratio là proxy; không gọi điểm ranking là xác suất giải đúng đã hiệu chuẩn hoặc suy ra Actual Learning Improvement từ đánh giá offline.
12. Demo dùng bundle chuẩn bị trước, trả tối đa 10 bài. Handle ngoài dataset là chưa có dữ liệu offline, không phải tài khoản đã xác minh hoặc đã kiểm tra lịch sử Accepted.
13. Không thêm live sync vào điều kiện hoàn thành MVP, không retrain trong request, không thêm microservices, Redis, cloud, GPU hoặc mô hình mới.

### 2.2. Bắt buộc, bổ sung và mở rộng

| Mức | Hạng mục | Cách áp dụng |
| --- | --- | --- |
| Bắt buộc | Collector batch, provenance, xử lý dữ liệu, temporal audit, Candidate Coverage và Feasibility Gate | Là nền tảng trước thực nghiệm chính; không cắt để dành thời gian cho UI |
| Bắt buộc | Profiles, ba Baseline, Hybrid/ablation, evaluator và tái lập | Giữ cùng candidates, labels và bộ đo tham chiếu; báo cả kết quả không cải thiện |
| Bắt buộc | PreparedDemoBundle, FastAPI cục bộ, React + Vite, fallback và nghiệm thu offline | Chỉ xây luồng demo đã thống nhất; không biến frontend thành bản sao scoring Python |
| Bắt buộc | Báo cáo môn học, slide, hướng dẫn chạy và giới hạn nghiên cứu | Viết dần từ tuần 1; hoàn thiện tuần 6 |
| Mục tiêu điểm cộng | Bản thảo paper, submit và bằng chứng nộp | Phụ thuộc quy định giảng viên, venue, lịch và chi phí được xác nhận; bản thảo không đồng nghĩa đã submit |
| Tùy nguồn lực | Practice-only so với Contest + Practice | Sau phần bắt buộc và khi định nghĩa nguồn lịch sử được chốt |
| Mở rộng | Xác minh/live synchronization handle mới | Hoãn khỏi lịch cơ sở; giữ ranh giới hỗ trợ trong thiết kế |
| Chỉ sau review riêng | Prospective Evaluation thay thế/bổ sung | Không tự kích hoạt khi Historical Temporal Split gặp khó |

## 3. Triển khai theo Phase

Mỗi gói việc kết thúc bằng đầu ra có thể review riêng. Khi triển khai xử lý dữ liệu/domain, viết và chạy test fixture trước, xác nhận thất bại đúng lý do rồi hiện thực và chạy lại. Với cấu hình/tài liệu đơn giản, chỉ kiểm tra phù hợp, không viết test sao chép nội dung. Các lệnh trong checklist là mục tiêu nghiệm thu tương lai, chưa phải lệnh hiện có hoặc đã chạy. Checkpoint Git theo gói chỉ thực hiện khi người dùng đã yêu cầu hoặc cho phép quy trình commit.

Trong Phase 2 chỉ xây phần pipeline đủ cho pilot/audit; độ bền và mở rộng dữ liệu được hoàn thiện ở Phase 3. Phần tối thiểu của P03/P04 được làm trên dữ liệu Smoke Test trước khi tăng crawl, không đợi thu đủ pilot mới khảo sát temporal feasibility. Giữ các ràng buộc nghiên cứu ở mục 2 ngay cả với phiên bản tối thiểu, đặc biệt nguồn thời gian và first AC.

<a id="phase-1"></a>

### Phase 1 — Chuẩn bị và xác nhận khả năng triển khai

**Mục tiêu:** Có môi trường tối thiểu chạy được và biết rõ các ràng buộc nguồn lực trước khi thu pilot.

**Điều kiện bắt đầu:** PRD/Architecture là cơ sở; chưa cần có dataset hoặc kết quả thực nghiệm.

**Công việc:** P01. Chi tiết và đầu ra từng gói ở dưới.

#### P01 — Chuẩn bị dự án và kiểm tra stack tối thiểu

**Thời điểm/phụ thuộc:** Phase 1, đầu tuần 1; dùng PRD/Architecture đã review.

**Files:** `AGENTS.md` ở thư mục gốc đã được chuẩn bị; các file package/contracts/CLI/config ở Phụ lục A và `tests/test_contracts.py` được tạo khi triển khai. Chưa scaffold frontend hoặc xây UI ở gói này.

**Hợp đồng:** định nghĩa các ID/version/cutoff và manifest tối thiểu; config chưa có giá trị gate/estimator được duyệt phải giữ trạng thái chưa khóa và chặn main experiment.

- [x] Trước khi viết code, đọc [AGENTS.md](../AGENTS.md), đối chiếu PRD/Architecture/PLAN và xác định Pxx/phạm vi đã được giao. Việc tạo hướng dẫn agent không tự hoàn thành các kiểm chứng kỹ thuật P01.
- [x] Ghi nhận số thành viên, giờ/tuần, hạn nộp/rubric; xác nhận quy định điểm cộng paper. Nếu chưa có câu trả lời, ghi rõ phần lịch/paper còn phụ thuộc, không tự suy diễn. **Đã gửi câu hỏi và ghi trạng thái chưa xác nhận bên dưới; checkbox này không xác nhận đã chốt nguồn lực hoặc quy định paper.**
- [x] Kiểm tra tài liệu chính thức theo References, khả năng cài/chạy stack trên Windows và BPR CPU với ma trận tổng hợp nhỏ; khóa môi trường có thể tái tạo. Không đổi thuật toán nếu `implicit` gặp lỗi; ghi trở ngại để review.
- [x] Tạo package/config/contracts tối thiểu; kiểm tra `test_manifest_requires_versions_and_utc_cutoff`: thiếu version/cutoff bị từ chối, manifest hợp lệ round-trip giữ nguyên ID/hash. Không đưa nhãn tương lai vào hợp đồng as-of.
- [x] Kiểm chứng bằng `python -m pytest tests/test_contracts.py -q` và `python -m pers.cli --help`; đạt khi test thành công, CLI nêu đúng các bước đã hiện thực và ghi được environment manifest.
- [x] Bắt đầu đọc nguồn M01–M03, E03–E05 và nhóm Related Work chính trong References; ghi nhiệm vụ, dữ liệu, protocol và giới hạn so sánh. Ghi rõ các chi tiết protocol chưa xác minh, chưa coi là bằng chứng tính mới.

**Đầu ra:** môi trường Python đã kiểm chứng, hợp đồng/config khởi đầu, ghi chú related work và các ràng buộc tổ chức còn mở. Smoke test tổng hợp không phải kết quả trên dữ liệu Codeforces.

**Bằng chứng P01 — 24/10/2026:**

- CPython 3.10.11 x64 trên Windows; runtime/dev dependencies khóa bằng `uv.lock`, build backend pin trong `pyproject.toml`. `implicit` CPU 0.7.2, NumPy 2.2.6, SciPy 1.15.3, DuckDB 1.5.6 đã chạy smoke tổng hợp; frontend chưa scaffold/kiểm chứng.
- `.venv/Scripts/python.exe -m pytest -q`: **38 passed**; môi trường mới `.cache/p01-repro` dựng bằng `uv sync --locked` cũng **38 passed**. CLI `--help` chỉ có `check-environment`; không quảng bá lệnh pipeline chưa hiện thực.
- `artifacts/runs/p01-foundation/environment.json`: evidence tổng hợp, phiên bản, code/lockfile checksums, UTC và nguồn BPR CPU; artifact được bỏ qua trong Git, có thể tạo lại theo [README](../README.md). Kết quả này không chứng minh temporal feasibility hoặc Gate PASS.
- `SnapshotManifest` và `configs/protocol.yaml` là hợp đồng/config khởi đầu; các đối tượng dữ liệu khác được bổ sung tại Pxx sử dụng chúng. Config vẫn draft/PENDING, cutoff/ngưỡng null. Readiness guard kiểm tra khai báo, không thay bước đánh giá bằng chứng Gate hoặc review G2.
- Đã bắt đầu/đối chiếu các nguồn tại [References](REFERENCES.md), ghi rõ phần đọc được và protocol còn mở. Số thành viên, giờ/tuần, deadline/rubric và quy định venue/tác giả/chi phí paper **chưa xác nhận**; lịch/paper tiếp tục là mục tiêu có điều kiện.

**Điều kiện hoàn thành Phase 1:** P01 có environment manifest, smoke test BPR CPU và kiểm chứng contracts/CLI. Câu trả lời còn thiếu về nguồn lực/điểm cộng được ghi rõ; không ngăn công việc độc lập nhưng chưa được coi lịch/paper là cam kết.

**Nếu chưa đạt:** Nếu stack BPR chưa chạy được, xử lý tương thích hoặc đưa trở ngại kỹ thuật ra review; không tự thay Baseline.

<a id="phase-2"></a>

### Phase 2 — Pilot Data Collection và Feasibility Gate

**Mục tiêu:** Kiểm tra sớm dữ liệu quá khứ có đủ bằng chứng và đủ mẫu cho Historical Temporal Split hay không.

**Điều kiện bắt đầu:** Phase 1 đạt kiểm chứng tối thiểu; sampling/config pilot có nguồn gốc và seed.

**Công việc:** P02/Smoke Test → kiểm tra temporal trên mẫu nhỏ bằng phần tối thiểu của P03/P04 → P02/pilot → hoàn thiện P03/P04 → P05/G1. Đây là thứ tự thực hiện trong các gói hiện có, không thêm Pxx hoặc G mới. Chi tiết và đầu ra từng gói ở dưới.

#### P02 — Collector batch tối thiểu cho pilot

**Thời điểm/phụ thuộc:** Phase 2, bắt đầu tuần 1 và điều chỉnh trong tuần 1–2 theo kết quả Smoke Test/pilot; P01.

**Files:** `ingestion.py`, `tests/test_ingestion.py`, `configs/pilot.yaml`, bổ sung subcommand `collect` trong `cli.py`.

**Giao diện:** `collect(config_path: Path) -> RawManifest`. Input gồm phạm vi endpoint/handles, seed và checkpoint; output chứa raw paths, request params, received time, checksum, số trang, lỗi và trạng thái `running/complete/partial/failed`.

- [x] Viết/chạy fixture HTTP cho `test_failed_payload_retries_through_shared_limiter`, `test_resume_overlap_deduplicates_ids` và `test_shifted_offsets_require_boundary_check`: retry hữu hạn qua cùng limiter, JSON FAILED không là thành công, overlap không làm tăng số submission duy nhất, trang dịch không được đánh dấu đủ chỉ bằng offset cũ.
- [x] Hiện thực collector đồng bộ dùng chung limiter, cache/checkpoint, backoff và raw response bất biến; giữ Contest, Practice, loại khác và dữ liệu đội. Đối chiếu lại giới hạn request chính thức trước khi cấu hình, kế thừa mức tối thiểu 2 giây trong Architecture nếu chưa có thay đổi được xác minh.
- [x] Thực hiện **Smoke Test thu thập khoảng 10–20 user** trước pilot để kiểm tra phản hồi API, raw manifest, phân trang/biên trang, rate limit, lỗi và checkpoint/resume. Kiểm tra collector đạt chưa đủ để tăng quy mô: phải thực hiện bước temporal ngay sau đây. Smoke Test này khác smoke test BPR bằng ma trận tổng hợp ở P01 và không xác nhận Feasibility Gate PASS.
- [x] **Ngay sau Smoke Test, kiểm tra temporal feasibility trên mẫu nhỏ trước khi mở rộng crawl:** chọn một số bài/submissions từ dữ liệu đã thu và cutoff quá khứ thuộc phần phát triển, không dùng cửa sổ Test dự kiến. Dùng phần tối thiểu của P03/P04 để đối chiếu nguồn bằng chứng theo bảng dưới; chưa cần hoàn thiện toàn bộ pipeline hoặc train mô hình.
- [ ] Chỉ tăng lên pilot 50–100 user khi collector đạt và kiểm tra temporal sơ bộ có cơ sở để tiếp tục: có nguồn/quy tắc tái dựng trên mẫu cho dữ liệu bắt buộc, trường hợp thiếu bằng chứng được loại bảo thủ và còn dữ liệu/candidates có thể dùng để kiểm chứng tiếp. Loại hết dữ liệu cần thiết không được coi là đã chứng minh khả thi. Nếu còn trở ngại chặn protocol chưa có hướng xử lý có cơ sở, dừng tăng quy mô, ghi nguyên nhân và đề xuất thu bổ sung có mục tiêu để kiểm chứng/review; không crawl rộng hơn chỉ với hy vọng dữ liệu nhiều sẽ giải quyết được thiếu evidence.
- [ ] Sau bước kiểm tra temporal sơ bộ, thu pilot 50–100 user theo sampling policy/seed; ghi tỷ lệ hoàn tất, thời gian/request/trang, lỗi và độ đầy đủ quan sát được. User của Smoke Test có thể được tính trong pilot nếu cùng sampling/policy và dữ liệu đạt kiểm tra; báo số user duy nhất, không cộng trùng. Không tải source code/toàn văn đề.
- [x] Kiểm chứng bằng `python -m pytest tests/test_ingestion.py -q` và `python -m pers.cli collect --config configs/pilot.yaml`; thử gián đoạn/tiếp tục trên cùng crawl để đối chiếu checkpoint và raw manifest.

**Bằng chứng P02 hiện tại — 24/10/2026:**

- Collector nằm ở `src/pers/ingestion.py`, hợp đồng `RawManifest`, CLI `collect` và `configs/pilot.yaml`. Sampling smoke: seed 42, 10 handle từ 27.828 handle của `contest.ratingChanges?contestId=2000`; đây là mẫu thuận tiện có thiên lệch contest/current visibility, chưa chốt sampling cho dataset chính. Không dùng current user rating để dựng feature quá khứ.
- Run kiểm chứng sau review `p02-smoke-02`: **10 users, 54 requests, 7.076 submission IDs duy nhất**; manifest hoàn tất `data/raw/p02-smoke-02/manifest-b5866ffc88d444c6a97f7e25ac5fb4d1.json`. Trước đó ngắt có kiểm soát bằng KeyboardInterrupt sau 5 requests, công bố manifest partial, rồi chạy đúng lệnh CLI để resume; một user được quét lại, raw files cũ giữ nguyên checksum. Bằng chứng đối chiếu tại `artifacts/runs/p02-smoke-02/interrupt.json` và `temporal-check.json`. Run `p02-smoke-01` trước review được giữ riêng, không ghi đè.
- **62 tests pass** toàn bộ suite, trong đó 24 tests ingestion. Review độc lập phát hiện và đã sửa hai lỗi bằng regression tests RED→GREEN: trang tiếp rỗng phải kiểm tra overlap; raw của user đã complete vẫn phải kiểm tra checksum khi resume và trước công bố. HTTP/network/FAILED/error và phân trang dịch được kiểm tra bằng fixture; không tuyên bố tất cả loại lỗi đã xuất hiện trên API thật.
- Kiểm tra temporal nhỏ dùng cutoff minh họa **2025-01-01T00:00:00Z**, không phải `t_train/t_test/t_end` đã khóa. Chỉ dùng các identity/sự kiện trước mốc này để chọn 20 bài xác định; không chọn bằng nhãn Test. Quan sát 4.747 submission IDs trước cutoff, thuộc 1.352 bài; trong 20 bài khảo sát có 16 bài với sự kiện Practice trước cutoff. Đây là bằng chứng hỗ trợ cần kiểm chứng policy, chưa tự xác nhận strict Practice Availability.
- **Trở ngại:** trong phạm vi tài liệu API chính thức và responses đã kiểm tra, chưa có nguồn xác minh rating/tags và thời điểm verdict/rejudge tại cutoff cho 20 bài. Không backdate dữ liệu ngày crawl; chưa có bài mẫu đủ toàn bộ evidence bắt buộc. Catalog hiện tại có 11.474 bài nhưng không phải mẫu số catalog quá khứ; Candidate Coverage tại cutoff là **N/A**, chưa tạo labels hoặc suy số nhãn bị mất. Kết quả này không chứng minh mọi nguồn lịch sử đều bất khả thi.
- **Quyết định thực thi:** dừng trước pilot 50–100 users; temporal review `REVIEW_REQUIRED`, khai báo Gate trong `configs/protocol.yaml` vẫn `PENDING` vì chưa có P05/G1/ngưỡng/review đầy đủ. Hai checkbox mở rộng phía trên chưa đạt; P02 và Phase 2 chưa hoàn thành. Giữ Historical Temporal Split và mọi ràng buộc hiện tại.
- **Nội dung cần review ngay theo mục 4.4:** có nên kiểm chứng bổ sung nguồn lịch sử chính thức hay không, với phạm vi/ngân sách/mốc dừng cụ thể; nếu chưa có hướng tái dựng có cơ sở thì đề xuất protocol thay thế để duyệt riêng. G1 và mở rộng pilot phải lùi sau bước evidence này; Phase 3/G2 và các mốc tuần 3–6 chưa thể cam kết giữ nguyên. Chưa tự gia hạn crawl, đổi cutoffs, dùng prospective hoặc dùng tuần 7 dự phòng.

**Vòng kiểm chứng bổ sung đã được giao — 25/10/2026:**

- Người dùng đồng ý **hướng 1: tiếp tục kiểm chứng Historical Temporal Split**. Đã thực hiện một vòng trên cùng 10 users/20 bài, với 20 truy vấn tìm kiếm và 11 requests trực tiếp cho nguồn/metadata; không crawl thêm user/submission history hoặc tải toàn bộ dataset ngoài. Báo cáo: `artifacts/runs/p02-temporal-evidence-01/report.md`, `evidence-review.json`; raw nguồn, hashes và scripts kiểm tra giữ cùng run. Không ghi đè báo cáo Smoke Test trước đó.
- Nguồn quản trị viên xác nhận từng tính lại problem ratings và từng có sự cố rejudge; đây là bằng chứng rủi ro có thật, không chứng minh các trường của 20 bài đã thay đổi. API/schema đã khảo sát chưa cung cấp lịch sử phiên bản phù hợp để khép khoảng trống. Đối chiếu lại 16 Practice events trước cutoff, vẫn tách evidence hỗ trợ khỏi strict eligibility/policy đã duyệt; 4 bài thiếu sự kiện trong mẫu không đồng nghĩa chưa mở Practice.
- **Đầu mối tiến triển:** dataset bên thứ ba của Denk có ZIP upload 03/12/2024, revision `a0f63ccd2d12045064f571e84a6f6d508479e03b`; cùng LFS SHA-256 giữa revision cũ và main. Bài giới thiệu Codeforces có thời điểm tạo/sửa 03/12/2024. Các dấu mốc củng cố provenance của artifact trước cutoff, không tự chứng minh thời điểm crawl/trạng thái lịch sử của từng trường. README năm 2024 thiếu tags, participantType, submission ID gốc và ánh xạ handle công khai; chưa thể thay nguồn kiểm chứng first AC của users hiện có.
- Truy vấn Dataset Viewer cho bài đầu tiên rồi retry một lần đều HTTP 500; dừng trước 19 bài còn lại. Chưa trích xuất được rating cho bài mẫu nào, **độ phủ archive chưa đo được/N/A**, không báo 0% hoặc suy bài không có trong archive. Chỉ kiểm tra metadata/schema của Open R1: repo tạo 12/02/2025, sau cutoff minh họa; chưa dùng làm nguồn trước cutoff hoặc tự dời mốc nghiên cứu.
- **Kết thúc vòng này:** chưa có bài mẫu đủ toàn bộ evidence bắt buộc; Candidate Coverage vẫn N/A, chưa tạo labels hoặc chạy mô hình. Hai mục mở rộng P02 vẫn chưa đạt; Gate khai báo PENDING, temporal review REVIEW_REQUIRED. Người dùng cho phép kiểm chứng hướng 1 không đồng nghĩa đã cho phép đổi protocol hoặc mở pilot bất chấp kết quả.
- **Review tiếp theo và lịch:** chỉ đề xuất vòng lịch sử nữa khi có nguồn cụ thể có khả năng cung cấp tags/verdict/attribution còn thiếu, cùng giới hạn chi phí/mốc dừng. Nếu chưa có nguồn như vậy trong nguồn lực còn lại, đưa protocol với giả định/giới hạn hoặc prospective ra review riêng. G1/mở rộng pilot và G2 tiếp tục phụ thuộc việc này; chưa thể chốt lại lịch Baselines/Hybrid/Test/demo, không tự dùng tuần 7 để kéo dài tìm nguồn. Giữ nguyên mọi quyết định nghiên cứu hiện tại.

**Vòng đo độ lệch metadata bằng archive (A1 + A3) — 25/10/2026:**

- Người dùng duyệt hai nguồn cụ thể có mốc dừng: Wayback CDX cho `problemset.problems` và ZIP Denk tại revision đã ghim. Dùng **4 HTTP requests**: CDX đầu tiên timeout, retry một lần, tải một snapshot, tải ZIP. Không crawl thêm user/submission, không đọc cột handle ẩn danh. Báo cáo: `artifacts/runs/p02-temporal-evidence-02/report.md`, `drift-report.json`, `verification.json`; ZIP 135 MB ở `data/external/denk-a0f63ccd/` với SHA-256 khớp LFS SHA của run trước.
- Snapshot Wayback 2024-11-16 (46 ngày trước cutoff minh họa) có 9.939 bài với rating và tags. Rating của Denk (khoảng cuối 11/2024) khớp Wayback trên 9.925 bài chung, **0 bài khác giá trị**. Từ snapshot tới catalog 2026-10-24: **0/9.920 bài đổi giá trị rating**; 6 bài từ chưa có thành có rating, đều thuộc contest kết thúc dưới 30 ngày trước snapshot. Tags đổi ở 75 bài (0,76%), trong đó 69 lần thêm `*special`; bỏ `*special` còn 6 bài đổi tag chủ đề, 4 bài thuộc contest kết thúc một ngày trước snapshot. Cả 20 bài mẫu có metadata Wayback trùng hiện tại.
- Ý nghĩa: trạng thái tại cutoff là suy ra, không quan sát trực tiếp. Với bài đã có trong snapshot, rating không đổi trong khoảng 23 tháng nên metadata tại cutoff gần như chắc chắn trùng snapshot. 160 bài thuộc 18 contest kết thúc giữa snapshot và cutoff chưa có metadata Wayback: Denk có rating 46 bài (trùng hiện tại), 23 bài chưa có rating, 91 bài vắng; tags đều chưa biết, nên nhóm này phải bị loại hoặc gắn cờ. Rủi ro tập trung ở bài mới chưa có hoặc đang chỉnh metadata. Snapshot cho mẫu số catalog có provenance tại thời điểm chụp. Giới hạn: khoảng 46 ngày giữa snapshot và cutoff không quan sát được; chưa đo cho cutoff trước 2024; archive không giải quyết lịch sử verdict/rejudge (mẫu smoke có 50 `SKIPPED`), participantType/attribution team hoặc Practice Availability.
- **Trạng thái khi kết thúc vòng đo:** Gate `PENDING`, temporal review `REVIEW_REQUIRED`, hai checkbox mở rộng P02 chưa đạt. Đề xuất cần review: metadata policy dùng snapshot gần nhất trước cutoff (không backdate catalog hiện tại); cách chọn cutoff gắn với snapshot có sẵn là quyết định G2, không dựa trên nhãn Test; verdict/participantType/Practice Availability cần policy riêng có giả định và phân tích độ nhạy.

**Quyết định review temporal — 25/10/2026:**

- Người dùng **duyệt evidence policy v1** (`temporal-evidence-v1`), nội dung đầy đủ tại [Architecture §7.5](ARCHITECTURE.md#evidence-policy-v1): P1 metadata từ snapshot Wayback trước cutoff; P2 Practice Availability = contest thường đã kết thúc trước cutoff **và** bài có trong snapshot catalog; P3 dùng verdict hiện tại kèm phân tích độ nhạy `SKIPPED`; P4 submission team không dùng train, first AC theo team là mơ hồ; P5 cutoff phải có snapshot trước nó và contest chọn cohort kết thúc trước `t_train`.
- Ý nghĩa: trở ngại chặn protocol giờ có hướng xử lý đã duyệt, nên temporal review không còn chờ quyết định policy. **Chưa** đủ điều kiện mở pilot: checkbox mở rộng P02 yêu cầu chứng minh trên mẫu rằng policy vẫn để lại candidates/nhãn dùng được, việc này thuộc P03/P04 tối thiểu bên dưới. Gate vẫn `PENDING` (chưa có P05, ngưỡng hay G1); cutoffs, ngưỡng và cohort chưa khóa.
- Chưa thực hiện: review ảnh hưởng lịch theo §4.4.2 (pilot đã dừng qua hai vòng kiểm chứng; các mốc tuần 3–6 chưa cam kết lại).

**Bàn giao — P03/P04 tối thiểu theo policy v1 (người thực hiện: teammate):**

Đọc trước: Architecture §7 (đặc biệt §7.5), §8; AGENTS.md; `artifacts/runs/p02-temporal-evidence-02/report.md` và `p02_drift_analysis.py` (cách đọc snapshot/catalog); `artifacts/runs/p02-smoke-audit-01/README.md` (cơ sở số liệu P2–P4); raw smoke tại `data/raw/p02-smoke-02/`. Dữ liệu và artifacts không nằm trong Git và chứa handle thật; cách chia sẻ bản sao cục bộ do chủ dự án quyết định theo AGENTS §6.

- [ ] **Nạp snapshot metadata:** đọc `artifacts/runs/p02-temporal-evidence-02/wayback-snapshot.gz` (gzip hai lớp: lớp lưu trữ và Content-Encoding gốc). Kiểm tra SHA-256 body đã giải mã = `e2d27a57c070df673c37184f5ac9c9361b30dab84aadbefaed5f2fb1bda7850b`; ghi snapshot ID, timestamp `20241116133254`, digest CDX `L45FXBJKMAZ74GPMG5X2SJV5VZWJ5H4Y` vào provenance. Không tải lại Wayback khi chưa cần snapshot khác.
- [ ] **Policy file:** thêm khai báo `temporal-evidence-v1` (YAML) để `normalize/build_as_of/build_candidates/build_labels` đọc qua `policy_path` như giao diện P03/P04. Không tự điền cutoffs hay ngưỡng Gate vào `configs/protocol.yaml`; file đó giữ `draft`.
- [ ] **P03 theo TDD**, ngoài ba test đã có tên ở P03: viết thêm `test_metadata_comes_from_latest_snapshot_before_cutoff` (bài không có trong snapshot không có metadata tại `t`; catalog hiện tại không được đọc cho `t`) và `test_snapshot_after_cutoff_is_rejected`. Xác nhận test thất bại đúng lý do trước khi hiện thực.
- [ ] **P04 theo TDD**, ngoài sáu test đã có tên ở P04: `test_practice_confirmed_requires_contest_end_and_snapshot_membership`, `test_unfinished_contest_is_excluded_and_gym_is_unknown`, `test_team_ac_blocks_candidate_but_is_not_positive` và `test_skipped_is_not_accepted`. Lý do loại dùng tên cố định: `metadata_unverified_at_cutoff`, `practice_unknown`, `practice_excluded`, `ambiguous_team_first_ac`.
- [ ] **Chạy trên mẫu smoke** với cutoff minh họa `2025-01-01T00:00:00Z` (cutoff phát triển, không phải `t_train/t_test/t_end`) và cửa sổ phát triển 2025-01-01 → 2025-07-01. Xuất: `N_catalog`, ba nhóm Practice, `N_global_candidates`, Candidate Coverage, số bài loại theo từng lý do, candidates mỗi user, số nhãn Practice và user có nhãn; kèm bản phân tích độ nhạy P3 (loại cặp có `SKIPPED`). Lưu vào run mới `artifacts/runs/p04-smoke-policy-v1/`, không ghi đè run cũ. Kết quả run này chỉ dùng cho phát triển: tại G2, cửa sổ Test phải nằm ngoài cửa sổ trên hoặc loại 10 user smoke khỏi Test (mục P06), và không chọn `t_test` dựa trên số nhãn ở đây.
- [ ] **Báo cáo để review mở pilot:** nếu còn candidates và nhãn dùng được trên mẫu, đánh dấu được checkbox "Chỉ tăng lên pilot 50–100 user" ở trên kèm bằng chứng; nếu không, ghi nguyên nhân và đưa ra review. Checkbox đó chỉ xác nhận đủ cơ sở; **việc crawl pilot** (checkbox kế tiếp) còn chờ review lịch theo §4.4.2 và chủ dự án duyệt `configs/pilot.yaml`, gồm contest chọn cohort kết thúc trước `t_train` dự kiến (P5). Contest 2000 (2024-08-13) chỉ hợp lệ khi `t_train` sau mốc đó.

**Nội dung kiểm tra temporal sơ bộ trên mẫu Smoke Test:**

| Nhóm bằng chứng | Điều cần đối chiếu trước khi tăng quy mô |
| --- | --- |
| Catalog và metadata | Có cơ sở xác định bài đã thuộc catalog, rating/tags cần thiết đã khả dụng tại cutoff hay chưa; lưu nguồn, event/observed/available time. Không gán metadata ngày crawl cho quá khứ |
| Verdict và lịch sử Accepted | Kiểm tra độ đầy đủ lịch sử, first AC trên mọi participant type và khả năng biết verdict tại cutoff; ghi trường hợp rejudge/attribution không xác minh được, không tự lùi verdict hiện tại về quá khứ |
| Practice Availability | Áp dụng policy đã duyệt [Architecture §7.5, P2](ARCHITECTURE.md#evidence-policy-v1): contest thường đã kết thúc trước cutoff và bài có trong snapshot catalog; contest start/end đơn lẻ hoặc lượt Practice sau cutoff không đủ để xác nhận |
| Tác động thiếu bằng chứng | Ghi số bài/sự kiện/user được khảo sát, số có/thiếu evidence và nguyên nhân mất ứng viên/nhãn trên mẫu. Không suy coverage toàn catalog từ mẫu nhỏ; nếu chưa có mẫu số catalog đáng tin thì Candidate Coverage là N/A |

**Đầu ra:** manifest/kết quả Smoke Test, bảng evidence và kết luận temporal sơ bộ có nguồn/cutoff/giới hạn, sau đó mới có pilot raw snapshot nếu đủ cơ sở tăng quy mô. Lưu ghi nhận trong artifacts/run hiện có, không yêu cầu tài liệu thiết kế mới. Bước sơ bộ không đánh giá đủ quy mô mẫu dataset chính, không thay EDA/Candidate Coverage đầy đủ tại P05 hoặc G1/G2, không tự xác nhận Feasibility Gate PASS và không cho phép chạy thực nghiệm chính.

#### P03 — Chuẩn hóa, provenance và views theo cutoff

**Thời điểm/phụ thuộc:** Phase 2, tuần 1–2; bắt đầu phần tối thiểu ngay khi P02 có raw Smoke Test để kiểm tra temporal trước khi tăng crawl, rồi hoàn thiện trên pilot. Không yêu cầu P02 đã thu đủ 50–100 user mới bắt đầu P03. Hoàn thiện độ bền pipeline tại P06 trong Phase 3.

**Files:** `datasets.py`, `temporal.py`, `tests/test_temporal.py`; subcommand `prepare`.

**Giao diện:** `normalize(raw: RawManifest, policy_path: Path) -> SnapshotManifest`; `build_as_of(snapshot: SnapshotManifest, cutoff: datetime, policy_path: Path) -> tuple[AsOfDataset, TemporalAudit]`.

- [ ] Viết/chạy `test_future_metadata_is_not_backdated`, `test_rejudged_verdict_does_not_rewrite_history` và `test_appending_future_events_preserves_as_of_view`: nguồn chỉ có observed time muộn không đi vào feature quá khứ; thêm tương lai không đổi view tại cutoff.
- [ ] Chuẩn hóa submission ID, `(contestId, index)`, user aliases có bằng chứng, participant/team flags và versioned metadata/verdict; trường thiếu giữ missing flag. Không xóa loại submission ngoài phạm vi train khỏi raw/nhánh kiểm tra Accepted.
- [ ] Tạo view UTC phân biệt event/available/observed time; xuất audit trường được giữ/loại, uncertainty và source references. Việc đọc timestamp lịch sử để tái dựng phải theo evidence policy đã kiểm chứng, không sửa observed time.
- [ ] Kiểm chứng bằng `python -m pytest tests/test_temporal.py -q` và `python -m pers.cli prepare --config configs/pilot.yaml`; đối chiếu raw/processed counts, trùng khóa, missing fields và dữ liệu bị loại theo lý do.

**Đầu ra:** processed pilot và as-of views/audit có thể truy vết. Consumer chỉ đọc snapshot đã công bố hoàn tất, một pipeline writer quản lý dữ liệu làm việc.

#### P04 — Candidates và Accepted đầu tiên/nhãn Practice

**Thời điểm/phụ thuộc:** Phase 2, tuần 1–2; sau phần tối thiểu của P03, kiểm tra candidate/first AC/Practice trên mẫu Smoke Test trước khi tăng crawl, rồi hoàn thiện trên pilot.

**Files:** `candidates.py`, `labels.py`, `tests/test_candidates_labels.py`; khai báo `CandidateSet`/`LabelSet` trong `contracts.py`.

**Giao diện:** `build_candidates(as_of: AsOfDataset, user_id: str, filters: RecommendationRequest | None) -> CandidateSet`; `build_labels(snapshot: SnapshotManifest, cutoff: datetime, window_end: datetime, candidates: CandidateSet, policy_path: Path) -> LabelSet`. Nhánh labels được quyền đọc lịch sử mọi loại đến hết cửa sổ; quyền đó không truyền sang candidate/profile/scorer.

- [ ] Viết/chạy `test_contest_ac_before_cutoff_excludes_problem`, `test_future_contest_ac_blocks_practice_label_not_candidate` và `test_first_practice_ac_is_positive`: kiểm tra đúng ba trường hợp đầu bảng Architecture §8.2.
- [ ] Viết/chạy `test_unknown_practice_availability_is_ineligible`, `test_nontraining_type_ac_still_counts` và `test_ambiguous_team_or_first_ac_is_not_assumed_practice`: bài chưa có bằng chứng Practice không vào candidates; first AC mọi loại vẫn được xét dù loại đó không dùng train.
- [ ] Hiện thực history index trước cutoff và label index riêng; lặp AC không tạo nhiều positives. Giữ bài thử thất bại nhưng chưa AC; không loại candidate bằng một AC trong tương lai.
- [ ] Kiểm chứng bằng `python -m pytest tests/test_candidates_labels.py -q`; xuất candidate/label IDs và exclusion reasons cho các cửa sổ phát triển của pilot, đối chiếu thủ công các trường hợp đại diện với raw.

**Đầu ra:** candidate/label policy tối thiểu đủ kiểm tra gate; chưa tự quyết định mapping team/loại hoạt động còn mở.

#### P05 — EDA pilot, Candidate Coverage và review Feasibility Gate

**Thời điểm/phụ thuộc:** Phase 2, mục tiêu review trong tuần 1–2 sau P02–P04. Kế thừa bảng evidence temporal sơ bộ sau Smoke Test và kiểm tra lại ở quy mô pilot, không coi bước nhỏ đã thay cho audit/gate đầy đủ. Nếu thiếu bằng chứng, đề xuất thu thập bổ sung để kiểm chứng và báo ảnh hưởng tới lịch; không ép kết luận Gate để kịp mốc.

**Files:** `pilot.py`, `tests/test_pilot.py`, các policy/ngưỡng ứng viên trong config; subcommand `pilot`.

**Giao diện:** `analyze_pilot(snapshot: SnapshotManifest, config_path: Path) -> PilotReport`; `check_gate(report: PilotReport, config_path: Path) -> GateDecision`. Hàm gate kiểm tra bằng chứng/ngưỡng/review record, không tự cấp phê duyệt khoa học.

- [ ] Viết/chạy `test_problem_acceptance_rate_counts_distinct_problems`: fixture một user thử 2 bài, AC 1 bài với 5 submissions cho tỷ lệ theo bài `1/2`, submissions/bài `5/2`; tập chưa thử bài trả N/A. Đây là fixture tổng hợp, không là số liệu pilot.
- [ ] Xuất đầy đủ EDA Architecture §6.4: phân bố bài thử/AC theo user, submissions/cặp user–problem và trung bình theo user, tỷ lệ AC theo bài, phân tầng rating/tags/participant type, mật độ/đầy đủ lịch sử và user thiếu bằng chứng năng lực. Ghi mẫu số và cách đếm tags chồng lặp.
- [ ] Xuất `N_catalog`, confirmed/unknown/excluded, `N_global_candidates`, membership chưa rõ, nguyên nhân loại và ảnh hưởng lên ứng viên/user/nhãn. Dùng `CandidateCoverage = N_global_candidates / N_catalog`; mẫu số không đáng tin hoặc bằng 0 thì N/A. Không đổi thành tỷ lệ trên tập Practice đã xác minh.
- [ ] Khảo sát thêm nguồn chính thức theo Architecture §7.3 để cải thiện bằng chứng trên cùng cutoff/catalog; ghi số bài xác minh thêm và chi phí. Không nới Practice Availability hoặc dùng sự kiện sau cutoff làm bằng chứng cho trước cutoff.
- [ ] Viết/chạy `test_coverage_partition_and_primary_reasons_reconcile`, `test_gate_missing_review_is_pending` và `test_failed_gate_never_changes_protocol`: ba nhóm Practice phân hoạch catalog xác minh được, nguyên nhân chính không đếm trùng, thiếu ngưỡng/review không PASS, gate lỗi không bật Prospective hay dùng metadata hiện tại.
- [ ] Kiểm chứng bằng `python -m pytest tests/test_pilot.py -q` và `python -m pers.cli pilot --config configs/pilot.yaml`; chuẩn bị gói review G1 với nguồn thời gian, EDA, mất mẫu/nhãn và đề xuất ngưỡng, chưa điền giá trị ngưỡng theo trực giác.

**Đầu ra/G1 — Pilot Review:** `PilotReport`, đánh giá tính khả thi và quyết định có nên mở rộng dữ liệu hay cần thu thập bổ sung để kiểm chứng. Review evidence/catalog/participant/verdict policy, coverage/mất mẫu và đề xuất các ngưỡng `coverage_min`, `candidates_per_user_min`, `users_min`, `practice_labels_min` với giá trị/đơn vị/phạm vi dataset, cohort và cửa sổ áp dụng rõ ràng. Tiêu chí đủ bằng chứng riêng cho pilot, nếu có, được ghi tách với yêu cầu dataset chính; ngưỡng đủ ứng viên không mặc định là đúng 10 bài.

Pilot 50–100 user phục vụ kiểm chứng dữ liệu và ước lượng nhu cầu mở rộng, **không mặc định phải đạt quy mô mẫu hoặc số nhãn yêu cầu cho dataset chính**. G1 phải phân biệt bằng chứng đủ để quyết định bước thu thập tiếp với điều kiện đủ để thực nghiệm chính. Thiếu dữ liệu thì nêu rõ cần kiểm chứng gì, đề xuất phạm vi/chi phí thu thêm và đưa ra review; không tự đặt ngưỡng thấp hơn hoặc gọi Gate PASS để mở rộng.

Ghi riêng quyết định review G1 và trạng thái Feasibility Gate `PENDING`/`PASS`/`REVIEW_REQUIRED` theo bằng chứng, ngưỡng/phạm vi đã duyệt. **Cho phép thu thập thêm không đồng nghĩa Gate PASS**; thiếu bằng chứng, ngưỡng hoặc review thì Gate chưa đạt. Không suy PASS cho dataset chính từ kết luận khả thi của pilot.

**Điều kiện hoàn thành Phase 2:** Raw/processed pilot, EDA, coverage/temporal audit và kết luận G1 đã được review, với quyết định rõ về kế hoạch thu thập tiếp. Nếu còn thiếu bằng chứng, tiếp tục kiểm chứng trong Phase 2; chỉ chuyển sang phần thu thập của Phase 3 theo phạm vi được G1 cho phép. Hoàn tất Pilot Review hoặc cho phép thu thêm không tự xác nhận Gate PASS và không cho phép chạy thực nghiệm chính.

**Nếu chưa đạt:** PENDING thì bổ sung audit/ngưỡng/review còn thiếu; có thể đề xuất thu thêm dữ liệu kiểm chứng trong phạm vi được review. REVIEW_REQUIRED thì nêu nguyên nhân và dừng phần thực nghiệm chính liên quan; mọi bước thu tiếp phải đúng phạm vi được cho phép, không tự chuyển prospective, backdate metadata hoặc nới Practice Availability. Thực hiện đường xử lý và review ảnh hưởng lịch theo [mục 4.4](#gate-recovery), kể cả trở ngại phát hiện ngay sau Smoke Test.

<a id="phase-3"></a>

### Phase 3 — Dataset chính và khóa Historical Temporal Split

**Mục tiêu:** Đóng băng dữ liệu/protocol đủ tin cậy cho so sánh mô hình, đồng thời giữ Test ngoài quá trình chọn thiết kế.

**Điều kiện bắt đầu:** G1 đã review tính khả thi và cho phép kế hoạch thu thập tiếp với quy mô/nguồn evidence có cơ sở từ pilot. Nếu Gate chưa PASS, chỉ thực hiện phần thu thập bổ sung/audit để kiểm chứng trong phạm vi được duyệt; chưa khóa dataset/protocol như đã đạt Gate và chưa chạy thực nghiệm chính.

**Công việc:** P06. Chi tiết và đầu ra từng gói ở dưới.

#### P06 — Dataset chính, khóa protocol và bảo vệ Test

**Thời điểm/phụ thuộc:** Phase 3, mục tiêu tuần 2 và điều chỉnh theo G1; phần thu thập tiếp cần kế hoạch được G1 review. Chỉ hoàn tất khóa dataset/protocol và sang thực nghiệm chính sau khi điều kiện Gate được đáp ứng và G2 review đầy đủ.

**Files:** hoàn thiện `ingestion.py`, `datasets.py`, `temporal.py`, `pilot.py` và `tests/test_pilot.py`; `configs/protocol.yaml`; subcommand `freeze-data`.

**Giao diện:** `freeze_protocol(snapshot: SnapshotManifest, config_path: Path, gate: GateDecision) -> SnapshotManifest`. Manifest tham chiếu split IDs, policy versions, evidence/gate review và phạm vi nhãn được niêm phong.

- [ ] Quyết định quy mô chính từ tốc độ/request/RAM và độ đầy đủ đã đo; lấy mẫu reproducible, thu bổ sung/mở rộng theo kế hoạch được G1 review. Mốc 1.000–3.000 user là mục tiêu có điều kiện, không là dữ liệu sẵn có, quota bắt buộc hoặc ngưỡng áp lên pilot 50–100 user.
- [ ] Khóa nguồn dữ liệu, scope catalog, mapping participant/team, verdict/rejudge/alias policy, quy tắc loại, cohort theo lịch sử trước cutoff và các mốc `t_train < t_test < t_end`. Ghi thiên lệch chọn mẫu/mất mẫu và review G2 trước main experiment.
- [ ] Dùng các cửa sổ phát triển thuộc Train/Validation cho EDA/tuning/gate. Phần sẽ là Test không được dùng để chọn cutoff/cohort/ngưỡng; nếu dữ liệu pilot đã được dùng để quyết định, không gọi phần đó là Test giữ lại.
- [ ] Tách đường dẫn/đối tượng nhãn Test khỏi training/profile/scoring; không log nội dung nhãn hoặc metric Test trong lệnh Validation. Kiểm tra catalog/metadata/Practice tại cutoff không đồng nghĩa được đọc tương tác tương lai để chọn cấu hình.
- [ ] Chạy lại audit/coverage/gate trên snapshot chính theo policy/ngưỡng đã duyệt, không suy PASS từ pilot sang mọi dữ liệu mới. Kiểm tra quy mô nhãn trên cửa sổ phát triển; audit nhãn Test theo quy tắc cố định chỉ thực hiện sau khóa cấu hình ở P10, không dùng nó điều chỉnh gate/protocol.
- [ ] Kiểm chứng bằng các test P02–P05 và `python -m pers.cli freeze-data --config configs/protocol.yaml`; `test_unreviewed_gate_blocks_main_run` và `test_validation_inputs_exclude_test_label_paths` trong `tests/test_pilot.py` phải thành công. Kiểm tra hợp đồng input/config của nhánh Validation không nhận đường dẫn nhãn Test; đây là ranh giới pipeline, không phải yêu cầu dựng hệ thống phân quyền mới.

**Đầu ra/G2 — Main Dataset/Protocol Review:** review snapshot/split/cohort/cutoffs/policy, lượng mẫu/nhãn hợp lệ và audit/coverage của dataset chính theo các ngưỡng có phạm vi đã duyệt. Chỉ công bố snapshot/split/policy đã khóa và phê duyệt thực nghiệm chính khi điều kiện Feasibility Gate được đáp ứng, trạng thái PASS có bằng chứng và review đầy đủ. Nếu chưa đạt, tiếp tục thu thập/kiểm chứng trong phạm vi được duyệt hoặc đề xuất để review; không âm thầm đổi mốc, hạ ngưỡng hay bỏ user dựa trên Test.

**Điều kiện hoàn thành Phase 3:** G2 xác nhận dataset/protocol và Feasibility Gate PASS trên bằng chứng/phạm vi được duyệt trước thực nghiệm chính; quyết định cho phép thu thêm ở G1 không thay điều kiện này. Train/Validation truy cập đúng input, nhãn Test được tách và chưa dùng chọn protocol.

**Nếu chưa đạt:** Audit dữ liệu mở rộng không đạt thì quay lại kiểm chứng phần dữ liệu/policy bị ảnh hưởng. Nếu cần đổi phạm vi/cửa sổ/protocol, đề xuất review; không lấy PASS pilot thay cho kiểm tra dataset chính. Trước khi kéo dài thu thập hoặc cam kết lịch Baselines từ tuần 3, áp dụng review tại [mục 4.4](#gate-recovery); chưa đạt Gate/G2 thì Phase 4 chưa được chạy thực nghiệm chính.

<a id="phase-4"></a>

### Phase 4 — User Profiles, evaluator và ba Baseline

**Mục tiêu:** Có bộ đo đúng và pipeline Validation dùng chung để đánh giá mô hình.

**Điều kiện bắt đầu:** G2 đã khóa dữ liệu/protocol và gate còn hiệu lực. Fixture có thể được viết trước mốc này.

**Công việc:** P07 → P08. Chi tiết và đầu ra từng gói ở dưới.

#### P07 — Reference profiles, challenge policy và evaluator

**Thời điểm/phụ thuộc:** Phase 4, tuần 3; G2. Có thể viết fixture sớm hơn, chưa chạy thực nghiệm chính trước gate.

**Files:** `profiles.py`, `evaluation.py`, `tests/test_profiles_evaluation.py`, `configs/profiles.yaml`.

**Giao diện:** `build_profile(as_of: AsOfDataset, user_id: str, config_path: Path) -> UserProfile`; `evaluate(recommendations: list[RecommendationResult], labels: LabelSet, reference_profiles: dict[str, UserProfile], config_path: Path) -> EvaluationReport`.

- [ ] Viết/chạy fixture kiểm tra quantile trên các bài AC khác nhau có rating hợp lệ, AC lặp không tăng bằng chứng; skill làm trơn, bài nhiều tags chia đều, tag mới lùi về global kèm uncertainty; thiếu bằng chứng trả unknown. Chốt method quantile trong artifact, chưa thêm attempts/success rate.
- [ ] Hiện thực preferences từ bài đã tương tác, tách với skills từ bài AC. Estimator/band ứng viên lấy từ Train/Validation; dùng chung reference estimator/band cho mọi mô hình trong một so sánh, không fit lại theo từng danh sách Test.
- [ ] Viết/chạy `test_ranking_metrics_match_hand_calculation`: ranking tổng hợp `[irrelevant, relevant]` với một nhãn có `Recall@10 = 1`, `NDCG@10 = 1/log2(3)`; user không có nhãn bị loại khỏi macro ranking và đếm riêng.
- [ ] Viết/chạy `test_gap_preserves_sign_and_band_ratio_uses_valid_items`: Gap âm/dương được giữ ở per-item output, mean không thay báo cáo phân vị; band ratio chia số item đủ dữ liệu, mẫu rỗng N/A và không lấp danh sách dưới 10.
- [ ] Kiểm chứng bằng `python -m pytest tests/test_profiles_evaluation.py -q`; ghi công thức, evidence coverage, missing counts và macro denominators trong output mẫu. Tham số cuối được chọn ở P09, không tự nhận proxy đã được xác thực.

**Đầu ra:** profiles/evaluator đã kiểm chứng tính toán, có per-user outputs và policy candidates; chưa có kết luận về xác suất giải đúng hoặc tiến bộ.

#### P08 — Ba Baseline và shared recommendation service

**Thời điểm/phụ thuộc:** Phase 4, tuần 3; P07.

**Files:** `models/base.py`, `models/popularity.py`, `models/content.py`, `models/bpr.py`, `recommendation.py`, `experiments.py`, `tests/test_models_experiments.py`.

**Giao diện:** `train_model(as_of: AsOfDataset, profiles: dict[str, UserProfile], config_path: Path) -> ModelBundle`; scorer `score(user_id: str, candidate_ids: list[str]) -> dict[str, tuple[float | None, str]]` trả đúng mỗi candidate ID, gồm điểm hoặc trạng thái thiếu điểm và score source; `recommend(request: RecommendationRequest, bundle: ModelBundle, as_of: AsOfDataset) -> RecommendationResult`. Trainer/scorer không nhận `LabelSet` và không tự đổi tập ứng viên; ranking service áp fallback theo policy đã khóa.

- [ ] Viết/chạy `test_popularity_counts_distinct_train_users`, `test_bpr_binary_input_ignores_repeated_ac` và `test_future_labels_do_not_filter_training_negatives`: không dùng solvedCount cuối kỳ, không giả định weighted BPR, không nhìn positives tương lai để loại negative train.
- [ ] Hiện thực Popularity theo unique AC users, Content theo Topics/Difficulty của Architecture và BPR CPU qua adapter/mappings/seed. Cả ba dùng chung snapshot/split/policy theo protocol và cùng tập candidates hợp lệ tại cutoff. **Trainer/scorer chỉ nhận lịch sử/feature khả dụng trước cutoff, không nhận hoặc đọc future labels. Chỉ evaluator sử dụng nhãn Validation hoặc Test tương ứng để đánh giá theo protocol**; nhãn Test chỉ được mở theo P10 sau G3. Score theo lô, không bắt buộc giữ ma trận điểm đặc trong RAM.
- [ ] Viết/chạy `test_cold_item_uses_declared_popularity_not_random_factors`, `test_known_user_without_embedding_uses_flagged_content_fallback` và `test_top_k_has_no_duplicates_and_respects_filters`: item/user mới không dùng factor chưa học; fallback có nguồn rõ, vẫn loại bài đã AC ở cutoff.
- [ ] Hiện thực shared ranking, tie-break problem ID, thiếu năng lực không tạo Difficulty giả. Chạy các Baseline trên Validation với cấu hình/budget được ghi; đo train/score time, RAM và tỷ lệ fallback.
- [ ] Kiểm chứng bằng `python -m pytest tests/test_models_experiments.py -q` và `python -m pers.cli validate --config configs/experiments.yaml`; xác nhận manifest chỉ đọc labels Validation, không xuất metric Test.

**Đầu ra:** ba Baseline và pipeline Validation tái lập; BPR/CF là cùng một cấu hình, không đếm đôi như hai mô hình độc lập.

**Điều kiện hoàn thành Phase 4:** P07 xác minh quantile/skills/preferences và metric trên ví dụ tính tay; P08 chạy Popularity, Content-based và BPR-MF trên cùng Validation/candidates/labels, ghi missing/fallback/tài nguyên. Đây là điều kiện kỹ thuật, không thêm gate phê duyệt.

**Nếu chưa đạt:** Sửa lỗi tính toán/đầu vào và chạy lại phần Validation bị ảnh hưởng trước Hybrid; không mở Test để gỡ lỗi hoặc chọn estimator.

<a id="phase-5"></a>

### Phase 5 — Difficulty-aware Hybrid, ablation và khóa trước Test

**Mục tiêu:** Kiểm tra đóng góp từng thành phần và chọn cấu hình cân bằng ranking/challenge bằng Train/Validation.

**Điều kiện bắt đầu:** Ba Baseline/evaluator ở Phase 4 chạy đúng; ngân sách tìm kiếm và các lựa chọn kỹ thuật được ghi rõ.

**Công việc:** P09. Chi tiết và đầu ra từng gói ở dưới.

#### P09 — Hybrid, ablation, lựa chọn Validation và khóa trước Test

**Thời điểm/phụ thuộc:** Phase 5, tuần 4; P08.

**Files:** `models/hybrid.py`, `experiments.py`, `tests/test_models_experiments.py`; bổ sung đầu ra chẩn đoán trong `profiles.py`/`evaluation.py` và kiểm chứng tương ứng ở `tests/test_profiles_evaluation.py`; hoàn thiện `configs/profiles.yaml`, `configs/experiments.yaml`; subcommand `freeze-experiment`.

**Giao diện:** Hybrid dùng cùng scoring contract P08; cấu hình ghi component toggles, estimator/band/normalizer IDs, `alpha/beta/gamma`, `tau`, budget và seed. Freeze artifact chứa config hash, tham chiếu báo cáo Validation, định nghĩa nhóm/policy fallback và danh sách run/so sánh Test được định trước.

- [ ] Viết/chạy `test_difficulty_score_peaks_inside_band`, `test_fusion_weights_and_disabled_components` và `test_normalizer_never_fits_test_scores`: trọng số không âm/tổng 1, thành phần tắt không góp điểm, normalizer chỉ fit trên lịch sử train phù hợp.
- [ ] Hiện thực fusion trên toàn bộ candidates, không chỉ rerank top 10 CF. Xác minh ma trận đúng sáu cấu hình: Popularity, Content, CF, CF+Topics, CF+Difficulty, CF+Topics+Difficulty.
- [ ] Chọn trên Train/Validation: q/cửa sổ/ngưỡng bằng chứng/smoothing, challenge band và tau, transform CF, trọng số Content/Hybrid, BPR hyperparameters và quy tắc fallback. Giữ band/reference estimator chung khi so sánh trọng số; không mở band để làm đẹp Challenge-Band Ratio.
- [ ] Phân tích Proficiency trên Train/Validation theo Architecture §11.4: lượng bằng chứng/độ phủ global và effective proficiency, unknown/tag fallback; độ nhạy với q/cửa sổ/ngưỡng bằng chứng trên cùng user/cutoff. Kiểm tra bỏ một bài AC trên mẫu/quy tắc đã ghi và đối chiếu các mốc lịch sử nếu đủ bằng chứng as-of. Ghi ngân sách, phân bố thay đổi và trạng thái đủ/thiếu bằng chứng; khi so estimator giữ band cố định. Không thêm attempts/success rate hoặc coi ổn định là bằng chứng chính xác.
- [ ] Phân tích challenge band theo Architecture §11.4: báo Gap dưới/trong/trên band, số/tỷ lệ ứng viên và bài khuyến nghị đủ rating/năng lực, user không có hoặc ít ứng viên trong band. Giữ estimator cố định khi khảo sát biên band; đối chiếu độ nhạy/trade-off bằng các metrics đã thống nhất và ghi lý do chọn policy. Thiếu bằng chứng hoặc cấu hình quá nhạy phải đưa ra G3 review; không nới Practice Availability, tối đa hóa riêng Band Ratio hoặc dùng Test để chọn lại.
- [ ] Ghi rõ budget và việc dùng chung BPR factors/config/seed giữa các biến thể để so sánh công bằng. Mô tả ablation thành phần scoring: bỏ Topics không loại hết tags vì Difficulty còn dùng skill theo tag; Content cũng chứa thông tin độ khó.
- [ ] Định nghĩa và kiểm chứng nhóm warm-user/warm-item theo tương tác dương hợp lệ và factor đã học trong artifact tại cutoff, độc lập với nhãn tương lai và mức đủ bằng chứng Proficiency/Topics. Trên Validation, báo kết quả đầy đủ, nhóm user theo CF và đối chiếu bổ trợ warm-user × warm-item dùng chung theo Architecture §11.5. Đối chiếu warm dùng lại điểm trên tập con ứng viên, không train/tuning lại; chỉ evaluator lọc nhãn tương ứng, kèm số user/candidates/labels giữ hoặc loại. Kết quả tập con không thay kết quả chính.
- [ ] Báo fallback theo từng biến thể trên Validation: số/tỷ lệ request-user, cặp user–candidate và vị trí top 10 theo score source, thành phần khả dụng và trọng số sau điều chỉnh. Ghi mẫu số riêng/lý do chồng lặp; so sánh ablation ghép cặp trên cùng user/candidates/reference estimator/band, phân biệt đóng góp scorer với coverage hoặc đổi đường fallback. Khóa định nghĩa nhóm, cách tổng hợp và phép đối chiếu trước Test; generic fallback ngoài dataset không vào metrics cá nhân hóa.
- [ ] Chốt quy tắc chọn Ranking–Challenge Trade-off bằng Validation, tập cấu hình được báo Test, nhóm theo lịch sử trước cutoff, ít nhất 3 seed cho nhánh ngẫu nhiên, cách tổng hợp seed và paired bootstrap theo user. Không mặc định tạo composite metric mới.
- [ ] Kiểm chứng bằng test P07–P09, `python -m pers.cli validate --config configs/experiments.yaml` và `python -m pers.cli freeze-experiment --config configs/experiments.yaml`; đối chiếu artifact, số đếm/mẫu số và nhóm warm/fallback với đầu ra chẩn đoán trên cùng input/config. Nhãn Validation chỉ tới evaluator, không tới trainer/profile builder/scorer; `test_frozen_config_change_invalidates_test_run` phải phát hiện thay config sau freeze.

**Đầu ra/G3:** bảng/đồ thị trade-off và báo cáo Validation về bằng chứng/độ nhạy Proficiency, tính khả dụng/độ nhạy challenge band, nhóm warm và fallback theo Architecture §11.4–11.5; lý do chọn policy, giới hạn và cấu hình/analysis plan đã khóa; quyết định review trước mở Test. Những lựa chọn nghiên cứu còn thiếu không được điền bằng kết quả Test.

**Điều kiện hoàn thành Phase 5:** G3 review đầy đủ phân tích Validation ở Architecture §11.4–11.5 và xác nhận sáu cấu hình scoring, estimator/band/normalizer, hyperparameters, fallback, nhóm warm/user, seed/bootstrap và quy tắc chọn trade-off đã khóa trước Test. Phạm vi khảo sát, số đếm/mẫu số và các giới hạn còn lại phải truy vết được; không tự coi proxy đã được xác thực.

**Nếu chưa đạt:** Tham số hoặc quy tắc còn thiếu thì hoàn tất bằng Train/Validation. Gate dữ liệu mất hiệu lực thì quay lại review phần dữ liệu, không tiếp tục Test.

<a id="phase-6"></a>

### Phase 6 — Test đã khóa và phân tích thực nghiệm

**Mục tiêu:** Tạo kết quả cuối và phân tích độ bất định mà không chọn lại thiết kế từ Test.

**Điều kiện bắt đầu:** G3 hoàn tất, config/hash/snapshot tương thích và Feasibility Gate còn hiệu lực.

**Công việc:** P10. Chi tiết và đầu ra từng gói ở dưới.

#### P10 — Test theo kế hoạch đã khóa và báo cáo thực nghiệm

**Thời điểm/phụ thuộc:** Phase 6, tuần 5; G3 và gate có hiệu lực.

**Files:** hoàn thiện `evaluation.py`, `experiments.py`, test tương ứng; subcommand `test`. Output tại `artifacts/runs/<run_id>/`, không tạo số liệu trong tài liệu kế hoạch.

**Giao diện:** Test runner nhận freeze artifact, refit policy và snapshot/split IDs; từ chối hash/policy không khớp. Đầu ra `EvaluationReport` gồm per-user lists/metrics, aggregates, seed variation, paired-bootstrap intervals, counts và manifests.

- [ ] Audit nhãn Test theo policy/ngưỡng đã khóa: first AC mọi loại, attribution, membership candidates và mất mẫu. Chỉ kiểm tra điều kiện/công bố mẫu, không dùng nhãn hay số lượng Test để chọn lại cutoff/cohort/ngưỡng. Vi phạm hoặc không đủ theo tiêu chí đã duyệt thì REVIEW_REQUIRED; không sửa Test để vượt gate.
- [ ] Refit trên lịch sử hợp lệ trước `t_test` nếu quy trình G3 cho phép, gồm estimator/normalizer theo policy khóa; dự đoán một lần tại `t_test`, không cập nhật profile trong cửa sổ Test.
- [ ] Chạy sáu cấu hình và số seed đã định trên full candidates; xuất NDCG@10, Recall@10, Gap có dấu/phân vị, Challenge-Band Ratio, độ dài danh sách, missing/fallback rates, số user/labels và nhóm ít lịch sử/cold item.
- [ ] Thực hiện analysis plan warm/fallback đã khóa ở G3 theo Architecture §11.5: nhóm warm dựa trên artifact cuối và tương tác hợp lệ trước `t_test`, tách với bằng chứng Proficiency/Topics; báo nhóm user và đối chiếu warm-user × warm-item chung bằng điểm đã tính, không train/tuning lại. Giữ kết quả chính trên full candidates; chỉ evaluator lấy nhãn tập con. Xuất số giữ/loại, mẫu số fallback theo request-user/cặp ứng viên/vị trí top 10, score source và thành phần thực sự hoạt động; diễn giải chênh lệch ablation theo coverage/fallback. Không chọn lại nhóm, estimator/band hoặc lặp khảo sát tham số bằng Test; nhóm thiếu mẫu báo counts/N/A theo policy đã khóa.
- [ ] Tính paired bootstrap theo user trên cùng mẫu của từng phép so sánh; báo biến động seed riêng theo quy tắc đã khóa, không coi user × seed là các quan sát người dùng độc lập. Báo trade-off đúng tập cấu hình định trước, không chọn lại cấu hình thắng bằng Test.
- [ ] Kiểm chứng bằng tests evaluation/experiments và `python -m pers.cli test --config configs/experiments.yaml`; chạy lại từ cùng immutable snapshot/config để đối chiếu IDs/counts/metrics trong độ sai khác đã ghi nhận của backend, không hứa bitwise determinism chưa kiểm chứng.

**Đầu ra:** kết quả thật và giới hạn, kể cả Hybrid không cải thiện. Nếu phát hiện bug sau xem Test, lưu run lỗi và đề xuất sửa/review; không gọi Test đã dùng để quyết định sửa là tập kiểm định chưa từng sử dụng.

**Điều kiện hoàn thành Phase 6:** P10 có audit nhãn theo quy tắc khóa, sáu cấu hình/seed đã định, per-user outputs, ranking/challenge/trade-off, bootstrap và phân tích warm/fallback đã định tại G3. Kết quả không tăng metric vẫn là kết quả hợp lệ; không thêm gate chọn mô hình bằng Test.

**Nếu chưa đạt:** Vi phạm dữ liệu hoặc lỗi sau khi xem Test phải được ghi nhận để review; không đổi cutoff/cohort/ngưỡng theo Test hoặc tiếp tục gọi Test đã dùng để quyết định sửa là tập kiểm định chưa dùng. Nếu Gate mất hiệu lực, dừng các run bị ảnh hưởng và review ngay tác động tới demo/báo cáo/paper theo [mục 4.4](#gate-recovery).

<a id="phase-7"></a>

### Phase 7 — Prepared Bundle, API và demo React + Vite

**Mục tiêu:** Có demo cá nhân hóa từ model/dataset chuẩn bị trước, hoạt động qua localhost khi không có Internet.

**Điều kiện bắt đầu:** Chuẩn bị fixture/API/UI sau P08 khi contract ổn định; nghiệm thu cuối cần cấu hình khóa ở G3 và artifacts phù hợp đã kiểm chứng tại P10.

**Công việc:** P11 → P12. Chi tiết và đầu ra từng gói ở dưới.

#### P11 — PreparedDemoBundle và API Python cục bộ

**Thời điểm/phụ thuộc:** Phase 7, chuẩn bị bằng fixture sau P08 khi hợp đồng ổn định; tích hợp/nghiệm thu tuần 5 với artifacts đã khóa và kiểm chứng từ P10.

**Files:** `bundles.py`, `demo_api.py`, `tests/test_demo_api.py`; subcommand `package-demo` và `serve-demo`.

**Giao diện:** `package_demo(bundle: ModelBundle, as_of: AsOfDataset, output_dir: Path) -> PreparedDemoBundle`; API giữ hai endpoint Architecture §4.1: `GET /api/demo`, `POST /api/recommendations`.

- [ ] Đóng gói model, mappings, profiles/as-of history, catalog, evidence/fallback policy và handle mẫu đủ/ít lịch sử/thiếu embedding. Không đóng gói labels Test cho backend demo; nếu tạo bundle mới hơn để trình bày thì tách ID, không thay kết quả nghiên cứu đã khóa.
- [ ] Viết/chạy `test_incompatible_bundle_is_rejected`, `test_api_and_offline_ranking_match` và `test_requests_never_call_codeforces_or_train`: checksums/mappings lệch không nạp; cùng request/input cho cùng danh sách; không crawl/retrain/live sync trong request.
- [ ] Hiện thực FastAPI adapter read-only gọi shared recommendation, request k trong 1–10, tags/rating filters; invalid request 422, bundle chưa sẵn sàng/không tương thích 503. Endpoint không nhận đường dẫn file/cutoff tùy ý.
- [ ] Viết/chạy `test_unknown_handle_returns_offline_domain_state` và `test_generic_fallback_never_claims_accepted_filtering`: handle ngoài dataset trả unavailable hoặc generic đúng mode, không 404 để nói không tồn tại, không giả lập năng lực/lịch sử.
- [ ] Kiểm chứng bằng `python -m pytest tests/test_demo_api.py -q`, `python -m pers.cli package-demo --config configs/experiments.yaml` và `python -m pers.cli serve-demo --bundle artifacts/demo/prepared`; manifest chỉ được công bố khi bundle hợp lệ.

**Đầu ra:** bundle có thể mang sang demo và hai endpoint hoạt động cục bộ; chưa nghiệm thu giao diện cho đến P12.

#### P12 — Frontend React + Vite và kiểm chứng demo offline

**Thời điểm/phụ thuộc:** Phase 7, có thể chuẩn bị giao diện bằng fixture sau hợp đồng P11; build/tích hợp/nghiệm thu tuần 5. Không đưa live synchronization vào gói này.

**Files:** nhóm `frontend/` ở mục 3, static serving trong `demo_api.py`, cập nhật `tests/test_demo_api.py`.

**Giao diện:** `frontend/src/types.ts` đối chiếu JSON API; `api.ts` chỉ gọi `/api/demo` và `/api/recommendations`. Backend phục vụ Vite build cùng origin, route API đăng ký trước static mount; Vite dev proxy chỉ dùng khi phát triển.

- [ ] Scaffold đúng React + Vite/TypeScript, kiểm tra phiên bản Node theo stack đã chọn và khóa dependency; thêm script `typecheck`/`build`. Không thêm framework full-stack, thư viện state riêng hoặc backend frontend thứ hai.
- [ ] Xây một luồng nhập/chọn handle, tags/rating filters và kết quả tối đa 10 bài có tên/tags/rating/link/lý do, cutoff/timestamps và fallback. Không gọi đó là lịch sử hiện tại hoặc xác suất giải đúng.
- [ ] Quản lý loading, empty, invalid input, ít lịch sử, ngoài dataset, thiếu rating/năng lực và lỗi API/bundle; chỉ áp response của request mới nhất. Xóa/đánh dấu kết quả cũ khi request đổi hoặc lỗi, không hiển thị sai bộ lọc.
- [ ] Chạy `npm --prefix frontend run typecheck` và `npm --prefix frontend run build`; kiểm tra API/static routing bằng tests P11. Không cần viết unit test chỉ để xác nhận nhãn giao diện tĩnh.
- [ ] Với browser, cố ý cho response A chậm hơn B rồi đổi bộ lọc: màn hình phải giữ B; thử backend tắt, bundle lỗi, không có candidates và handle ngoài dataset. Ghi checklist/input/kết quả thực tế vào artifacts nghiệm thu.
- [ ] Ngắt Internet, chạy frontend build qua backend cục bộ với assets/fonts/bundle đã chuẩn bị: nhập/chọn handle, lọc và fallback vẫn hoạt động. Kiểm tra không có request Codeforces/CDN, không cần Vite dev server/Node lúc trình bày; link Codeforces chỉ mở được khi có mạng.

**Đầu ra:** demo FR-01–FR-07, gồm fallback đúng nghĩa, cần localhost API nhưng không cần Internet. Không có latency cam kết trước khi đo.

**Điều kiện hoàn thành Phase 7:** P11/P12 kiểm chứng bundle/mappings, API chung scoring, frontend build, FR-01–FR-07 và fallback. Chạy thử khi ngắt Internet, đổi bộ lọc, API lỗi và response về sai thứ tự; không thêm review gate riêng ngoài nghiệm thu kỹ thuật.

**Nếu chưa đạt:** Sửa adapter/UI/bundle bị ảnh hưởng; không dùng Codeforces trực tiếp để che thiếu dữ liệu offline, không đưa live sync thành điều kiện hoàn thành. Lỗi chỉ ở UI không tự cho phép thay model/protocol Test.

<a id="phase-8"></a>

### Phase 8 — Tái lập, báo cáo, paper và bàn giao

**Mục tiêu:** Hoàn thiện đầu ra môn học và hồ sơ tái lập; xử lý mục tiêu paper theo điều kiện đã xác nhận.

**Điều kiện bắt đầu:** Viết bản thảo từ Phase 1; phần kết quả lấy từ Phase 6, phần demo/nghiệm thu từ Phase 7. G4 chỉ hoàn tất khi các đầu ra bắt buộc đã có.

**Công việc:** P13. Chi tiết và đầu ra từng gói ở dưới.

#### P13 — Tái lập, báo cáo môn học, paper và bàn giao

**Thời điểm/phụ thuộc:** Phase 8 hoàn tất tuần 6 sau P10–P12; related work, ghi chú phương pháp và bản thảo được làm xuyên suốt từ tuần 1.

**Files:** cập nhật `README.md`; bổ sung `REFERENCES.md` chỉ khi có nguồn đã xác minh. Báo cáo/slide/paper theo định dạng và vị trí được thống nhất khi chốt yêu cầu môn học; PLAN không tự tạo thêm các tài liệu này ở bước hiện tại.

**Giao diện đầu ra:** chỉ đọc các run đã hoàn tất và manifest được khóa; bảng/figure truy vết tới run/config, không chép số liệu thủ công không có nguồn.

- [ ] Hoàn thiện mô tả dữ liệu, sampling, temporal protocol, Candidate Coverage/gate, Quantile-based Proficiency, baselines/fusion/ablation, metric definitions và nguồn tham khảo. Xác minh metadata/toàn văn nguồn trích dẫn trước khi hoàn thiện bibliography.
- [ ] Viết kết quả và giới hạn từ P10: selection bias, lịch sử/verdict/metadata chưa xác minh, mất mẫu, proxy difficulty và tính phụ thuộc giữa Difficulty scorer/Challenge-Band Ratio. Phân biệt đủ bốn khái niệm nghiên cứu; không tuyên bố learning improvement hoặc tính mới chưa được kiểm chứng.
- [ ] Ghi hướng dẫn cài từ lockfiles, khôi phục snapshot/manifests theo quyền chia sẻ, chạy pipeline/Validation/Test, đóng gói và mở demo. Tái lập trên môi trường sạch phù hợp hoặc theo kịch bản kiểm tra độc lập với artifacts không được ghi đè.
- [ ] Diễn tập demo FR/NFR, kiểm tra không đưa raw data/handle mapping/artifacts lớn vào Git mặc định; ghi chính sách chia sẻ/lưu giữ đã xác nhận, checksum và giới hạn tái lập nếu dữ liệu không thể tái phân phối.
- [ ] Hoàn thiện báo cáo/slide và review G4. Với paper, chốt venue/loại submission/hạn/chi phí/tác giả theo quy định giảng viên từ sớm; chỉ submit khi các điều kiện đã được xác nhận và có chỉ dẫn cho thao tác nộp, lưu bằng chứng thực tế. Không đánh dấu đã submit khi mới có PDF/bản thảo.

**Đầu ra/G4:** repo và demo đã nghiệm thu, báo cáo/slides, hồ sơ tái lập; paper và bằng chứng nộp nếu mục tiêu điểm cộng được thực hiện. Không yêu cầu accept hoặc metric tăng để kết luận hoàn thành đồ án theo phạm vi đã duyệt.

**Điều kiện hoàn thành Phase 8:** G4 review báo cáo/slides, repo/hướng dẫn tái lập và demo đã nghiệm thu. Paper ghi riêng đúng trạng thái và bằng chứng submission; chưa chốt venue không được gọi là đã đạt mục tiêu điểm cộng.

**Nếu chưa đạt:** Giữ nguyên kết quả thật/giới hạn và bổ sung bằng chứng còn thiếu. Nếu đầu ra môn học hoặc điều kiện paper chưa rõ, xác nhận đúng phần đó; không thêm mô hình/tính năng để bù việc chưa hoàn tất.

## 4. Công việc xuyên suốt và các điểm quyết định

### 4.1. Các việc làm dần trong mọi Phase

Các việc này thuộc P01/P13 và các gói sở hữu artifact, không tạo thêm nhánh tính năng hoặc yêu cầu phải thực hiện đồng thời bằng nhiều người.

| Nhóm việc | Thực hiện ở đâu | Bằng chứng cần giữ |
| --- | --- | --- |
| Related work và tính mới | Bắt đầu Phase 1; cập nhật khi thiết kế/kết quả thay đổi | Nguồn đã đọc, metadata/toàn văn xác minh, khác biệt nhiệm vụ/dữ liệu/protocol; chưa giả định có đóng góp mới |
| Viết báo cáo/paper | Phase 2–3 viết dữ liệu/protocol, Phase 4–5 viết phương pháp, Phase 6 thêm kết quả/giới hạn, Phase 8 hoàn thiện | Bản thảo dựa trên phiên bản thiết kế và run ID, không tự điền số liệu |
| Reproducibility và Data Governance | Mỗi gói thu/xử lý/train/evaluate/package | Manifest, checksum, config/seed/environment/code revision, exclusion counts và policy lưu/chia sẻ |
| Kiểm tra nguồn lực | Sau pilot và các lần train/score/build quan trọng | Request/time/RAM/dung lượng thực đo; điều chỉnh kế hoạch có review khi ảnh hưởng phạm vi/protocol |
| Venue và quy định điểm cộng | Từ tuần 1, ưu tiên chốt tuần 2; theo dõi tới Phase 8 | Xác nhận giảng viên, điều kiện venue/tác giả/chi phí và bằng chứng nộp thực tế nếu có |

### 4.2. Bốn mốc review kế thừa v0.1

| Mốc | Vị trí | Nội dung cần quyết định / bằng chứng | Tác động |
| --- | --- | --- | --- |
| G1 — Pilot Review | Cuối Phase 2/P05 | Tính khả thi, evidence/policy, pilot EDA/coverage và đề xuất ngưỡng theo phạm vi; quyết định có nên mở rộng hay cần thu bổ sung kiểm chứng | Pilot không phải đạt quy mô dataset chính; cho phép thu thêm theo phạm vi review không đồng nghĩa Gate PASS hoặc cho phép thực nghiệm chính |
| G2 — Main Dataset/Protocol Review | Cuối Phase 3/P06 | Dataset/splits/cohort/cutoffs/policy, lượng mẫu/nhãn hợp lệ, audit/coverage và điều kiện Gate trên dữ liệu chính; ranh giới Test | Chỉ cho phép thực nghiệm chính khi Gate PASS có bằng chứng và dataset/protocol được review đầy đủ |
| G3 | Cuối Phase 5/P09 | Phân tích Validation Proficiency/band và warm/fallback theo Architecture §11.4–11.5; estimator/band/normalizer/config/budget, nhóm/fallback, trade-off selection và seed/bootstrap/analysis plan đã khóa | Cho phép mở nhánh audit/evaluation Test theo plan; không bỏ qua phân tích Validation khi khóa cấu hình |
| G4 | Cuối Phase 8/P13 | FR/NFR, kết quả/giới hạn, demo, báo cáo/slides, tái lập và trạng thái paper | Nghiệm thu/bàn giao |

G1–G4 là mốc review, không phải bốn Feasibility Gate khác nhau. G1 quyết định bước thu thập tiếp từ bằng chứng pilot; G2 quyết định dataset/protocol đã đủ điều kiện cho thực nghiệm chính. Phải ghi rõ phạm vi các ngưỡng quy mô/bằng chứng, không mặc định pilot cần đạt quy mô dataset chính. Feasibility Gate của Architecture có ba trạng thái PENDING/PASS/REVIEW_REQUIRED; cho phép thu bổ sung để kiểm chứng không làm đổi trạng thái này thành PASS và Gate phải tiếp tục có hiệu lực khi dữ liệu/policy thay đổi. Không thêm yêu cầu xin duyệt sau từng gói kỹ thuật; sửa lỗi/kiểm chứng trong phạm vi đã được giao vẫn tiếp tục theo phụ thuộc.

### 4.3. Quyết định còn mở và nơi cần chốt

| Vấn đề | Bằng chứng/cơ sở cần có | Hạn quyết định |
| --- | --- | --- |
| Số người/giờ mỗi tuần, deadline/rubric | Thông tin người học/giảng viên | Phase 1/P01; trước khi cam kết lịch |
| Chạy được BPR CPU/stack trên Windows, version và lockfiles | Smoke test tổng hợp, tài liệu chính thức | Phase 1/P01; frontend xác nhận tiếp tại Phase 7/P12 |
| Catalog/evidence policy cho metadata/verdict/Practice | **Đã duyệt v1 ngày 25/10/2026** ([Architecture §7.5](ARCHITECTURE.md#evidence-policy-v1)); còn audit lại trên pilot và coverage theo cutoff | Audit tại Phase 2/G1, xác nhận lại Phase 3/G2 |
| Participant types ngoài hai loại train ứng viên, đội/ghost, alias/rejudge | Team và `SKIPPED` đã có quy tắc trong policy v1; còn mở VIRTUAL/OUT_OF_COMPETITION có dùng train hay không, ghost và alias | Phase 2–3/G1–G2; khóa trước Test |
| Giá trị/đơn vị/phạm vi dataset và cửa sổ của ngưỡng gate, quy mô/cohort và cutoffs | EDA/coverage/mất nhãn từ phần phát triển; tách tiêu chí pilot và yêu cầu dataset chính khi review | Phase 2–3/G1–G2, không dựa trên Test |
| q/cửa sổ/ngưỡng bằng chứng, smoothing và rating-history fallback nếu cần | Train/Validation và phân tích độ nhạy/độ phủ Architecture §11.4; giữ estimator Accepted-only | Phase 4–5/P07–P09, khóa G3 |
| Biên band/tau, CF transform, trọng số/BPR budget, quy tắc trade-off | Validation; cùng reference estimator/band, phân tích tính khả dụng/độ nhạy band Architecture §11.4 | Phase 5/P09/G3 |
| Nhóm user/warm-user/warm-item, policy và mẫu số fallback, kế hoạch seed/bootstrap và tổng hợp missing values | Train/Validation, bằng chứng artifact tại cutoff và metric contract; Architecture §11.5 | Phase 5/P09/G3 |
| Practice-only có dùng rating history từ Contest hay không | Định nghĩa phạm vi kết luận và nguồn lực còn lại | Sau phần bắt buộc, chỉ khi duyệt thí nghiệm bổ sung |
| Data retention/chia sẻ và thông tin có thể xuất | Quy định nguồn, nhu cầu tái lập và phạm vi được phép | Phase 2 ghi nhận, chốt trước chia sẻ snapshot/bàn giao công khai |
| Venue, điều kiện tính điểm, tác giả và chi phí | Xác nhận giảng viên, yêu cầu venue đã kiểm tra | Theo dõi xuyên suốt; bắt đầu tuần 1, ưu tiên chốt tuần 2 |

Giá trị chưa chốt là công việc cần quyết định bằng đúng dữ liệu/quy trình, không phải placeholder được phép tự điền khi thực thi. Mọi thay đổi công thức Proficiency, mô hình, ground truth, evaluation protocol hoặc phạm vi bắt buộc phải được đề xuất/review riêng.

<a id="gate-recovery"></a>

### 4.4. Khi Gate chưa đạt: đường xử lý và review ảnh hưởng lịch

#### 4.4.1. Dừng đúng phần phụ thuộc và chọn bước kiểm chứng

PENDING và REVIEW_REQUIRED đều chưa cho phép thực nghiệm chính; không dùng trạng thái “đang bổ sung dữ liệu” để mở trainer/evaluator chính trước Gate. Kiểm tra temporal sơ bộ sau Smoke Test cũng áp dụng đường xử lý này khi phát hiện trở ngại chặn protocol, nhưng không phải một Gate hoặc G mới.

| Tình huống | Việc được tiếp tục trong phạm vi đã duyệt | Phần phải dừng / quyết định cần review |
| --- | --- | --- |
| PENDING vì thiếu audit, ngưỡng hoặc review | Hoàn thiện evidence/quality report, đề xuất ngưỡng có đơn vị/phạm vi, chuẩn bị nội dung review | Chưa khóa dataset/protocol như đã đạt Gate; chưa chạy thực nghiệm chính; thiếu phê duyệt không được tự suy thành PASS |
| Evidence lịch sử còn thiếu nhưng có nguồn chính thức khả thi | Thu bổ sung có mục tiêu, đối chiếu raw/provenance, kiểm tra phương án loại bảo thủ và tác động mất mẫu | Không crawl rộng chỉ để tăng số lượng; thay scope/cutoffs/cohort/policy chính phải review trước |
| REVIEW_REQUIRED do vi phạm thời gian, coverage/nhãn/mẫu không đủ theo tiêu chí đã duyệt | Phân tích nguyên nhân và chi phí khắc phục; phân biệt lỗi thu thập với nguồn không thể tái dựng | Dừng các run chính bị ảnh hưởng. G1 cho phép thu thêm không thay G2 hoặc Gate PASS; không hạ ngưỡng/nới Practice/đổi ground truth |
| Không còn phương án tái dựng Historical Temporal Split có cơ sở trong nguồn lực còn lại | Chuẩn bị đề xuất phạm vi/cửa sổ hợp lệ hoặc protocol thay thế/bổ sung, kèm bằng chứng và lịch mới | Chỉ triển khai thay đổi sau review/phê duyệt; không tự chuyển prospective hoặc dùng metadata hiện tại cho quá khứ |
| Gate từng PASS nhưng audit sau đó phát hiện vi phạm | Lưu nguyên run/snapshot cũ, ghi phạm vi kết quả bị ảnh hưởng và kế hoạch kiểm chứng lại | Đưa phần liên quan về REVIEW_REQUIRED, dừng run phụ thuộc; không sửa Test đã xem rồi coi là tập kiểm định chưa dùng |

Trong khi chờ review, được tiếp tục test fixture, sửa lỗi collector/kiểm tra dữ liệu, related work và bản thảo không phụ thuộc kết quả chính, miễn nằm trong phạm vi/nguồn lực đã duyệt. Không gọi kết quả fixture hoặc demo là hoàn tất thực nghiệm/MVP khi điều kiện bắt buộc còn thiếu.

Sau mỗi vòng bổ sung: cập nhật audit/coverage và trạng thái Gate theo cùng tiêu chí đã duyệt → ghi kết quả và quyết định review cần thiết → chỉ mở lại phần phụ thuộc khi Gate PASS có bằng chứng và G2 hoàn tất. Không đặt số ngưỡng mới hoặc chỉnh protocol theo nhãn/metric Test. Quy tắc kỹ thuật chi tiết kế thừa [Architecture §7.4](ARCHITECTURE.md).

#### 4.4.2. Thời điểm bắt buộc review ảnh hưởng tới lịch

- **Ngay khi phát hiện:** phải báo và yêu cầu review ảnh hưởng tới lịch khi kiểm tra temporal sơ bộ phát hiện trở ngại chặn protocol chưa có hướng xử lý có cơ sở, có REVIEW_REQUIRED, một PASS trước đó mất hiệu lực, hoặc PENDING có nguy cơ làm trượt mốc phụ thuộc. Thực hiện trước khi mở rộng thu thập hay tiếp tục công việc phụ thuộc ngoài phạm vi đã duyệt; không chờ đến hết tuần.
- **Cuối tuần 1:** nếu G1 chưa có kết luận về bước thu thập tiếp, hoặc kiểm tra temporal sơ bộ/pilot chưa đủ cơ sở để tăng quy mô, bắt buộc review lại phân bổ tuần 2 và ảnh hưởng tới các mốc sau. Đây là mốc review tiến độ, không ép pilot/Gate phải PASS vào cuối tuần 1.
- **Cuối tuần 2:** nếu G2 chưa review đầy đủ hoặc Gate chưa PASS để bắt đầu Phase 4, bắt buộc review lịch Baselines/Hybrid/Test/demo/báo cáo/paper trước khi cam kết bước sang tuần 3. Không tự coi các mốc tuần 3–6 vẫn giữ nguyên.
- **Khi hết phạm vi hoặc ngân sách kiểm chứng đã duyệt:** nếu vẫn chưa đạt, review lại kết quả và ảnh hưởng lịch trước một vòng thu thập/kiểm chứng bổ sung. Mỗi vòng phải có mục tiêu, giới hạn nguồn lực và mốc review tiếp theo; không tự gia hạn hoặc lặp crawl vô hạn.
- **Trước khi đổi kế hoạch vì Gate:** review trước khi điều chuyển thời gian sang tuần 7 dự phòng, dời hạn/mốc bàn giao, đổi phạm vi/cửa sổ/policy hoặc đề xuất Prospective Evaluation. Phải tính cả thời gian quan sát/Validation/Test của protocol thay thế, không mặc định vẫn vừa lịch cũ.

Các mốc trên là lần cập nhật/follow-up của G1/G2 hoặc review vi phạm phát sinh sau đó, không tạo G5 hay buộc xin duyệt lại thao tác đã nằm trong phạm vi được giao. Lịch được review dựa trên bằng chứng; chờ phản hồi không cho phép tự chuyển protocol hoặc chạy phần còn bị chặn.

#### 4.4.3. Nội dung cần mang ra review

Ghi trong artifacts/manifest hiện có: snapshot/policy IDs; trạng thái và điều kiện chưa đạt; evidence/mất ứng viên/nhãn/user; bước khắc phục hoặc phương án thay thế; phạm vi thu bổ sung, chi phí và mốc review kế tiếp. So sánh lịch cũ với lịch đề xuất cho Phase 3–8, thời gian dự phòng và hạn báo cáo/paper; đánh dấu phần không còn đủ cơ sở cam kết.

Người dùng review quyết định tiếp tục kiểm chứng trong giới hạn nào, phê duyệt thay đổi nếu cần, hoặc giữ phần nghiên cứu bị ảnh hưởng chưa triển khai. Nếu chưa có protocol khả thi được duyệt trong thời gian còn lại, phải báo chưa đủ điều kiện hoàn tất thực nghiệm chính; không tự tuyên bố hoàn thành MVP/điểm cộng.

## 5. Rủi ro, dự phòng và thu gọn

| Rủi ro | Phản ứng trong kế hoạch |
| --- | --- |
| Không tái dựng được metadata/verdict/Practice quá khứ | Kiểm tra ngay sau Smoke Test, dừng tăng quy mô nếu chưa có hướng xử lý có cơ sở; theo đường xử lý mục 4.4 và review ngay ảnh hưởng lịch. G1/G2 và Gate vẫn bắt buộc; không tự chuyển prospective hoặc chờ tới tuần 7 |
| Thu thập chậm, lịch sử hoặc ground truth quá thưa | Dùng pilot đo chi phí và mất mẫu; quyết định quy mô/cửa sổ trước khóa protocol bằng phần phát triển, không đổi ground truth hoặc nhìn Test để lấy thêm positives |
| Tuần 1 có quá nhiều hạng mục | Smoke Test 10–20 user → kiểm tra temporal nhỏ bằng P03/P04 tối thiểu → pilot 50–100 user; hoàn thiện pipeline ở P06, điều chỉnh phân bổ tuần 1–2 và báo ảnh hưởng các mốc sau. Không bỏ bước kiểm tra sớm, tuyên bố Gate PASS hoặc bỏ chống leakage để kịp lịch |
| BPR không chạy được hoặc tài nguyên hạn chế | Kiểm tra P01, đo train/score theo lô; giảm quy mô trong phạm vi review trước khóa protocol. Không tự thay Baseline hoặc thêm thuật toán |
| Demo chiếm thời gian nghiên cứu | Giữ một luồng UI và hai endpoint; ưu tiên pipeline/evaluator trước trang trí. Chuẩn bị request contract bằng fixture, nghiệm thu bằng bundle thật |
| Hybrid không tăng ranking hoặc proxy challenge thiếu giá trị độc lập | Giữ kết quả, phân tích trade-off/ablation/giới hạn; không tuning Test hoặc chỉ báo metric thuận lợi |
| Venue không kịp hoặc không đáp ứng quy định điểm cộng | Xác nhận từ sớm, tìm lựa chọn phù hợp để review; báo riêng trạng thái paper, không coi hoàn tất đồ án là đã có điểm cộng |

Nếu thiếu thời gian, hoãn live sync và thí nghiệm nguồn lịch sử trước; giảm trang trí UI và số cấu hình tìm kiếm Validation với budget công bằng được chốt trước Test. Không cắt ba Baseline, Hybrid/bốn ablation, bộ metrics, kiểm tra first AC/Practice, chống leakage hoặc tái lập. Nếu vẫn vượt nguồn lực, cần review lại lịch/phạm vi, không tự bỏ yêu cầu bắt buộc.

## 6. Truy vết và nghiệm thu cuối

| Yêu cầu | Phase | Gói/đầu ra chứng minh |
| --- | --- | --- |
| FR-01 | Phase 7 | P11/P12: handle có dữ liệu, ít dữ liệu, sai định dạng, ngoài dataset được phân biệt |
| FR-02 | Phase 2, 4, 7 | P04/P08/P11/P12: candidates đã mở Practice/chưa AC tại cutoff, tối đa 10 bài không trùng; generic fallback tách riêng |
| FR-03 | Phase 2, 7 | P03/P11/P12: metadata/link và trạng thái thiếu rating |
| FR-04 | Phase 4, 5, 6, 7 | P07–P12: giải thích từ component score/evidence, không tạo nhận định năng lực hoặc xác suất giả |
| FR-05 | Phase 2, 4, 7 | P04/P08/P12: lọc tags/rating đúng, thiếu ứng viên trả số thực có |
| FR-06 | Phase 4, 7 | P07/P08/P11/P12: unknown proficiency, cold-start, offline unavailable/generic fallback |
| FR-07 | Phase 7 | P11/P12: bundle tương thích, React build + API localhost không cần Internet |
| NFR-01 | Phase 1, 3, 5, 6, 7, 8 | P01/P06/P09/P10/P11/P13: lockfiles, snapshot/run manifests, mappings, seeds, checksums và hướng dẫn tái lập |
| NFR-02 | Phase 2, 3, 8 | P02/P03/P06/P13: raw giữ participantType/provenance, internal IDs và chính sách dữ liệu |
| NFR-03 | Phase 2, 7 | P02/P11/P12: checkpoint/retry, API/UI loading/error và fallback |
| NFR-04 | Phase 2, 3, 5, 6 | P03–P06/P09/P10: temporal audit, Candidate Coverage/gate, labels tách biệt và khóa trước Test |
| NFR-05 | Phase 1, 3, 4, 7 | P01/P06/P08/P11/P12: stack CPU cục bộ, đo tài nguyên, một backend và frontend cùng repository |

- [ ] G1 có Pilot Review và quyết định về kế hoạch thu thập tiếp; G2 có Main Dataset/Protocol Review với evidence, ngưỡng/phạm vi và Feasibility Gate PASS còn hiệu lực trước thực nghiệm chính. Không coi quyết định thu thêm ở G1 là Gate PASS.
- [ ] G3 có báo cáo Validation về Proficiency/band và warm/fallback theo Architecture §11.4–11.5; khóa policy/config/reference estimator/band/nhóm/analysis plan trước Test. P10 thực hiện báo cáo warm/fallback đã khóa, không lựa chọn lại bằng Test.
- [ ] Có kết quả thật của ba Baseline, Hybrid và bốn nhánh ablation, tương đương sáu cấu hình scoring; mọi cấu hình dùng cùng điều kiện đánh giá đã chốt.
- [ ] Có đủ năm metrics/phân tích, counts/mẫu số/missing/fallback và bootstrap/seed reporting; kết luận không vượt bằng chứng offline.
- [ ] Demo nghiệm thu đủ FR/NFR, gồm ngắt Internet, handle ngoài dataset, thiếu embedding/năng lực, hết ứng viên và response cũ.
- [ ] Có manifests, môi trường, hướng dẫn chạy và kiểm chứng tái lập; báo cáo/slides truy vết được kết quả.
- [ ] Trạng thái paper được ghi đúng: đang xác nhận venue, bản thảo, hoặc đã submit có bằng chứng; không tự đánh dấu hoàn thành điểm cộng.

## 7. Phụ lục triển khai

### A. File, artifact và hợp đồng chung

`AGENTS.md` và các file tối thiểu của P01 đã có; các file của P02–P13 được bổ sung khi thực hiện gói tương ứng. Tên file tổ chức theo các module của Architecture; không tạo thêm service triển khai riêng.

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `AGENTS.md` | Hướng dẫn agent đọc tài liệu, thực hiện Pxx, kiểm chứng và tuân thủ Gate; đã chuẩn bị, đọc lại trước khi viết code | P01 |
| `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore`, `src/pers/__init__.py` | Package Python, khóa môi trường, dependency/test config và loại dữ liệu/artifact khỏi Git | P01 |
| `src/pers/config.py`, `src/pers/environment.py`, `tests/test_contracts.py`, `tests/test_environment_cli.py` | Đọc config draft, chặn khai báo chưa đủ điều kiện, smoke tổng hợp và ghi environment evidence | P01 |
| `src/pers/contracts.py`, `src/pers/cli.py` | Hợp đồng domain và CLI điều phối tuần tự | P01, bổ sung tại gói dùng hợp đồng |
| `configs/pilot.yaml`, `configs/protocol.yaml`, `configs/profiles.yaml`, `configs/experiments.yaml` | Sampling, evidence policy/cutoffs/gate, estimator và ngân sách thực nghiệm | P01–P09; giá trị nghiên cứu chỉ khóa sau pilot/Validation |
| `src/pers/ingestion.py`, `tests/test_ingestion.py` | Client batch, limiter, retry/checkpoint và phân trang | P02 |
| `src/pers/datasets.py`, `src/pers/temporal.py`, `tests/test_temporal.py` | Raw → versioned snapshot → views as-of và temporal audit | P03/P06 |
| `src/pers/candidates.py`, `src/pers/labels.py`, `tests/test_candidates_labels.py` | Candidate policy và hai chỉ mục Accepted tách theo mục đích | P04 |
| `src/pers/pilot.py`, `tests/test_pilot.py` | EDA, coverage và kiểm tra gate theo cấu hình đã review | P05/P06 |
| `src/pers/profiles.py`, `src/pers/evaluation.py`, `tests/test_profiles_evaluation.py` | Estimator/reference band, metrics, per-user outputs và bootstrap | P07/P10 |
| `src/pers/models/base.py`, `popularity.py`, `content.py`, `bpr.py`, `hybrid.py` trong cùng `src/pers/models/` | Scoring interface, ba Baseline và tổ hợp ablation | P08/P09 |
| `src/pers/recommendation.py`, `src/pers/experiments.py`, `tests/test_models_experiments.py` | Shared ranking/fallback, điều phối runs và khóa trước Test | P08–P10 |
| `src/pers/bundles.py`, `src/pers/demo_api.py`, `tests/test_demo_api.py` | Đóng gói/kiểm tra bundle, JSON adapter và phục vụ frontend build | P11 |
| `frontend/package.json`, `frontend/index.html`, `frontend/vite.config.ts`, `frontend/tsconfig.json` | Cấu hình React + Vite/TypeScript và proxy phát triển | P12 |
| `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/api.ts`, `frontend/src/types.ts`, `frontend/src/styles.css` | Form/request state, JSON contract, danh sách/lỗi/fallback | P12 |
| `README.md` | Hướng dẫn môi trường, pipeline, tái lập và chạy demo | Cập nhật dần; nghiệm thu P13 |

Dependency Python được khóa bằng `uv.lock`, CPython kiểm chứng ghi ở `.python-version`; frontend dùng `frontend/package-lock.json` khi scaffold P12. Chỉ ghi phiên bản/kết quả đã kiểm chứng; P01 không xác nhận môi trường frontend đã chạy được.

**Artifact ngoài Git:** `data/raw/`, `data/processed/`, `data/splits/`, `artifacts/models/`, `artifacts/runs/`, `artifacts/demo/` theo Architecture §5. Báo cáo pilot/gate/Validation/Test là output theo run, không bắt buộc tạo một tài liệu thiết kế mới cho mỗi bước.

**Hợp đồng domain trong `contracts.py`:** `RawManifest`, `SnapshotManifest`, `AsOfDataset`, `TemporalAudit`, `CandidateSet`, `LabelSet`, `PilotReport`, `GateDecision`, `UserProfile`, `ModelBundle`, `PreparedDemoBundle`, `RecommendationRequest`, `RecommendationResult` và `EvaluationReport`. Đây là tên giao diện dự kiến; trường bắt buộc kế thừa Architecture §4–5. `LabelSet` chỉ được truyền cho evaluator/audit nhãn, không được xuất hiện trong input của profile builder, scorer hoặc recommendation service.

**Quy ước CLI dự kiến:** `python -m pers.cli` với các subcommand nêu tại từng gói. Mỗi run nhận cấu hình, ghi ID/hash/cutoff UTC và từ chối output directory đã hoàn tất. Các lệnh ở đây là mục tiêu để triển khai và nghiệm thu, chưa phải lệnh đang hoạt động.

### B. Tình huống cần kiểm chứng xuyên suốt

| Tình huống dễ sai | Kỳ vọng | Gói kiểm chứng |
| --- | --- | --- |
| Retry/trang chồng lặp hoặc offset dịch trong khi crawl | Không nhân đôi sự kiện, không báo đủ lịch sử khi chưa đối chiếu; raw versions vẫn giữ | P02/P03 |
| Contest AC xảy ra trong tương lai trước Practice AC | Không là nhãn Practice; vẫn có thể là candidate tại cutoff nếu chưa AC và đủ điều kiện khác | P04 |
| Chỉ có rating/tags/verdict hiện tại hoặc thiếu bằng chứng Practice quá khứ | Không backdate; coverage phản ánh mất mẫu và gate không tự PASS | P03/P05/P06 |
| Cold-start, không đủ ứng viên, không có mẫu tính độ khó | Không tạo factor/năng lực giả; tối đa k bài duy nhất, N/A có mẫu số rõ | P07–P11 |
| Response cũ về sau response mới hoặc API/bundle lỗi | React chỉ hiện kết quả cho request hiện tại, thông báo lỗi; không gọi Codeforces hoặc nhận fallback chung là cá nhân hóa | P11/P12 |

PLAN v0.10 ghi nhận P01 hoàn thành kỹ thuật; P02 có collector/Smoke Test, kiểm tra temporal và hai vòng tìm nguồn lịch sử. Người dùng đã duyệt evidence policy v1; P03/P04 tối thiểu theo policy đã được bàn giao (checklist tại P02) và phải chạy trên mẫu trước khi mở pilot 50–100 users; review lịch còn chờ. Phase 2 chưa hoàn thành, Phase 3–8 chưa bắt đầu. Yêu cầu/thiết kế tiếp tục theo PRD v0.5 và Architecture v0.7; nguồn tham khảo theo References v0.13. Đã có raw Smoke Test, chưa có thực nghiệm chính, Gate vẫn PENDING; nguồn lực/rubric/paper còn mở theo P01 và mục 4.3.
