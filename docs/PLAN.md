# PLAN — Tổng quan triển khai Programming Exercise Recommendation System

- Phiên bản kế hoạch: **0.12**.
- Mục tiêu: pipeline offline, ba Baseline, Difficulty-aware Hybrid/ablation, evaluation tái lập và demo React + Vite từ bundle chuẩn bị trước trong khung **6–7 tuần có điều kiện**.
- Cơ sở: [PRD v0.5](PRD.md), [Architecture v0.7](ARCHITECTURE.md), [References v0.14](REFERENCES.md), [AGENTS.md](../AGENTS.md).

**Bố cục kế hoạch:** tám kế hoạch Phase của P01–P13 nằm trong [Superpowers](superpowers/plans/phases/). PLAN theo dõi tiến độ, phụ thuộc và các mốc G1–G4. Checklist, quyết định và bằng chứng từng gói nằm trong file Phase tương ứng.

## 1. Đang ở đâu và tiếp theo làm gì

**Thực nghiệm đã hoàn tất.** Cả hai bộ 1.000 và 5.000 user đều có kết quả Temporal v2 và Random AC cho Validation và Test, đủ tám cấu hình ở Top 10/20/50. Hai lượt Temporal Test đã được chạy lại và đối chiếu. [Bảng kết quả](project_summary.md#tiến-độ-theo-bộ-split-và-k) · [Hồ sơ tái lập](superpowers/plans/phases/phase06-test-and-analysis.md)

**Demo đã có (03/12/2026).** P11–P12 hoàn thành theo xác nhận người dùng: bundle `cf5000-demo-v1`, API cục bộ và giao diện React chạy được; còn biên bản diễn tập ngắt Internet cho G4.

**Việc còn lại.** P13 hoàn thiện báo cáo, slide, hướng dẫn chạy và bàn giao tại G4. [Demo](superpowers/plans/phases/phase07-api-and-demo.md) · [Bàn giao](superpowers/plans/phases/phase08-report-and-handoff.md)

### Bảng task P01–P13

| Task | Việc làm | Trạng thái | Đầu ra hoặc bằng chứng |
| --- | --- | --- | --- |
| [P01](superpowers/plans/phases/phase01-foundation.md#p01) | Chuẩn bị dự án và kiểm tra stack | Hoàn thành phần kỹ thuật | Môi trường Python, lockfile và BPR chạy được trên CPU |
| [P02](superpowers/plans/phases/phase02-pilot-and-feasibility.md#p02) | Thu dữ liệu thử và pilot | Hoàn thành | Collector có checkpoint, smoke test và pilot 50 user |
| [P03](superpowers/plans/phases/phase02-pilot-and-feasibility.md#p03) | Chuẩn hóa dữ liệu và dựng view tại cutoff | Hoàn thành | Dữ liệu chuẩn hóa, view lịch sử và dấu vết nguồn |
| [P04](superpowers/plans/phases/phase02-pilot-and-feasibility.md#p04) | Dựng tập ứng viên và nhãn Practice | Hoàn thành | Quy tắc loại bài đã AC và dựng nhãn first AC, có kiểm chứng trên fixture và dữ liệu thật |
| [P05](superpowers/plans/phases/phase02-pilot-and-feasibility.md#p05) | Phân tích pilot và review tính khả thi | G1 đã duyệt thu tiếp | Có EDA, Candidate Coverage và hồ sơ G1. Theo dõi thêm nguồn metadata được ghi trong checklist Phase 2 |
| [P06](superpowers/plans/phases/phase03-dataset-and-protocol.md#p06) | Thu và freeze dataset chính | Hoàn thành, G2 đã duyệt | Hai bộ 1.000 và 5.000 user, protocol và đầu vào đánh giá đã ghim |
| [P07](superpowers/plans/phases/phase04-profiles-and-baselines.md#p07) | Xây hồ sơ năng lực và bộ đánh giá | Hoàn thành | Proficiency, challenge band và evaluator dùng chung |
| [P08](superpowers/plans/phases/phase04-profiles-and-baselines.md#p08) | Xây baseline và dịch vụ xếp hạng | Hoàn thành | Popularity, Content, BPR-MF và logic gợi ý dùng chung |
| [P09](superpowers/plans/phases/phase05-hybrid-and-ablation.md#p09) | Xây Hybrid, chạy ablation và khóa cấu hình | Hoàn thành, G3 đã khóa cả hai bộ | Các nhánh CF, Topics, Difficulty, kết quả Validation và audit độ phủ/fallback |
| [P10](superpowers/plans/phases/phase06-test-and-analysis.md#p10) | Chạy Test và đối chiếu tái lập | Hoàn thành cả hai bộ | Temporal Test, bootstrap, kiểm chứng tái lập và kết quả Random AC bổ trợ |
| [P11](superpowers/plans/phases/phase07-api-and-demo.md#p11) | Đóng gói bundle và làm API cục bộ | Hoàn thành (người dùng xác nhận 03/12/2026) | Bundle `cf5000-demo-v1` có manifest, hai endpoint FastAPI dùng dịch vụ gợi ý, lệnh `package-demo`/`serve-demo` |
| [P12](superpowers/plans/phases/phase07-api-and-demo.md#p12) | Làm giao diện và kiểm chứng offline | Hoàn thành (người dùng xác nhận 03/12/2026) | React + Vite đã build, bộ lọc, gợi ý tối đa 10 bài, đánh dấu vùng thử thách và xử lý thiếu dữ liệu. Còn biên bản diễn tập ngắt Internet cho G4 |
| [P13](superpowers/plans/phases/phase08-report-and-handoff.md#p13) | Hoàn thiện báo cáo và bàn giao | Đang làm, chưa review G4 | Đã có notebook EDA hai bộ dữ liệu; còn báo cáo, slide, hướng dẫn chạy và hồ sơ G4 |

### 1.1. Cách dùng bộ kế hoạch

- Bảng task trong `PLAN.md` dùng để theo dõi toàn dự án. Mở file Phase tương ứng để xem checklist chính, yêu cầu nghiệm thu và bằng chứng của từng Pxx.
- Các kế hoạch Phase trong [phases/](superpowers/plans/phases/) ghi trạng thái bàn giao và các bước còn lại. Các kế hoạch theo ngày trong [plans/](superpowers/plans/) ghi chi tiết của từng đợt, chẳng hạn đợt thực nghiệm Random AC. [Kế hoạch Random AC](superpowers/plans/2026-11-21-random-benchmark.md)
- PRD là nguồn yêu cầu; Architecture là nguồn thiết kế/policy; Phase mô tả cách thực hiện và kiểm chứng. Nếu có mâu thuẫn ảnh hưởng dữ liệu/mô hình/protocol, đưa ra review trước phần phụ thuộc.
- Bố trí `src`/`tests` đã được nhóm lại ngày 09/11/2026 theo [Architecture §4](ARCHITECTURE.md#source-layout). Đường dẫn code/test trong file Phase theo checkout hiện hành; lệnh/hash trong bằng chứng lịch sử theo layout tại thời điểm chạy, được bảo toàn ở `artifacts/maintenance/source-layout-before-v1/` khi cần đối chiếu G2.
- `configs/` đã chia nhóm hiện hành/lịch sử; dữ liệu cũ lưu lossless trong `data/archive/`. Khi tái lập run cũ cần khôi phục đường dẫn theo [config index](../configs/README.md) và [data index](../data/README.md); không sửa manifests cũ hoặc tự chạy config trong archive.
- Artifacts hiện chia `runs/reviews/maintenance/archive`; tra [artifact index](../artifacts/README.md) và mapping cục bộ trước khi replay các đường dẫn lịch sử. Báo cáo và kết quả phân tích P08 chuyển sang [output](../output/README.md), mapping/checksums tại `output/relocations.json`; manifests và đầu vào Baselines đang được audit đọc giữ tại chỗ. Không suy tiến độ nghiên cứu hoặc Gate từ thao tác tổ chức này.
- Trạng thái Phase: **Chưa bắt đầu → Đang làm → Chờ review → Hoàn thành**. Chỉ đổi checkbox khi có bằng chứng; không suy hoàn thành từ tuần dự kiến.
- Khi triển khai dùng TDD cho logic domain theo AGENTS; kiểm chứng phù hợp cho tài liệu/cấu hình. Dùng skill `superpowers:executing-plans` cho gói đã được giao; duyệt tài liệu không tự cho phép code/crawl/thực nghiệm hay commit/push.
- File Phase giữ checklist, kết luận bàn giao và run IDs/đường dẫn; artifacts giữ log, counts, hashes và báo cáo đầy đủ. Raw, handle mapping và artifacts lớn tiếp tục ngoài Git. Không thêm công cụ tracking hoặc tài liệu nhật ký riêng.

<a id="phase-index"></a>

### 1.2. Lộ trình và trạng thái

| Phase | Trọng tâm / gói việc | Thời gian mục tiêu | Đầu ra / điều kiện kết thúc | Trạng thái |
| --- | --- | --- | --- | --- |
| <a id="phase-1"></a>[1](superpowers/plans/phases/phase01-foundation.md) | Chuẩn bị và kiểm tra stack — P01 | Đầu tuần 1 | Môi trường Python/BPR CPU và hợp đồng tối thiểu đã kiểm chứng | Hoàn thành P01; thông tin tổ chức còn mở |
| <a id="phase-2"></a>[2](superpowers/plans/phases/phase02-pilot-and-feasibility.md) | Pilot và tính khả thi — P02–P05 | Bắt đầu tuần 1, có thể tiếp sang tuần 2 | Smoke Test 10–20 user → kiểm tra temporal trên mẫu nhỏ → pilot 50–100 user, EDA/audit/coverage; G1 review bước thu thập tiếp, không mặc định Gate PASS | G1 đã review/duyệt thu tiếp có điều kiện; follow-up nguồn cùng cutoff còn theo dõi |
| <a id="phase-3"></a>[3](superpowers/plans/phases/phase03-dataset-and-protocol.md) | Dataset chính và protocol — P06 | Mục tiêu tuần 2, theo kết quả G1 | Thu thập theo phạm vi được duyệt; G2 review dataset/protocol và Gate PASS trước khi sang thực nghiệm chính | Hoàn thành: G2 đã duyệt, Gate PASS, protocol/dataset đã khóa và run inputs đã kiểm chứng |
| <a id="phase-4"></a>[4](superpowers/plans/phases/phase04-profiles-and-baselines.md) | Profiles, evaluator và Baselines — P07–P08 | Tuần 3 | Metrics đúng trên fixture; ba Baseline chạy Validation cùng protocol | Hoàn thành 13/11/2026 (P07–P08 đã hiện thực; Validation lần 1 với cấu hình ứng viên xong; tham số khóa ở P09/G3) |
| <a id="phase-5"></a>[5](superpowers/plans/phases/phase05-hybrid-and-ablation.md) | Hybrid, ablation và khóa cấu hình — P09 | Tuần 4 | Sáu cấu hình scoring, phân tích Validation Proficiency/band và warm/fallback, trade-off và cấu hình/analysis plan đã khóa; G3 | G3 đã khóa cho cả hai bộ Temporal v2 |
| <a id="phase-6"></a>[6](superpowers/plans/phases/phase06-test-and-analysis.md) | Test và phân tích kết quả — P10 | Tuần 5 | Kết quả Test theo plan đã khóa, phân tích warm/fallback, seed/bootstrap, giới hạn và artifacts tái lập | Hoàn thành cho cả hai bộ Temporal v2, gồm đối chiếu lượt tái lập |
| <a id="phase-7"></a>[7](superpowers/plans/phases/phase07-api-and-demo.md) | Bundle, API và demo React + Vite — P11–P12 | Chuẩn bị sau Phase 4; nghiệm thu tuần 5 | Demo đã build dùng bundle thật, API localhost và fallback đúng khi ngắt Internet | Hoàn thành 03/12/2026 theo xác nhận người dùng; còn biên bản diễn tập offline cho G4 |
| <a id="phase-8"></a>[8](superpowers/plans/phases/phase08-report-and-handoff.md) | Hoàn thiện và bàn giao — P13 | Viết dần từ tuần 1; hoàn tất tuần 6 | Báo cáo, slide, hướng dẫn tái lập/demo; G4. Paper theo điều kiện đã xác nhận | Đang làm; EDA đã có, chưa review G4 |

### 1.3. Phụ thuộc và lịch có điều kiện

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

P03/P04/P07 có thể kiểm chứng bằng dữ liệu tổng hợp trước gate. Chạy fixture để xác minh phần mềm không được gọi là thực nghiệm chính trên Codeforces. Phase 8 là mốc hoàn tất; related work, ghi chú phương pháp và báo cáo được cập nhật trong mọi Phase theo Phase 8 §6.1.

Tuần 1–2 linh hoạt theo smoke/temporal audit/pilot; G1/G2 dựa trên bằng chứng, không ép PASS để giữ lịch. Tuần 7 chỉ dự phòng trễ/sửa lỗi/review/submission, không là Phase tính năng mới. Cập nhật 28/10: người dùng cho biết còn khoảng **6 tuần**, chưa có ngày nộp/giờ mỗi tuần cụ thể; đây là khung tương đối để review lại phân bổ, không tự đặt deadline hoặc gia hạn. Nguồn lực hiện giả định một người; rubric và điều kiện paper chưa xác nhận. Không tự kéo dài crawl hoặc chuyển sang tuần dự phòng để bỏ qua review.

## 2. Ràng buộc và phạm vi đã chốt

### 2.1. Các quyết định phải giữ nguyên

1. Mục tiêu cân bằng Solvability và Appropriate Challenge; không đặt điều kiện Hybrid phải thắng Baseline.
2. Giữ Contest + Practice ở raw và mô hình chính; giữ `participantType`. G2 ngày 09/11 đã khóa train/profile cá nhân `CONTESTANT` + `PRACTICE`, loại explicit ghost; loại khác/team vẫn giữ cho raw và kiểm tra Accepted. Không đoán alias; áp evidence policy v1 ở Architecture §7.5 và study policy đã ghim. Accepted mọi loại vẫn được kiểm tra.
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

## 3. Tra cứu triển khai và đầu ra

| Cần tra cứu | Nơi lưu chính |
| --- | --- |
| Checklist, giao diện hàm, test cases và file của từng Pxx | File Phase liên kết ở bảng §1.2 |
| Định nghĩa domain, dữ liệu, mô hình, metrics và demo | [Architecture](ARCHITECTURE.md) |
| Yêu cầu sản phẩm và MVP/FR/NFR | [PRD](PRD.md) |
| Related Work và nguồn kỹ thuật | [References](REFERENCES.md) |
| Quy trình khi Gate không đạt | [§4.4](#gate-recovery) và [chi tiết vận hành](superpowers/plans/phases/phase02-pilot-and-feasibility.md#gate-recovery-detail) |
| Công việc xuyên suốt và truy vết FR/NFR, nghiệm thu cuối | [Phase 8 §6](superpowers/plans/phases/phase08-report-and-handoff.md#acceptance) |

Tên file/hợp đồng/CLI trong các Phase là mục tiêu triển khai trừ khi có bằng chứng đã chạy. Consumer chỉ dùng snapshot đã công bố; future labels chỉ đi vào nhánh nhãn/audit và evaluator, không tới trainer/profile/scorer/service. Tất cả đường dẫn code/config/artifact tính từ gốc repository.

## 4. Review và quyết định đang mở

### 4.1. Công việc xuyên suốt

Related work, bản thảo báo cáo/paper, reproducibility/governance, đo nguồn lực và xác nhận venue được làm dần theo [Phase 8 §6.1](superpowers/plans/phases/phase08-report-and-handoff.md#crosscutting). Công việc thuộc P01/P13 và gói sở hữu artifact, không thêm Phase hoặc yêu cầu nhân lực song song.

### 4.2. G1–G4

| Mốc | Vị trí | Nội dung cần quyết định / bằng chứng | Tác động |
| --- | --- | --- | --- |
| G1 — Pilot Review | Cuối Phase 2/P05 | Tính khả thi, evidence/policy, pilot EDA/coverage và đề xuất ngưỡng theo phạm vi; quyết định có nên mở rộng hay cần thu bổ sung kiểm chứng | Pilot không phải đạt quy mô dataset chính; cho phép thu thêm theo phạm vi review không đồng nghĩa Gate PASS hoặc cho phép thực nghiệm chính |
| G2 — Main Dataset/Protocol Review | Cuối Phase 3/P06 | Dataset/splits/cohort/cutoffs/policy, lượng mẫu/nhãn hợp lệ, audit/coverage và điều kiện Gate trên dữ liệu chính; ranh giới Test | Chỉ cho phép thực nghiệm chính khi Gate PASS có bằng chứng và dataset/protocol được review đầy đủ |
| G3 | Cuối Phase 5/P09 | Phân tích Validation Proficiency/band và warm/fallback theo Architecture §11.4–11.5; estimator/band/normalizer/config/budget, nhóm/fallback, trade-off selection và seed/bootstrap/analysis plan đã khóa | Cho phép mở nhánh audit/evaluation Test theo plan; không bỏ qua phân tích Validation khi khóa cấu hình |
| G4 | Cuối Phase 8/P13 | FR/NFR, kết quả/giới hạn, demo, báo cáo/slides, tái lập và trạng thái paper | Nghiệm thu/bàn giao |

G1–G4 là mốc review, không phải bốn Feasibility Gate khác nhau. G1 quyết định bước thu thập tiếp từ bằng chứng pilot; G2 quyết định dataset/protocol đã đủ điều kiện cho thực nghiệm chính. Phải ghi rõ phạm vi các ngưỡng quy mô/bằng chứng, không mặc định pilot cần đạt quy mô dataset chính. Feasibility Gate của Architecture có ba trạng thái PENDING/PASS/REVIEW_REQUIRED; cho phép thu bổ sung để kiểm chứng không làm đổi trạng thái này thành PASS và Gate phải tiếp tục có hiệu lực khi dữ liệu/policy thay đổi. Không thêm yêu cầu xin duyệt sau từng gói kỹ thuật; sửa lỗi/kiểm chứng trong phạm vi đã được giao vẫn tiếp tục theo phụ thuộc.

<a id="open-decisions"></a>

### 4.3. Quyết định còn mở và nơi cần chốt

| Vấn đề | Bằng chứng/cơ sở cần có | Hạn quyết định |
| --- | --- | --- |
| Số người/giờ mỗi tuần, deadline/rubric | Thông tin người học/giảng viên | Phase 1/P01; trước khi cam kết lịch |
| Frontend Node/React/Vite trên Windows | Python/BPR CPU và lockfile đã kiểm chứng ở P01; frontend đã scaffold, typecheck sạch và người dùng đã chạy demo trên Windows (03/12/2026) | Phase 7/P12 |
| Catalog/evidence policy cho metadata/verdict/Practice | **Đã duyệt v1 ngày 25/10/2026** ([Architecture §7.5](ARCHITECTURE.md#evidence-policy-v1)); còn audit lại trên pilot và coverage theo cutoff | Audit tại Phase 2/G1, xác nhận lại Phase 3/G2 |
| Participant types ngoài hai loại train ứng viên, đội/ghost, alias/rejudge | Team và `SKIPPED` đã có quy tắc trong policy v1; đề xuất cuối giữ train cá nhân CONTESTANT/PRACTICE, loại explicit ghost; các loại khác giữ cho solved/first-AC, không đoán alias. Đã duyệt/khóa ngày 09/11 tại [G2](superpowers/plans/phases/phase03-dataset-and-protocol.md#g2-approved) | Phase 2–3/G1–G2; khóa trước Test |
| Giá trị/đơn vị/phạm vi dataset và cửa sổ của ngưỡng gate, quy mô/cohort và cutoffs | 08/11: đồng ý phương án kiểm chứng 1.000 users, cutoffs 01/05–01/07–01/09/2025, ngưỡng 0,95/100/200/1.000; đã duyệt bằng chứng/giới hạn và khóa chính thức ngày 09/11, xem [Phase 3](superpowers/plans/phases/phase03-dataset-and-protocol.md#g2-approved) | Phase 3/G2; không dùng nhãn Test |
| Estimator Proficiency, challenge band và cấu hình mô hình | Đã khóa theo từng bộ sau Validation. [Khóa bộ 1.000](../configs/protocols/cf1000-historical-v2/g3-test-lock.yaml) · [Khóa bộ 5.000](../configs/protocols/cf5000-historical-v2/g3-test-lock.yaml) | Đã chốt ở G3 |
| Nhóm warm/cold, fallback, seed, bootstrap và báo cáo giá trị thiếu | Đã khóa ở G3 và thực hiện trên Test. [Kết quả và tái lập](superpowers/plans/phases/phase06-test-and-analysis.md) | Đã kiểm chứng ở P10 |
| Kế hoạch chọn cấu hình trên Validation | Lưới tham số, cách chọn band, transform CF và phép so sánh chính được ghi tại [Architecture §11.6](ARCHITECTURE.md#validation-selection-plan). Quyết định cuối nằm trong khóa G3 của từng bộ. | Đã chốt ở G3 |
| Dùng contest rating tại cutoff để đối chiếu Proficiency | **Đã duyệt 11/11/2026, chỉ dùng cho phân tích** ([Architecture §11.6](ARCHITECTURE.md#validation-selection-plan)): thời điểm cập nhật rating coi là thời điểm khả dụng; rating không vào feature/scorer, dataset và as-of view đã khóa giữ nguyên. Còn mở: mức chênh lệch Spearman coi là không đáng kể | Phase 5/P09, khóa G3 |
| Practice-only có dùng rating history từ Contest hay không | Định nghĩa phạm vi kết luận và nguồn lực còn lại | Sau phần bắt buộc, chỉ khi duyệt thí nghiệm bổ sung |
| Data retention/chia sẻ và thông tin có thể xuất | Quy định nguồn, nhu cầu tái lập và phạm vi được phép | Phase 2 ghi nhận, chốt trước chia sẻ snapshot/bàn giao công khai |
| Venue, điều kiện tính điểm, tác giả và chi phí | Xác nhận giảng viên, yêu cầu venue đã kiểm tra | Theo dõi xuyên suốt; bắt đầu tuần 1, ưu tiên chốt tuần 2 |

Giá trị chưa chốt là công việc cần quyết định bằng đúng dữ liệu/quy trình, không phải placeholder được phép tự điền khi thực thi. Mọi thay đổi công thức Proficiency, mô hình, ground truth, evaluation protocol hoặc phạm vi bắt buộc phải được đề xuất/review riêng.

<a id="gate-recovery"></a>

### 4.4. Khi Gate chưa đạt và review ảnh hưởng lịch

- `PENDING`/`REVIEW_REQUIRED`, kể cả PASS mất hiệu lực: dừng run chính phụ thuộc. Chỉ tiếp tục fixture, phần độc lập và kiểm chứng/thu bổ sung có mục tiêu trong phạm vi/ngân sách đã duyệt.
- Không tự hạ ngưỡng, nới Practice Availability, đổi ground truth/cutoffs/cohort/protocol, chấp nhận leakage hoặc chuyển prospective. Thu thêm không làm Gate PASS; mở thực nghiệm chính cần Gate PASS còn hiệu lực và G2 đầy đủ.
- Review **ngay khi phát hiện blocker**; **cuối tuần 1** nếu G1/bước thu tiếp chưa rõ; **cuối tuần 2** nếu G2 chưa đủ để mở Phase 4; **khi hết ngân sách kiểm chứng**; **trước khi đổi lịch hoặc dùng tuần 7**. Không cam kết lại tuần 3–6 khi chưa review ảnh hưởng.
- Đưa ra review: snapshot/policy IDs, bằng chứng thiếu, mất candidates/labels/users, chi phí và phạm vi khắc phục, mốc review tiếp cùng tác động tới demo/báo cáo/paper. Không tự coi lịch đề xuất là đã duyệt.
- Chi tiết xử lý từng trạng thái và điều kiện mở lại được giữ tại [Phase 2 §6](superpowers/plans/phases/phase02-pilot-and-feasibility.md#gate-recovery-detail), áp dụng cho mọi Phase; thiết kế Gate theo Architecture §7.4 và lịch review §15.1. Lỗi sau khi xem Test phải ghi nhận/review theo protocol, không coi Test đã dùng để quyết định sửa là tập chưa sử dụng.

## 5. Rủi ro và nguyên tắc điều chỉnh

| Rủi ro | Hướng xử lý đã chốt |
| --- | --- |
| Không đủ bằng chứng temporal, coverage hoặc nhãn | Kiểm chứng nhỏ trước mở rộng; review nguồn/policy và lịch theo §4.4; không nới điều kiện để đủ mẫu |
| Thu thập chậm hoặc thiếu nguồn lực | Đo chi phí bằng phần phát triển; quyết định quy mô/cửa sổ qua G1/G2, không chọn bằng Test |
| BPR/stack gặp lỗi | Xử lý tương thích CPU, đo train/score theo lô; thay thuật toán cần review |
| Demo chiếm thời gian nghiên cứu | Giữ một luồng UI, hai endpoint và fixture sau P08; ưu tiên dữ liệu/evaluator trước trang trí |
| Hybrid không tăng metric hoặc proxy challenge thiếu giá trị độc lập | Giữ kết quả, phân tích trade-off/ablation/giới hạn; không tuning Test hoặc chỉ báo kết quả thuận lợi |
| Venue/điểm cộng chưa rõ hoặc không kịp | Xác nhận sớm, báo riêng trạng thái paper; đồ án hoàn thành không tự đồng nghĩa đã có điểm cộng |

Nếu thiếu thời gian, hoãn live sync/thí nghiệm bổ sung, giảm trang trí UI và budget tìm kiếm Validation công bằng trước khóa Test. Không cắt ba Baseline, Hybrid/bốn ablation, metrics, first AC/Practice, chống leakage hoặc tái lập. Nếu vẫn vượt nguồn lực, review lịch/phạm vi; không tự thay quyết định nghiên cứu.

**Bổ trợ random A — 21/11/2026:** người dùng chọn random holdout AC cá nhân Contest + Practice trên cf1000, tách khỏi temporal. Preparation và hai stage thực nghiệm đã complete, đủ16lượt scoring/sáu fit BPR; random Test có982user/31.244nhãn. [Recipe](../configs/experiments/cf1000/random-ac/cf1000-random-ac-v1/README.md), [bằng chứng P09 bổ trợ](superpowers/plans/phases/phase05-hybrid-and-ablation.md#random-a-completed). BPR ranking cao hơn Hybrid, Hybrid tăng challenge-band ratio; không tuning lại bằng random Test. Không hoàn thành G3 hoặc mở Test temporal.

## 6. Lịch sử tiến độ

<details>
<summary>Xem ghi chép các lượt triển khai và review trước đây</summary>

Những trạng thái bên dưới phản ánh thời điểm ghi nhận. Xem bảng task ở mục 1 để tra tiến độ hiện tại.

**Temporal v2 bộ 5.000.** Validation và Test đã hoàn tất tám cấu hình ở Top 10/20/50 theo khóa G3. [Báo cáo Test](../output/cf5000/temporal/test/cf5000-historical-v2-top50-v1/top-k-report.md) · [Bằng chứng Phase 6](superpowers/plans/phases/phase06-test-and-analysis.md#chuẩn-bị-test-temporal-v2-bộ-5000)

**Audit nguồn định danh và catalog đã hoàn tất trên Validation.** Cả 434 observations thiếu problem ID thuộc acmsguru. Trong 2.340 cặp ngoài catalog, 1.974 thuộc contest bắt đầu tại hoặc sau cutoff và 220 có submission trước cutoff. [Recipe](../configs/experiments/cf1000/temporal/cf1000-label-evidence-v1/README.md) · [Bằng chứng P09](superpowers/plans/phases/phase05-hybrid-and-ablation.md#label-evidence-audit).

**Audit temporal label funnel — tiếp nhận22/11/2026:** [recipe](../configs/experiments/cf1000/temporal/cf1000-label-funnel-v1/README.md) complete10phút21,65giây; first-AC Practice381user/7.594cặp còn255/4.239nhãn hợp lệ. Mất3.355cặp:2.092metadata,1.026history ambiguous,237not candidate; cold-item chỉ62nhãn. [Bằng chứng P09](superpowers/plans/phases/phase05-hybrid-and-ablation.md#temporal-label-funnel). Cần audit tiếp missing identity/catalog trước kết luận lỗi temporal; không tự nới policy, không train hoặc mở Test/G3.

**Baseline bổ trợ — 22/11/2026:** theo yêu cầu người dùng, thêm ItemKNN và implicit ALS cho cf1000 temporal/random, [recipe](../configs/experiments/cf1000/temporal/cf1000-itemknn-als-v1/README.md), [phạm vi/bằng chứng P09](superpowers/plans/phases/phase05-hybrid-and-ablation.md#cf1000-itemknn-als). Validation trước; chưa train dữ liệu thật hoặc có metrics mới, giữ bốn mô hình chính và G3/Test temporal. Ghi nhận phát triển sau khi đã xem random Test cf1000 cũ.

**Random5.000/Validation — tiếp nhận22/11/2026:** người dùng đã chạy [recipe](../configs/experiments/cf5000/random-ac/cf5000-random-ac-v1/README.md), prepare/Validation complete, đủ8lượt/3seed trong1giờ23phút35,47giây. Có4.856user/155.843nhãn; BPR Recall0,16952190/NDCG0,24962852, Hybrid0,14552980/0,21433046. [Bằng chứng P09](superpowers/plans/phases/phase05-hybrid-and-ablation.md#cf5000-random-validation). Giữ cấu hình random1.000/catalog lịch sử; chưa đánh giá random Test. Không tuyên bố hiệu ứng nhân quả từ việc tăng dataset; G3/Test temporal giữ trạng thái cũ.

**Audit catalog/metadata — 21/11/2026:** người dùng đã chạy [recipe audit](../configs/experiments/cf1000/temporal/cf1000-catalog-audit-v1/README.md), complete sau11phút20,25giây; regression51fixture pass/review độc lập đạt trước bàn giao. Giữ availability, nhãn Validation4.239→4.471, user có nhãn255→273; 29rating missing→known, 15bài đổi tags. [Bằng chứng P09 bổ trợ](superpowers/plans/phases/phase05-hybrid-and-ablation.md#catalog-metadata-audit). Không train/đo ranking mới, không mở Test temporal hoặc thay protocol chính. Chưa chứng minh catalog là nguyên nhân chính của điểm thấp.

**Bốn phương pháp/full metrics bộ 1.000 — tiếp nhận 21/11/2026:** đã train/score mới Popularity, Content, BPR và Hybrid (tám lượt, ba seed cho hai nhánh ngẫu nhiên), báo Precision/Recall/NDCG/Hit Rate/MRR/Band Ratio/Gap cho Solved và Attempted. [Bằng chứng Phase 4](superpowers/plans/phases/phase04-profiles-and-baselines.md#1-mục-tiêu-và-điều-kiện-bắt-đầu), [report](../output/cf1000/temporal/validation/runs/cf1000-four-methods-full-v1/report.md). Mean Solved Hybrid có NDCG/MRR/Hit Rate/Band Ratio cao hơn BPR nhưng Recall thấp hơn; chưa có CI/bootstrap để kết luận chắc chắn hoặc khóa G3/Test. Giữ cấu hình đại diện, không grid hoặc đổi protocol.

**Hiện tại:** P01 và pilot 50 users đã có bằng chứng kỹ thuật; G1 cho phép thu tiếp có điều kiện. Bộ **1.000 users/685.948 submission IDs** đã kiểm tra/normalize và audit phát triển. Ngày 08/11, người dùng đồng ý [phương án kiểm chứng G2](superpowers/plans/phases/phase03-dataset-and-protocol.md#g2-verification): cutoffs 01/05–01/07–01/09/2025, ngưỡng 0,95/100/200/1.000. As-of/candidates tại hai cutoff và nhãn Validation tháng 5–6 đã có: **4.239 nhãn/255 users**, coverage ≈97,23%/97,45%, tối thiểu 7.317/7.346 candidates/user; đạt các ngưỡng định lượng đề xuất. Ngày 09/11 đã nhóm source/tests/configs/data và triển khai `freeze-data` cùng consumer guards/Validation runner bằng fixtures: **183 tests pass**. Dữ liệu hiện hành giữ nguyên; dữ liệu lịch sử lưu lossless và export/code trùng đã gỡ khỏi materialization có ZIP gốc. Ngày 09/11 người dùng phê duyệt G2 và các giới hạn: **Gate PASS**, protocol chính locked và dataset thật đã freeze tại `data/frozen/cf1000-historical-v1/`. `check-run-inputs` thành công; chưa mở nhãn Test hoặc crawl/resume 300. Phase 3 hoàn thành, Phase 4–8 chưa bắt đầu; xem [quyết định G2](superpowers/plans/phases/phase03-dataset-and-protocol.md#g2-approved). Ngày 10/11, sau bàn giao cho người tiếp nhận, manifest chuyển sang đường dẫn tương đối để repository chạy ở thư mục bất kỳ: **198 tests pass**, `check-run-inputs` 1.000 users; không đổi dữ liệu/protocol đã khóa ([bảo trì sau bàn giao](superpowers/plans/phases/phase03-dataset-and-protocol.md#post-handoff-paths)).

**Tiếp theo:** P09 (Hybrid, ablation, chọn tham số trên Validation). P07–P08 đã hiện thực và ba Baseline đã chạy Validation lần 1 với một cấu hình ứng viên ngày 13/11/2026, xem [Phase 4](superpowers/plans/phases/phase04-profiles-and-baselines.md#handoff-p08). Tích hợp consumers thật vào guarded Validation runner; Proficiency/band/config/analysis plan khóa tại G3 trước mở Test. Không crawl bổ sung hoặc chọn tham số bằng Test từ phê duyệt G2 này.

**Bổ sung Validation — 14/11/2026:** người dùng duyệt đánh giá thêm Attempted trên rankings train AC đã có, giữ Solved/protocol chính. Đã có 4.531 nhãn/267 user và đối chiếu với Solved trên user chung; báo cáo/kiểm chứng tại [Phase 5](superpowers/plans/phases/phase05-hybrid-and-ablation.md#5-trạng-thái-bàn-giao-và-bước-tiếp-theo). Không train lại, mở Test hoặc đánh dấu hoàn thành P09/G3.

**Chẩn đoán BPR — 14/11/2026:** người dùng đã chạy `p08-bpr-reproduction-v1` có lưu factors/full scores và rank nhãn Solved trên toàn bộ candidates; tái lập top 10 và metrics P08 khớp cả ba seed, factors hữu hạn. Khoảng 44% cặp nhãn nằm sau hạng 1.000; trung vị hạng nhãn 686–720. Bằng chứng và giới hạn tại [Phase 5](superpowers/plans/phases/phase05-hybrid-and-ablation.md#5-trạng-thái-bàn-giao-và-bước-tiếp-theo); chưa kết luận hội tụ/nguyên nhân dữ liệu, không hoàn thành P09/G3.

**Đối chiếu rank–support — 14/11/2026:** đã ghép các JSON audit sẵn có, không train/quét dataset. Bài ít tương tác thường xếp thấp, nhưng 61% lỗi sau hạng 1.000 vẫn ở item có ≥20 user AC; nhóm user ≥200 AC/item ≥100 user AC vẫn có 46–49% nhãn sau hạng 1.000. Phân tích mô tả bổ sung và giới hạn tại Phase 5; bước tiếp theo đề xuất là chọn cấu hình BPR theo lưới Validation đã khai báo, chưa tuning thêm hoặc hoàn thành P09/G3.

**P09 đang làm — 14/11/2026:** đã tiếp nhận grid 12 điểm × 3 seed, 33 lượt train mới/3 reuse trên bộ 1.000. Ứng viên CF được chọn là 128 factors/regularization 0,01/learning rate 0,05 (20 epochs), mean NDCG 0,05851203 so với mốc 0,05643929; cải thiện mô tả +3,67% trên Validation, chưa là bằng chứng Test. Báo cáo/provenance và giới hạn tại [Phase 5](superpowers/plans/phases/phase05-hybrid-and-ablation.md#5-trạng-thái-bàn-giao-và-bước-tiếp-theo). Estimator/band/Hybrid/ablation, analysis plan và khóa G3 vẫn còn lại.

**P09 Proficiency — 15/11/2026:** người dùng chạy xong 16 estimator, chưa mở nhãn Validation/Test. Đề xuất `q09-all-n5` để review trước stage band: rho 0,729274 trên 868 user chung, kém đỉnh 0,004381 trong epsilon 0,01 đã duyệt; phủ 951 user, P90 LOO hữu hạn 20. Bằng chứng, shortlist và trade-off tại [review estimator](superpowers/plans/phases/phase05-hybrid-and-ablation.md#proficiency-estimator-candidate). Chưa chạy curve/chọn band, Hybrid/ablation và G3 giữ đang làm.

**P09 band — 15/11/2026:** người dùng đã chọn q09-all-n5 và chạy xong curve Validation; proposal **[0,400]** theo nửa đỉnh macro không âm, peak có 951 user. CF cố định có mean Band Ratio 28,92%; dịch band ±100 thay thành 48,39%/16,62%, cần giữ giới hạn độ nhạy khi review. NDCG/Recall giữ nguyên, chưa chạy Hybrid hoặc mở Test. [Bằng chứng và proposal chờ review](superpowers/plans/phases/phase05-hybrid-and-ablation.md#proficiency-band-candidate); G3 chưa hoàn tất.

**P09 Hybrid chuẩn bị — 15/11/2026:** người dùng đã đồng ý q09-all-n5 + band [0,400]. Đã hiện thực/kiểm chứng scorer và runner hai stage full Hybrid → review transform → ablation, reuse factors ba seed. Regression 256 pass, thêm 22 Hybrid tests pass sau hoàn thiện provenance; [bằng chứng/lệnh chạy](superpowers/plans/phases/phase05-hybrid-and-ablation.md#hybrid-grid-preparation). Chưa chạy grid thật hoặc chọn weights/transform/tau; Test và G3 giữ nguyên trạng thái.

**P09 Hybrid kết quả — 15/11/2026:** grid thật complete 288 config/818 lượt, 18 phút 31 giây, không train mới BPR. Đề xuất min–max cho ablation, chưa duyệt transform/weights/tau cuối: điểm NDCG lớn nhất 0,06115786 có Topics weight0, Recall thấp hơn CF; điểm đủ ba thành phần 0,06065734/Band Ratio51,48%. [Trade-off, seed sensitivity và giới hạn](superpowers/plans/phases/phase05-hybrid-and-ablation.md#hybrid-transform-candidate); ablation/warm/fallback/bootstrap/G3 còn mở, chưa đọc Test.

**P09 ablation — 15/11/2026:** người dùng chọn min–max, run 35 config/103 lượt complete trong 6 phút 32 giây; 35 seed-report groups khớp các điểm/control trong grid trước. [Tổng hợp đủ sáu nhánh](superpowers/plans/phases/phase05-hybrid-and-ablation.md#validation-comparison-review): Topics chưa cải thiện trong grid; Difficulty có mean NDCG/Band Ratio cao hơn CF nhưng Recall thấp hơn, điểm Hybrid tối đa NDCG có beta0. Derived report giữ cả điểm có trọng số dương. Chưa chọn config/trade-off cuối; warm/fallback, sensitivity/analysis plan và G3 còn mở, Test chưa dùng.

**Báo cáo hai ground truth — yêu cầu 15/11/2026:** chuẩn bị evaluator-only cho **4 phương pháp chính / 8 lượt**, xuất Solved và Attempted trên cùng rankings train AC. Recipe bắt buộc chỉ định config IDs; ablation và grid tuning giữ riêng. Đã dọn output đánh giá rộng theo yêu cầu người dùng, giữ manifest lịch sử; chưa chạy recipe main-models mới. Kiểm chứng sau rút gọn: **48 tests pass**. [Phạm vi/bằng chứng](superpowers/plans/phases/phase05-hybrid-and-ablation.md#dual-ground-truth-report); Hybrid là điểm đại diện Validation, chưa khóa G3. Không đổi selection rule Solved hoặc mở Test.

**Mở rộng raw độc lập — người dùng đồng ý 14/11/2026:** mục tiêu 5.000 handle tổng cộng, bổ sung 4.000 qua 8 batch 500 với nguồn contest trước cutoff và loại known handles. Đã tiếp nhận đủ tám batch thu và normalize complete ngày 15/11: 5.792.505 observations mới, 1.386 observations thiếu problem ID; chưa audit/gộp hoặc duyệt G2 cho bộ mới. [Số đếm từng batch và giới hạn kiểm tra](superpowers/plans/phases/phase03-dataset-and-protocol.md#cf5000-normalization). Không sửa bộ 1.000/G2 cũ hoặc ghép dữ liệu mới vào grid đã chạy. Nguồn, trần thời gian/request, kiểm chứng và điều kiện review ở [Phase 3](superpowers/plans/phases/phase03-dataset-and-protocol.md#1-mục-tiêu-và-điều-kiện-bắt-đầu), [lệnh chạy](../configs/README.md#cf5000-expansion). Dataset mở rộng chưa có Gate PASS.

**G2 bộ 5.000 — phê duyệt 16/11/2026:** merge/hai views/Validation và consistency rebuild toàn bộ 5.000 users đã complete; Solved 1.312 users/24.602 cặp, Attempted 1.370 users/26.306 cặp, coverage Train 97,23%, min 7.239 candidates/user. Người dùng xác nhận “ok mình duyệt” sau review cuối. Protocol riêng `configs/protocols/cf5000-historical-v1/` locked/PASS, review records bound SHA đã tạo. Đã tiếp nhận freeze complete/PASS và ghim manifest thật trong Validation run config; `check-run-inputs` pass với 5.000 users, không nạp model/nhãn. [Bằng chứng và phần còn lại](superpowers/plans/phases/phase03-dataset-and-protocol.md#cf5000-temporal-validation): chuẩn bị recipe Train/Validation riêng; chưa train/evaluate bộ mới hoặc tự chuyển tham số bộ 1.000. Test vẫn sealed, G3 chưa hoàn tất.

**Phân tích cohort — tiếp nhận 18/11/2026:** [tách 1.000 gốc/4.000 bổ sung](../configs/experiments/cf5000/temporal/cf5000-cohort-analysis-v1/README.md) đã complete trên cùng kết quả Validation 5.000; all vẫn là kết quả chính. BPR Solved NDCG original=0,05499/expansion=0,04792/all=0,04929; nhóm gốc cũng thấp hơn run 1.000 trước đó (0,05851). Nhóm mới có NDCG thấp hơn nhưng Recall hơi cao hơn nhóm gốc, chưa thể quy điểm giảm cho chất lượng data. [Bằng chứng và giới hạn](superpowers/plans/phases/phase05-hybrid-and-ablation.md#cf5000-cohort-analysis); không train/rescore, thay cấu hình hoặc mở Test. Chẩn đoán support user/item/fallback là bước đề xuất tiếp theo.

**BPR bộ 5.000 — tiếp nhận 17/11/2026:** người dùng chạy xong [recipe fixed BPR](../configs/experiments/cf5000/temporal/cf5000-bpr-fixed-v1/README.md), đủ seeds 0/1/2, giữ 128/0,01/0,05/20 theo yêu cầu bỏ dò lại. Đã có factors/mappings và báo Solved/Attempted từng seed + mean/SD; [bằng chứng tại Phase 5](superpowers/plans/phases/phase05-hybrid-and-ablation.md). Theo yêu cầu gom output, kết quả hiện tại ở `output/cf5000/temporal/validation/runs/bpr-v1/`, baseline ở `output/cf5000/temporal/validation/runs/popularity-content-v1/`; manifests/recipes giữ nguyên checksum, đường cũ có alias. Chưa nối Hybrid fixed-run hoặc khóa G3/Test.

**Baseline bộ 5.000 — tiếp nhận 17/11/2026:** Popularity và Content đã chạy xong theo [recipe riêng](../configs/experiments/cf5000/temporal/cf5000-popularity-content-v1/README.md), dùng cấu hình ứng viên P08 và báo hai ground truth. [Bằng chứng kết quả](superpowers/plans/phases/phase04-profiles-and-baselines.md#training-inputs); BPR cũng đã hoàn tất theo dòng trên. Estimator/band/Hybrid và G3 còn mở, chưa dùng Test.

**Metric bổ sung được chốt 16/11/2026:** Precision@10 = hits/10 kể cả danh sách ngắn, macro cùng cohort có nhãn như Recall/NDCG, báo Solved/Attempted và sensitivity/user chung. [Phạm vi và kiểm chứng](superpowers/plans/phases/phase05-hybrid-and-ablation.md#precision-at10); không đổi NDCG làm tiêu chí chọn cấu hình, không suy có kết quả mới hoặc G2/G3 PASS từ bổ sung evaluator.

</details>
