# Architecture — Programming Exercise Recommendation System

- Phiên bản: **0.7 — ghi evidence policy v1 cho metadata, Practice Availability, verdict và team đã được duyệt**.
- Ngày cập nhật: 25/10/2026 cho thiết kế v0.7; các ghi chú triển khai/tiến độ cập nhật đến 10/11/2026 không đổi thiết kế mô hình, protocol hoặc metrics. Ngày 11/11/2026 bổ sung [mục 11.6](#validation-selection-plan): kế hoạch chọn cấu hình Validation khai báo trước, cụ thể hóa các quyết định mở, không đổi mô hình/protocol/metrics.
- Bổ sung được người dùng duyệt ngày 14/11/2026: [đánh giá Attempted trên rankings train AC](#attempted-supplement); nhánh Solved chính và protocol/dataset đã khóa giữ nguyên.
- Cơ sở yêu cầu: [PRD v0.5](PRD.md), kế thừa các quyết định nghiên cứu và các phần thiết kế đã được người dùng review.
- Phạm vi tài liệu: kiến trúc MVP và thiết kế thực nghiệm; chưa phải mã nguồn, kết quả pilot hay kế hoạch triển khai chi tiết.
- Khung nguồn lực: 6 tuần thực hiện, tuần 7 dự phòng; chưa xác nhận số thành viên và số giờ mỗi tuần.
- PRD là nguồn yêu cầu. Những lựa chọn kỹ thuật dưới đây là đề xuất để duyệt; tham số nghiên cứu chỉ được chọn bằng Train/Validation.

### Ghi chú thay đổi v0.7

- Người dùng duyệt ngày 25/10/2026 **evidence policy v1** (mục 7.5) dựa trên bằng chứng `p02-temporal-evidence-02`: metadata tại cutoff lấy từ snapshot Wayback trước cutoff; Practice Availability theo contest đã kết thúc và có mặt trong snapshot catalog; verdict hiện tại là giới hạn có phân tích độ nhạy; submission team không dùng train và first AC theo team là mơ hồ.
- Sửa các câu ở mục 7.3 và 8.3 mâu thuẫn với policy đã duyệt. Giữ nguyên Historical Temporal Split, ground truth, mô hình, metrics và MVP. Gate vẫn PENDING; policy được duyệt không phải Gate PASS.

### Ghi chú thay đổi v0.6 (lịch sử)

- Làm rõ đơn vị/phạm vi ngưỡng Gate cho pilot và dataset chính: G1 đề xuất từ bằng chứng pilot, G2 xác nhận điều kiện thực nghiệm chính; pilot không phải đạt quy mô dataset chính.
- Đồng bộ với [PLAN v0.9](PLAN.md): P09/G3 có đầu ra phân tích mục 11.4–11.5, P10 thực hiện báo cáo warm/fallback theo analysis plan đã khóa. Cập nhật tham chiếu/trạng thái; giữ nguyên công thức, mô hình, metrics, protocol và MVP.

### Ghi chú thay đổi v0.5 (lịch sử)

- Bổ sung phân tích Validation để kiểm chứng challenge band và độ ổn định của Quantile-based Proficiency, gồm độ nhạy tham số, lượng bằng chứng, độ phủ và giới hạn diễn giải proxy; khóa policy trước Test.
- Làm rõ warm-user/warm-item theo artifact huấn luyện, phân biệt với việc đủ bằng chứng Proficiency; bổ sung phân tích nhóm warm dùng chung và đường fallback để diễn giải ablation.
- Giữ nguyên công thức ứng viên, Baselines, Hybrid, metrics, Temporal Split, Gate và phạm vi MVP; chưa có kết quả thực nghiệm, không thêm mô hình hoặc tín hiệu scoring.

### Ghi chú thay đổi v0.4 (lịch sử)

- Làm rõ phần phải dừng, phần kiểm chứng được tiếp tục, ngân sách/mốc review của từng vòng và điều kiện mở lại khi Gate chưa đạt hoặc PASS mất hiệu lực.
- Phân biệt G1/Pilot Review với G2/Main Dataset/Protocol Review và đồng bộ mốc review ảnh hưởng lịch với [PLAN v0.5](PLAN.md), gồm kiểm tra temporal nhỏ sau Smoke Test. Không đổi stack, mô hình, metrics, Proficiency hoặc protocol đã thống nhất.

### Ghi chú thay đổi v0.3 (lịch sử)

- Theo quyết định người dùng, frontend demo chuyển sang React + Vite; đề xuất FastAPI làm lớp HTTP mỏng gọi shared recommendation service của backend Python.
- Model/dataset vẫn nạp từ PreparedDemoBundle. Demo đã build chạy trên máy cục bộ, không cần Internet hoặc Codeforces API; live sync vẫn là mở rộng.
- Cập nhật sơ đồ, hợp đồng API, cách phục vụ frontend build, trạng thái lỗi và tài liệu tham khảo. Không đổi mô hình, User Proficiency, metrics, Candidate Coverage hoặc Feasibility Gate; chưa viết code/cài dependency.

### Ghi chú thay đổi v0.2 (lịch sử)

- Đồng bộ MVP offline với PRD v0.3: model/dataset chuẩn bị trước, handle có dữ liệu và fallback được phân biệt; xác minh/live synchronization handle mới là mở rộng, không là điều kiện nghiệm thu.
- Bổ sung Candidate Coverage tại mục 7.3: catalog tại cutoff, bằng chứng Practice, nguyên nhân loại, mẫu số và giới hạn tái dựng; khảo sát nguồn chính thức để cải thiện độ phủ mà không dùng thông tin tương lai.
- Bổ sung Feasibility Gate tại mục 7.4: kiểm tra metadata/verdict/Practice, tác động lên ứng viên và nhãn; chốt tiêu chí bằng pilot và review, không tự đổi protocol hoặc chấp nhận leakage.
- Giữ nguyên Contest + Practice, Baseline, Difficulty-aware Hybrid, Ablation Study, Quantile-based Proficiency, EDA và bộ metrics đã thống nhất. Chưa có kết quả pilot hoặc thực nghiệm.

## 1. Mục tiêu và các ràng buộc xuyên suốt

Hệ thống đề xuất tối đa 10 bài Codeforces chưa được người dùng giải thành công, cân bằng **Solvability** và **Appropriate Challenge**. Dữ liệu đầu vào gồm User Proficiency, Topic Preferences, Skill Profiles, Problem Difficulty và Historical Interactions.

Các nguyên tắc không thay đổi:

1. Thu thập cả Contest và Practice; giữ raw submissions và `participantType`.
2. Mô hình chính dùng Contest + Practice, chỉ với thông tin khả dụng trước mốc dự đoán.
3. Kiểm tra Accepted đầu tiên trên mọi loại submission. Ground truth chính chỉ nhận Accepted đầu tiên thuộc Practice trong tương lai.
4. Ứng viên phải đã có thể Practice tại mốc dự đoán và chưa Accepted trước mốc đó. Không dùng kết quả tương lai để lọc ứng viên.
5. Giữ Popularity-based, Content-based, BPR-MF và Difficulty-aware Hybrid; không mặc định Hybrid tốt hơn.
6. Tách dữ liệu nhãn tương lai khỏi dữ liệu huấn luyện/hồ sơ. Không dùng Test để chọn năng lực, challenge band, trọng số hoặc ngưỡng.
7. Ranking Quality, Difficulty Suitability, Predicted Solvability và Actual Learning Improvement là bốn khái niệm khác nhau. MVP không chứng minh tiến bộ học tập bằng đánh giá offline.

## 2. Kiểu kiến trúc và stack đề xuất

### 2.1. So sánh lựa chọn

| Lựa chọn | Điểm phù hợp | Chi phí/giới hạn |
| --- | --- | --- |
| **React + Vite, API Python cục bộ, backend modular monolith** | Giao diện theo quyết định người dùng; API dùng chung logic với pipeline/evaluation và nạp bundle chuẩn bị trước | Cần hợp đồng JSON và đóng gói frontend build; một backend cục bộ, không thêm hạ tầng phân tán |
| React + Vite chỉ đọc kết quả JSON đã tính sẵn | Giao diện có thể hiển thị kết quả cố định | Không chọn vì muốn dùng lại scoring Python và xếp hạng theo bộ lọc mà không phải tính sẵn mọi tổ hợp |
| Notebook làm toàn bộ hệ thống | Thuận tiện khám phá dữ liệu ban đầu | Dễ lệch logic giữa thí nghiệm và demo, khó quản lý trạng thái và tái lập |

Chọn frontend React + Vite theo yêu cầu người dùng; đề xuất FastAPI nối frontend với backend Python ở phương án đầu. Backend giữ các module/domain logic trong một ứng dụng, frontend nằm cùng repository. Notebook chỉ phục vụ khám phá, không chứa bản sao riêng của logic tạo nhãn, ứng viên hoặc metric.

### 2.2. Công nghệ

| Thành phần | Đề xuất | Vai trò và giới hạn |
| --- | --- | --- |
| Ngôn ngữ | Python; TypeScript cho frontend | Python cho pipeline/mô hình/API, TypeScript mô tả request/result phía React; khóa môi trường Python/Node và dependency trước triển khai |
| HTTP collector | HTTPX, client đồng bộ | Collector gọi Codeforces API theo batch để chuẩn bị dataset, qua một đầu mối có rate limit, retry và checkpoint; không gọi Codeforces trong luồng demo MVP |
| Raw storage | JSON nén + manifest | Giữ phản hồi gốc và nguồn gốc từng lần thu thập |
| Dữ liệu xử lý | Parquet; DuckDB cho truy vấn | Join theo thời gian, thống kê và tạo bộ dữ liệu trên máy cục bộ |
| Tính toán | NumPy, SciPy sparse | Ma trận tương tác thưa, vector và tính điểm theo lô |
| BPR-MF | `implicit.cpu.bpr.BayesianPersonalizedRanking` qua adapter | Tái sử dụng một backend BPR; cần xác minh cài đặt/chạy trên môi trường Windows trong pilot |
| Cấu hình | YAML; manifest JSON | Phiên bản hóa protocol, estimator, scorer và experiment |
| Frontend demo | React + Vite (TypeScript) | Nhập/chọn handle, gửi bộ lọc, hiển thị kết quả/fallback từ API cục bộ; không tải model/raw dataset hoặc gọi Codeforces |
| API demo | FastAPI, backend Python cục bộ | Lớp HTTP mỏng, validate JSON và gọi shared candidate/ranking service; nạp bundle read-only, không huấn luyện/crawl trong request |
| Frontend build | Node.js và công cụ Vite đã khóa | Dùng để phát triển/build trước demo; static assets đã build được phục vụ cùng backend, không phụ thuộc Vite dev server lúc trình bày |
| Kiểm tra | pytest cho domain/API; kiểm tra frontend và luồng tích hợp | Kiểm chứng quy tắc dữ liệu/thời gian, JSON contract và kết quả UI khi triển khai; không tạo backend scoring thứ hai bằng TypeScript |

P01 đã kiểm chứng môi trường Python/BPR CPU trên Windows bằng dữ liệu tổng hợp và khóa dependency trong `uv.lock`; phiên bản, lệnh và giới hạn xem [README](../README.md) và PLAN/P01. Frontend/Node chưa được kiểm chứng; vẫn cần kiểm tra stack khi triển khai phần tương ứng. Không tự thay BPR bằng thuật toán khác nếu backend gặp vấn đề.

Không cần GPU, Redis, hàng đợi phân tán, microservices hoặc dịch vụ cloud để đáp ứng MVP. Các module là ranh giới trong cùng codebase, không phải dịch vụ triển khai riêng.

React/Vite được tham chiếu theo [hướng dẫn React](https://react.dev/learn/build-a-react-app-from-scratch) và [Vite Guide](https://vite.dev/guide/); API Python theo [FastAPI](https://fastapi.tiangolo.com/tutorial/first-steps/). Không chốt version hoặc giả định môi trường đã cài được trước khi kiểm tra; không yêu cầu SSR, framework full-stack hoặc state-management library riêng cho demo một luồng này.

### 2.3. Thành phần bắt buộc của MVP và phần mở rộng

| Hạng mục | Phạm vi | Điều kiện hoàn thành/giới hạn |
| --- | --- | --- |
| Thu thập và offline pipeline | **MVP bắt buộc** | Collector chạy batch trước demo; giữ Contest + Practice, raw data, provenance, checkpoint và quality report |
| Historical Temporal Split và tạo nhãn/ứng viên | **MVP bắt buộc** | Tái dựng theo cutoff, temporal audit, Candidate Coverage và Feasibility Gate đạt; kiểm tra Accepted mọi loại submission và ground truth Practice theo PRD/A-07 |
| Baseline và Hybrid | **MVP bắt buộc** | Popularity-based, Content-based, BPR-MF, Difficulty-aware Hybrid và bốn biến thể ablation đã thống nhất |
| Evaluation và Reproducibility | **MVP bắt buộc** | Metrics ranking/challenge, trade-off, seeds, per-user outputs và manifests; không dùng Test để chọn tham số |
| Demo từ model/dataset chuẩn bị trước | **MVP bắt buộc** | React + Vite gọi API Python cục bộ, nạp bundle hợp lệ và xếp hạng bằng shared service; frontend build/API hoạt động khi không có Internet |
| Fallback và trạng thái thiếu dữ liệu | **MVP bắt buộc** | Phân biệt hồ sơ ít lịch sử, chưa có embedding và handle ngoài dataset; hiển thị giới hạn, không giả lập lịch sử đã giải |
| Live synchronization cho handle mới/cập nhật lịch sử | **Mở rộng** | Dùng lại collector và profile service qua hook nội bộ; không là điều kiện chạy demo hoặc nghiệm thu MVP |
| Practice-only so với Contest + Practice | **Thực nghiệm bổ sung** | Chỉ thực hiện khi còn nguồn lực và đã chốt định nghĩa nguồn lịch sử |
| Prospective Evaluation | **Phương án nghiên cứu thay thế/bổ sung** | Chỉ cân nhắc theo kết quả pilot và A-07; không là bước chờ dữ liệu mặc định của MVP |

Offline pipeline vẫn cần Internet khi thu thập dữ liệu Codeforces. Demo sau khi chuẩn bị xong không phụ thuộc Codeforces API/Internet, nhưng React cần gọi API Python qua HTTP cục bộ để xếp hạng trên bundle. Không bắt buộc lưu sẵn mọi danh sách top 10. Live sync, coordinator và trạng thái chờ theo yêu cầu chỉ được triển khai nếu chọn phần mở rộng.

## 3. Sơ đồ thành phần

```mermaid
flowchart TD
    CF[Codeforces public API] --> COL[Collector: rate limit, checkpoint]
    COL --> RAW[Raw responses + provenance]
    RAW --> NORM[Normalize + quality checks]
    NORM --> VERS[Versioned Parquet snapshots]
    VERS --> VIEW[As-of views + candidate policy]
    VIEW --> FEAT[Profiles + train interactions]
    FEAT --> TRAIN[Baseline / Hybrid training]
    TRAIN --> BUNDLE[Model bundle + manifests]
    VERS -->|History through label window| LABEL[Future Practice label builder]
    VIEW -->|Candidates at cutoff| LABEL
    BUNDLE --> RANK[Shared ranking service]
    VIEW --> RANK
    RANK --> EVAL[Evaluator: ranking + challenge]
    LABEL --> EVAL
    EVAL --> OUT[Run artifacts + reports]
    BUNDLE --> PACK[Prepared demo bundle]
    VIEW --> PACK
    PACK --> API[Local FastAPI adapter]
    API --> RANK
    DEMO[React and Vite frontend] -->|HTTP localhost| API
    API -. Extension only .-> SYNC[Live sync hook - extension]
    SYNC -. Reuse collector .-> COL
```

`Label builder` chỉ xuất dữ liệu cho evaluator; trainer, profile builder và ranking service không nhận đường dẫn/đối tượng nhãn tương lai. Dùng chung candidate policy và ranking service giữa offline và demo để giảm khác biệt hành vi.

Các cạnh liền là luồng MVP; cạnh nét đứt chỉ phần mở rộng live sync. Backend nạp PreparedDemoBundle với model và dữ liệu as-of cần thiết; trình duyệt chỉ nhận JSON cần cho giao diện, không nhận nhãn tương lai hoặc raw dataset. MVP không khởi tạo live sync hook; HTTP cục bộ không đồng nghĩa đồng bộ trực tiếp Codeforces.

## 4. Ranh giới module và hợp đồng dữ liệu

<a id="source-layout"></a>

**Bố trí source hiện tại — 22/11/2026:** package Python được nhóm theo trách nhiệm; runner nằm trong `experiments/` theo temporal, random AC, selection và analysis. CLI chính vẫn là `python -m pers.cli`; dùng đường dẫn module mới, các wrapper cũ đã được gỡ theo yêu cầu dọn gọn source. Đây là thay đổi đường dẫn/import, không thay mô hình, protocol, công thức hoặc dữ liệu. Tra cây thư mục và entry point tại [chỉ mục source](../src/pers/README.md).

| Package/file hiện có | Nội dung |
| --- | --- |
| `src/pers/core/` | `contracts.py`, `config.py`, `paths.py`, `provenance.py`: domain contracts, UTC, protocol readiness, đường dẫn, checksum và môi trường; guarded dispatch nằm trong `experiments/execution.py` |
| `src/pers/data/` | `ingestion.py`, `datasets.py`, `temporal.py`, `freeze.py`, `run_inputs.py`: raw collection, normalization, views tại cutoff, khóa metadata và feature-only inputs sau review |
| `src/pers/profiles.py` | Quantile Proficiency, skills theo tag, topic preferences và bằng chứng; chỉ nhận `AsOfDataset` (P07a) |
| `src/pers/models/` | `base.py` (`Scorer`, `ModelBundle`), Popularity, Content, BPR và Hybrid; ItemKNN/ALS bổ trợ. Không import `evaluation` hoặc runner; Hybrid dùng hằng số top-k từ contracts |
| `src/pers/recommendation/` | `candidates.py`: candidates dùng chung, không import nhánh nhãn tương lai; `service.py`: xếp hạng/fallback dùng chung cho mọi scorer (P08a) |
| `src/pers/evaluation/` | Labels, relevance, metrics, EDA/review và evaluator-only inputs; `validation_preparation.py` dựng candidates/nhãn Validation, chuyển từ `data/` |
| `src/pers/experiments/` | `execution.py`: guarded Validation dispatch; `common.py`: report helpers; `temporal/`: runner và dual evaluation; `random_ac/`: preparation/runner bổ trợ; `selection/`: BPR/Hybrid; `analysis/`: diagnostics, Proficiency/band, cohorts và catalog audit |
| `src/pers/cli.py`, `src/pers/environment.py` | Điều phối lệnh (gồm `validate`) và kiểm tra môi trường |
| `tests/core/`, `tests/data/`, `tests/evaluation/`, `tests/integration/` | Kiểm chứng domain theo nhóm; CLI và luồng candidate–label thuộc integration |
| `tests/conftest.py` | Fixtures tổng hợp dùng chung; test không import fixture từ file test khác |

Các package `__init__.py` không tự import module con; đặc biệt import candidates không tải label builder. Package `experiments` không export lại runner; import trực tiếp module cần dùng. Bundle/API demo và frontend chưa triển khai vẫn là kế hoạch, không tạo file rỗng để lấp cấu trúc. Runner mới ghim source theo vị trí thực tế; source cũ khác checksum cần review trước khi reuse, không sửa manifest cũ để hợp thức hóa việc di chuyển.

**Consumer guards P06 đã triển khai:** `load_validation_features` chỉ trả `ValidationFeatures` gồm as-of Train/cohort/versions, không trả đường dẫn nhãn, normalized history hoặc view tại cutoff Test. `execute_validation` kiểm tra protocol/reviews/frozen metadata trước callback, materialize ranking rồi mới nạp nhãn qua `evaluation.run_inputs` và gọi evaluator. CLI `check-run-inputs` chỉ kiểm tra nhánh feature. Config Validation từ chối Test stage/fields; Test phải chờ G3/P10. Đây là ranh giới input/orchestration, không phải filesystem sandbox. P07/P08 đã tích hợp các consumers thật vào hợp đồng này (13/11/2026) qua `experiments.py` mà không sửa các guard hay config đã ghim; lần chạy Validation đầu tiên của ba Baseline xem [Phase 4](superpowers/plans/phases/phase04-profiles-and-baselines.md#handoff-p08). Bằng chứng và gói G2 cuối tại [Phase 3](superpowers/plans/phases/phase03-dataset-and-protocol.md#consumer-guards); dataset thật đã freeze sau G2, Gate PASS; xem quyết định tại mục tiến độ cuối tài liệu.

Source/config/tests trước di chuyển được giữ nguyên bytes cùng manifest tại `artifacts/maintenance/source-layout-before-v1/`, khớp source checksums G2 hiện có. Gói bàn giao `pers-g2-d98ce36-v1` không chép `artifacts/maintenance/` và `artifacts/archive/`; các bằng chứng này nằm ở máy công bố gốc. Các báo cáo cũ giữ đường dẫn/hash tại thời điểm công bố; không sửa chúng theo layout mới. Khi đối chiếu source cũ, tra bản snapshot này thay vì đòi checkout hiện tại có cùng đường dẫn. Các file Phase tham chiếu vị trí code/test hiện hành; lệnh và source paths trong bằng chứng lịch sử được hiểu theo layout tại thời điểm chạy.

**P06 bước 1 — 09/11:** `freeze-data` khóa metadata/tham chiếu bằng recipe có checksum và review Gate/G2 gắn đúng protocol/inputs. Output mới công bố manifest cuối, tách as-of features, nhãn Validation và phạm vi Test chưa mở; không tự phê duyệt hoặc sửa nguồn. Hợp đồng chi tiết tại [Phase 3 — freeze-data](superpowers/plans/phases/phase03-dataset-and-protocol.md#freeze-data). Triển khai đã kiểm chứng bằng fixtures; sau đó consumer guards bước 2 đã triển khai, G2 được duyệt và dataset thật đã freeze ngày 09/11/2026.

| Module | Nhận | Trả về | Trách nhiệm chính |
| --- | --- | --- | --- |
| `ingestion` | Endpoint, tham số, checkpoint từ batch run | Raw response, crawl manifest | Rate limit toàn cục, phân trang, retry, giữ bản gốc; không bắt buộc được gọi từ demo |
| `datasets` | Raw manifests, normalization policy | Snapshot, quality report | Chuẩn hóa khóa, ánh xạ user, giữ phiên bản verdict/metadata |
| `temporal` | Snapshot, cutoff, availability policy | `AsOfDataset`, temporal audit | Chỉ cấp dữ liệu khả dụng tại cutoff; chặn nguồn thời gian không đủ bằng chứng, báo coverage và cung cấp bằng chứng cho gate; không tự chọn protocol thay thế |
| `labels` | Lịch sử mọi loại submission, cửa sổ tương lai, candidate IDs | Ground truth + exclusion report | Xác định Accepted đầu tiên rồi mới chọn Practice; không xây feature |
| `profiles` | `AsOfDataset`, estimator config | `UserProfile`, estimator artifact | Năng lực, preferences, skills, mức bằng chứng và trạng thái thiếu |
| `candidates` | `AsOfDataset`, user, bộ lọc | Candidate IDs + exclusion reasons | Bài có thể Practice, chưa Accepted, cùng chính sách cho mọi mô hình |
| `models` | Train interactions, profiles, metadata, config | Scorer artifacts | Ba Baseline, Hybrid và các biến thể ablation |
| `recommendation` | Request, model bundle, as-of context | Recommendation result | Kiểm tra tính tương thích, xếp hạng, fallback, giải thích |
| `evaluation` | Ranked lists, ground truth, reference estimator | Per-user metrics, aggregates, uncertainty | NDCG/Recall, Difficulty Gap, Challenge-Band Ratio và trade-off |
| `experiments` | Experiment config, snapshot IDs, seeds | Run manifest + artifacts | Điều phối tuần tự, quản lý ngân sách Validation, khóa cấu hình trước Test |
| `src/pers/demo/` (`bundle`, `runtime`, `api`) | Config đóng gói; PreparedDemoBundle, JSON request | Bundle bất biến; JSON result/error và metadata hiển thị | `bundle` đóng gói/kiểm tra, `runtime` xếp hạng bằng `recommendation`, `api` là adapter FastAPI validate request và nạp bundle; không chứa bản sao logic scoring hoặc gọi Codeforces trong MVP |
| `demo` | Metadata/result JSON từ API cục bộ, handle, bộ lọc | React UI state và request | Frontend React + Vite quản lý form, loading, empty/error/fallback và hiển thị kết quả; không trực tiếp đọc file model/dataset |

Một scorer nhận cùng danh sách candidate IDs và trả điểm cho từng ID cùng cờ khả dụng/nguồn fallback. Scorer không được tự tạo ground truth hoặc loại bài bằng lịch sử tương lai.

Live sync là adapter mở rộng gọi lại `ingestion`, `datasets` và `profiles` trong cùng codebase; module MVP không phụ thuộc adapter này. Chưa cần tiến trình worker hoặc dịch vụ điều phối riêng cho demo.

Các đối tượng chung cần có:

- **AsOfDataset:** snapshot ID, cutoff UTC, policy versions, các view chỉ chứa dữ liệu hợp lệ; không có nhãn tương lai.
- **UserProfile:** user ID, cutoff, global proficiency, skills theo tag, topic preferences, evidence counts, missing flags, estimator version và nguồn dữ liệu.
- **ModelBundle:** model ID, training cutoff, snapshot/split IDs, scorer configs, estimator/normalizer artifacts, mapping IDs, environment và checksums.
- **PreparedDemoBundle:** model bundle ID, dataset snapshot ID/cutoff, metadata, profiles/history và danh sách handle đã chuẩn bị; manifest kiểm tra mappings và policy tương thích. Có thể tham chiếu các artifact cục bộ đã đóng gói thay vì sao chép toàn bộ dataset nghiên cứu.
- **RecommendationRequest:** handle/user ID, `k` từ 1 đến 10, topic/rating filters, model bundle ID và context thời gian.
- **RecommendationResult:** status, result mode (`personalized`, `generic_fallback` hoặc `unavailable_offline`), tối đa `k` items, component scores, reason codes, số ứng viên, số kết quả, data/model timestamps và fallback flags.

Các hợp đồng domain ở trên được giữ nội bộ Python; FastAPI ánh xạ một phần sang JSON cho React. Demo không hiển thị toàn bộ manifest hoặc thông tin huấn luyện nếu không giúp người dùng chọn bài.

### 4.1. Hợp đồng API tối thiểu cho demo

| Endpoint | Input | Output/hành vi |
| --- | --- | --- |
| `GET /api/demo` | Không nhận đường dẫn file hoặc cutoff tùy ý | Bundle ID, danh sách bối cảnh (`context`: `temporal`, `random_ac`; mốc dữ liệu, model khả dụng, `default_model`), mẫu ẩn danh theo bối cảnh (`sample_id`, nhãn, nhóm lịch sử) và lựa chọn tags/rating có thể hiển thị. Trả lỗi dịch vụ nếu bundle chưa sẵn sàng; không trả raw submissions, nhãn đánh giá hoặc handle thật của user mẫu |
| `POST /api/recommendations` | `context`, `model` (`hybrid`, `bpr`, `time_bpr`, `als`, `time_als`, `content`, `popularity`; `time_*` chỉ có ở context có factor tương ứng, nếu không là 422), `handle` hoặc `sample_id` (gửi cả hai là 422; không gửi cái nào thì xin danh sách chung), `k` từ 1 đến 10, topic/rating filters | `RecommendationResult` ở dạng JSON: result mode, tối đa `k` items với dữ liệu hiển thị/lý do và `band_position` (`below`, `within`, `above` hoặc `null`), cutoff/model timestamps, fallback flags, `proficiency_estimate` và `challenge_band` (`{low, high}` là biên của gap = rating − năng lực) của user hoặc `null`. Kèm `profile`: bản tóm tắt hồ sơ tại cutoff chỉ để hiển thị (năng lực toàn cục, số bài AC/đã thử/đã thử chưa AC, `skills` theo tag có cờ `sufficient`, `topic_preferences` kèm `topic_other_share`, phân bố rating bài AC, tham số estimator, cờ thiếu bằng chứng), `null` với danh sách chung và handle ngoài dataset; không chứa user ID và không tính lại điểm. Mỗi item có thêm `breakdown` (hoặc `null` với danh sách chung và model `popularity`): `model` (`hybrid`, `cf` hoặc `content`), `score` và `components` (`cf`, `topics`, `difficulty`) gồm `value`, `weight` cấu hình, `applied_weight` sau khi chia lại cho các thành phần có dữ liệu và `contribution`; tổng `contribution` bằng `score` của Hybrid. ALS/BPR và hai bản time-aware chỉ có thành phần `cf` ở điểm thô, không chuẩn hóa. Backend tính lại bằng chính các hàm của model trên cùng danh sách ứng viên, không đổi thứ hạng. Handle ngoài dataset đi theo policy `unavailable_offline`/`generic_fallback`, không gọi API Codeforces |

Backend nạp một bundle và phục vụ cả hai bối cảnh; client chỉ chọn `context`/`model` trong tập đã công bố. Chi tiết hợp đồng và lý do thiết kế: [thiết kế demo](superpowers/specs/2026-12-03-demo-design.md) §5.3. Backend validate kiểu dữ liệu và khoảng giá trị; frontend không được tự truyền file path/cutoff để truy cập snapshot hoặc nhãn khác. Sai request trả HTTP 422; thiếu/bundle không tương thích trả 503 và thông báo có cấu trúc. Handle ngoài dataset là trạng thái domain của response hợp lệ, không dùng HTTP 404 để khẳng định tài khoản Codeforces không tồn tại.

React dùng cùng schema trường với API, chỉ hiển thị kết quả của request mới nhất để tránh bộ lọc hiện tại bị ghi đè bởi response cũ. API và offline evaluator gọi cùng `recommendation`/candidate policy; không triển khai lại BPR/Hybrid trên frontend. Hai endpoint này đủ cho MVP, chưa thêm route train, upload dataset hoặc live sync.

## 5. Lưu trữ, định danh và provenance

### 5.1. Ba lớp dữ liệu

1. **Raw:** phản hồi API bất biến theo từng request; giữ cả bản ghi ngoài phạm vi mô hình.
2. **Processed:** Parquet có schema/version, tạo lại được từ raw và policy; gồm lịch sử nhiều phiên bản khi dữ liệu thay đổi.
3. **Artifacts:** dữ liệu chia thời gian, mô hình, estimator, danh sách xếp hạng và metrics theo từng run; không ghi đè một run đã hoàn tất.

Sơ đồ thư mục tổng thể; demo (`src/pers/demo/`, `frontend/`) đã triển khai ở Phase 7, `artifacts/demo/` chứa bundle cục bộ ngoài Git:

```text
configs/                 # protocol chính; datasets/g2/templates và archive lịch sử
src/pers/                # các module Python ở mục 4, gồm demo (`src/pers/demo/`)
frontend/                # React + Vite (TypeScript), cùng repository
tests/                   # kiểm chứng dữ liệu, scoring, evaluation, demo
data/raw/                # response gốc + manifest theo crawl
data/raw/                # raw handoff 1.000 và các batch mở rộng, giữ provenance
data/processed/          # Parquet theo snapshot
data/splits/             # views/IDs theo cutoff; labels tách riêng
data/archive/            # bản ZIP lossless và mapping khôi phục layout lịch sử
configs/path-relocations.json # mapping đường dẫn raw lịch sử sang vị trí vật lý hiện tại
artifacts/models/        # bundle bất biến
artifacts/runs/          # kết quả hiện hành và nguồn metadata đã ghim đường dẫn
artifacts/reviews/       # gói review G2 và audit intake dữ liệu
artifacts/maintenance/   # source snapshots, kiểm chứng triển khai và các đợt tổ chức file
artifacts/archive/       # bằng chứng lịch sử lưu lossless, có chỉ mục khôi phục
artifacts/demo/          # gói model/dataset mẫu để demo không cần Internet
docs/                    # PRD và architecture
```

Không đưa raw data, khóa ánh xạ handle hoặc artifact lớn vào Git theo mặc định. Git quản lý mã nguồn/cấu hình; manifest ghi checksum để truy vết dữ liệu bên ngoài Git.

**Bố trí hiện hành 09/11:** raw handoff 1.000 users, snapshot normalize và hai views G2 giữ đường dẫn/bytes cũ. Các run raw/processed/splits lịch sử được lưu lossless trong `data/archive/legacy-pre-g2-v1.zip`, có checksum từng member và chỉ mục khôi phục; manifests cũ không bị viết lại. 22 YAML gốc giữ nguyên bytes tại vị trí mới theo `configs/archive/relocations.json`; riêng recipe EDA thao tác mới đổi đường dẫn protocol và output ID, chưa chạy. `core.paths.config_root` hỗ trợ mọi thư mục con `configs/` tính path từ gốc repository; CLI từ chối chạy config thuộc `configs/archive/` để tránh vô tình tạo lại run cũ. Xem [configs](../configs/README.md) và [data](../data/README.md) trước tái lập; không suy Gate PASS từ việc dọn layout.

Artifacts được tổ chức thành `runs`, `reviews`, `maintenance`, `archive` theo [chỉ mục artifacts](../artifacts/README.md). Năm gói đang cấp dữ liệu/kết quả hiện hành giữ vị trí; review/source snapshots chỉ đổi prefix; 2.354 files lịch sử lưu lossless và bảy Parquet inspection trùng từng giữ trong ZIP nguồn. Ngày 15/11/2026 người dùng xác nhận xóa ZIP và export lịch sử, nên không còn nguồn khôi phục bảy file đó; raw/snapshots hiện hành vẫn giữ. `artifacts/relocations.json` ghi mapping, không tự sửa hoặc redirect manifests đã công bố. Kiểm tra sau di chuyển xác nhận toàn bộ 7.173 tham chiếu/checksum dữ liệu hiện hành không đổi; không sửa source/config hoặc mở nhãn Test trong đợt này.

<a id="portable-paths"></a>

**Đường dẫn trong manifest — 10/11/2026:** publication mới ghi đường dẫn POSIX tương đối với gốc repository (`data/...`, `configs/...`, `.` cho gốc); chỉ đường dẫn nằm ngoài gốc mới ghi tuyệt đối. Writer và reader cùng tính gốc qua `core.paths.config_root`, nên config chạy pipeline phải nằm dưới `configs/`. Manifest đã công bố trước đó vẫn giữ nguyên bytes với đường dẫn tuyệt đối của máy tạo ra chúng; khi đọc, `core.paths.rebase_recorded` quy phần nằm dưới `source_context.reference_root` đã ghi về gốc checkout hiện tại. Thay đổi này chỉ nới vị trí thư mục; nội dung vẫn ràng buộc bằng checksum, review records và thứ tự nạp nhãn sau ranking như trước. Các bước lịch sử (normalize/as-of/P04/pilot/freeze) chạy lại trên manifest cũ ở thư mục khác vẫn có thể bị chặn; luồng Validation chính đã hỗ trợ.

### 5.2. Các tập dữ liệu logic

| Tập dữ liệu | Khóa và nhóm trường chính | Ghi chú |
| --- | --- | --- |
| `crawl_responses` | crawl/request ID, endpoint, params, received time, status, checksum, raw path | Lưu response thành công/lỗi và nguồn gốc; không ghi thông tin xác thực vào log |
| `user_aliases` | internal user ID, handle, observed time, nguồn xác minh alias | Không gộp hai handle chỉ bằng suy đoán tên gần giống |
| `submission_versions` | submission ID + observed time; user/members, problem ID, event time, verdict, participant type, team flag | Giữ snapshot verdict; `author.participantType` được giữ cả ở raw và trường chuẩn hóa |
| `problem_versions` | problem ID + observed time; name, tags, rating, source | `(contestId, index)` cho bài contest thường; giữ null khi thiếu, không tự gán rating |
| `contest_versions` | contest ID + observed time; thông tin lịch/phase và nguồn | Dùng làm bằng chứng hỗ trợ; không tự coi lịch kết thúc là thời điểm Practice chính xác |
| `practice_availability` | problem ID, confirmed available time, evidence type/reference, observed time, status | Phân biệt bằng chứng quan sát với thời điểm ước lượng; unknown không đủ điều kiện strict evaluation |
| `rating_changes` | user ID, contest ID, rating update time, old/new rating, observed time | View theo cutoff chỉ dùng bản ghi đã khả dụng |
| `first_acceptance` | user–problem, first submission ID/time/type, evidence status, cutoff/window ID | Chỉ mục suy ra theo context; không dùng một bảng “first AC toàn bộ tương lai” làm feature |
| `profile_snapshots` | user ID, cutoff, estimator version, proficiency, preferences, skills, evidence | Không ghi đè profile của mốc quá khứ bằng lịch sử mới |

Khóa submission giúp khử trùng sự kiện; khóa phiên bản giữ thay đổi qua nhiều lần crawl. Nếu submission có nhiều thành viên, giữ association với từng thành viên và cờ team; quy tắc dùng cho học năng lực cá nhân tách khỏi việc giữ bằng chứng đã Accepted.

API cung cấp metadata bài, các trường submission và loại hoạt động trong đối tượng tác giả; các trường này không tự tạo thành lịch sử đầy đủ về lúc metadata/verdict được công bố. Cần kiểm chứng provenance theo thiết kế, không suy ra thời điểm khả dụng chỉ từ thời điểm tạo submission. [Codeforces return objects](https://codeforces.com/apiHelp/objects).

### 5.3. Quyền ghi và công bố snapshot

Một pipeline process sở hữu quyền ghi working database và checkpoint. DuckDB chỉ phục vụ truy vấn/xử lý cục bộ; demo đọc Parquet/model bundles đã công bố, không mở working database để ghi đồng thời. Lựa chọn này phù hợp với giới hạn concurrency của DuckDB. [DuckDB concurrency](https://duckdb.org/docs/lts/connect/concurrency).

Ghi output vào vùng staging theo run ID, kiểm tra checksum/schema rồi công bố manifest hoàn tất; consumer chỉ đọc run đã hoàn tất. Trong MVP, collector và việc chuẩn bị bundle chạy batch ngoài luồng UI; API Python chỉ đọc artifact đã công bố. Nếu triển khai live sync mở rộng, gộp yêu cầu trùng handle qua hook/coordinator nội bộ; không để mỗi request/browser session tạo collector riêng hoặc thêm hàng đợi/dịch vụ phân tán.

## 6. Thu thập batch và quản lý trạng thái pipeline

### 6.1. Endpoint và nhiệm vụ

- `problemset.problems`: danh mục metadata, lưu snapshot.
- `user.status`: phân trang toàn bộ lịch sử thu thập được, không lọc Contest tại ingestion.
- `user.rating`: rating history.
- `user.ratedList` hoặc `contest.ratingChanges`: tập handle ban đầu.
- `contest.list`: thông tin contest phục vụ kiểm tra thời gian và phạm vi bài.
- `user.info`: kiểm tra handle khi cần; không dùng current rating/maxRating để lấp vào lịch sử quá khứ.

Collector không tải source code hoặc toàn văn đề. Các endpoint và khả năng phân trang được tham chiếu từ [Codeforces API methods](https://codeforces.com/apiHelp/methods).

### 6.2. Trạng thái và khả năng tiếp tục

Trạng thái batch run MVP: `running`, `complete`, `partial`, `failed`; pipeline chạy tuần tự với checkpoint, không yêu cầu job scheduler. `complete` nghĩa là hoàn tất phạm vi crawl đã định và kiểm tra phân trang; không có nghĩa chứng minh dữ liệu nền tảng chưa từng thiếu hoặc bị xóa. Trạng thái `queued` và tiến trình đồng bộ theo yêu cầu chỉ thuộc live sync mở rộng.

Một rate limiter dùng chung cho toàn bộ request, giãn cách tối thiểu 2 giây theo tài liệu API hiện tại; retry cũng đi qua limiter. Xử lý cả HTTP/network error và JSON `status = FAILED`, retry có backoff hữu hạn; handle không hợp lệ không retry vô hạn. [Codeforces API introduction](https://codeforces.com/apiHelp).

Lưu request params, số trang, ID biên, số bản ghi và lỗi cuối. Sau gián đoạn, tiếp tục với phần chồng lặp và khử trùng theo ID. Vì submissions mới có thể làm dịch offset phân trang, không đánh dấu hoàn tất chỉ vì đã đến một offset cũ; cần quét đối chiếu biên/đầu trang và ghi cảnh báo nếu phát hiện khoảng trống.

Theo PLAN, bắt đầu bằng Smoke Test thu thập khoảng 10–20 người dùng, kiểm tra temporal feasibility trên mẫu nhỏ ngay sau đó trước khi tăng lên pilot 50–100 người dùng. Pilot kiểm tra tiếp độ ổn định phân trang/đầy đủ lịch sử và evidence tại cutoff; không suy đủ dữ liệu hoặc Gate PASS từ HTTP 200. Nếu có trở ngại chặn protocol, áp dụng đường xử lý mục 7.4 và review ảnh hưởng lịch ở mục 15.1 trước khi tăng quy mô ngoài phạm vi đã duyệt.

### 6.3. Data Governance

Raw responses và ánh xạ handle ở vùng dữ liệu hạn chế truy cập cục bộ; bản xuất nghiên cứu ưu tiên internal user IDs. Không thu thêm dữ liệu cá nhân ngoài nhu cầu; không coi dữ liệu công khai là tự động được tái phân phối. Thời hạn lưu, phạm vi chia sẻ và điều kiện nguồn cần xác nhận trước khi chia sẻ dataset.

Mỗi snapshot có normalization policy, số bản ghi theo loại hoạt động, số bản ghi thiếu/không dùng, checksum và crawl manifest. Việc loại khỏi thí nghiệm không làm mất bản ghi raw.

### 6.4. EDA bắt buộc trong Pilot Data Collection cho User Proficiency

Mục tiêu EDA là kiểm tra lượng bằng chứng và giới hạn của Quantile-based Proficiency trước khi chốt tham số, không mặc định estimator đúng hoặc thay công thức dựa trên trực giác. Dùng cohort pilot và phần lịch sử được phép khảo sát thuộc Train/Validation; thống kê tại cutoff phải tuân thủ as-of policy. Không dùng kết quả mô hình hoặc tương tác Test để lựa chọn estimator, ngưỡng đủ bằng chứng hay challenge band.

**Đơn vị đếm và mẫu số:** với một người dùng `u`, cutoff `t` và phạm vi lịch sử hợp lệ đã ghi nhận, định nghĩa:

- `A(u,t)`: tập **bài khác nhau đã thử**, có ít nhất một submission hợp lệ trước cutoff; mỗi bài chỉ đếm một lần theo problem ID.
- `C(u,t)`: tập bài thuộc `A(u,t)` có ít nhất một Accepted đã khả dụng trước cutoff; Accepted lặp không tăng số bài, và `C(u,t)` là tập con của `A(u,t)`.
- `S(u,t)`: số submissions hợp lệ sau khử trùng ID trước cutoff; nhiều submissions cho cùng bài vẫn được đếm riêng ở đại lượng này.
- `n(u,i,t)`: số submissions của cặp user–problem trước cutoff. Số submissions trung bình mỗi bài của người dùng là `S(u,t) / |A(u,t)|` khi đã thử ít nhất một bài.
- **Problem-level acceptance rate:** `|C(u,t)| / |A(u,t)|`. Đây là tỷ lệ số bài Accepted trên tổng số bài đã thử, không phải tỷ lệ số submission Accepted trên `S(u,t)`. Không có bài đã thử thì tỷ lệ là N/A, không tự gán bằng 0.

Các đại lượng trên là thống kê mô tả theo phạm vi hoạt động/cutoff; không thay định nghĩa ground truth Accepted đầu tiên thuộc Practice trong tương lai. Số submissions trung bình mặc định gồm mọi submissions hợp lệ trong phạm vi, kể cả lượt nộp lặp sau Accepted; không tự diễn giải nó là số lần cần để giải thành công.

| Nhóm EDA | Phân tích phải có trong pilot | Điều cần kiểm tra/ghi rõ |
| --- | --- | --- |
| Lượng bài theo người dùng | Phân bố số bài đã thử và số bài Accepted; báo cả người dùng không có bài thử/Accepted | Phân biệt số bài khác nhau với số submissions; báo số người và các tóm tắt phân bố, không chỉ trung bình |
| Số submissions cho mỗi bài | Phân bố `n(u,i,t)` và trung bình mỗi bài theo người dùng | Nếu tổng hợp toàn pilot, phân biệt trung bình trên các cặp user–problem với trung bình của các giá trị theo user; ghi rõ trọng số và mẫu số |
| Tỷ lệ Accepted theo bài | Phân bố `count(C(u,t)) / count(A(u,t))` theo người dùng | Không thay bằng submission-level acceptance rate; nếu trình bày cả hai phải đặt tên/mẫu số riêng; tỷ lệ tổng số bài và macro-average theo user không mặc nhiên bằng nhau |
| Problem Rating và Tags | Phân tích bài đã thử, bài Accepted, số submissions mỗi bài và tỷ lệ Accepted theo các nhóm rating/tags | Dùng metadata hợp lệ theo cutoff; tách thiếu rating/tags. Bài nhiều tags có thể thuộc nhiều nhóm, phải ghi cách đếm và không cộng các nhóm thành tổng bài duy nhất |
| Participant Type | Phân tích riêng Contest/Practice và tập kết hợp, gồm lượng tương tác, rating/tags và tỷ lệ Accepted theo bài | Áp mapping đã công bố; `CONTESTANT`/`PRACTICE` là phạm vi ứng viên hiện tại, loại khác/đội chưa ánh xạ được phải báo riêng. Một bài xuất hiện ở hai loại chỉ đếm một lần trong tập kết hợp, không cộng cơ học hai nhóm |
| Mật độ và chất lượng lịch sử | Số bài/sự kiện theo thời gian, độ dài/khoảng trống lịch sử, bản ghi trùng/thiếu, phân trang chưa hoàn tất, metadata/verdict thiếu bằng chứng thời gian | Phân biệt lịch sử thực sự thưa với lỗi thu thập hoặc nguồn không xác minh được; số bản ghi quan sát không chứng minh đã có toàn bộ lịch sử |
| Bằng chứng để ước lượng năng lực | Số và tỷ lệ user không có Accepted, quá ít bài Accepted có rating hợp lệ, lịch sử không đầy đủ hoặc không đủ bằng chứng theo tag/cửa sổ | Báo số bài Accepted dùng được cho estimator sau kiểm tra rating/provenance; tách lý do thiếu và số user duy nhất bị ảnh hưởng, không cộng trùng các lý do chồng lặp |

Báo độ phủ của estimator theo các ngưỡng bằng chứng ứng viên trên Train/Validation; chưa tự chốt một ngưỡng số bài tối thiểu khi chưa có dữ liệu. Thống kê phân tầng phải ghi cách chọn cohort, cutoff, mapping loại hoạt động, quy tắc khử trùng và số mẫu bị loại. Đối chiếu raw/processed để phát hiện mất dữ liệu, đồng thời giữ nguyên ràng buộc thời gian khi tạo thống kê phục vụ chọn estimator.

Đầu ra pilot dự kiến là bảng/phân bố EDA, coverage và quality report trong artifacts của pipeline đã thiết kế; hiện chưa có số liệu hoặc kết luận thực nghiệm. Attempts và problem-level acceptance rate trong mục này **chỉ phục vụ EDA**, chưa trở thành feature, trọng số hoặc thành phần điểm mới trong Proficiency/Hybrid. Mọi thay đổi estimator sau EDA cần được đề xuất và review riêng; không tự thay Baseline, Hybrid, Temporal Split hoặc protocol Evaluation.

## 7. Ngữ nghĩa thời gian và phòng tránh leakage

### 7.1. Ba mốc thời gian khác nhau

- **Event time:** lúc submission/rating event diễn ra theo nguồn.
- **Observed time:** lúc collector nhận và lưu một phiên bản dữ liệu.
- **Available time:** lúc có đủ bằng chứng thông tin đã khả dụng để hệ thống sử dụng. Nếu không có bằng chứng lịch sử, chỉ có thể dùng mốc quan sát làm giới hạn bảo thủ; không tự lùi mốc về event time.

Tất cả mốc lưu bằng UTC. View tại `t` chỉ cấp sự kiện trước `t`, phiên bản feature đã khả dụng trước `t` và chính sách cutoff tương ứng. Nhãn được xây ở nhánh khác từ cửa sổ tương lai. Cùng một raw snapshot có thể chứa cả hai phần, nhưng hợp đồng dữ liệu không cho trainer tự đọc toàn bộ snapshot.

Đối với verdict thay đổi/rejudge, giữ các phiên bản quan sát được; không sửa ngược hồ sơ quá khứ bằng verdict mới. Khi thiếu bằng chứng về verdict tại mốc quá khứ, đánh dấu uncertainty và áp dụng quy tắc loại đã khóa; không tuyên bố biết chính xác lịch sử mà API không cung cấp.

### 7.2. Historical Temporal Split và khả năng tái dựng dữ liệu quá khứ

Ưu tiên **Historical Temporal Split**: sử dụng lịch sử Codeforces đã thu thập để chia Train/Validation/Test theo các mốc thời gian chung trong quá khứ. Tái dựng đầu vào tại từng cutoff, dùng các tương tác xảy ra sau cutoff trong lịch sử làm nhãn Validation/Test; không cần mặc định chờ dữ liệu mới phát sinh để thực hiện đánh giá chính.

Trình tự đề xuất: thu thập lịch sử → pilot kiểm tra khả năng tái dựng, Candidate Coverage và temporal audit → review tiêu chí/kết quả Feasibility Gate ở mục 7.4 → khi gate đạt mới cố định cohort, cutoffs và policy cho thực nghiệm chính → tạo Train/Validation → chọn và khóa cấu hình → đánh giá Test từ phần lịch sử giữ lại. Test vẫn là dữ liệu chưa dùng để chọn mô hình, dù đã được thu thập trong cùng snapshot.

Trong pilot, kiểm tra và ghi nhận:

- Khả năng khôi phục lịch sử tương tác, rating người dùng, Accepted đầu tiên và loại hoạt động tại các mốc quá khứ; mức độ thiếu dữ liệu và ảnh hưởng của verdict/rejudge.
- Nguồn và khả năng tái dựng rating/tags bài tập, cùng bằng chứng bài đã có thể Practice trước mỗi cutoff. Phân biệt thông tin có bằng chứng lịch sử với thông tin chỉ có trong snapshot hiện tại.
- Nguy cơ leakage từ metadata cập nhật muộn, thống kê toàn bộ lịch sử, cách chọn cohort và việc dùng nhãn tương lai; xác định dữ liệu cần loại hoặc xử lý theo policy cố định trước thực nghiệm chính.
- Số người/bài/nhãn hợp lệ sau các kiểm tra, giả định tái dựng và những giới hạn phải công bố. Không điều chỉnh protocol hoặc tham số theo kết quả mô hình trên Test.

Thời điểm crawl không thay thế thời điểm thông tin đã khả dụng trong quá khứ. Một snapshot hiện tại không tự chứng minh rating/tags/verdict của nó đúng ở mọi cutoff; phải lưu nguồn bằng chứng, uncertainty và cách xử lý. Không dùng thông tin biết là thuộc tương lai để huấn luyện/xây hồ sơ, và không tuyên bố đã loại bỏ leakage khi khả năng tái dựng còn chưa được kiểm chứng.

**Prospective Evaluation chỉ là phương án thay thế hoặc bổ sung nếu cần**, chẳng hạn khi pilot cho thấy một phần dữ liệu quá khứ không thể tái dựng đáng tin cậy. Chỉ thực hiện sau khi đề xuất đã được review/phê duyệt, với lịch quan sát, nguồn lực và phạm vi so sánh riêng. Không tự chuyển protocol khi gate chưa đạt hoặc chấp nhận leakage để giữ lịch; không trộn kết quả hai protocol mà không phân biệt.

### 7.3. Bằng chứng bài đã mở Practice

`practice_availability` hỗ trợ ba trạng thái: confirmed, unknown, excluded. Một lượt Practice công khai đã quan sát trước `t` có thể là bằng chứng bài đã luyện được chậm nhất ở mốc quan sát đó; đây là mốc bảo thủ, không phải thời điểm mở Practice chính xác.

Với Historical Temporal Split, pilot có thể kiểm tra bản ghi Practice lịch sử có event time trước `t` như một nguồn bằng chứng tái dựng, kể cả khi bản ghi được crawl sau `t`. Chỉ sử dụng theo policy đã xác minh độ tin cậy của timestamp, loại hoạt động và phạm vi truy cập; giữ nguyên observed time thực tế, không giả lập rằng hệ thống đã crawl ở quá khứ.

Kết hợp bằng chứng này với trạng thái/phạm vi contest và dữ liệu danh mục trước cutoff. Policy đã duyệt cho việc kết hợp nằm ở mục 7.5: contest kết thúc trước `t` **và** bài có mặt trong snapshot catalog trước `t`; contest start/end đơn lẻ, không kèm snapshot catalog, vẫn không đủ. Không dùng một lượt Practice xảy ra sau `t` để đưa bài vào ứng viên tại `t`. Chỉ bài confirmed và không có bằng chứng hạn chế tại cutoff mới vào strict evaluation; công bố số bài bị mất vì quy tắc bảo thủ.

#### Candidate Coverage bắt buộc trong pilot

Tại mỗi cutoff `t` được khảo sát, cố định phạm vi catalog và nguồn tái dựng, rồi báo các tập/số đếm sau. Mỗi bài chỉ đếm một lần; không dùng lịch sử Accepted hoặc bộ lọc riêng của từng user để thu hẹp mẫu số catalog.

| Tập/số đếm | Định nghĩa |
| --- | --- |
| `Catalog(t)` / `N_catalog(t)` | Tập/số bài thuộc catalog trong phạm vi đã chốt tại `t`, trước lọc Practice Availability, metadata đủ dùng, Accepted của user và bộ lọc UI. Không mặc định danh mục crawl hiện tại chính là catalog quá khứ |
| `PracticeConfirmed(t)` / `N_practice_confirmed(t)` | Bài trong `Catalog(t)` có bằng chứng đã mở Practice trước cutoff theo policy mục 7.5; không chỉ dựa vào thời điểm công bố hoặc kết thúc contest |
| `PracticeUnknown(t)` / `N_practice_unknown(t)` | Bài trong `Catalog(t)` chưa có đủ bằng chứng Practice trước cutoff; không đưa vào strict candidates |
| `PracticeExcluded(t)` / `N_practice_excluded(t)` | Bài trong `Catalog(t)` có bằng chứng không đáp ứng điều kiện Practice tại cutoff, chẳng hạn chưa mở hoặc có hạn chế truy cập |
| `GlobalCandidates(t)` / `N_global_candidates(t)` | Phần của `PracticeConfirmed(t)` còn lại sau các điều kiện chung của bộ đánh giá chính, gồm metadata/rating cần thiết có nguồn thời gian hợp lệ; chưa loại bài đã giải theo từng user |

**Công thức:** `CandidateCoverage(t) = N_global_candidates(t) / N_catalog(t)`, có thể báo thêm dưới dạng phần trăm. Nếu `N_catalog(t) = 0` hoặc chưa xác định được mẫu số đáng tin cậy thì báo N/A cùng nguyên nhân, không gán 0/100% hoặc chỉ chia cho số bài đã xác minh Practice.

Candidate Coverage là chỉ số chất lượng/độ phủ dữ liệu cho pilot, không thay metrics đánh giá khuyến nghị đã thống nhất. Báo riêng `N_practice_confirmed`, `N_practice_unknown`, `N_practice_excluded` để thấy mất bao phủ do bằng chứng Practice, và số bài tiếp tục bị loại vì metadata/rating để thấy mất bao phủ ở các bước sau. Khi các trạng thái đã được phân loại đầy đủ, ba nhóm Practice phải phân hoạch `Catalog(t)`; số ứng viên cuối không được lớn hơn số bài confirmed.

Báo số bài bị loại theo từng nguyên nhân, ví dụ thiếu bằng chứng Practice, xác nhận chưa mở/bị hạn chế, thiếu rating hoặc metadata bắt buộc không xác minh được tại cutoff. Quy định thứ tự gán một nguyên nhân chính để tổng số bài bị loại bằng `N_catalog(t) − N_global_candidates(t)`; nếu báo nhiều nguyên nhân cùng lúc phải ghi rõ các nhóm có thể chồng lặp, không cộng chúng như các bài khác nhau. Báo thêm phân bố số ứng viên mỗi user sau lọc Accepted và số nhãn Practice bị mất để phục vụ gate, không thay mẫu số Candidate Coverage bằng số ứng viên từng user.

Trường hợp chưa xác minh được một bài đã thuộc catalog tại cutoff hay chưa phải được báo riêng là **catalog membership chưa rõ**, cùng số lượng và phạm vi nguồn khảo sát. Không âm thầm bỏ nhóm này để làm đẹp độ phủ. Nếu chỉ tái dựng được một phần catalog, ghi rõ mẫu số/coverage chỉ có điều kiện trên phần đó, không gọi là độ phủ toàn bộ Codeforces; việc dùng phạm vi giới hạn cho thực nghiệm chính phải được review trong gate. Không tự thu hẹp catalog sau khi nhìn kết quả Test.

Pilot phải đánh giá khả năng cải thiện độ phủ bằng **nguồn chính thức** trong phạm vi API/quyền truy cập cho phép: khảo sát thêm lịch sử từ `user.status`/`contest.status` để tìm bằng chứng Practice có event time trước cutoff; đối chiếu thông tin contest và các snapshot chính thức có mốc thời gian phù hợp nếu có. So sánh số bài được xác minh thêm trên cùng catalog/cutoff và ghi chi phí thu thập. Bản ghi crawl sau cutoff chỉ được dùng tái dựng khi provenance và ngữ nghĩa thời gian đã được xác minh; rating/tags/verdict hiện tại không tự trở thành phiên bản lịch sử, và một lượt Practice sau cutoff không phải bằng chứng cho trước cutoff. Thêm nguồn dữ liệu không được làm nới Practice Availability; thiếu bằng chứng vẫn giữ unknown/excluded theo policy.

### 7.4. Feasibility Gate cho Historical Temporal Split

Gate là bước đánh giá khả thi của dữ liệu/protocol, bắt đầu trong pilot và xác nhận lại trên dataset chính tại G2, không phải mô hình hoặc dịch vụ mới. Hiện chưa có dữ liệu/kết quả để kết luận gate đã đạt. Dùng giai đoạn thăm dò/Train–Validation và temporal audit để chốt điều kiện; không dùng kết quả mô hình hoặc nhãn Test để điều chỉnh ngưỡng, cutoff hay cách chọn cohort.

**Cập nhật 08/11/2026:** người dùng đồng ý đưa bộ 1.000 users và phương án cutoffs/ngưỡng vào kiểm chứng G2: `coverage_min=0.95`, `candidates_per_user_min=100`, `users_min=200`, `practice_labels_min=1000`. Coverage áp tại cả hai cutoff trên toàn catalog snapshot; số candidates kiểm tra theo user, không âm thầm lọc người không đạt; số users có nhãn và cặp dương kiểm tra trên Validation. Đây là ngưỡng vận hành đề xuất, không là chuẩn khoa học hoặc bảo đảm power thống kê. Giá trị và phạm vi tại `configs/protocols/cf1000-historical-v1/development/protocol.yaml`, bằng chứng/quyết định tại [Phase 3 — kiểm chứng G2](superpowers/plans/phases/phase03-dataset-and-protocol.md#g2-verification). Chưa phải Gate PASS hoặc protocol chính đã khóa; không dùng nhãn Test để xác nhận/chỉnh ngưỡng trước G3.

#### Bằng chứng và tác động phải báo cáo

- Khả năng tái dựng rating/tags/metadata cần thiết tại từng cutoff, cùng nguồn, event/available/observed time và mức chưa xác minh. Không lấy metadata ở ngày crawl gán cho quá khứ nếu không có cơ sở phù hợp.
- Verdict đã khả dụng, các trường hợp rejudge/thiếu lịch sử và Accepted đầu tiên trên mọi loại submission; báo số tương tác/bài Accepted còn đủ bằng chứng để huấn luyện và xây hồ sơ.
- Practice Availability và Candidate Coverage tại các cutoff theo mục 7.3, gồm catalog membership chưa rõ, nguyên nhân loại và ảnh hưởng lên ứng viên từng user.
- Tác động lên nhãn: số sự kiện Practice Accepted quan sát được, số đủ bằng chứng là Accepted đầu tiên, số còn thuộc ứng viên hợp lệ và số user còn ít nhất một nhãn. Báo số mất ở từng bước do metadata, verdict/lịch sử hoặc Practice Availability; không gọi toàn bộ sự kiện Accepted quan sát được là ground truth hợp lệ.
- Lượng mẫu còn lại và thiên lệch sau lọc theo nhóm người dùng/rating/tags/hoạt động; giả định tái dựng, giới hạn nguồn và tác động lên việc diễn giải các metric. Phân biệt mất mẫu do thiếu bằng chứng với việc thật sự không có tương tác.

#### Tiêu chí quyết định

| Nhóm điều kiện | Điều kiện tiếp tục Historical Temporal Split |
| --- | --- |
| Nguồn thời gian | Mọi feature/candidate/nhãn được giữ đáp ứng policy thời gian đã review; trường không xác minh được được xử lý/loại rõ ràng, không dùng mặc định snapshot hiện tại cho quá khứ |
| Lịch sử và ground truth | Kiểm tra Accepted mọi loại và attribution đủ bằng chứng theo protocol; không tự đổi ground truth Practice hoặc biến trường hợp không rõ thành nhãn dương |
| Catalog và độ phủ | Mẫu số catalog, phạm vi tái dựng và nhóm membership chưa rõ được công bố/review; Candidate Coverage tại các cutoff dùng chung đạt ngưỡng đã chốt, không tăng coverage bằng cách bỏ điều kiện Practice |
| Lượng ứng viên/nhãn | Số ứng viên mỗi user, số user và nhãn Practice hợp lệ đủ cho so sánh theo các ngưỡng đã chốt; tác động mất mẫu được review, không quyết định bằng metric Test |
| Tái lập và phê duyệt | Có audit/coverage report, snapshot và policy versions, quy tắc loại, ngưỡng, giới hạn và quyết định review; cùng bộ dữ liệu/điều kiện cho mọi Baseline và Hybrid |

Các ngưỡng định lượng cần chốt gồm `coverage_min` cho Candidate Coverage tại từng cutoff, `candidates_per_user_min` cho điều kiện user đủ ứng viên, `users_min` và `practice_labels_min` cho quy mô đánh giá hợp lệ. Mỗi ngưỡng phải ghi rõ giá trị, đơn vị, cách áp dụng, phạm vi dataset/cohort/cửa sổ và tỷ lệ user bị loại. Nếu có tiêu chí đủ bằng chứng riêng cho pilot, ghi tách phạm vi đó với yêu cầu dataset chính; không dùng một giá trị thiếu context cho cả hai.

G1 dùng bằng chứng pilot để đề xuất/review ngưỡng và quyết định bước thu thập tiếp; **pilot 50–100 user không mặc định phải đạt quy mô user/nhãn của dataset chính**. G2 kiểm tra dataset chính theo ngưỡng và phạm vi đã duyệt trước thực nghiệm chính, không suy PASS từ pilot. Quy mô nhãn dùng để chốt Gate được kiểm tra trên cửa sổ phát triển; nhãn Test chỉ được audit theo quy tắc đã khóa sau G3 tại P10, không dùng để điều chỉnh ngưỡng/cohort/cutoffs. Nếu audit Test không đạt, đưa phần liên quan về REVIEW_REQUIRED thay vì sửa protocol theo Test.

Giá trị ngưỡng phải dựa trên pilot/phần phát triển và được review/phê duyệt **trước thực nghiệm chính**, không tự đặt số hoặc suy từ NDCG/Recall trên Test. Không mặc định mỗi user phải có đúng 10 ứng viên; FR-02 vẫn cho phép trả ít hơn 10 bài. Ngưỡng chưa được chốt hoặc phạm vi catalog chưa được review thì gate chưa đạt.

Trạng thái gate và hành động:

- **PENDING:** thiếu audit, ngưỡng hoặc quyết định review. Chưa chạy thực nghiệm chính hoặc tuyên bố protocol đã khả thi; chỉ tiếp tục kiểm chứng/thu bổ sung có mục tiêu trong phạm vi đã duyệt, với giới hạn nguồn lực và mốc review rõ ràng.
- **PASS:** bằng chứng đáp ứng các điều kiện trên, các ngưỡng đã được review đều đạt và phạm vi/giới hạn đã được chấp thuận. Tiếp tục Historical Temporal Split với cohort/cutoffs/policy được khóa; PASS không đồng nghĩa đã chứng minh không còn mọi nguồn thiên lệch hoặc leakage ngoài khả năng kiểm chứng.
- **REVIEW_REQUIRED:** có điều kiện không đạt, nguy cơ dùng dữ liệu tương lai chưa giải quyết hoặc mẫu còn lại không đủ. Dừng phần thực nghiệm chính bị ảnh hưởng và báo nguyên nhân; có thể tiếp tục kiểm chứng/thu thập bằng chứng từ nguồn chính thức trong phạm vi pilot và policy đã duyệt. Nếu cần thay phạm vi/cửa sổ, policy của thực nghiệm chính hoặc dùng protocol thay thế, phải đề xuất để người dùng review/phê duyệt trước; không tự chuyển sang Prospective Evaluation hoặc chấp nhận leakage để vượt gate.

Ghi trạng thái, bằng chứng và quyết định trong artifacts/manifest hiện có. Sau khi khóa protocol, nếu audit tiếp theo phát hiện vi phạm thì quay lại review phần bị ảnh hưởng; không sửa Test theo kết quả đã xem hoặc tiếp tục báo như thể gate vẫn đạt. Gate/pilot và các số đếm ở đây là yêu cầu dự kiến, chưa phải kết quả đã đo.

#### Đường xử lý khi Gate chưa đạt hoặc mất hiệu lực

1. **Khoanh phạm vi bị chặn:** PENDING hoặc REVIEW_REQUIRED không được khởi chạy/tiếp tục huấn luyện, so sánh và đánh giá chính phụ thuộc vào dữ liệu/policy đó. Nếu PASS cũ bị audit phát hiện vi phạm, đưa phần liên quan về REVIEW_REQUIRED, giữ nguyên run/snapshot cũ và ghi kết quả bị ảnh hưởng; không sửa ngược Test đã xem.
2. **Phân loại nguyên nhân:** thiếu audit/ngưỡng/review thì hoàn thiện evidence và đề xuất ngưỡng có phạm vi rõ; lỗi thu thập thì kiểm chứng khả năng khôi phục; metadata/verdict/Practice không có bằng chứng lịch sử thì đánh giá nguồn chính thức bổ sung hoặc tác động loại bảo thủ. Không coi disclaimer hoặc crawl nhiều user hơn là cách thay thế bằng chứng thời gian.
3. **Giới hạn bước được tiếp tục:** có thể thu bổ sung/audit có mục tiêu trong phạm vi, ngân sách và policy đã duyệt; vẫn làm test fixture, sửa lỗi pipeline, related work và bản thảo độc lập. Mỗi vòng phải ghi mục tiêu bằng chứng, giới hạn thu/thời gian và mốc review tiếp theo; hết giới hạn mà chưa đạt thì không tự gia hạn. Thay scope/cutoffs/cohort/policy chính cần review trước.
4. **Nếu Historical Temporal Split chưa có phương án khả thi:** chuẩn bị đề xuất nguồn/phạm vi/cửa sổ hợp lệ hoặc Prospective Evaluation thay thế/bổ sung, nêu giới hạn và lịch/nguồn lực thực tế để người dùng review/phê duyệt. Không tự đổi protocol, hạ ngưỡng, nới Practice Availability, đổi ground truth hoặc dùng metadata tương lai.
5. **Điều kiện mở lại:** chạy lại audit/coverage/Gate theo tiêu chí đã duyệt, ghi bằng chứng và quyết định review; chỉ tiếp tục thực nghiệm chính khi Gate PASS có hiệu lực và Main Dataset/Protocol Review (G2) hoàn tất. Nếu chưa có protocol khả thi được duyệt trong lịch còn lại, báo chưa đủ điều kiện hoàn tất thực nghiệm chính/MVP, không thay bằng kết quả fixture hoặc demo.

**G1 và G2 theo PLAN:** G1 (Pilot Review) đánh giá tính khả thi và bước thu thập tiếp; pilot không mặc định phải đạt quy mô mẫu dataset chính. G2 review dataset/protocol, lượng mẫu/nhãn hợp lệ và điều kiện Gate trước thực nghiệm chính. Cho phép thu bổ sung ở G1 không đồng nghĩa Gate PASS hoặc phê duyệt thực nghiệm chính. Bước kiểm tra temporal nhỏ sau Smoke Test là phát hiện sớm để áp dụng đường xử lý trên, không thay G1/G2 hoặc thêm Gate mới.

Thời điểm bắt buộc review ảnh hưởng lịch tại mục 15.1; checklist vận hành tại [PLAN §4.4](PLAN.md#gate-recovery).

<a id="evidence-policy-v1"></a>

### 7.5. Evidence policy v1 đã duyệt (25/10/2026)

Người dùng duyệt policy này sau vòng kiểm chứng `p02-temporal-evidence-02`. Bằng chứng lưu cục bộ (không nằm trong Git): số liệu P1 tại `artifacts/runs/p02-temporal-evidence-02/report.md`; số liệu P2–P4 tại `artifacts/runs/p02-smoke-audit-01/README.md`, kèm script, output và hash. Policy ID: `temporal-evidence-v1`. Policy chỉ quy định cách tái dựng dữ liệu tại cutoff, **không** chốt cutoffs, ngưỡng Gate hay cohort và không làm Gate PASS.

| # | Nội dung | Quy tắc đã duyệt | Cơ sở bằng chứng |
| --- | --- | --- | --- |
| P1 | Metadata (rating/tags) tại `t` | Lấy từ snapshot Wayback của `problemset.problems` **chụp trước `t` gần nhất**, ghim bằng timestamp, digest CDX và SHA-256 của body đã giải mã. Bài không có trong snapshot đó không có metadata tại `t`: không vào `GlobalCandidates(t)`, ghi lý do `metadata_unverified_at_cutoff`. Không dùng catalog hiện tại hay rating gắn trong submission cho quá khứ. Dataset Denk chỉ dùng để đối chiếu, không làm nguồn metadata | Snapshot 2024-11-16 so với catalog 2026-10-24: 0/9.920 bài đổi giá trị rating; tags đổi 0,76%, chỉ 6 bài đổi tag chủ đề. Denk khớp Wayback trên 9.925 bài |
| P2 | Practice Availability tại `t` | `confirmed` khi đồng thời: contest thường (không gym) có trong `contest.list`, `startTimeSeconds + durationSeconds < t`, **và** bài có mặt trong snapshot catalog dùng cho `t` theo P1. `excluded` khi contest chưa kết thúc tại `t`. `unknown` cho các trường hợp còn lại (contest không rõ, gym, không có trong snapshot). Lượt Practice quan sát được trước `t` vẫn được ghi làm bằng chứng hỗ trợ trong audit | 0/1.504 bài có lượt Practice trước khi contest kết thúc (mẫu smoke 10 user) |
| P3 | Verdict | Dùng verdict quan sát tại thời điểm crawl làm xấp xỉ verdict tại `t`, ghi là giới hạn của nghiên cứu. `SKIPPED` không phải Accepted. Phân tích độ nhạy bắt buộc: loại các cặp user–problem có submission `SKIPPED`, so số candidates/nhãn trước và sau | 50/7.076 submission `SKIPPED` trong mẫu smoke; API không cung cấp thời điểm rejudge |
| P4 | Team và participantType | `participantType` lấy theo giá trị ghi trên submission. Submission team (`len(members) > 1` hoặc có `teamId`) **không dùng train/profile**, nhưng Accepted của team vẫn vào history index để loại bài đã giải khỏi candidates. Nếu Accepted đầu tiên của cặp user–problem là submission team, cặp đó là `ambiguous_team_first_ac`, không thành nhãn dương | 235 submission team trong mẫu smoke, 18 là CONTESTANT ngoài gym |
| P5 | Nguyên tắc chọn cutoff | Mọi cutoff có dựng candidates/profile (ít nhất `t_train`, `t_test`, và mốc Validation nếu riêng) phải có snapshot Wayback trước nó; ưu tiên cutoff gần sau một snapshot. Trước khi dùng snapshot khác 2024-11-16, lặp lại phép đo độ lệch snapshot → hiện tại. Contest dùng để chọn cohort phải kết thúc trước `t_train`. Giá trị cutoff cụ thể chốt ở G2 bằng dữ liệu phát triển, không dùng nhãn Test | CDX có snapshot 2024-01-22, 06-09, 07-24, 07-26, 11-16, 2025-04-28, 06-20; độ lệch mới đo cho 2024-11-16 |

**Giới hạn phải công bố:** trạng thái tại `t` là suy ra từ snapshot trước `t`, không quan sát trực tiếp; khoảng giữa snapshot và `t` không quan sát được. Bài thuộc contest kết thúc trong khoảng đó bị loại theo P1, gây mất ứng viên có hệ thống ở các bài mới nhất. Verdict và participantType dựa trên giá trị hiện tại. Quy tắc P2 được kiểm chứng trên mẫu 10 user, phải audit lại trên pilot. Thay đổi policy này cần review mới và tăng version.

## 8. Ứng viên, Accepted đầu tiên và nhãn Practice

### 8.1. Candidate policy dùng chung

Tại mốc `t`, chọn các bài trong phạm vi contest thường có khóa hợp lệ, metadata đủ cho protocol, bằng chứng đã mở Practice trước `t`, và không có Accepted đã biết của người dùng trước `t` trên mọi loại submission. Bài từng thử nhưng chưa Accepted vẫn có thể là ứng viên.

Đánh giá chính dùng bài có rating và tập ứng viên đầy đủ; demo có thể xử lý thiếu rating bằng fallback ghi rõ, nhưng không gán Difficulty Gap hoặc challenge band giả. Không dùng lọc popularity/top-N retrieval trước khi tính metric chính. Tính điểm theo lô nếu danh mục lớn để tránh tạo ma trận user × toàn bộ bài trong RAM.

Lọc topic/rating do người dùng chọn được áp trước ranking ở demo. Offline dùng cùng điều kiện đã khóa cho mọi mô hình; không tạo bộ lọc từ hành vi tương lai.

### 8.2. Hai chỉ mục Accepted độc lập theo mục đích

- **History index tại `t`:** chỉ biết các Accepted khả dụng trước `t`; dùng loại bài đã giải và xây profile.
- **Label index theo cửa sổ:** đọc đủ lịch sử mọi loại submission đến hết cửa sổ để tìm Accepted đầu tiên, xác minh activity và tạo ground truth; chỉ evaluator được dùng.

Một bài là ground truth nếu thuộc ứng viên tại `t`, Accepted đầu tiên của cặp user–problem nằm trong cửa sổ tương lai và có `participantType = PRACTICE`. Trường hợp đồng thời không rõ thứ tự, history thiếu hoặc activity không xác minh được phải có exclusion reason, không tự gán thành Practice.

| Tình huống | Ứng viên tại `t` | Nhãn dương Practice |
| --- | --- | --- |
| Accepted Contest trước `t`, Practice lại sau `t` | Không | Không |
| Chưa Accepted trước `t`; Accepted Contest rồi Practice trong cửa sổ tương lai | Có nếu đủ điều kiện khác | Không; không được lọc ứng viên bằng Accepted Contest tương lai |
| Chưa Accepted trước `t`; Accepted đầu tiên là Practice trong cửa sổ | Có nếu đủ điều kiện khác | Có |
| Bài chỉ mở Practice sau `t` | Không | Không cho dự đoán tại `t` |
| Thiếu lịch sử hoặc không xác định được Accepted đầu tiên | Theo quy tắc loại đã khóa | Không tự nhận là nhãn dương |

<a id="attempted-supplement"></a>

**Đánh giá bổ sung Attempted — duyệt 14/11/2026:** giữ nguyên mô hình train bằng AC, rankings P08, cohort, candidates và cửa sổ Validation. Nhãn Attempted là bài thuộc candidates tại cutoff có ít nhất một submission cá nhân `PRACTICE` hợp lệ trong cửa sổ, attribution xác minh, không explicit ghost=True; AC hoặc thất bại đều được tính, lặp cùng cặp user–problem chỉ đếm một lần. Không yêu cầu first attempt: bài từng thử trước cutoff nhưng chưa AC vẫn là ứng viên và có thể là nhãn. Giữ xử lý bảo thủ lịch sử thiếu problem identity và trường hợp thiếu/mơ hồ event/verdict/attribution; không dùng nhãn tương lai để lọc cohort train. `SKIPPED` chứng minh đã submit nên tính vào Attempted, đồng thời báo riêng và phân tích độ nhạy nhãn loại cặp có SKIPPED/candidate sensitivity trên rankings cố định. Đây không phải thay đổi nhãn first-AC Practice chính hoặc policy dataset đã freeze.

Nguồn tham khảo [R10](REFERENCES.md#r10-attempted-solved); khác với random split/next-basket của paper, phần bổ sung dùng temporal protocol hiện hành. Báo NDCG@10/Recall@10 và số user/nhãn/hit cho từng relevance, kèm đối chiếu trên user chung; không diễn giải đổi điểm/mẫu số thành cải thiện mô hình. Challenge metrics không đổi vì danh sách, profile và band không đổi. Nhãn bổ sung chỉ ở audit/evaluator, không vào trainer/profile/scorer. Chưa áp dụng phần này cho Test; cần khóa phạm vi ở G3/P10 trước khi mở nhãn Test.

**Yêu cầu báo cáo 15/11/2026:** hiển thị song song Solved và Attempted cho các phương pháp chính, không tự đánh giá toàn bộ grid tuning. Bước evaluator-only `pers.experiments.temporal.dual_evaluation` dùng lại rankings bất biến của config IDs được chỉ định rõ, tạo `report.md` mới với hai bảng mean ± SD, mẫu số/hits riêng và user chung; summary/per-user giữ cả sensitivity. Recipe hiện hành chỉ có Popularity/Content/BPR/Hybrid, ablation là báo cáo riêng. Không sửa published reports, train AC, source rankings hoặc selection rule Solved. Nhãn Solved được tái dựng/đối chiếu và metric phải replay đúng nguồn. Xem [recipe/hướng dẫn](../configs/experiments/cf1000/temporal/p09-main-models-dual-v1/README.md). Phạm vi Test vẫn cần khóa riêng ở G3/P10.

### 8.3. Participant types và dữ liệu đội

Raw giữ mọi loại hoạt động. G2 ngày 09/11/2026 đã khóa train/profile chính dùng tương tác cá nhân `CONTESTANT` và `PRACTICE`, loại explicit ghost=True; flag thiếu được giữ là unknown, không tự coi True. Accepted trên mọi loại vẫn tham gia lịch sử đã giải/Accepted đầu tiên. `VIRTUAL`, `OUT_OF_COMPETITION`, `MANAGER`, ghost và team giữ ở raw, không dùng train/profile và không tự gán sang hai loại train. Không đoán rename/fuzzy merge; quy tắc attribution/first-AC theo study policy trong frozen bundle. Đây là policy đã duyệt cho dataset này, không khẳng định định danh/lịch sử luôn đầy đủ.

Việc mở rộng tập train sang các loại trên cần policy được review sau pilot. Không dùng Accepted theo đội làm bằng chứng chắc chắn về năng lực cá nhân; bằng chứng đã giải gắn với handle/thành viên vẫn được giữ để kiểm tra điều kiện theo PRD. Nhãn dương đánh giá cá nhân cần loại trường hợp đội hoặc attribution không rõ; quy tắc cụ thể đã duyệt tại [mục 7.5, P4](#evidence-policy-v1).

## 9. User Proficiency, Topic Preferences và Skill Profiles

### 9.1. Công thức ứng viên để kiểm chứng

Giữ **Quantile-based Proficiency** làm công thức ứng viên ban đầu để ước lượng năng lực toàn cục, cùng thang đo với problem rating; không thay công thức hoặc thêm mô hình dự đoán xác suất giải đúng trong lần review này:

- **Global proficiency:** quantile `q` của độ khó các bài đã Accepted trong lịch sử hợp lệ trước cutoff; cửa sổ lịch sử, `q` và số bài tối thiểu chọn trên Train/Validation.
- **Skill theo tag:** trung bình độ khó các bài đã Accepted có tag đó, làm trơn về global proficiency. Mỗi bài chia trọng số đều cho các tags để không tự nhân số lượng bằng chứng.
- **Topic preferences:** phân bố số bài khác nhau đã tương tác theo tags trước cutoff, chia đều trọng số tags; dùng cả lượt thử thất bại như bằng chứng quan tâm, không coi là dislike. Đây là proxy hành vi, không đồng nhất với skill.
- **Effective proficiency cho một bài:** trung bình các skill đã làm trơn trên tags của bài; tag chưa đủ bằng chứng lùi về global proficiency và giữ cờ uncertainty. Bài thiếu tags dùng global proficiency.

Nếu không đủ dữ liệu xây global proficiency, trạng thái là unknown; demo dùng bộ lọc tự chọn và fallback, không suy ra năng lực từ số 0. Rating history có thể được khảo sát làm fallback trên Validation, nhưng không tự coi tương đương với estimator trên; chỉ dùng nếu policy được duyệt và có bằng chứng thời gian.

Estimator luôn trả evidence counts và nguồn từng giá trị. Số bài ít là thiếu bằng chứng, không phải kết luận yếu kỹ năng. Các công thức này là ứng viên cần review, không phải phương pháp đã được chứng minh hoặc tham số đã chốt.

Global proficiency tiếp tục chỉ dùng độ khó các bài Accepted hợp lệ; số lần thử và problem-level acceptance rate mới được yêu cầu khảo sát ở mục 6.4, chưa được thêm vào công thức. Giữ nguyên các công thức Skill Profiles/Topic Preferences hiện có; EDA không tự tạo thêm tín hiệu scoring. Việc chốt tham số quantile/cửa sổ/ngưỡng bằng chứng vẫn chỉ dựa trên Train/Validation theo quy trình đã thống nhất.

### 9.2. Bộ đo tham chiếu dùng chung

Một reference estimator và challenge-band policy được chọn trên Train/Validation, dùng chung cho mọi mô hình trong một so sánh. Profile ở mốc Test chỉ dùng lịch sử trước mốc đó. Estimator được phép refit trên Train + Validation theo quy trình đã khóa, không học từ tương tác Test.

Việc chọn và khóa estimator/band phải đi kèm phân tích Validation ở mục 11.4; không chỉ chọn một cấu hình cho Challenge-Band Ratio cao rồi coi năng lực hoặc khoảng thử thách đã được xác thực.

Skill Profiles đi vào thành phần Difficulty qua effective proficiency; Topics scorer chỉ dùng preferences. Vì Difficulty vẫn cần tags để tra skill, ablation bỏ Topics scorer không có nghĩa bỏ toàn bộ thông tin tags. Báo cáo phải gọi đúng là ablation thành phần scoring.

### 9.3. Giới hạn của việc chỉ dùng độ khó các bài Accepted

- **Thiên lệch chọn bài và chỉ quan sát thành công:** quantile mô tả độ khó của các bài người dùng đã chọn và giải thành công trong lịch sử. Nó bỏ qua phần phân bố bài đã thử nhưng chưa Accepted; người chủ yếu chọn bài dễ hoặc chọn ít bài khó có thể có quantile không phản ánh đầy đủ năng lực. Chưa có dữ liệu để kết luận mức lệch hoặc chiều lệch trong dataset này.
- **Không thể hiện số lần thử/nỗ lực:** hai người có cùng tập độ khó Accepted có thể nhận cùng quantile dù số submissions mỗi bài rất khác nhau. Estimator hiện tại không phân biệt giải ngay với giải sau nhiều lượt thử; EDA cần đo khác biệt này trước khi cân nhắc thay đổi công thức.
- **Không xác minh mức độ giải độc lập:** Accepted có thể đi kèm việc tham khảo tài liệu, editorial hoặc trợ giúp mà dữ liệu hiện tại không đo được. Không diễn giải Accepted thành bằng chứng chắc chắn người dùng có thể tự giải một bài mới tương đương.
- **Thưa dữ liệu và tính thời điểm:** ít bài Accepted có rating hợp lệ có thể làm quantile nhạy với vài bài; lịch sử cũ hoặc tập trung vào một giai đoạn có thể không đại diện cho năng lực hiện tại. Cần kiểm tra mật độ lịch sử, độ phủ theo cửa sổ và số user chưa đủ bằng chứng, không tự gán năng lực thấp khi thiếu dữ liệu.
- **Khác biệt chủ đề và bối cảnh hoạt động:** cùng một rating có thể đi kèm lịch sử khác nhau giữa Tags và Contest/Practice; global quantile có thể che khuất thiếu bằng chứng theo chủ đề. Skill Profiles làm trơn vẫn kế thừa giới hạn của dữ liệu Accepted và global estimator, không tự khắc phục được các vấn đề này.
- **Chất lượng metadata và lịch sử:** rating thiếu/cập nhật muộn, verdict/rejudge, phân trang thiếu hoặc Accepted ở loại hoạt động khác chưa được kiểm tra có thể ảnh hưởng tập bài dùng ước lượng. Cần công bố số mẫu dùng được và các giả định tái dựng, không xem dữ liệu crawl là bằng chứng lịch sử hoàn chỉnh.

Đây là các rủi ro cần kiểm chứng trong pilot, không phải kết quả đã quan sát. Quantile-based Proficiency là **proxy năng lực từ thành tích quan sát**, không phải thang năng lực đã được xác thực hoặc xác suất giải đúng. Problem-level acceptance rate trong EDA cũng phụ thuộc bài đã chọn và lịch sử quan sát, nên không tự được coi là xác suất giải một bài mới. Giữ estimator hiện tại cho đến khi có bằng chứng thực nghiệm và review quyết định điều chỉnh; không thêm attempts/success rate vào mô hình ở bước này.

## 10. Baselines, Hybrid và scoring contract

### 10.1. Ba Baseline

| Mô hình | Điểm đề xuất | Đầu vào |
| --- | --- | --- |
| Popularity-based | Số người dùng khác nhau có Accepted; tie-break theo problem ID | Chỉ lịch sử train hợp lệ, không dùng `solvedCount` tại thời điểm crawl cuối |
| Content-based | Kết hợp cosine giữa preferences và vector tags với điểm phù hợp độ khó | Profile/metadata tại cutoff; không có CF score |
| BPR-MF | Điểm từ user/item factors qua adapter | Ma trận user–problem Accepted nhị phân của lịch sử train hợp lệ |

BPR backend `implicit` coi các phần tử khác 0 là tín hiệu nhị phân và không dùng độ lớn của giá trị làm trọng số. Vì vậy bản đầu dùng Contest/Practice với cùng tín hiệu dương trong BPR; chưa triển khai weighted BPR. Cần lưu user/item mappings, seed và backend version. [Implicit CPU BPR](https://benfred.github.io/implicit/api/models/cpu/bpr.html).

Lượt thử thất bại không trở thành dislike/nhãn âm chắc chắn. Negative sampling BPR chỉ dùng tập huấn luyện khả dụng; không loại “âm” bằng cách nhìn trước các Accepted Validation/Test. Sử dụng cơ chế kiểm tra negative không trùng positive của backend và ghi cấu hình trong run manifest.

### 10.2. Difficulty-aware Hybrid

Đề xuất hợp nhất tuyến tính các thành phần:

`Hybrid = alpha × CF_normalized + beta × Topic_score + gamma × Difficulty_score`

- `Topic_score`: cosine preference–tags, bằng 0 khi không có bằng chứng sở thích; không diễn giải số 0 thành không thích.
- `Gap(u,i,t) = rating(i,t) − effective_proficiency(u,i,t)`; giữ dấu để phân biệt dễ/khó hơn năng lực ước lượng.
- Challenge band là `[delta_low, delta_high]` trên Gap; biên và cách làm trơn do Train/Validation lựa chọn, phải biểu diễn ý nghĩa thử thách chứ không chỉ tối ưu metric của chính band.
- `Difficulty_score` đạt tối đa trong band, giảm theo khoảng cách tới band ở hai phía; đề xuất dạng giảm mũ với độ rộng `tau` được chọn trên Validation. Không mặc định Gap bằng 0 là tối ưu.
- `alpha`, `beta`, `gamma` không âm, tổng bằng 1; không chọn trọng số bằng Test.

CF score được chuẩn hóa bằng transform/đặc trưng phân bố điểm học từ dữ liệu Train, lưu thành artifact rồi dùng cố định trên Validation; sau bước refit cuối, có thể fit lại normalizer bằng Train + Validation theo quy trình đã khóa rồi giữ cố định cho Test. Không fit scaler bằng score hoặc nhãn Test. Lựa chọn cụ thể của transform là quyết định pilot trước khi so sánh chính. Content-based dùng cùng Topic/Difficulty definitions, với trọng số riêng được chọn trên Validation.

Đây là fusion/reranking trên toàn bộ ứng viên; không chỉ lấy top 10 CF rồi thêm độ khó vì cách đó có thể bỏ mất bài phù hợp. Tie-break cuối bằng problem ID để tái lập. Sigmoid hoặc điểm chuẩn hóa, nếu dùng, vẫn là ranking score, không phải xác suất giải thành công đã hiệu chuẩn.

### 10.3. Cold start và fallback

| Trường hợp | Hành vi đề xuất |
| --- | --- |
| User và item có embedding | Dùng CF score và các thành phần bật trong biến thể |
| Item không có embedding train | **Quy tắc duyệt 13/11/2026:** BPR đặt bài vào mức sàn cố định trong thang CF, luôn xếp dưới mọi bài warm của cùng user, hòa nhau thì theo problem ID, score source `cold_item`. Không dùng popularity vì độ phổ biến của bài chưa có Accepted train bằng 0 theo định nghĩa. Hybrid vẫn tính được Topics/Difficulty khi đủ metadata |
| User có lịch sử đã chuẩn bị nhưng chưa có embedding train | Dùng Content-based/fallback trên lịch sử đã đóng gói; không tự giả lập embedding hoặc retrain trong request, ghi rõ chưa dùng đủ Hybrid |
| Chưa đủ năng lực ước lượng | Không tạo Difficulty score giả; dùng thành phần còn khả dụng, chuẩn hóa lại trọng số theo policy đã khóa và ghi fallback |
| Đánh giá offline: user không có thành phần nào cho điểm (không có embedding train lẫn bằng chứng Content) | **Quy tắc duyệt 13/11/2026:** giữ danh sách xếp theo problem ID, điểm không có, cờ `missing_score`, vẫn tính vào metric; không lấp bằng popularity hay sửa candidate set. Số user thuộc nhóm này được báo trong `score_source_counts`/`users_with_fallback` của manifest |
| Không có lịch sử nhưng người dùng chọn tags/rating | Lọc theo lựa chọn rồi xếp popularity; lựa chọn rating là tự khai/bộ lọc, không coi là năng lực đã đo |
| Handle ngoài dataset chuẩn bị trước | Trả `unavailable_offline`, cho chọn handle mẫu hoặc xem `generic_fallback` theo tags/rating; không tự crawl, không kết luận tài khoản không tồn tại |
| Không có dữ liệu hoặc không đủ ứng viên | Trả ít hơn 10 hoặc danh sách rỗng, kèm lý do; không lặp bài hoặc nới điều kiện chưa Accepted |

Không dùng ngẫu nhiên item factors chưa được huấn luyện như điểm cold-start. Offline báo cáo tỷ lệ fallback và kết quả theo nhóm; cùng policy eligibility cho mọi mô hình. Trường hợp thiếu đủ feature cho full Hybrid cần được nhận diện, không gọi fallback là dự đoán đầy đủ của Hybrid.

Warm-user/warm-item phải dựa trên bằng chứng huấn luyện và artifact thực tế, không chỉ việc có ID trong dataset. Báo cáo fallback và phân tích ablation theo mục 11.5; có embedding không đồng nghĩa đủ bằng chứng Proficiency và ngược lại.

Nếu handle ngoài dataset chưa có lịch sử đã giải, `generic_fallback` là danh sách tham khảo chung, không gắn với hồ sơ handle và không được trình bày như đã kiểm tra bài chưa Accepted của người đó. Danh sách này không được dùng để tuyên bố đã đáp ứng FR-02 cho handle chưa có dữ liệu hoặc trộn vào metrics cá nhân hóa. Với hồ sơ đã chuẩn bị, vẫn loại đầy đủ Accepted đã biết theo cutoff, kể cả khi scoring phải fallback.

## 11. Thiết kế huấn luyện và thực nghiệm

### 11.1. Chronological Split

Protocol chính là **Historical Temporal Split**. Sau pilot, chọn hai mốc chung trong quá khứ `t_train < t_test` và điểm kết thúc `t_end` nằm trong phạm vi lịch sử đã thu thập, với `t_test < t_end`. Train chỉ dùng dữ liệu được tái dựng là khả dụng trước `t_train`; Validation dự đoán tại `t_train`, nhận nhãn trong `[t_train, t_test)`. Sau khi khóa cấu hình, có thể refit trên lịch sử hợp lệ trước `t_test`; Test dự đoán tại `t_test`, nhận nhãn trong `[t_test, t_end)`.

Phương án người dùng đồng ý để kiểm chứng G2 ngày 08/11/2026: `t_train=2025-05-01T00:00:00Z`, `t_test=2025-07-01T00:00:00Z`, `t_end=2025-09-01T00:00:00Z`. Metadata tại hai cutoff lần lượt lấy snapshot 28/04 và 20/06/2025 theo P1. Validation tháng 5–6 thuộc phần phát triển đã audit; Test tháng 7–8 nằm ngoài cửa sổ nhãn đã dùng phát triển. Rà soát phạm vi script/log đã chạy và công bố việc kiểm tra integrity/aggregate của toàn bộ raw, phân biệt với đọc nhãn/metric Test. Chỉ audit lịch sử/candidates trước cutoff Test tại G2; chưa dựng nhãn Test. Hai cửa sổ bằng độ dài không bảo đảm cùng phân bố. Chi tiết và trạng thái khóa tại [Phase 3](superpowers/plans/phases/phase03-dataset-and-protocol.md#g2-verification).

Feasibility Gate ở mục 7.4 phải PASS theo các tiêu chí/ngưỡng được review trước khi thực nghiệm chính bắt đầu. Nếu chưa đạt, chỉ tiếp tục kiểm chứng pilot hoặc chuẩn bị đề xuất để review; không tự chuyển protocol, nới Practice Availability hay dùng metadata hiện tại làm dữ liệu quá khứ.

“Tương lai” của nhãn được hiểu tương đối với cutoff trong lịch sử, không phải yêu cầu chờ tương lai tính từ ngày crawl. Cách tái dựng dữ liệu và metadata tại từng cutoff phải đi kèm temporal audit ở mục 7.2. Nếu sử dụng Prospective Evaluation thay thế/bổ sung, giữ nguyên ranh giới Train/Validation/Test và ghi rõ chế độ đánh giá riêng.

Một lần dự đoán cố định cho mỗi người ở mỗi mốc trong protocol chính; không cập nhật hồ sơ bằng các tương tác xảy ra trong cửa sổ Test. Không tuning sau khi đọc Test; thay đổi protocol hoặc lỗi dữ liệu sau đó phải được ghi nhận, không tiếp tục gọi Test đã xem là tập kiểm định chưa dùng.

Tập nhãn dùng Accepted đầu tiên trên mọi loại submission; người không có ground truth hợp lệ không tham gia macro ranking, nhưng phải được đếm và báo cáo để tránh che giấu việc loại mẫu. Nhóm cold-start/ít lịch sử xác định bằng dữ liệu trước cutoff, không dựa vào tương lai.

### 11.2. Ma trận thực nghiệm tối thiểu

| Nhánh | CF | Topics scorer | Difficulty scorer | Vai trò |
| --- | --- | --- | --- | --- |
| Popularity | Không | Không | Không | Baseline |
| Content-based | Không | Có | Có | Baseline không CF |
| CF | Có | Không | Không | BPR-MF Baseline và ablation gốc |
| CF + Topics | Có | Có | Không | Ablation |
| CF + Difficulty | Có | Không | Có | Ablation |
| CF + Topics + Difficulty | Có | Có | Có | Hybrid đầy đủ |

Đây là sáu cấu hình scoring, không thêm sáu họ mô hình; BPR-MF và ablation CF là cùng một cấu hình. Các biến thể chia sẻ BPR backend, candidate policy, snapshot, split và reference estimator; ngân sách chọn tham số được ghi rõ và so sánh công bằng.

Với nhánh tùy chọn Practice-only/Contest + Practice, giữ cùng cohort/candidates/ground truth và thay nguồn lịch sử dùng xây feature/huấn luyện. Chỉ mục kiểm tra Accepted mọi loại vẫn dùng ở cả hai nhánh. Phải chốt có cho Practice-only dùng rating history từ Contest hay không; nếu có, kết luận chỉ nói về nguồn submission, không tuyên bố không dùng bất kỳ tín hiệu Contest nào.

### 11.3. Chọn cấu hình và quản lý runs

- Xây estimator và normalizer bằng Train; chọn cấu hình và challenge band bằng Validation.
- Giữ challenge band/reference estimator cố định khi so sánh trọng số scorer; không thay band cho từng mô hình để làm đẹp kết quả.
- Khóa trước Test cách chọn cân bằng ranking/challenge. Có thể khảo sát các điểm trade-off trên Validation; Test chỉ báo cáo cấu hình hoặc tập cấu hình đã định trước, không chọn lại người thắng.
- Chạy ít nhất 3 seed cho các cấu hình ngẫu nhiên theo PRD; ghi cả seed, số threads và môi trường. Không hứa bitwise determinism khi backend/chế độ song song chưa được kiểm chứng.
- Run manifest chứa config đầy đủ, hash cấu hình, snapshot/split/policy IDs, chế độ Historical/Prospective Evaluation, temporal audit/Candidate Coverage, trạng thái/ngưỡng/bằng chứng và quyết định review của Feasibility Gate, các giả định tái dựng, code revision, environment, training/model timestamps, seeds, normalizer/estimator IDs, candidate/label counts và fallback counts. Ghi tham chiếu tới phân tích Validation ở mục 11.4, định nghĩa nhóm warm/fallback và policy tổng hợp ở mục 11.5 để tái lập cách chọn cấu hình và diễn giải ablation.

### 11.4. Phân tích Validation: challenge band và độ ổn định của Proficiency

Đây là phân tích bắt buộc trong bước review/khóa cấu hình trước Test hiện có, không tạo Gate mới. Giữ Quantile-based Proficiency làm công thức ứng viên; chỉ khảo sát tham số và giới hạn của công thức đã nêu. Tại mỗi cutoff khảo sát, profile/skill/metadata chỉ dùng dữ liệu hợp lệ trước cutoff. Nhãn Validation tương lai chỉ do evaluator sử dụng để tính metrics; trainer, profile builder và scorer không nhận các nhãn này. Không dùng Test để chọn phạm vi khảo sát, ngưỡng hoặc cách giải thích kết quả.

| Nội dung | Phân tích cần báo cáo trên Train/Validation | Giới hạn/điều kiện khóa |
| --- | --- | --- |
| Bằng chứng và độ phủ | Phân bố số bài Accepted có rating dùng được; tỷ lệ global/effective proficiency hợp lệ, unknown và tag phải lùi về global; phân tầng theo lượng/độ mới lịch sử và Contest/Practice | Dùng EDA mục 6.4, giữ số user/item và mẫu số; không loại nhóm ít bằng chứng chỉ để làm đẹp kết quả |
| Độ nhạy của Proficiency | Trên cùng user/cutoff và lịch sử hợp lệ, khảo sát các giá trị ứng viên của `q`, cửa sổ lịch sử và ngưỡng bằng chứng; báo phân bố mức thay đổi global/effective proficiency, chuyển trạng thái đủ/thiếu bằng chứng và thay đổi phân loại trong/ngoài band | Phạm vi và ngân sách khảo sát xác định bằng Train/Validation; khi so estimator giữ band cố định, khi so band giữ estimator cố định để phân biệt nguồn thay đổi |
| Ảnh hưởng của ít bài Accepted | Với mẫu và quy tắc kiểm tra đã ghi trước trong phân tích Validation, khảo sát độ nhạy khi bỏ một bài Accepted khỏi lịch sử dùng ước lượng; báo thay đổi năng lực và trạng thái unknown, nhất là nhóm ít bằng chứng | Không bổ sung bài hoặc metadata sau cutoff; đây là kiểm tra độ nhạy của estimator, không phải mô hình mới hoặc chứng minh sai số ước lượng đã được hiệu chuẩn |
| Thay đổi theo thời gian | Đối chiếu cùng user tại các mốc quá khứ hợp lệ trong Train/Validation nếu đủ bằng chứng as-of; báo thay đổi Proficiency cùng lượng bài mới, tuổi lịch sử và thay đổi metadata đã xác minh | Phân biệt độ nhạy trên cùng lịch sử với thay đổi do lịch sử phát triển; biến động theo thời gian không tự chứng minh người dùng tiến bộ hoặc estimator bất ổn |
| Tính khả dụng của challenge band | Với từng policy ứng viên, báo phân bố Gap có dấu, số/tỷ lệ ứng viên có rating/năng lực hợp lệ nằm dưới/trong/trên band và số user không có hoặc có ít ứng viên trong band; báo tương tự trên danh sách khuyến nghị | Không nới Practice Availability hoặc lọc lại ứng viên bằng nhãn tương lai; band có ít ứng viên là giới hạn cần công bố, không tự ép đủ 10 bài |
| Độ nhạy và trade-off của band | Giữ reference estimator cố định khi khảo sát biên band; báo NDCG@10, Recall@10, Difficulty Gap, Challenge-Band Ratio và độ phủ trên cùng mẫu, rồi cố định estimator/band khi so scorer và trọng số | Không chỉ tối đa hóa Challenge-Band Ratio; đối chiếu cả ranking, phân bố dễ/khó và độ ổn định trước các lựa chọn tham số lân cận trong ngân sách đã ghi |

Độ ổn định không đồng nghĩa độ chính xác: một estimator ít thay đổi vẫn có thể thiên lệch do chỉ quan sát Accepted. Band rộng hơn có thể làm tăng tỷ lệ nằm trong band mà không chứng minh thử thách phù hợp hơn. Quan hệ giữa nhãn Practice quan sát và Gap, nếu được mô tả trên Validation, cũng chịu thiên lệch chọn bài/không quan sát bài chưa thử; không diễn giải thành xác suất giải đúng đã hiệu chuẩn.

Đầu ra cần có phạm vi khảo sát, mẫu/số đếm, bảng hoặc đồ thị độ nhạy, lý do chọn estimator/band và các giới hạn chưa kiểm chứng. Giá trị `q`, cửa sổ, ngưỡng bằng chứng, biên band và mức biến động có thể chấp nhận vẫn là **quyết định mở**, cần bằng chứng Train/Validation và review trước Test; không tự đặt ngưỡng hoặc coi kiểm chứng đã đạt. Nếu dữ liệu không đủ hoặc cấu hình quá nhạy, báo rõ để review cách xử lý trước khi khóa; không tự đổi công thức, thêm attempts/success rate hoặc dùng Test giải quyết. Policy refit trước Test giữ cách tính/tham số đã khóa; giá trị Proficiency có thể đổi theo lịch sử hợp lệ mới, không phải lý do tuning lại bằng Test.

### 11.5. Phân tích warm-user/warm-item và fallback để diễn giải ablation

**Định nghĩa theo artifact tại cutoff dự đoán:** warm-user có tương tác dương Train hợp lệ và user factor đã được huấn luyện, sử dụng được; warm-item tương tự với item factor. ID chỉ tồn tại trong catalog/mapping hoặc factor chưa được học từ tương tác không đủ điều kiện warm. Validation dùng artifact Train trước `t_train`; Test dùng artifact cuối theo policy refit đã khóa trước `t_test`. Ghi quy tắc xác định warm và ID artifact; không dùng nhãn Validation/Test hoặc tương tác sau cutoff để gán nhóm. Các biến thể ablation dùng chung BPR artifact theo seed để trạng thái warm không đổi vì biến thể scorer.

Warmth của CF và mức đủ bằng chứng hồ sơ là hai trục riêng: warm-user vẫn có thể thiếu Accepted có rating để tính Proficiency; user chưa có embedding vẫn có thể có profile từ lịch sử hợp lệ. Trong mỗi nhóm warm/cold phải báo thêm tình trạng Proficiency/Topics, metadata và nguồn fallback, không gộp chúng thành một nhãn “cold-start”.

| Phân tích | Yêu cầu báo cáo và so sánh |
| --- | --- |
| Kết quả chính trên toàn bộ ứng viên | Giữ nguyên candidate policy, ground truth và macro metrics của protocol chính, gồm cả fallback hợp lệ. Đây là kết quả vận hành của cấu hình; không thay bằng kết quả chỉ trên nhóm warm |
| Nhóm user theo CF | Báo riêng warm-user và user chưa có factor sử dụng được trên cùng ứng viên của protocol chính; cùng nhóm user giữa các biến thể, kèm số có/không có nhãn ranking và số đủ điều kiện tính metrics độ khó |
| Nhóm warm-user × warm-item dùng chung | Đối chiếu bổ trợ các biến thể trên cùng warm-user và tập warm-item trong ứng viên gốc của từng user, dùng lại điểm đã tính để xếp hạng, không huấn luyện/tuning lại. Chỉ evaluator lấy nhãn tương ứng thuộc tập này; báo số ứng viên, nhãn và user được giữ/loại, gồm trường hợp không còn nhãn dương. Không so trực tiếp mức metric trên tập thu hẹp với tập đầy đủ như cùng một bài toán |
| Đường fallback và thành phần thực sự hoạt động | Với từng biến thể, báo số/tỷ lệ request-user phải fallback và số/tỷ lệ cặp user–candidate, vị trí top 10 dùng CF factor, popularity thay CF, hoặc thiếu Topics/Difficulty; ghi lý do và trọng số sau điều chỉnh. Các tỷ lệ dùng mẫu số riêng, lý do có thể chồng lặp nên không cộng thành tổng user |
| Chênh lệch ablation trên mẫu so sánh được | Báo chênh lệch ghép cặp trên cùng user/candidates/reference estimator/band, giữ quy tắc mẫu số metric ở mục 12. Tách trường hợp thành phần bổ sung thực sự khả dụng với trường hợp bị tắt do thiếu dữ liệu; công bố số mẫu và thay đổi đường fallback giữa các biến thể |

Phân tích warm dùng chung giúp xem đóng góp scorer khi CF có bằng chứng huấn luyện; phân tích toàn bộ tập cho thấy ảnh hưởng thực tế của cold-start/fallback. Nếu kết quả khác chủ yếu do coverage, chuẩn hóa lại trọng số hoặc chuyển sang Content/popularity fallback, phải nêu rõ, không quy toàn bộ chênh lệch cho Topics/Difficulty. Giữ cách gọi ablation thành phần scoring ở mục 9.2: tắt Topics scorer vẫn có thể dùng tags qua Skill Profiles trong Difficulty.

Chốt định nghĩa nhóm, policy fallback, phép đối chiếu và cách tổng hợp trên Train/Validation trước Test. Với nhóm không đủ mẫu, báo số đếm/N/A hoặc độ bất định phù hợp theo mục 12; không chọn lại nhóm sau khi xem Test. `generic_fallback` cho handle chưa có lịch sử vẫn nằm ngoài metrics cá nhân hóa. Đây là phân tích chẩn đoán bằng các mô hình/metrics hiện có, không thêm mô hình, nới điều kiện dữ liệu hoặc thay mục tiêu đánh giá.

<a id="validation-selection-plan"></a>

### 11.6. Kế hoạch chọn cấu hình Validation khai báo trước (duyệt hướng 11/11/2026)

Người dùng duyệt ngày 11/11/2026 sau khi đối chiếu với dữ liệu Train trước `t_train`. Mục này cụ thể hóa các quyết định mở ở mục 9–11, **không** đổi mô hình, công thức Proficiency, ground truth, năm metrics chính, cutoffs hoặc dataset đã khóa. Lưới dưới đây là phạm vi tìm kiếm khai báo trước khi chạy Validation thật; giá trị được chọn vẫn khóa tại G3. Mở rộng lưới sau khi đã xem kết quả Validation phải được ghi nhận và review.

**Cơ sở đối chiếu (chỉ đếm trên view Train và nhãn Validation đã audit, không phải kết quả mô hình):** ma trận Accepted nhị phân 990 users × 9.091 bài, 211.644 cặp; 951/911 trong 1.000 users có ít nhất 5/10 bài Accepted khác nhau có rating (929/868 nếu chỉ tính 12 tháng trước cutoff). Trong 255 users có nhãn Validation, 254 đạt ngưỡng 5 và 252 đạt ngưỡng 10; trung vị 8 nhãn/user, 112 users có hơn 10 nhãn, lớn nhất 139.

| # | Nội dung | Quy định khai báo trước |
| --- | --- | --- |
| 1 | Lưới và ngân sách | **Estimator:** `q` ∈ {0,5; 0,7; 0,8; 0,9} × cửa sổ {toàn bộ; 12 tháng trước cutoff} × ngưỡng bằng chứng {5; 10} = 16 cấu hình. **BPR:** factors {32; 64; 128} × regularization {0,001; 0,01} × learning rate {0,01; 0,05} = 12 cấu hình, số vòng lặp cố định ghi trong config; chọn một lần ở cấu hình CF bằng NDCG@10 Validation **lấy trung bình 3 seed**, rồi dùng chung factors cho mọi biến thể. **Trọng số:** Hybrid trên simplex bước 0,1 (66 điểm); CF + Topics, CF + Difficulty và Content mỗi loại 11 điểm. **`tau`** ∈ {100; 200}. Mọi cấu hình đã thử đều được ghi trong artifact, kể cả cấu hình không được chọn |
| 2 | Thứ tự chọn | Estimator trước (band cố định), band sau (estimator cố định), rồi mới tới trọng số; đúng nguyên tắc tách nguồn thay đổi ở mục 11.4 |
| 3 | Căn cứ chọn challenge band | Bắt buộc dựng đường cong **Gap → tỷ lệ Practice Accepted đầu tiên** trên candidates Validation theo khoảng Gap 100 điểm, chỉ ở nhánh evaluator. Báo cả bản gộp và bản **mỗi user trọng số bằng nhau**, vì nhãn tập trung ở ít user. Band ứng viên nằm ở vùng Gap ≥ 0 nơi tỷ lệ còn đáng kể so với đỉnh; ngưỡng “đáng kể” phải ghi trước khi xem đường cong và khóa tại G3. Khảo sát thêm hai band lân cận (dịch biên ±100) theo yêu cầu độ nhạy mục 11.4. Đường cong chịu thiên lệch chọn bài, không phải xác suất giải đúng đã hiệu chuẩn |
| 4 | Thống kê bổ trợ | Trong các bài khuyến nghị là nhãn dương, tỷ lệ có Gap > 0. Báo kèm, không thay Challenge-Band Ratio và không dùng làm tiêu chí chọn |
| 5 | Chuẩn hóa CF khi fusion | Chỉ chuẩn hóa **CF score**; Topic score và Difficulty score giữ nguyên thang [0,1] theo mục 10.2 (xếp hạng lại Difficulty score sẽ làm mất tác dụng của `tau`). Hai transform ứng viên, đều tính trong tập candidates của từng user tại cutoff và không cần fit: phần trăm thứ hạng và min–max. Chọn một lần trên Hybrid đầy đủ rồi dùng chung cho mọi biến thể. Phần trăm thứ hạng nén khoảng cách giữa các bài đứng đầu CF, nên phải báo kết quả của cả hai. Cách xếp bài cold-item đã chốt ngày 13/11/2026 tại §10.3 (mức sàn cố định, không dùng popularity); khi chuẩn hóa CF ở P09, bài cold-item phải luôn nằm dưới mọi bài warm sau chuẩn hóa (min–max thuần làm bài warm thấp nhất bằng 0 và hòa với sàn nên cần ánh xạ lại) |
| 6 | Phép so sánh chính | Bốn phép so sánh định trước: Hybrid với CF, CF + Topics với CF, CF + Difficulty với CF, Hybrid với Popularity. Paired bootstrap theo user, báo khoảng tin cậy của chênh lệch; hiệu chỉnh Holm trên bốn phép so sánh cho **NDCG@10**. Các metrics còn lại báo khoảng tin cậy ở dạng mô tả. Khoảng tin cậy chứa 0 được báo là chưa thấy khác biệt, không diễn giải thành thắng/thua |

**Đối chiếu Proficiency với contest rating tại cutoff (người dùng duyệt 11/11/2026, chỉ dùng cho phân tích):** với mỗi cấu hình estimator trong lưới, tính tương quan hạng Spearman giữa global Proficiency và rating gần nhất của user có `event_time` (`ratingUpdateTimeSeconds`) trước cutoff. Đây là căn cứ chính để chọn `q`/cửa sổ vì độc lập với metrics khuyến nghị; độ lệch có dấu và MAE chỉ báo mô tả, không dùng để chọn vì hai thang không được giả định trùng nhau. Mức chênh lệch coi là không đáng kể phải ghi trước khi xem kết quả; khi các cấu hình không phân biệt được thì chọn bằng phân tích độ nhạy/độ phủ mục 11.4 và metrics Validation. Báo số user có/không có rating và đủ/thiếu bằng chứng.

Phạm vi của quyết định này: coi thời điểm cập nhật rating là thời điểm khả dụng, cùng kiểu xấp xỉ với verdict ở P3, vì cột `available_time` của `rating_changes` rỗng trên toàn bộ 34.110 dòng (đủ 1.000 users có bản ghi trước `t_train`). Giới hạn phải công bố: rating quan sát tại ngày crawl có thể đã bị Codeforces điều chỉnh sau sự kiện; rating đo thành tích Contest, không phải ground truth năng lực. Rating **không** đi vào feature, profile, scorer hoặc fallback; view as-of và dataset đã khóa giữ nguyên, `temporal-evidence-v1` không đổi. Phân tích đọc bảng `rating_changes` đã ghim trong frozen manifest ở nhánh phân tích/audit, lọc theo cutoff, và ghi nguồn trong artifact. Dùng rating làm fallback năng lực (mục 9.1) vẫn là quyết định riêng, chưa duyệt.

## 12. Evaluator và ý nghĩa metrics

| Đầu ra | Định nghĩa triển khai đề xuất | Trường hợp cần công bố |
| --- | --- | --- |
| NDCG@10 | Binary relevance theo ground truth Practice, log discount, IDCG theo số nhãn dương và k = 10 | Người không có nhãn dương được loại khỏi macro ranking và đếm riêng |
| Recall@10 | Số nhãn dương trong top 10 chia tổng nhãn dương hợp lệ | Danh sách dưới 10 không được lấp bằng bài trùng |
| Precision@10 (bổ sung, người dùng chốt 16/11/2026) | Số nhãn dương trong top 10 chia cố định 10 kể cả danh sách ngắn/rỗng | Macro trên cùng user có nhãn như Recall/NDCG, riêng Solved/Attempted; không thay NDCG làm tiêu chí chọn cấu hình |
| Hit Rate@10 (bổ sung, người dùng chốt 21/11/2026) | Trung bình indicator có ít nhất một nhãn dương trong top 10 của mỗi user | Cùng mẫu user có nhãn như Recall/NDCG; user có nhãn nhưng không hit/danh sách rỗng nhận 0; không nhãn là N/A |
| MRR@10 (bổ sung, người dùng chốt 21/11/2026) | Trung bình nghịch đảo vị trí hit đầu tiên trong top 10; không hit nhận 0, các hit sau không cộng thêm | Mẫu số như Hit Rate/Recall/NDCG, riêng từng relevance và user chung; không suy MRR từ Recall/NDCG của report legacy |
| Difficulty Gap | Gap có dấu cho từng item theo reference estimator; lưu cả mean và phân vị phân bố | Mean có thể triệt tiêu âm/dương; không diễn giải càng gần 0 càng tốt |
| Challenge-Band Ratio | Số bài được gợi ý nằm trong band chia số bài được gợi ý có đủ rating/năng lực | Không có mẫu hợp lệ thì N/A; báo độ dài danh sách, số mẫu và tỷ lệ thiếu |
| Ranking–Challenge Trade-off | Bảng/đồ thị NDCG/Recall cùng Challenge-Band Ratio và phân bố Gap theo cấu hình đã khóa | Không mặc định một composite score hoặc suy ra hiệu quả học tập |

Các metric độ khó tính trên toàn bộ bài được gợi ý đủ bằng chứng, không chỉ bài người dùng thực sự Accepted. Dùng cùng reference estimator/band và mẫu đủ điều kiện khi so sánh các mô hình; báo khác biệt mẫu so với ranking. Macro-average theo người dùng; giữ per-user outputs để kiểm tra và bootstrap.

Hit Rate/MRR là metric bổ sung đã duyệt, không đổi selection NDCG@10, protocol/candidates/ground truth hoặc điều kiện G3/Test. Các evaluator mới xuất per-user `hit`/`reciprocal_rank` và summary `macro_hit_rate`/`macro_mrr`. Contract dùng trường cuối có default để đọc legacy; report nguồn bất biến. Khi đánh giá lại rankings cũ, tính metric mới từ rankings + nhãn ở evaluator-only run mới; nếu nguồn đã có hai metric này thì phải replay khớp. Phân tích cohort chỉ có per-user legacy mà không có vị trí hit đầu tiên phải báo MRR N/A. Báo riêng từng seed và mean ± SD mẫu, không coi SD giữa seed là CI theo user.

Bootstrap theo user cho chênh lệch giữa hai cấu hình trên cùng tập user; báo riêng biến động giữa seed. Kế hoạch tổng hợp seed/bootstrap phải khóa trước Test, không chọn cách tổng hợp theo kết quả đẹp hơn. Coverage và đa dạng tags là thống kê bổ trợ như PRD.

**Difficulty Suitability** được đánh giá gián tiếp bằng các **proxy metrics**, gồm Difficulty Gap và Challenge-Band Ratio, phụ thuộc vào estimator năng lực và định nghĩa challenge band. Challenge-Band Ratio cao chỉ cho biết nhiều bài gợi ý nằm trong khoảng theo proxy đã chọn; nó không chứng minh khoảng đó phù hợp sư phạm, xác suất giải đúng cao hoặc người dùng thực sự tiến bộ. Giữ nguyên công thức, mẫu số, cách tổng hợp và protocol Evaluation ở trên.

Difficulty score và Challenge-Band Ratio cùng dựa trên proxy nên không phải hai bằng chứng độc lập; giới hạn của Quantile-based Proficiency ở mục 9.3 cũng ảnh hưởng cách diễn giải các metric này. Nếu chưa có mô hình xác suất và kiểm chứng calibration, không công bố Predicted Solvability dưới dạng xác suất. Không suy từ bất kỳ bảng offline nào rằng Actual Learning Improvement đã xảy ra; báo proxy độ khó cùng metrics ranking và các giới hạn, không dùng chúng thay cho bằng chứng về xác suất giải đúng hoặc tiến bộ học tập.

## 13. Luồng demo và trạng thái vận hành

### 13.1. MVP bắt buộc: demo bằng bundle chuẩn bị trước

1. Khi backend khởi động, nạp PreparedDemoBundle đã kiểm tra schema, mappings, model và policy; có sẵn mẫu ẩn danh (`sample_id`) đại diện cho đủ/ít lịch sử và fallback, theo từng `context`. Frontend React nhận metadata hiển thị qua `GET /api/demo`. Thiết kế bundle: [thiết kế demo](superpowers/specs/2026-12-03-demo-design.md) §5.2.
2. Người dùng chọn `context`, `model`, nhập handle hoặc chọn mẫu (`sample_id`) và đặt bộ lọc trên React; gửi `POST /api/recommendations`. Không có handle lẫn `sample_id` thì backend trả danh sách chung (`generic_fallback`), không tuyên bố đã lọc bài Accepted. Backend kiểm tra định dạng và tra dataset cục bộ; handle ngoài dataset đi theo mục 13.2.
3. Backend áp bộ lọc trên snapshot, gọi shared candidate/ranking service và trả tối đa 10 bài ở dạng JSON, kèm `proficiency_estimate`, `challenge_band` và `band_position` từng bài để UI đánh dấu độ khó so với vùng thử thách. Không gọi Codeforces, cập nhật dataset hoặc huấn luyện lại trong request.
4. React hiển thị loading, empty/error hoặc kết quả: tên, tags, rating/trạng thái thiếu, link Codeforces, lý do, thời điểm dữ liệu/model và fallback cần thiết.

Các gợi ý chỉ phản ánh lịch sử tại cutoff của bundle; UI không gọi chúng là trạng thái hiện tại của tài khoản. Demo đã build hoạt động khi không có Internet nhưng cần backend/API cục bộ đang chạy; link bài mở Codeforces khi có Internet. Assets, fonts và thư viện frontend phải được chuẩn bị cục bộ, không dựa vào CDN để hoàn thành luồng demo.

### 13.2. MVP bắt buộc: fallback và giới hạn xác minh handle

- Handle nhập sai định dạng: báo lỗi nhập liệu.
- Handle không có trong dataset: báo chưa có dữ liệu offline, không suy ra tài khoản không tồn tại; cho chọn handle mẫu hoặc dùng tags/rating để xem danh sách tham khảo chung theo mục 10.3.
- Hồ sơ có sẵn nhưng ít/chưa có lịch sử hoặc chưa có embedding: dùng fallback tương ứng; thông báo thiếu bằng chứng về năng lực và nguồn score.
- Trạng thái handle không tồn tại/lỗi API đã được xác nhận ở bước thu thập có thể hiển thị kèm thời điểm kiểm tra; demo offline không xác minh lại theo thời gian thực.

Như vậy, MVP giữ khả năng nhập handle, xử lý thiếu dữ liệu và fallback của PRD, nhưng không hứa kiểm tra trực tiếp một tài khoản bất kỳ. Chọn fallback thay cho đồng bộ là cách triển khai MVP; kiểm tra tồn tại theo thời gian thực thuộc phần mở rộng.

### 13.3. Mở rộng: live synchronization theo yêu cầu

Chỉ bổ sung khi MVP offline đã hoàn tất và còn nguồn lực. Live sync hook dùng lại collector để xác minh handle, thu lịch sử, công bố snapshot/profile mới và báo trạng thái chờ/partial/failed; không xây dịch vụ hoặc hạ tầng riêng. Thiếu mạng/lỗi API thì giữ bundle cũ với timestamp hoặc dùng fallback MVP; demo không phụ thuộc việc sync thành công.

Lịch sử mới có thể dùng để lọc bài đã Accepted và tạo profile với model cũ; handle chưa có embedding vẫn dùng Content-based/fallback, không tự retrain/fold-in BPR trong request. Ghi rõ thời điểm model/dữ liệu và tách kết quả live khỏi Test đã cố định. Phần mở rộng này không phải điều kiện nghiệm thu MVP.

### 13.4. Cache, giải thích và lỗi vận hành

Backend giữ bundle/model đã nạp như tài nguyên read-only trong vòng đời process, không mutate profile/model dùng chung theo từng request. Không cần Redis hoặc cache kết quả riêng cho MVP; nếu có cache cục bộ thì khóa bằng bundle/snapshot/profile-policy versions, handle và bộ lọc, không chỉ bằng handle. React giữ trạng thái form/request/result; không lưu raw dataset, model factors hoặc tự suy ra Accepted history ngoài dữ liệu API cung cấp.

Reason codes lấy từ component score thực tế, ví dụ tương đồng tags hoặc Gap trong band. Không sinh câu “bạn yếu chủ đề này” từ dữ liệu thiếu; không dùng LLM cho phần giải thích MVP.

| Sự cố | Phạm vi | Hành vi |
| --- | --- | --- |
| API lỗi/limit | Collector batch MVP hoặc live sync mở rộng | Retry hữu hạn qua limiter; lưu partial/failed; bundle demo đã chuẩn bị không bị ảnh hưởng |
| API Python cục bộ không sẵn sàng/lỗi request | Demo MVP | React hiển thị lỗi kết nối/validation/bundle, cho thử lại; không gọi Codeforces thay thế hoặc hiển thị kết quả cũ như kết quả của bộ lọc mới |
| Handle ngoài dataset | Demo MVP | Báo chưa có dữ liệu offline, cho chọn mẫu/danh sách chung; không báo là tài khoản không tồn tại |
| Handle được nguồn xác nhận không tồn tại | Collector batch hoặc live sync mở rộng | Ghi lỗi cùng timestamp; không tạo profile rỗng như thể đã xác minh người dùng mới |
| Lịch sử thu thập chưa đủ | Pipeline MVP hoặc live sync mở rộng | Gắn cờ chất lượng; không đưa vào strict evaluation; demo nêu giới hạn |
| Bundle không khớp mapping/snapshot policy | MVP | Từ chối nạp với lỗi có thể truy vết; không ghép im lặng |
| Hết ứng viên sau bộ lọc | MVP | Trả số bài thực có và hướng dẫn điều chỉnh bộ lọc |
| Thiếu rating/năng lực | MVP | Fallback hoặc không tính metric độ khó; không gán 0 thay dữ liệu thiếu |

### 13.5. Chạy khi phát triển và khi demo đã build

| Chế độ | Cách chạy đề xuất | Phụ thuộc |
| --- | --- | --- |
| Phát triển | Vite dev server cho React; proxy `/api` sang FastAPI cục bộ để frontend dùng URL tương đối | Node và Python trong môi trường phát triển đã khóa; không cần gateway hoặc CORS wildcard |
| Demo đã build | Vite build tạo static assets; cùng backend FastAPI phục vụ assets và `/api` trên một địa chỉ cục bộ, đăng ký route API trước static mount | Python backend và frontend build/bundle đã chuẩn bị; không cần Node/Vite dev server hoặc Internet lúc trình bày |

Thiết kế proxy/build dựa trên [Vite Guide](https://vite.dev/guide/), [Vite server.proxy](https://vite.dev/config/server-options#server-proxy) và [FastAPI Static Files](https://fastapi.tiangolo.com/tutorial/static-files/). Đây là frontend và một backend monolith cùng repository, không phải yêu cầu triển khai microservices. Không mở endpoint Codeforces, collector hoặc file dataset trực tiếp cho browser.

## 14. Kiểm chứng kiến trúc khi triển khai

Các tình huống dưới đây là checklist kiểm chứng kiến trúc khi triển khai; trạng thái và bằng chứng từng phần được ghi trong PLAN, không suy đã hoàn thành từ việc có danh sách test trong tài liệu:

- Lặp trang crawl, dịch offset và retry không làm mất/nhân đôi sự kiện; raw versions vẫn giữ nguồn gốc.
- Contest Accepted trước cutoff rồi Practice lại không thành nhãn dương mới.
- Contest Accepted trong tương lai làm mất nhãn Practice sau nó nhưng không bị dùng để lọc ứng viên hoặc xây hồ sơ tại cutoff.
- Bài xuất hiện trước cutoff nhưng chưa có bằng chứng mở Practice không thành ứng viên.
- Metadata/verdict quan sát sau cutoff không được đưa vào as-of features khi không có bằng chứng lịch sử hợp lệ.
- Cùng một user có Accepted ở loại submission không dùng train vẫn bị loại bài đã giải; loại submission/đội không được âm thầm đổi thành Practice.
- Thay đổi dữ liệu sau mốc Test không làm đổi profile, model hoặc candidate list đã đóng cho mốc dự đoán đó.
- Metric có ví dụ tính tay cho thứ hạng, danh sách dưới 10, không có nhãn dương, Gap âm/dương và Challenge-Band Ratio N/A.
- Reference estimator và band không đổi giữa mô hình; tắt thành phần ablation có đúng tác dụng đã mô tả.
- Phân tích Validation ở mục 11.4 tái lập được từ dữ liệu trước cutoff và cấu hình khảo sát; nhãn tương lai chỉ tới evaluator, policy estimator/band được khóa trước Test.
- User/item mới không dùng embedding ngẫu nhiên; fallback có cờ và score source.
- Nhóm warm ở mục 11.5 khớp bằng chứng huấn luyện/artifact, độc lập với nhãn tương lai và trạng thái đủ Proficiency; đối chiếu warm dùng cùng user/candidates giữa các biến thể, số đếm/mẫu số fallback truy vết được.
- API demo gọi cùng ranking/candidate policy với một run offline trên cùng inputs; React với frontend build và backend cục bộ chạy khi không có Internet.
- MVP nạp bundle, đổi bộ lọc và xử lý handle ngoài dataset qua API cục bộ mà không gọi Codeforces/khởi tạo live sync; không gắn danh sách chung thành kết quả cá nhân hóa đã lọc Accepted.
- JSON contract kiểm tra request hợp lệ/sai, handle ngoài dataset, bundle chưa sẵn sàng, danh sách dưới 10 và fallback; UI xử lý loading/empty/error và không hiển thị response cũ sai bộ lọc.
- Candidate Coverage giữ nguyên mẫu số catalog trước lọc Practice/metadata/user; unknown, excluded và các nguyên nhân loại có số đếm nhất quán, không cộng trùng; mẫu số chưa xác minh thì không báo như coverage đầy đủ.
- Gate PENDING/REVIEW_REQUIRED không khởi chạy thực nghiệm chính hoặc tự chuyển protocol; metadata/verdict hiện tại không được tự lùi về cutoff quá khứ.

Test xác minh handle trực tiếp, gộp yêu cầu sync và công bố snapshot theo yêu cầu chỉ cần khi triển khai phần mở rộng; không là tiêu chí chặn nghiệm thu demo offline.

Đo thời gian crawl, xử lý, train, score theo lô, dung lượng dữ liệu và mức dùng RAM trong pilot. Chưa cam kết latency hoặc mức tăng metric khi chưa đo.

## 15. Truy vết về PRD và phạm vi 6–7 tuần

| Yêu cầu PRD | Thành phần đáp ứng |
| --- | --- |
| FR-01 | React nhập/chọn handle; API Python validate và tra profile cục bộ. Không có dữ liệu offline khác với tài khoản không tồn tại; xác minh/live sync Codeforces trực tiếp là mở rộng |
| FR-02 | As-of views, candidate policy và Accepted mọi loại tại cutoff của bundle; shared ranking trả tối đa 10 bài cho hồ sơ có dữ liệu. Generic fallback không được tính là đã đáp ứng gợi ý cá nhân hóa FR-02 |
| FR-03 | Metadata snapshot và item renderer |
| FR-04 | Component scores, reason codes, evidence/fallback flags |
| FR-05 | Request filters và candidate policy; không thay evaluator band |
| FR-06 | Profile missing states, cold-start và fallback cho handle ngoài dataset; không suy ra năng lực/lịch sử chưa biết |
| FR-07 | PreparedDemoBundle, React + Vite build và FastAPI cục bộ; luồng demo không cần Internet hoặc Codeforces API |
| NFR-01 | Snapshot/run manifests, mappings, environment, seeds, immutable artifacts; PreparedDemoBundle kiểm tra tương thích model/dataset/policy |
| NFR-02 | Raw retention, provenance, internal IDs, export policy |
| NFR-03 | Rate limiter/checkpoint/retry ở collector batch; React/API cục bộ xử lý lỗi kết nối, validation, bundle và fallback; live sync states thuộc mở rộng |
| NFR-04 | Availability audit, Candidate Coverage và Feasibility Gate; nhánh labels tách biệt, chronological cutoffs, không tự đổi protocol hoặc dùng dữ liệu tương lai |
| NFR-05 | Một repository, backend Python monolith/batch CPU, React + Vite và lớp API mỏng; không thêm hạ tầng phân tán |

Giữ khung mục tiêu trong PRD: tuần 1 pilot/protocol; tuần 2 pipeline; tuần 3 baseline/evaluator; tuần 4 Hybrid/ablation; tuần 5 thực nghiệm/demo; tuần 6 báo cáo/paper; tuần 7 dự phòng. Tuần 1–2 phân bổ linh hoạt theo Smoke Test → kiểm tra temporal mẫu nhỏ → pilot/G1 → dữ liệu chính/G2; Gate PASS và G2 đầy đủ mới cho phép thực nghiệm chính. Không áp quy mô dataset chính lên pilot hoặc tự coi lịch tuần 3–6 vẫn khả thi khi G2 trễ. Prospective Evaluation chỉ là đề xuất thay thế/bổ sung cần phê duyệt riêng với lịch/nguồn lực thực tế; xem các mốc review bắt buộc ở mục 15.1.

Tuần 5 ưu tiên đóng gói model/dataset, build frontend React + Vite và kiểm tra luồng API Python cục bộ khi không có Internet. Live sync cho handle mới và thí nghiệm nguồn lịch sử là phần bổ sung được cắt trước nếu thiếu thời gian; tuần 7 không mặc định dành để xây thêm các phần này. Không cắt Baseline, Hybrid, ablation bắt buộc, evaluation, quy tắc Accepted đầu tiên, chống leakage hoặc khả năng tái lập; không đổi ground truth để lấy thêm kết quả.

Nghiệm thu MVP theo PRD v0.5 gồm pipeline chạy lại được, Candidate Coverage/gate có bằng chứng và ngưỡng đã review, các mô hình/thực nghiệm bắt buộc và demo React/API Python cục bộ từ bundle với fallback đúng mục 13. Gate chưa đạt thì chưa thể khẳng định hoàn tất thực nghiệm chính. Xác minh trực tiếp tài khoản bất kỳ, đồng bộ lịch sử mới hoặc coordinator theo yêu cầu không là điều kiện hoàn thành MVP. Không đổi mục tiêu nghiên cứu, Historical Temporal Split, User Proficiency hoặc bộ metrics để vượt điều kiện dữ liệu.

### 15.1. Thời điểm bắt buộc review ảnh hưởng tới lịch khi Gate chưa đạt

- **Ngay khi phát hiện:** phải báo và yêu cầu review ảnh hưởng tới lịch khi kiểm tra temporal sơ bộ phát hiện trở ngại chặn protocol chưa có hướng xử lý có cơ sở, có REVIEW_REQUIRED, một PASS trước đó mất hiệu lực, hoặc PENDING có nguy cơ làm trượt mốc phụ thuộc. Thực hiện trước khi mở rộng thu thập hay tiếp tục công việc phụ thuộc ngoài phạm vi đã duyệt; không chờ đến hết tuần.
- **Cuối tuần 1:** nếu G1 chưa có kết luận về bước thu thập tiếp, hoặc kiểm tra temporal sơ bộ/pilot chưa đủ cơ sở để tăng quy mô, bắt buộc review lại phân bổ tuần 2 và ảnh hưởng tới các mốc sau. Đây là mốc review tiến độ, không ép pilot/Gate phải PASS vào cuối tuần 1.
- **Cuối tuần 2:** nếu G2 chưa review đầy đủ hoặc Gate chưa PASS để bắt đầu Phase 4, bắt buộc review lịch Baselines/Hybrid/Test/demo/báo cáo/paper trước khi cam kết bước sang tuần 3. Không tự coi các mốc tuần 3–6 vẫn giữ nguyên.
- **Khi hết phạm vi hoặc ngân sách kiểm chứng đã duyệt:** nếu vẫn chưa đạt, review lại kết quả và ảnh hưởng lịch trước một vòng thu thập/kiểm chứng bổ sung. Mỗi vòng phải có mục tiêu, giới hạn nguồn lực và mốc review tiếp theo; không tự gia hạn hoặc lặp crawl vô hạn.
- **Trước khi đổi kế hoạch vì Gate:** review trước khi điều chuyển thời gian sang tuần 7 dự phòng, dời hạn/mốc bàn giao, đổi phạm vi/cửa sổ/policy hoặc đề xuất Prospective Evaluation. Phải tính cả thời gian quan sát/Validation/Test của protocol thay thế, không mặc định vẫn vừa lịch cũ.

Review phải có snapshot/policy IDs, điều kiện chưa đạt và bằng chứng; số ứng viên/nhãn/user bị ảnh hưởng trong phạm vi được phép khảo sát; phương án khắc phục/thay thế, chi phí/giới hạn thu bổ sung và mốc review kế tiếp. Đối chiếu lịch cũ với lịch đề xuất cho Baselines, Hybrid, Test, demo, báo cáo/paper và dự phòng; không dùng nhãn Test để chọn lại protocol hoặc ngưỡng.

Ghi quyết định người dùng trong artifacts/manifest hiện có. Các lần review này cập nhật G1/G2 hoặc xử lý vi phạm phát sinh, không tạo một Gate/mốc G mới. Trong khi chờ, chỉ tiếp tục công việc độc lập hoặc kiểm chứng đã được cho phép; không tự coi lịch đề xuất đã được duyệt. Chi tiết thực hiện theo [PLAN §4.4](PLAN.md#gate-recovery).

## 16. Quyết định đề xuất và các điểm cần review

| Mã | Đề xuất trong architecture | Trạng thái/điều kiện |
| --- | --- | --- |
| A-01 | React + Vite (TypeScript) và API Python cục bộ; backend modular monolith giữ batch pipeline và shared scoring | React + Vite theo quyết định người dùng; đề xuất FastAPI làm adapter HTTP mỏng, frontend build phục vụ cùng backend; không thêm microservices/cloud |
| A-02 | JSON raw, Parquet snapshots, DuckDB xử lý, một writer | Đề xuất duyệt; đo tài nguyên và khóa dependency trong pilot |
| A-03 | BPR CPU qua adapter; tương tác Accepted nhị phân, Contest/Practice cùng trọng số BPR | Backend CPU đã chạy smoke tổng hợp trên Windows tại P01; mô hình trên dữ liệu thật và adapter thuộc P08, không suy khả thi nghiên cứu hoặc giả định weighted BPR được hỗ trợ |
| A-04 | Giữ Quantile-based Proficiency làm công thức ứng viên ban đầu; skill làm trơn theo tag và preference từ bài đã tương tác không đổi | Pilot bổ sung EDA ở mục 6.4 và kiểm tra giới hạn ở mục 9.3; chưa thêm attempts/success rate vào estimator hoặc scoring; tham số/evidence threshold và khả năng dùng rating fallback chỉ được chọn bằng Train/Validation theo quy trình đã duyệt |
| A-05 | Fusion CF + Topics + Difficulty, điểm độ khó ưu tiên challenge band | Đề xuất duyệt; transform CF, biên band, độ rộng và trọng số chưa khóa; chỉ chọn bằng Train/Validation |
| A-06 | Hai snapshot/nhánh Accepted cho lịch sử và nhãn; conservative Practice Availability và báo Candidate Coverage ở mục 7.3 | Evidence/catalog policy cần kiểm chứng trong pilot; thiếu bằng chứng không được nới điều kiện hoặc thu hẹp mẫu số để làm đẹp độ phủ |
| A-07 | Ưu tiên Historical Temporal Split với các mốc chung; Prospective Evaluation chỉ là phương án thay thế/bổ sung được review/phê duyệt | Pilot kiểm tra metadata/verdict/Practice và tác động mất ứng viên/nhãn; Feasibility Gate ở mục 7.4 phải PASS trước thực nghiệm chính. Không tự chuyển protocol hoặc chấp nhận leakage khi gate chưa đạt |
| A-08 | Train cá nhân CONTESTANT + PRACTICE; giữ các loại khác ở raw và kiểm tra Accepted | Đã khóa tại G2 ngày 09/11/2026; loại explicit ghost/team khỏi train, giữ all-type Accepted, không đoán alias; rejudge theo evidence policy v1 |
| A-09 | Shared reference estimator, band, evaluator và reporting theo user | Đề xuất duyệt; khóa quy tắc chọn trade-off và tổng hợp seed/bootstrap trước Test |
| A-10 | MVP xử lý handle ngoài dataset bằng trạng thái chưa có dữ liệu, chọn handle mẫu hoặc generic fallback; live synchronization thuộc mở rộng | Không suy ra tài khoản không tồn tại hoặc đã lọc đủ Accepted khi chưa có lịch sử; không retrain/fold-in BPR trong request; tách fallback khỏi full Hybrid |
| A-11 | Practice-only/Contest + Practice là thí nghiệm bổ sung | Chưa cam kết thực hiện; cần chốt việc sử dụng rating history trong nhánh Practice-only |
| A-12 | MVP gồm offline pipeline, Baseline, Hybrid/ablation, evaluation và React + Vite/API Python dùng PreparedDemoBundle; live sync/hook/coordinator không bắt buộc | Offline nghĩa là không cần Internet/Codeforces API, vẫn dùng HTTP cục bộ; giữ khả năng mở rộng cùng repository, không thêm microservices hoặc hạ tầng không cần thiết |

Evidence/catalog policy đã được duyệt dưới dạng `temporal-evidence-v1` (mục 7.5) và phải được audit lại trên pilot. Giá trị cutoffs, ngưỡng gate và tính đủ mẫu sau lọc từng là quyết định mở của pilot; đã được chốt tại G2 ngày 09/11/2026 (xem cập nhật cuối mục này), không có ngưỡng hoặc trạng thái PASS mặc định cho dataset khác. Giữ các lựa chọn tham số estimator/band đã nêu, không thêm attempts/success rate vào mô hình. Tính mới khoa học, venue/điều kiện submit paper, số thành viên và thời gian thực hiện mỗi tuần vẫn chưa xác nhận.

Architecture v0.7 giữ thiết kế và evidence policy v1 đã duyệt; tiến độ theo [PLAN v0.12](PLAN.md), checklist/bằng chứng theo các file Phase. Yêu cầu theo PRD v0.5, nguồn tham khảo theo References v0.13. Cập nhật 05/11/2026: sau G1 và phê duyệt tích hợp của người dùng, bộ dữ liệu bàn giao 1.000 users đã được kiểm tra, normalize lại từ raw, dựng as-of/candidates/nhãn và EDA trong cửa sổ phát triển 01/01–01/07/2025; kết quả và các cải tiến xử lý theo lô/trên đĩa tại [Phase 3](superpowers/plans/phases/phase03-dataset-and-protocol.md#external1000). Các thay đổi kỹ thuật giữ nguyên temporal policy, mô hình, estimator và metrics. Đợt 300 gián đoạn được giữ nguyên, không resume/crawl thêm. Các mốc khảo sát metadata chưa là cutoffs chính; ngưỡng, quy mô dataset cuối và G2 còn mở. Chưa có thực nghiệm mô hình chính hoặc tuyên bố hiệu quả; Phase 4–8 chưa bắt đầu, Gate PENDING.

Cập nhật tiến độ 08/11/2026: phương án kiểm chứng G2 tại mục 7.4/11.1 đã được người dùng đồng ý; as-of/candidates tại 01/05 và 01/07 cùng nhãn Validation tháng 5–6 đã đối chiếu raw/SQL độc lập. Có 4.239 nhãn/255 users; các ngưỡng định lượng đề xuất đạt. Gói bằng chứng tại [Phase 3 — G2](superpowers/plans/phases/phase03-dataset-and-protocol.md#g2-verification); chưa thay thế việc hoàn thiện freeze/isolation và review G2 cuối cùng. Protocol chính chưa khóa, Gate PENDING; không tạo nhãn Test hoặc chạy mô hình.

Cập nhật tiến độ 09/11/2026 sau phê duyệt G2: người dùng chấp thuận dataset/cohort/cutoffs/ngưỡng/policy và các giới hạn trong gói review. Protocol chính locked/PASS, dataset freeze `cf1000-historical-v1`, check-run-inputs thành công. Các trạng thái PENDING ở phần ghi nhận lịch sử trước quyết định giữ nguyên ngữ cảnh thời điểm; trạng thái hiện tại tại [G2 đã khóa](superpowers/plans/phases/phase03-dataset-and-protocol.md#g2-approved). Thiết kế mô hình/metrics không đổi; P07/P08 chưa bắt đầu, Test vẫn chờ G3/P10.

### Thí nghiệm bổ trợ random AC-pair A (duyệt 21/11/2026)

Người dùng chọn đánh giá khôi phục cặp AC cá nhân Contest + Practice bị giữ lại, tách khỏi Historical Temporal Split chính. Chỉ dùng lịch sử trước Test cutoff 01/07/2025, catalog temporal cố định tại 01/05/2025; random khoảng 70/15/15 theo user, split seed42, toàn bộ submissions của cặp giữ cùng tập. Features chỉ chứa lịch sử được giữ; random Validation dùng Train, random Test refit Train + Validation. Bốn phương pháp và tham số được cố định trước hai stage, model seeds0/1/2. Full candidates không lọc theo holdout AC, profile/band dùng chung trong mỗi stage; nhãn random có contract riêng, không giả lập cửa sổ thời gian.

[Recipe và kết quả tái lập](../configs/experiments/cf1000/random-ac/cf1000-random-ac-v1/README.md) ghi quy tắc làm tròn, user ít cặp, context và metrics. Run thật đã hoàn tất ngày21/11/2026. Đây không thay temporal ground truth hoặc trạng thái G2/G3; Test temporal vẫn sealed. Không quy chênh lệch metric riêng cho split hoặc tuyên bố cải thiện dự đoán tương lai.
