# Architecture — Programming Exercise Recommendation System

- Phiên bản: 0.2 — hoàn thiện phạm vi MVP, Candidate Coverage và Feasibility Gate; chờ review trước ROADMAP.
- Cơ sở yêu cầu: [PRD v0.3](PRD.md), kế thừa các quyết định nghiên cứu và các phần thiết kế đã được người dùng review.
- Phạm vi tài liệu: kiến trúc MVP và thiết kế thực nghiệm; chưa phải mã nguồn, kết quả pilot hay kế hoạch triển khai chi tiết.
- Khung nguồn lực: 6 tuần thực hiện, tuần 7 dự phòng; chưa xác nhận số thành viên và số giờ mỗi tuần.
- PRD là nguồn yêu cầu. Những lựa chọn kỹ thuật dưới đây là đề xuất để duyệt; tham số nghiên cứu chỉ được chọn bằng Train/Validation.

### Ghi chú thay đổi v0.2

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
| **Python modular monolith + batch pipeline + Streamlit** | Dùng chung logic offline/demo, phù hợp thí nghiệm và khung 6–7 tuần | Cần quản lý rõ snapshot và model bundle; demo MVP dùng dữ liệu chuẩn bị trước |
| Python backend API + frontend riêng | Tách giao diện và dịch vụ rõ | Thêm công việc API, frontend và vận hành; chưa cần cho MVP |
| Notebook làm toàn bộ hệ thống | Thuận tiện khám phá dữ liệu ban đầu | Dễ lệch logic giữa thí nghiệm và demo, khó quản lý trạng thái và tái lập |

Đề xuất chọn phương án đầu. Notebook chỉ phục vụ khám phá, không chứa bản sao riêng của logic tạo nhãn, ứng viên hoặc metric.

### 2.2. Công nghệ

| Thành phần | Đề xuất | Vai trò và giới hạn |
| --- | --- | --- |
| Ngôn ngữ | Python | Chung cho pipeline, mô hình và demo; khóa phiên bản cụ thể sau kiểm tra môi trường |
| HTTP | HTTPX, client đồng bộ | Collector gọi API theo batch để chuẩn bị dataset, qua một đầu mối có rate limit, retry và checkpoint; không bắt buộc gọi API trong demo |
| Raw storage | JSON nén + manifest | Giữ phản hồi gốc và nguồn gốc từng lần thu thập |
| Dữ liệu xử lý | Parquet; DuckDB cho truy vấn | Join theo thời gian, thống kê và tạo bộ dữ liệu trên máy cục bộ |
| Tính toán | NumPy, SciPy sparse | Ma trận tương tác thưa, vector và tính điểm theo lô |
| BPR-MF | `implicit.cpu.bpr.BayesianPersonalizedRanking` qua adapter | Tái sử dụng một backend BPR; cần xác minh cài đặt/chạy trên môi trường Windows trong pilot |
| Cấu hình | YAML; manifest JSON | Phiên bản hóa protocol, estimator, scorer và experiment |
| Demo | Streamlit | Nhập/chọn handle có trong dataset, lọc bài và xem kết quả từ model/dataset đã chuẩn bị; có fallback cho handle ngoài dataset |
| Kiểm tra | pytest | Kiểm chứng các quy tắc dữ liệu/thời gian và luồng gợi ý khi triển khai |

Chưa cài dependency hoặc chốt số phiên bản trong bước tài liệu này. Kiểm tra tương thích và khóa môi trường trước thực nghiệm; không tự thay BPR bằng thuật toán khác nếu backend gặp vấn đề.

Không cần GPU, Redis, hàng đợi phân tán, microservices hoặc dịch vụ cloud để đáp ứng MVP. Các module là ranh giới trong cùng codebase, không phải dịch vụ triển khai riêng.

### 2.3. Thành phần bắt buộc của MVP và phần mở rộng

| Hạng mục | Phạm vi | Điều kiện hoàn thành/giới hạn |
| --- | --- | --- |
| Thu thập và offline pipeline | **MVP bắt buộc** | Collector chạy batch trước demo; giữ Contest + Practice, raw data, provenance, checkpoint và quality report |
| Historical Temporal Split và tạo nhãn/ứng viên | **MVP bắt buộc** | Tái dựng theo cutoff, temporal audit, Candidate Coverage và Feasibility Gate đạt; kiểm tra Accepted mọi loại submission và ground truth Practice theo PRD/A-07 |
| Baseline và Hybrid | **MVP bắt buộc** | Popularity-based, Content-based, BPR-MF, Difficulty-aware Hybrid và bốn biến thể ablation đã thống nhất |
| Evaluation và Reproducibility | **MVP bắt buộc** | Metrics ranking/challenge, trade-off, seeds, per-user outputs và manifests; không dùng Test để chọn tham số |
| Demo từ model/dataset chuẩn bị trước | **MVP bắt buộc** | Nạp bundle hợp lệ, chọn/nhập handle trong dataset, lọc bài và xếp hạng bằng shared service; hoạt động khi không có mạng |
| Fallback và trạng thái thiếu dữ liệu | **MVP bắt buộc** | Phân biệt hồ sơ ít lịch sử, chưa có embedding và handle ngoài dataset; hiển thị giới hạn, không giả lập lịch sử đã giải |
| Live synchronization cho handle mới/cập nhật lịch sử | **Mở rộng** | Dùng lại collector và profile service qua hook nội bộ; không là điều kiện chạy demo hoặc nghiệm thu MVP |
| Practice-only so với Contest + Practice | **Thực nghiệm bổ sung** | Chỉ thực hiện khi còn nguồn lực và đã chốt định nghĩa nguồn lịch sử |
| Prospective Evaluation | **Phương án nghiên cứu thay thế/bổ sung** | Chỉ cân nhắc theo kết quả pilot và A-07; không là bước chờ dữ liệu mặc định của MVP |

Offline pipeline vẫn cần mạng khi thu thập dữ liệu Codeforces; demo sau khi chuẩn bị xong không phụ thuộc API. MVP xếp hạng theo bộ lọc trên dataset đóng gói, không bắt buộc lưu sẵn mọi danh sách top 10. Live sync, coordinator và trạng thái chờ theo yêu cầu chỉ được triển khai nếu chọn phần mở rộng.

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
    PACK --> DEMO[Streamlit offline demo]
    DEMO --> RANK
    DEMO -. Extension only .-> SYNC[Live sync hook - extension]
    SYNC -. Reuse collector .-> COL
```

`Label builder` chỉ xuất dữ liệu cho evaluator; trainer, profile builder và ranking service không nhận đường dẫn/đối tượng nhãn tương lai. Dùng chung candidate policy và ranking service giữa offline và demo để giảm khác biệt hành vi.

Các cạnh liền là luồng MVP; cạnh nét đứt chỉ phần mở rộng live sync. Prepared demo bundle chứa model và dữ liệu as-of cần thiết cho các handle mẫu, không chứa nhãn tương lai làm đầu vào xếp hạng. MVP không khởi tạo live sync hook.

## 4. Ranh giới module và hợp đồng dữ liệu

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
| `demo` | Prepared demo bundle, handle, bộ lọc | UI state và danh sách bài | Nạp dữ liệu chuẩn bị trước, gọi shared service, xử lý fallback; không gọi API hoặc huấn luyện lại trong luồng MVP |

Một scorer nhận cùng danh sách candidate IDs và trả điểm cho từng ID cùng cờ khả dụng/nguồn fallback. Scorer không được tự tạo ground truth hoặc loại bài bằng lịch sử tương lai.

Live sync là adapter mở rộng gọi lại `ingestion`, `datasets` và `profiles` trong cùng codebase; module MVP không phụ thuộc adapter này. Chưa cần tiến trình worker hoặc dịch vụ điều phối riêng cho demo.

Các đối tượng chung cần có:

- **AsOfDataset:** snapshot ID, cutoff UTC, policy versions, các view chỉ chứa dữ liệu hợp lệ; không có nhãn tương lai.
- **UserProfile:** user ID, cutoff, global proficiency, skills theo tag, topic preferences, evidence counts, missing flags, estimator version và nguồn dữ liệu.
- **ModelBundle:** model ID, training cutoff, snapshot/split IDs, scorer configs, estimator/normalizer artifacts, mapping IDs, environment và checksums.
- **PreparedDemoBundle:** model bundle ID, dataset snapshot ID/cutoff, metadata, profiles/history và danh sách handle đã chuẩn bị; manifest kiểm tra mappings và policy tương thích. Có thể tham chiếu các artifact cục bộ đã đóng gói thay vì sao chép toàn bộ dataset nghiên cứu.
- **RecommendationRequest:** handle/user ID, `k` từ 1 đến 10, topic/rating filters, model bundle ID và context thời gian.
- **RecommendationResult:** status, result mode (`personalized`, `generic_fallback` hoặc `unavailable_offline`), tối đa `k` items, component scores, reason codes, số ứng viên, số kết quả, data/model timestamps và fallback flags.

Đây là hợp đồng module nội bộ, chưa yêu cầu REST API. Demo không hiển thị toàn bộ manifest hoặc thông tin huấn luyện nếu không giúp người dùng chọn bài.

## 5. Lưu trữ, định danh và provenance

### 5.1. Ba lớp dữ liệu

1. **Raw:** phản hồi API bất biến theo từng request; giữ cả bản ghi ngoài phạm vi mô hình.
2. **Processed:** Parquet có schema/version, tạo lại được từ raw và policy; gồm lịch sử nhiều phiên bản khi dữ liệu thay đổi.
3. **Artifacts:** dữ liệu chia thời gian, mô hình, estimator, danh sách xếp hạng và metrics theo từng run; không ghi đè một run đã hoàn tất.

Đề xuất cây thư mục khi triển khai, chưa tạo ở bước hiện tại:

```text
configs/                 # protocol, profiles, models, experiments
src/pers/                # các module ở mục 4
tests/                   # kiểm chứng dữ liệu, scoring, evaluation, demo
data/raw/                # response gốc + manifest theo crawl
data/processed/          # Parquet theo snapshot
data/splits/             # views/IDs theo cutoff; labels tách riêng
artifacts/models/        # bundle bất biến
artifacts/runs/          # cấu hình, per-user outputs, metrics, audit
artifacts/demo/          # gói mẫu để demo không cần mạng
docs/                    # PRD và architecture
```

Không đưa raw data, khóa ánh xạ handle hoặc artifact lớn vào Git theo mặc định. Git quản lý mã nguồn/cấu hình; manifest ghi checksum để truy vết dữ liệu bên ngoài Git.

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

Ghi output vào vùng staging theo run ID, kiểm tra checksum/schema rồi công bố manifest hoàn tất; consumer chỉ đọc run đã hoàn tất. Trong MVP, collector và việc chuẩn bị bundle chạy batch ngoài luồng UI; demo chỉ đọc artifact đã công bố. Nếu triển khai live sync mở rộng, gộp yêu cầu trùng handle và thực hiện tuần tự qua hook/coordinator nội bộ, không để mỗi Streamlit session tự tạo collector riêng; không thêm hàng đợi hoặc dịch vụ phân tán.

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

Pilot phải kiểm tra thực tế độ ổn định phân trang và độ đầy đủ lịch sử trên 50–100 người dùng trước khi tăng lên quy mô đề xuất trong PRD. Không suy ra đã thu thập đủ chỉ từ việc nhận HTTP 200.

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

Kết hợp bằng chứng này với trạng thái/phạm vi contest và dữ liệu danh mục trước cutoff theo policy cần xác minh trong pilot. Không dùng một lượt Practice xảy ra sau `t` để đưa bài vào ứng viên tại `t`, cũng không chỉ lấy contest start/end để tự gán thời điểm mở Practice. Chỉ bài confirmed và không có bằng chứng hạn chế tại cutoff mới vào strict evaluation; công bố số bài bị mất vì quy tắc bảo thủ.

#### Candidate Coverage bắt buộc trong pilot

Tại mỗi cutoff `t` được khảo sát, cố định phạm vi catalog và nguồn tái dựng, rồi báo các tập/số đếm sau. Mỗi bài chỉ đếm một lần; không dùng lịch sử Accepted hoặc bộ lọc riêng của từng user để thu hẹp mẫu số catalog.

| Tập/số đếm | Định nghĩa |
| --- | --- |
| `Catalog(t)` / `N_catalog(t)` | Tập/số bài thuộc catalog trong phạm vi đã chốt tại `t`, trước lọc Practice Availability, metadata đủ dùng, Accepted của user và bộ lọc UI. Không mặc định danh mục crawl hiện tại chính là catalog quá khứ |
| `PracticeConfirmed(t)` / `N_practice_confirmed(t)` | Bài trong `Catalog(t)` có bằng chứng đã mở Practice trước cutoff, thỏa policy truy cập; không chỉ dựa vào thời điểm công bố hoặc kết thúc contest |
| `PracticeUnknown(t)` / `N_practice_unknown(t)` | Bài trong `Catalog(t)` chưa có đủ bằng chứng Practice trước cutoff; không đưa vào strict candidates |
| `PracticeExcluded(t)` / `N_practice_excluded(t)` | Bài trong `Catalog(t)` có bằng chứng không đáp ứng điều kiện Practice tại cutoff, chẳng hạn chưa mở hoặc có hạn chế truy cập |
| `GlobalCandidates(t)` / `N_global_candidates(t)` | Phần của `PracticeConfirmed(t)` còn lại sau các điều kiện chung của bộ đánh giá chính, gồm metadata/rating cần thiết có nguồn thời gian hợp lệ; chưa loại bài đã giải theo từng user |

**Công thức:** `CandidateCoverage(t) = N_global_candidates(t) / N_catalog(t)`, có thể báo thêm dưới dạng phần trăm. Nếu `N_catalog(t) = 0` hoặc chưa xác định được mẫu số đáng tin cậy thì báo N/A cùng nguyên nhân, không gán 0/100% hoặc chỉ chia cho số bài đã xác minh Practice.

Candidate Coverage là chỉ số chất lượng/độ phủ dữ liệu cho pilot, không thay metrics đánh giá khuyến nghị đã thống nhất. Báo riêng `N_practice_confirmed`, `N_practice_unknown`, `N_practice_excluded` để thấy mất bao phủ do bằng chứng Practice, và số bài tiếp tục bị loại vì metadata/rating để thấy mất bao phủ ở các bước sau. Khi các trạng thái đã được phân loại đầy đủ, ba nhóm Practice phải phân hoạch `Catalog(t)`; số ứng viên cuối không được lớn hơn số bài confirmed.

Báo số bài bị loại theo từng nguyên nhân, ví dụ thiếu bằng chứng Practice, xác nhận chưa mở/bị hạn chế, thiếu rating hoặc metadata bắt buộc không xác minh được tại cutoff. Quy định thứ tự gán một nguyên nhân chính để tổng số bài bị loại bằng `N_catalog(t) − N_global_candidates(t)`; nếu báo nhiều nguyên nhân cùng lúc phải ghi rõ các nhóm có thể chồng lặp, không cộng chúng như các bài khác nhau. Báo thêm phân bố số ứng viên mỗi user sau lọc Accepted và số nhãn Practice bị mất để phục vụ gate, không thay mẫu số Candidate Coverage bằng số ứng viên từng user.

Trường hợp chưa xác minh được một bài đã thuộc catalog tại cutoff hay chưa phải được báo riêng là **catalog membership chưa rõ**, cùng số lượng và phạm vi nguồn khảo sát. Không âm thầm bỏ nhóm này để làm đẹp độ phủ. Nếu chỉ tái dựng được một phần catalog, ghi rõ mẫu số/coverage chỉ có điều kiện trên phần đó, không gọi là độ phủ toàn bộ Codeforces; việc dùng phạm vi giới hạn cho thực nghiệm chính phải được review trong gate. Không tự thu hẹp catalog sau khi nhìn kết quả Test.

Pilot phải đánh giá khả năng cải thiện độ phủ bằng **nguồn chính thức** trong phạm vi API/quyền truy cập cho phép: khảo sát thêm lịch sử từ `user.status`/`contest.status` để tìm bằng chứng Practice có event time trước cutoff; đối chiếu thông tin contest và các snapshot chính thức có mốc thời gian phù hợp nếu có. So sánh số bài được xác minh thêm trên cùng catalog/cutoff và ghi chi phí thu thập. Bản ghi crawl sau cutoff chỉ được dùng tái dựng khi provenance và ngữ nghĩa thời gian đã được xác minh; rating/tags/verdict hiện tại không tự trở thành phiên bản lịch sử, và một lượt Practice sau cutoff không phải bằng chứng cho trước cutoff. Thêm nguồn dữ liệu không được làm nới Practice Availability; thiếu bằng chứng vẫn giữ unknown/excluded theo policy.

### 7.4. Feasibility Gate cho Historical Temporal Split

Gate là bước đánh giá khả thi của dữ liệu/protocol trong pilot, không phải mô hình hoặc dịch vụ mới. Hiện chưa có dữ liệu/kết quả để kết luận gate đã đạt. Dùng giai đoạn thăm dò/Train–Validation và temporal audit để chốt điều kiện; không dùng kết quả mô hình hoặc nhãn Test để điều chỉnh ngưỡng, cutoff hay cách chọn cohort.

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

Các ngưỡng định lượng cần chốt gồm `coverage_min` cho Candidate Coverage tại từng cutoff, `candidates_per_user_min` cho điều kiện user đủ ứng viên, `users_min` và `practice_labels_min` cho quy mô đánh giá hợp lệ trong phạm vi pilot. Giá trị, đơn vị, cách áp dụng và tỷ lệ user bị loại phải được đề xuất từ dữ liệu pilot rồi review/phê duyệt **trước thực nghiệm chính**, không tự đặt số trong tài liệu hoặc suy từ NDCG/Recall trên Test. Không mặc định mỗi user phải có đúng 10 ứng viên; FR-02 vẫn cho phép trả ít hơn 10 bài. Ngưỡng chưa được chốt hoặc phạm vi catalog chưa được review thì gate chưa đạt.

Trạng thái gate và hành động:

- **PENDING:** thiếu audit, ngưỡng hoặc quyết định review. Chưa chạy thực nghiệm chính hoặc tuyên bố protocol đã khả thi; tiếp tục thu thập/kiểm chứng trong pilot.
- **PASS:** bằng chứng đáp ứng các điều kiện trên, các ngưỡng đã được review đều đạt và phạm vi/giới hạn đã được chấp thuận. Tiếp tục Historical Temporal Split với cohort/cutoffs/policy được khóa; PASS không đồng nghĩa đã chứng minh không còn mọi nguồn thiên lệch hoặc leakage ngoài khả năng kiểm chứng.
- **REVIEW_REQUIRED:** có điều kiện không đạt, nguy cơ dùng dữ liệu tương lai chưa giải quyết hoặc mẫu còn lại không đủ. Dừng phần thực nghiệm chính bị ảnh hưởng và báo nguyên nhân; có thể tiếp tục kiểm chứng/thu thập bằng chứng từ nguồn chính thức trong phạm vi pilot và policy đã duyệt. Nếu cần thay phạm vi/cửa sổ, policy của thực nghiệm chính hoặc dùng protocol thay thế, phải đề xuất để người dùng review/phê duyệt trước; không tự chuyển sang Prospective Evaluation hoặc chấp nhận leakage để vượt gate.

Ghi trạng thái, bằng chứng và quyết định trong artifacts/manifest hiện có. Sau khi khóa protocol, nếu audit tiếp theo phát hiện vi phạm thì quay lại review phần bị ảnh hưởng; không sửa Test theo kết quả đã xem hoặc tiếp tục báo như thể gate vẫn đạt. Gate/pilot và các số đếm ở đây là yêu cầu dự kiến, chưa phải kết quả đã đo.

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

### 8.3. Participant types và dữ liệu đội

Raw giữ mọi loại hoạt động. Đề xuất train chính ban đầu dùng tương tác cá nhân `CONTESTANT` và `PRACTICE`; Accepted trên các loại khác vẫn tham gia kiểm tra lịch sử đã giải/Accepted đầu tiên. `VIRTUAL`, `OUT_OF_COMPETITION`, `MANAGER`, ghost và team được giữ, thống kê và chưa tự gán vào Contest hoặc Practice.

Việc mở rộng tập train sang các loại trên cần policy được review sau pilot. Không dùng Accepted theo đội làm bằng chứng chắc chắn về năng lực cá nhân; bằng chứng đã giải gắn với handle/thành viên vẫn được giữ để kiểm tra điều kiện theo PRD. Nhãn dương đánh giá cá nhân cần loại trường hợp đội hoặc attribution không rõ theo policy công bố trước Test.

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
| Item không có embedding train | BPR dùng normalized popularity fallback đã khóa; Hybrid vẫn tính được Topics/Difficulty khi đủ metadata; ghi score source |
| User có lịch sử đã chuẩn bị nhưng chưa có embedding train | Dùng Content-based/fallback trên lịch sử đã đóng gói; không tự giả lập embedding hoặc retrain trong request, ghi rõ chưa dùng đủ Hybrid |
| Chưa đủ năng lực ước lượng | Không tạo Difficulty score giả; dùng thành phần còn khả dụng, chuẩn hóa lại trọng số theo policy đã khóa và ghi fallback |
| Không có lịch sử nhưng người dùng chọn tags/rating | Lọc theo lựa chọn rồi xếp popularity; lựa chọn rating là tự khai/bộ lọc, không coi là năng lực đã đo |
| Handle ngoài dataset chuẩn bị trước | Trả `unavailable_offline`, cho chọn handle mẫu hoặc xem `generic_fallback` theo tags/rating; không tự crawl, không kết luận tài khoản không tồn tại |
| Không có dữ liệu hoặc không đủ ứng viên | Trả ít hơn 10 hoặc danh sách rỗng, kèm lý do; không lặp bài hoặc nới điều kiện chưa Accepted |

Không dùng ngẫu nhiên item factors chưa được huấn luyện như điểm cold-start. Offline báo cáo tỷ lệ fallback và kết quả theo nhóm; cùng policy eligibility cho mọi mô hình. Trường hợp thiếu đủ feature cho full Hybrid cần được nhận diện, không gọi fallback là dự đoán đầy đủ của Hybrid.

Nếu handle ngoài dataset chưa có lịch sử đã giải, `generic_fallback` là danh sách tham khảo chung, không gắn với hồ sơ handle và không được trình bày như đã kiểm tra bài chưa Accepted của người đó. Danh sách này không được dùng để tuyên bố đã đáp ứng FR-02 cho handle chưa có dữ liệu hoặc trộn vào metrics cá nhân hóa. Với hồ sơ đã chuẩn bị, vẫn loại đầy đủ Accepted đã biết theo cutoff, kể cả khi scoring phải fallback.

## 11. Thiết kế huấn luyện và thực nghiệm

### 11.1. Chronological Split

Protocol chính là **Historical Temporal Split**. Sau pilot, chọn hai mốc chung trong quá khứ `t_train < t_test` và điểm kết thúc `t_end` nằm trong phạm vi lịch sử đã thu thập, với `t_test < t_end`. Train chỉ dùng dữ liệu được tái dựng là khả dụng trước `t_train`; Validation dự đoán tại `t_train`, nhận nhãn trong `[t_train, t_test)`. Sau khi khóa cấu hình, có thể refit trên lịch sử hợp lệ trước `t_test`; Test dự đoán tại `t_test`, nhận nhãn trong `[t_test, t_end)`.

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
- Run manifest chứa config đầy đủ, hash cấu hình, snapshot/split/policy IDs, chế độ Historical/Prospective Evaluation, temporal audit/Candidate Coverage, trạng thái/ngưỡng/bằng chứng và quyết định review của Feasibility Gate, các giả định tái dựng, code revision, environment, training/model timestamps, seeds, normalizer/estimator IDs, candidate/label counts và fallback counts.

## 12. Evaluator và ý nghĩa metrics

| Đầu ra | Định nghĩa triển khai đề xuất | Trường hợp cần công bố |
| --- | --- | --- |
| NDCG@10 | Binary relevance theo ground truth Practice, log discount, IDCG theo số nhãn dương và k = 10 | Người không có nhãn dương được loại khỏi macro ranking và đếm riêng |
| Recall@10 | Số nhãn dương trong top 10 chia tổng nhãn dương hợp lệ | Danh sách dưới 10 không được lấp bằng bài trùng |
| Difficulty Gap | Gap có dấu cho từng item theo reference estimator; lưu cả mean và phân vị phân bố | Mean có thể triệt tiêu âm/dương; không diễn giải càng gần 0 càng tốt |
| Challenge-Band Ratio | Số bài được gợi ý nằm trong band chia số bài được gợi ý có đủ rating/năng lực | Không có mẫu hợp lệ thì N/A; báo độ dài danh sách, số mẫu và tỷ lệ thiếu |
| Ranking–Challenge Trade-off | Bảng/đồ thị NDCG/Recall cùng Challenge-Band Ratio và phân bố Gap theo cấu hình đã khóa | Không mặc định một composite score hoặc suy ra hiệu quả học tập |

Các metric độ khó tính trên toàn bộ bài được gợi ý đủ bằng chứng, không chỉ bài người dùng thực sự Accepted. Dùng cùng reference estimator/band và mẫu đủ điều kiện khi so sánh các mô hình; báo khác biệt mẫu so với ranking. Macro-average theo người dùng; giữ per-user outputs để kiểm tra và bootstrap.

Bootstrap theo user cho chênh lệch giữa hai cấu hình trên cùng tập user; báo riêng biến động giữa seed. Kế hoạch tổng hợp seed/bootstrap phải khóa trước Test, không chọn cách tổng hợp theo kết quả đẹp hơn. Coverage và đa dạng tags là thống kê bổ trợ như PRD.

**Difficulty Suitability** được đánh giá gián tiếp bằng các **proxy metrics**, gồm Difficulty Gap và Challenge-Band Ratio, phụ thuộc vào estimator năng lực và định nghĩa challenge band. Challenge-Band Ratio cao chỉ cho biết nhiều bài gợi ý nằm trong khoảng theo proxy đã chọn; nó không chứng minh khoảng đó phù hợp sư phạm, xác suất giải đúng cao hoặc người dùng thực sự tiến bộ. Giữ nguyên công thức, mẫu số, cách tổng hợp và protocol Evaluation ở trên.

Difficulty score và Challenge-Band Ratio cùng dựa trên proxy nên không phải hai bằng chứng độc lập; giới hạn của Quantile-based Proficiency ở mục 9.3 cũng ảnh hưởng cách diễn giải các metric này. Nếu chưa có mô hình xác suất và kiểm chứng calibration, không công bố Predicted Solvability dưới dạng xác suất. Không suy từ bất kỳ bảng offline nào rằng Actual Learning Improvement đã xảy ra; báo proxy độ khó cùng metrics ranking và các giới hạn, không dùng chúng thay cho bằng chứng về xác suất giải đúng hoặc tiến bộ học tập.

## 13. Luồng demo và trạng thái vận hành

### 13.1. MVP bắt buộc: demo bằng bundle chuẩn bị trước

1. Khi khởi động, nạp PreparedDemoBundle đã kiểm tra schema, mappings, model và policy; có sẵn các handle đại diện cho đủ/ít lịch sử và các tình huống fallback.
2. Người dùng nhập hoặc chọn handle; kiểm tra định dạng và tra cứu trong dataset cục bộ. Handle có sẵn dùng profile/history đã chuẩn bị; handle ngoài dataset đi theo mục 13.2.
3. Áp bộ lọc chủ đề/rating lên dữ liệu snapshot, gọi shared candidate/ranking service và trả tối đa 10 bài. Không gọi Codeforces, cập nhật dataset hoặc huấn luyện lại trong thao tác này.
4. UI hiển thị tên, tags, rating hoặc trạng thái thiếu, link Codeforces, lý do gợi ý, thời điểm dữ liệu/model và trạng thái ước lượng/fallback cần thiết.

Các gợi ý chỉ phản ánh lịch sử đã biết tại cutoff của bundle; UI không gọi chúng là trạng thái luyện tập hiện tại của tài khoản. Demo vẫn hoạt động khi không có mạng; link bài có thể mở Codeforces khi người dùng có kết nối.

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

Cache MVP được khóa bằng bundle ID, snapshot ID, profile/policy version, handle và bộ lọc; không chỉ khóa bằng handle. Resource model được dùng như đối tượng chỉ đọc, không mutate để phục vụ một session khác; cache dùng chung trong Streamlit cần bảo đảm an toàn đồng thời. [Streamlit caching](https://docs.streamlit.io/develop/concepts/architecture/caching).

Reason codes lấy từ component score thực tế, ví dụ tương đồng tags hoặc Gap trong band. Không sinh câu “bạn yếu chủ đề này” từ dữ liệu thiếu; không dùng LLM cho phần giải thích MVP.

| Sự cố | Phạm vi | Hành vi |
| --- | --- | --- |
| API lỗi/limit | Collector batch MVP hoặc live sync mở rộng | Retry hữu hạn qua limiter; lưu partial/failed; bundle demo đã chuẩn bị không bị ảnh hưởng |
| Handle ngoài dataset | Demo MVP | Báo chưa có dữ liệu offline, cho chọn mẫu/danh sách chung; không báo là tài khoản không tồn tại |
| Handle được nguồn xác nhận không tồn tại | Collector batch hoặc live sync mở rộng | Ghi lỗi cùng timestamp; không tạo profile rỗng như thể đã xác minh người dùng mới |
| Lịch sử thu thập chưa đủ | Pipeline MVP hoặc live sync mở rộng | Gắn cờ chất lượng; không đưa vào strict evaluation; demo nêu giới hạn |
| Bundle không khớp mapping/snapshot policy | MVP | Từ chối nạp với lỗi có thể truy vết; không ghép im lặng |
| Hết ứng viên sau bộ lọc | MVP | Trả số bài thực có và hướng dẫn điều chỉnh bộ lọc |
| Thiếu rating/năng lực | MVP | Fallback hoặc không tính metric độ khó; không gán 0 thay dữ liệu thiếu |

## 14. Kiểm chứng kiến trúc khi triển khai

Không chạy các kiểm chứng phần mềm dưới đây ở bước viết tài liệu. Đây là các tình huống cần được hiện thực hóa bằng test dữ liệu/domain và integration test khi có mã nguồn:

- Lặp trang crawl, dịch offset và retry không làm mất/nhân đôi sự kiện; raw versions vẫn giữ nguồn gốc.
- Contest Accepted trước cutoff rồi Practice lại không thành nhãn dương mới.
- Contest Accepted trong tương lai làm mất nhãn Practice sau nó nhưng không bị dùng để lọc ứng viên hoặc xây hồ sơ tại cutoff.
- Bài xuất hiện trước cutoff nhưng chưa có bằng chứng mở Practice không thành ứng viên.
- Metadata/verdict quan sát sau cutoff không được đưa vào as-of features khi không có bằng chứng lịch sử hợp lệ.
- Cùng một user có Accepted ở loại submission không dùng train vẫn bị loại bài đã giải; loại submission/đội không được âm thầm đổi thành Practice.
- Thay đổi dữ liệu sau mốc Test không làm đổi profile, model hoặc candidate list đã đóng cho mốc dự đoán đó.
- Metric có ví dụ tính tay cho thứ hạng, danh sách dưới 10, không có nhãn dương, Gap âm/dương và Challenge-Band Ratio N/A.
- Reference estimator và band không đổi giữa mô hình; tắt thành phần ablation có đúng tác dụng đã mô tả.
- User/item mới không dùng embedding ngẫu nhiên; fallback có cờ và score source.
- Demo gọi cùng ranking/candidate policy với một run offline trên cùng inputs; chế độ mẫu chạy khi không có mạng.
- MVP nạp bundle, đổi bộ lọc và xử lý handle ngoài dataset mà không gọi API/khởi tạo live sync; không gắn danh sách tham khảo chung thành kết quả cá nhân hóa đã lọc Accepted.
- Candidate Coverage giữ nguyên mẫu số catalog trước lọc Practice/metadata/user; unknown, excluded và các nguyên nhân loại có số đếm nhất quán, không cộng trùng; mẫu số chưa xác minh thì không báo như coverage đầy đủ.
- Gate PENDING/REVIEW_REQUIRED không khởi chạy thực nghiệm chính hoặc tự chuyển protocol; metadata/verdict hiện tại không được tự lùi về cutoff quá khứ.

Test xác minh handle trực tiếp, gộp yêu cầu sync và công bố snapshot theo yêu cầu chỉ cần khi triển khai phần mở rộng; không là tiêu chí chặn nghiệm thu demo offline.

Đo thời gian crawl, xử lý, train, score theo lô, dung lượng dữ liệu và mức dùng RAM trong pilot. Chưa cam kết latency hoặc mức tăng metric khi chưa đo.

## 15. Truy vết về PRD và phạm vi 6–7 tuần

| Yêu cầu PRD | Thành phần đáp ứng |
| --- | --- |
| FR-01 | MVP nhập/chọn handle, kiểm tra định dạng và tra profile trong dataset; không có dữ liệu offline khác với tài khoản không tồn tại. Xác minh/live sync trực tiếp là mở rộng |
| FR-02 | As-of views, candidate policy và Accepted mọi loại tại cutoff của bundle; shared ranking trả tối đa 10 bài cho hồ sơ có dữ liệu. Generic fallback không được tính là đã đáp ứng gợi ý cá nhân hóa FR-02 |
| FR-03 | Metadata snapshot và item renderer |
| FR-04 | Component scores, reason codes, evidence/fallback flags |
| FR-05 | Request filters và candidate policy; không thay evaluator band |
| FR-06 | Profile missing states, cold-start và fallback cho handle ngoài dataset; không suy ra năng lực/lịch sử chưa biết |
| FR-07 | PreparedDemoBundle và luồng demo mặc định chạy không cần mạng |
| NFR-01 | Snapshot/run manifests, mappings, environment, seeds, immutable artifacts; PreparedDemoBundle kiểm tra tương thích model/dataset/policy |
| NFR-02 | Raw retention, provenance, internal IDs, export policy |
| NFR-03 | Rate limiter/checkpoint/retry ở collector batch, lỗi bundle và fallback demo; sync states theo yêu cầu thuộc mở rộng |
| NFR-04 | Availability audit, Candidate Coverage và Feasibility Gate; nhánh labels tách biệt, chronological cutoffs, không tự đổi protocol hoặc dùng dữ liệu tương lai |
| NFR-05 | Một codebase, batch CPU, shared scoring, demo nhẹ |

Giữ các mốc tuần trong PRD: tuần 1 pilot/protocol; tuần 2 pipeline; tuần 3 baseline/evaluator; tuần 4 Hybrid/ablation; tuần 5 thực nghiệm/demo; tuần 6 báo cáo/paper; tuần 7 dự phòng. Tuần 1 kiểm tra EDA User Proficiency, tái dựng dữ liệu/metadata quá khứ, Candidate Coverage và nguy cơ leakage, đồng thời review tiêu chí/ngưỡng gate. Tuần 2 cố định snapshot, các mốc chia chung và policy cho thực nghiệm chính sau khi gate PASS; chưa đạt thì dừng phần bị ảnh hưởng để review phương án. Prospective Evaluation thay thế/bổ sung chỉ thực hiện sau phê duyệt, với lịch/nguồn lực riêng trong khung thời gian này.

Tuần 5 ưu tiên đóng gói model/dataset đã chuẩn bị và hoàn tất demo offline. Live sync cho handle mới và thí nghiệm nguồn lịch sử là phần bổ sung được cắt trước nếu thiếu thời gian; tuần 7 không mặc định dành để xây thêm các phần này. Không cắt Baseline, Hybrid, ablation bắt buộc, evaluation, quy tắc Accepted đầu tiên, chống leakage hoặc khả năng tái lập; không đổi ground truth để lấy thêm kết quả.

Nghiệm thu MVP theo PRD v0.3 gồm pipeline chạy lại được, Candidate Coverage/gate có bằng chứng và ngưỡng đã review, các mô hình/thực nghiệm bắt buộc và demo offline từ bundle với fallback đúng mục 13. Gate chưa đạt thì chưa thể khẳng định hoàn tất thực nghiệm chính. Xác minh trực tiếp tài khoản bất kỳ, đồng bộ lịch sử mới hoặc coordinator theo yêu cầu không là điều kiện hoàn thành MVP. Không đổi mục tiêu nghiên cứu, Historical Temporal Split, User Proficiency hoặc bộ metrics để vượt điều kiện dữ liệu.

## 16. Quyết định đề xuất và các điểm cần review

| Mã | Đề xuất trong architecture | Trạng thái/điều kiện |
| --- | --- | --- |
| A-01 | Modular monolith Python, batch offline + Streamlit với model/dataset chuẩn bị trước | Ưu tiên MVP offline theo quyết định người dùng; không tạo backend/frontend hoặc hạ tầng riêng |
| A-02 | JSON raw, Parquet snapshots, DuckDB xử lý, một writer | Đề xuất duyệt; đo tài nguyên và khóa dependency trong pilot |
| A-03 | BPR CPU qua adapter; tương tác Accepted nhị phân, Contest/Practice cùng trọng số BPR | Đề xuất duyệt; xác minh backend trên Windows; không giả định weighted BPR được hỗ trợ |
| A-04 | Giữ Quantile-based Proficiency làm công thức ứng viên ban đầu; skill làm trơn theo tag và preference từ bài đã tương tác không đổi | Pilot bổ sung EDA ở mục 6.4 và kiểm tra giới hạn ở mục 9.3; chưa thêm attempts/success rate vào estimator hoặc scoring; tham số/evidence threshold và khả năng dùng rating fallback chỉ được chọn bằng Train/Validation theo quy trình đã duyệt |
| A-05 | Fusion CF + Topics + Difficulty, điểm độ khó ưu tiên challenge band | Đề xuất duyệt; transform CF, biên band, độ rộng và trọng số chưa khóa; chỉ chọn bằng Train/Validation |
| A-06 | Hai snapshot/nhánh Accepted cho lịch sử và nhãn; conservative Practice Availability và báo Candidate Coverage ở mục 7.3 | Evidence/catalog policy cần kiểm chứng trong pilot; thiếu bằng chứng không được nới điều kiện hoặc thu hẹp mẫu số để làm đẹp độ phủ |
| A-07 | Ưu tiên Historical Temporal Split với các mốc chung; Prospective Evaluation chỉ là phương án thay thế/bổ sung được review/phê duyệt | Pilot kiểm tra metadata/verdict/Practice và tác động mất ứng viên/nhãn; Feasibility Gate ở mục 7.4 phải PASS trước thực nghiệm chính. Không tự chuyển protocol hoặc chấp nhận leakage khi gate chưa đạt |
| A-08 | Train cá nhân CONTESTANT + PRACTICE; giữ các loại khác ở raw và kiểm tra Accepted | Đề xuất mapping ban đầu; xử lý Virtual/Out-of-competition/Manager/team/ghost và rejudge phải khóa trước Test |
| A-09 | Shared reference estimator, band, evaluator và reporting theo user | Đề xuất duyệt; khóa quy tắc chọn trade-off và tổng hợp seed/bootstrap trước Test |
| A-10 | MVP xử lý handle ngoài dataset bằng trạng thái chưa có dữ liệu, chọn handle mẫu hoặc generic fallback; live synchronization thuộc mở rộng | Không suy ra tài khoản không tồn tại hoặc đã lọc đủ Accepted khi chưa có lịch sử; không retrain/fold-in BPR trong request; tách fallback khỏi full Hybrid |
| A-11 | Practice-only/Contest + Practice là thí nghiệm bổ sung | Chưa cam kết thực hiện; cần chốt việc sử dụng rating history trong nhánh Practice-only |
| A-12 | MVP bắt buộc gồm offline pipeline, Baseline, Hybrid/ablation, evaluation và demo từ PreparedDemoBundle; live sync/hook/coordinator không bắt buộc | Đã phân định theo quyết định MVP Simplification của người dùng; giữ khả năng mở rộng trong cùng codebase, không thêm microservices hoặc hạ tầng không cần thiết |

Các quyết định còn mở cho pilot gồm evidence/catalog policy, mức tái dựng quá khứ, giá trị các ngưỡng gate và tính đủ mẫu sau lọc; không có ngưỡng hoặc trạng thái PASS mặc định. Giữ các lựa chọn tham số estimator/band đã nêu, không thêm attempts/success rate vào mô hình. Tính mới khoa học, venue/điều kiện submit paper, số thành viên và thời gian thực hiện mỗi tuần vẫn chưa xác nhận.

Không có kết quả pilot/thực nghiệm hoặc tuyên bố về hiệu quả mô hình trong tài liệu này. Architecture v0.2 và PRD v0.3 đã được đồng bộ về phạm vi MVP, yêu cầu và nghiệm thu, đang chờ người dùng review các cập nhật trước khi lập ROADMAP. Dừng ở tài liệu; chưa tạo ROADMAP, scaffold, cài dependency hoặc viết mã sản phẩm trong bước hiện tại.
