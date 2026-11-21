# PRD — Programming Exercise Recommendation System

- Phiên bản: 0.5 — đồng bộ tài liệu trước triển khai; giữ nguyên phạm vi và các quyết định nghiên cứu.
- Ngày tạo: 19/10/2026.
- Ngày cập nhật: 24/10/2026.
- Lịch sử v0.2: thống nhất mục tiêu Solvability–Appropriate Challenge, dùng lịch sử Contest + Practice và đánh giá trên Accepted đầu tiên thuộc Practice trong tương lai.
- Thời gian dự kiến: 6 tuần thực hiện, tuần thứ 7 làm dự phòng.
- Bối cảnh: đồ án cuối kỳ môn Hệ khuyến nghị; theo thông tin người học cung cấp, submit paper được cộng 0.5 điểm, không phụ thuộc kết quả accept.
- Đã xác nhận: nguồn dữ liệu Codeforces; bắt đầu làm dần từ bây giờ; các quyết định nghiên cứu tại mục 12.
- Giả định lập kế hoạch: phạm vi đủ gọn cho một người. Quy mô nhóm và số giờ mỗi tuần chưa được xác nhận.

### Ghi chú thay đổi v0.5

- Đồng bộ trạng thái và tham chiếu với [Architecture v0.6](ARCHITECTURE.md), [PLAN v0.9](PLAN.md) và [References v0.12](REFERENCES.md); PLAN là kế hoạch triển khai theo Phase hiện tại.
- Giữ nguyên yêu cầu sản phẩm, mô hình, metrics và MVP; checklist triển khai đã bao phủ phân tích Validation và warm/fallback, đồng thời phân biệt phạm vi ngưỡng Gate giữa pilot và dataset chính. Chưa có kết quả pilot hoặc thực nghiệm.

### Ghi chú thay đổi v0.4 (lịch sử)

- Theo quyết định người dùng, demo dùng React + Vite; API Python cục bộ gọi logic gợi ý dùng chung và nạp model/dataset chuẩn bị trước. Thiết kế chi tiết tại [Architecture v0.3](ARCHITECTURE.md).
- Offline được hiểu là không cần Internet/Codeforces API khi demo; trình duyệt vẫn gọi API cục bộ. Giữ live synchronization là mở rộng và không thay đổi mô hình, dữ liệu đánh giá, User Proficiency hoặc Feasibility Gate.

### Ghi chú thay đổi v0.3 (lịch sử)

- Thống nhất MVP dùng model/dataset chuẩn bị trước; gợi ý cá nhân hóa cho handle có dữ liệu, phân biệt fallback chung cho handle ngoài dataset. Xác minh/live synchronization qua API là phần mở rộng.
- Đồng bộ yêu cầu chức năng, phi chức năng và nghiệm thu với [Architecture v0.2](ARCHITECTURE.md); yêu cầu pilot báo cáo Candidate Coverage và áp dụng Feasibility Gate trước thực nghiệm chính.
- Giữ nguyên Contest + Practice, Baseline, Difficulty-aware Hybrid, Ablation Study, User Proficiency và các metrics; bổ sung điều kiện kiểm chứng tính khả thi, không tự thay protocol hoặc chấp nhận Data Leakage.

## 1. Vấn đề và mục tiêu

Người luyện lập trình cần chọn bài phù hợp với lịch sử làm bài, chủ đề và mức độ thử thách mong muốn. Chỉ lọc theo rating toàn cục có thể bỏ qua khác biệt về kinh nghiệm giữa các chủ đề.

MVP nạp model và dataset đã chuẩn bị trước, nhận handle có dữ liệu và trả về tối đa 10 bài chưa giải thành công theo lịch sử đã biết tại cutoff của dataset. Với handle ngoài dataset, chỉ báo chưa có dữ liệu offline hoặc cung cấp danh sách tham khảo chung, không tuyên bố đã xác minh tài khoản hay lịch sử Accepted. Mục tiêu là **cân bằng giữa khả năng giải thành công (Solvability) và mức độ thử thách phù hợp (Appropriate Challenge)**. Việc chỉ ưu tiên bài dễ để tối đa hóa xác suất Accepted không đáp ứng đầy đủ mục tiêu này.

Khuyến nghị dựa trên năm nhóm thông tin, chỉ sử dụng dữ liệu có trước thời điểm khuyến nghị:

- **User Proficiency:** năng lực hiện tại được ước lượng từ lịch sử; không mặc định đồng nhất với rating Codeforces hiện tại.
- **Topic Preferences:** sở thích chủ đề do người dùng chọn hoặc được suy ra từ lịch sử tương tác. Tần suất làm bài là tín hiệu hành vi, chưa chứng minh sở thích thực sự.
- **Skill Profiles:** hồ sơ kỹ năng theo từng chủ đề, có xét bằng chứng tương tác và mức độ khó. Cần phân biệt năng lực theo chủ đề với sở thích chủ đề; thiếu lịch sử không đồng nghĩa kỹ năng yếu.
- **Problem Difficulty:** độ khó bài tập, với nguồn và thời điểm khả dụng được ghi nhận.
- **Historical Interactions:** lịch sử Contest và Practice, gồm các lượt thử và kết quả giải bài.

Phương pháp ước lượng năng lực, xây dựng hồ sơ chủ đề và xác định khoảng thử thách còn là lựa chọn kỹ thuật mở tại mục 12; không tự bổ sung một mô hình dự đoán xác suất giải đúng vào MVP.

Hai mục tiêu của đồ án:

1. Có pipeline dữ liệu, mô hình gợi ý và demo hoạt động từ đầu đến cuối.
2. Có thực nghiệm tái lập để đánh giá Ranking Quality và Difficulty Suitability, đủ để viết báo cáo và phát triển bản thảo paper với câu hỏi nghiên cứu rõ ràng. Không coi đánh giá offline là bằng chứng về Actual Learning Improvement.

Submit paper là một đầu ra dự kiến, phụ thuộc việc chốt nơi nhận bài và thời hạn phù hợp. Chưa chọn venue và chưa khẳng định tính mới của phương pháp.

## 2. Người dùng và tình huống sử dụng

Người dùng chính là người luyện Codeforces cá nhân. MVP hỗ trợ nhập/chọn handle có trong dataset chuẩn bị trước; nhóm có lịch sử làm bài là đối tượng đánh giá chính, người ít lịch sử được phục vụ bằng phương án dự phòng. Gợi ý phản ánh dữ liệu tại cutoff đã công bố, không xác nhận trạng thái hiện tại của tài khoản.

Luồng sử dụng tối thiểu:

1. Nạp bundle model/dataset hợp lệ; người dùng nhập hoặc chọn handle.
2. Tra cứu hồ sơ/lịch sử cục bộ và hiển thị cutoff, thời điểm dữ liệu/model. Không có handle trong dataset thì báo chưa có dữ liệu offline, cho chọn hồ sơ mẫu hoặc fallback chung theo chủ đề/rating; không suy ra tài khoản không tồn tại.
3. Với hồ sơ có dữ liệu, hiển thị tối đa 10 bài đã có thể luyện tập và chưa Accepted theo lịch sử tại cutoff: tên, rating nếu có, tags, lý do gợi ý về chủ đề/độ khó và link Codeforces. Năng lực hoặc mức thử thách được trình bày là ước lượng khi có đủ dữ liệu.
4. Người dùng có thể chọn chủ đề và khoảng rating để thu hẹp danh sách.
5. Khi bộ lọc làm danh sách còn ít hơn 10 bài, hiển thị số bài thực có và thông báo rõ.

Demo MVP dùng frontend React + Vite gọi API Python cục bộ để đọc bundle và xếp hạng. Khi đã chuẩn bị đủ dependency, frontend build và model/dataset, demo không cần Internet hoặc gọi Codeforces API, đồng bộ dữ liệu hay huấn luyện lại trong lúc sử dụng. Fallback chung khi chưa có lịch sử không được trình bày như gợi ý cá nhân hóa đã lọc bài Accepted của handle đó.

## 3. Phạm vi sản phẩm

### Bắt buộc

| Mã | Yêu cầu | Tiêu chí nghiệm thu |
| --- | --- | --- |
| FR-01 | Nhập/chọn handle và tải hồ sơ từ dataset chuẩn bị trước | Phân biệt sai định dạng, có hồ sơ, có hồ sơ nhưng ít/chưa có lịch sử và chưa có dữ liệu offline. Không kết luận tài khoản không tồn tại chỉ vì không có trong dataset; không bắt buộc xác minh API trực tiếp |
| FR-02 | Gợi ý cá nhân hóa tối đa 10 bài cho hồ sơ có dữ liệu | Không trùng bài; đã có thể Practice tại cutoff của bundle; không có bài đã Accepted trước cutoff ở bất kỳ loại submission nào trong lịch sử đã biết. Không tuyên bố đã kiểm tra Accepted hiện tại hoặc lịch sử của handle ngoài dataset |
| FR-03 | Hiển thị dữ liệu bài và đường dẫn | Có tên, tags, rating hoặc trạng thái thiếu rating, link Codeforces |
| FR-04 | Giải thích gợi ý | Phân biệt sở thích chủ đề, hồ sơ kỹ năng và phù hợp độ khó; nêu tín hiệu thực sự dùng cùng tính ước lượng; không gọi điểm xếp hạng là xác suất giải thành công hoặc hứa hẹn tiến bộ |
| FR-05 | Lọc theo chủ đề và rating | Danh sách thỏa bộ lọc; thông báo khi không đủ ứng viên; bộ lọc do người dùng chọn không tự trở thành khoảng thử thách chuẩn trong đánh giá |
| FR-06 | Xử lý thiếu dữ liệu và handle ngoài dataset | Hồ sơ có dữ liệu nhưng ít lịch sử/chưa có embedding dùng fallback phù hợp. Handle ngoài dataset chỉ báo chưa có dữ liệu offline hoặc xem danh sách chung theo chủ đề/rating và popularity; không giả lập năng lực, xác minh tài khoản hoặc lịch sử Accepted. Danh sách chung không được tính là đã đáp ứng FR-02 cho handle chưa có dữ liệu |
| FR-07 | Demo React + Vite với API Python cục bộ và model/dataset chuẩn bị trước | Nạp bundle có manifest/mappings tương thích; frontend đã build và API cục bộ hỗ trợ nhập/chọn handle, lọc bài, xếp hạng và fallback khi không có Internet; không phụ thuộc Codeforces API, live sync hoặc retrain trong request |

### Yêu cầu phi chức năng

| Mã | Yêu cầu | Tiêu chí nghiệm thu |
| --- | --- | --- |
| NFR-01 | Reproducibility | Truy vết được snapshot, tập chia, cấu hình, seed, phiên bản mã nguồn, bộ ước lượng năng lực và khoảng thử thách; bundle demo có manifest và kiểm tra tương thích model/dataset/mappings |
| NFR-02 | Data Governance | Giữ dữ liệu submission gốc và `participantType`; dữ liệu xử lý có nguồn gốc, quy tắc biến đổi, thời điểm thu thập và thống kê loại bỏ; hạn chế trường cá nhân ở bản xuất nghiên cứu |
| NFR-03 | Khả năng phục hồi | Collector batch có cache/checkpoint, phân trang và xử lý giới hạn Codeforces API; React hiển thị loading, thiếu dữ liệu, lỗi bundle/API cục bộ và timestamp/fallback phù hợp. Không cần Codeforces API hoặc live sync để chạy demo |
| NFR-04 | Tính đúng theo thời gian | Kiểm tra Practice Availability, Accepted trên mọi loại submission và nguồn thời gian feature; pilot báo Candidate Coverage và Feasibility Gate. Không dùng thông tin tương lai để xây hồ sơ/huấn luyện hoặc tự đổi protocol khi chưa được review/phê duyệt |
| NFR-05 | Phù hợp nguồn lực | Một repository gồm Python pipeline/backend và frontend React + Vite, không yêu cầu GPU hoặc hạ tầng phân tán; API cục bộ là lớp nối giao diện với logic Python, live sync vẫn là mở rộng. Khóa môi trường Python/Node để chuẩn bị frontend build; chưa cam kết latency khi chưa đo |

### Phần mở rộng, không bắt buộc để hoàn thành MVP

- Xác minh tài khoản và live synchronization cho handle mới/cập nhật lịch sử qua Codeforces API; dùng lại collector và cơ chế profile/fallback trong cùng codebase.
- Trạng thái chờ đồng bộ và điều phối yêu cầu theo handle chỉ cần khi triển khai live sync. Lỗi sync vẫn có thể dùng bundle cũ hoặc fallback phù hợp; không tự retrain trong thao tác gợi ý.

Thông tin lỗi API hoặc handle không tồn tại đã được xác minh ở bước batch có thể hiển thị kèm thời điểm kiểm tra, không được coi là xác minh trực tiếp trong demo. Các thí nghiệm bổ sung vẫn giữ trạng thái tùy nguồn lực như mục 7; không thêm mô hình hoặc chức năng mới.

### Ngoài phạm vi phiên bản đầu

- Xây hệ thống chấm bài, chạy mã nguồn hoặc thay thế Codeforces.
- Thu thập mã nguồn lời giải và toàn văn đề làm điều kiện bắt buộc.
- Chatbot, sinh lời giải, ứng dụng di động và hỗ trợ nhiều online judge.
- Huấn luyện online hoặc làm mới toàn bộ dữ liệu theo thời gian thực.
- Khẳng định hiệu quả học tập, tăng rating hoặc tối ưu lộ trình dài hạn từ thực nghiệm offline.

## 4. Các hướng tiếp cận và lựa chọn đã thống nhất

| Hướng | Giá trị | Đánh đổi |
| --- | --- | --- |
| Heuristic theo tags/rating | Dễ triển khai, dễ giải thích | Khả năng học từ cộng đồng còn hạn chế |
| Collaborative filtering | Học từ tương tác user–problem | Khó với dữ liệu thưa và người mới |
| Difficulty-aware Hybrid | Kết hợp Collaborative Filtering, thông tin chủ đề và mức phù hợp độ khó | Cần đo đồng thời chất lượng xếp hạng và mức thử thách; chưa biết trước kết quả |

Đã thống nhất sử dụng **Difficulty-aware Hybrid Recommendation** làm phương pháp đề xuất, phát triển từ baseline Collaborative Filtering rồi bổ sung thông tin chủ đề và độ khó. Thành phần độ khó phải thể hiện mức thử thách phù hợp với năng lực ước lượng, không đơn thuần thưởng cho bài càng dễ càng tốt. Đây là phương pháp dự kiến, chưa mặc định rằng Hybrid sẽ tốt hơn các Baseline.

Giữ phạm vi MVP: ba Baseline, một hướng Hybrid và các biến thể ablation tại mục 7; không thêm deep learning, LLM hoặc nhánh mô hình mới trong lần cập nhật này.

## 5. Dữ liệu và thu thập

### Nguồn

Ưu tiên API chính thức của Codeforces:

| Endpoint | Vai trò |
| --- | --- |
| `problemset.problems` | Danh mục bài, tags, rating khi có và thống kê bài |
| `user.status` | Toàn bộ lịch sử submission công khai thu thập được, gồm Contest và Practice; giữ thời điểm, verdict, `participantType` và thông tin bài |
| `user.rating` | Lịch sử rating để lấy mức rating có trước thời điểm đánh giá |
| `user.ratedList` hoặc `contest.ratingChanges` | Tạo tập handle ban đầu để lấy mẫu người dùng |

Theo tài liệu API được tham chiếu, giới hạn là tối đa một request mỗi hai giây; cần kiểm tra lại khi triển khai collector. Collector cần giãn cách request, retry có backoff, phân trang, cache và checkpoint để tiếp tục sau khi gián đoạn. Phản hồi có trạng thái `FAILED` phải được xử lý kể cả khi HTTP request thành công.

Nguồn xác minh thời điểm bài đã có thể Practice, bao gồm thông tin contest khi cần, phải được chốt trong pilot. Thời điểm bắt đầu contest hoặc thời điểm xuất hiện bài chưa đủ để tự động kết luận bài đã sẵn sàng cho Practice.

Pilot phải báo cáo Candidate Coverage với catalog/mẫu số tại từng cutoff, số bài xác minh được/thiếu bằng chứng và số bị loại theo nguyên nhân. Historical Temporal Split phải qua Feasibility Gate về metadata, verdict, Practice Availability và lượng ứng viên/nhãn còn lại; định nghĩa chi tiết ở mục 7.3–7.4 của [Architecture](ARCHITECTURE.md). Không dùng metadata tại thời điểm crawl cho cutoff quá khứ nếu thiếu cơ sở phù hợp, không nới điều kiện Practice chỉ để tăng độ phủ. Giá trị các ngưỡng gate cần được chốt và review trong pilot trước thực nghiệm chính; không phải kết quả đã có.

### Quy mô đề xuất, chưa phải dữ liệu đã có

- Pilot: 50–100 người dùng để đo số request, độ đầy đủ của lịch sử và phân bố tương tác.
- Sau pilot: hướng tới khoảng 1.000–3.000 người dùng nếu thời gian thu thập và tài nguyên cho phép.
- Lấy mẫu theo nhiều dải rating trong tập người dùng tiếp cận được; cố định seed và lưu danh sách mẫu.
- Nêu rõ thiên lệch chọn mẫu: tập lấy từ người thi rated không đại diện cho toàn bộ người học lập trình.
- Chốt quy mô và khoảng thời gian phân tích sau pilot, trước khi chạy các mô hình chính.

### Biểu diễn và làm sạch

- Thu thập cả Contest và Practice, không lọc bỏ Contest tại bước thu thập. Giữ phản hồi submission gốc, `participantType`, định danh tác giả/thành viên nếu có và thời điểm thu thập cùng manifest cho snapshot.
- Với bài thuộc contest thông thường, dùng `(contestId, index)` làm khóa bài; ghi nhận và loại khỏi phạm vi các trường hợp không ánh xạ được khóa này.
- Khử trùng submission theo ID; chuẩn hóa thứ tự thời gian và xử lý thay đổi handle khi phát hiện.
- Giữ các lượt thử thất bại làm lịch sử. Không diễn giải Wrong Answer hoặc Time Limit Exceeded thành việc người dùng không thích bài đó.
- Tạo các tập xử lý riêng từ dữ liệu gốc. Mô hình chính dùng lịch sử **Contest + Practice** trước thời điểm cắt; quy tắc ánh xạ `participantType`, xử lý `VIRTUAL`, `OUT_OF_COMPETITION` và submission theo đội còn cần chốt. Không xóa các bản ghi này khỏi dữ liệu gốc.
- Tạo chỉ mục Accepted đầu tiên cho từng cặp user–problem trên **tất cả loại submission quan sát được**, bao gồm Contest và Practice. Giữ loại hoạt động của sự kiện Accepted đầu tiên. Việc chọn tập huấn luyện không được làm mất bằng chứng bài đã Accepted ở chế độ khác.
- Các Accepted lặp không tạo thêm bài dương khác nhau. Khi huấn luyện, chỉ dùng sự kiện và thông tin có trước thời điểm cắt; cách dùng lượt thử thất bại và gán trọng số cho Contest/Practice còn cần chốt.
- Ứng viên có thể gồm bài từng thử nhưng chưa Accepted. Không đề xuất lại bài đã Accepted ở bất kỳ chế độ nào trong lịch sử đã biết tại thời điểm gợi ý.
- Bộ đánh giá chính dùng các bài có rating và metadata cần thiết; báo cáo tỷ lệ bài và sự kiện bị loại vì thiếu dữ liệu.
- Chỉ đưa trường hồ sơ cần thiết vào dữ liệu mô hình; bản xuất phục vụ nghiên cứu dùng mã người dùng thay cho handle khi có thể. Giữ snapshot thô tách biệt, không coi dữ liệu công khai là tự động đủ điều kiện tái phân phối; quy tắc chia sẻ và lưu giữ cần được xác nhận.

### Điều kiện chất lượng và nguồn gốc thời gian

- Kiểm tra phân trang và độ đầy đủ của lịch sử; ghi nhận bản ghi thiếu, lỗi tải, thay đổi handle và các trường hợp không xác định được thứ tự Accepted.
- Lưu mốc sự kiện và mốc thu thập; tách dữ liệu được phép làm feature khỏi dữ liệu tương lai chỉ dùng tạo nhãn đánh giá.
- Không mặc định thời điểm tạo submission cũng là thời điểm kết quả đã khả dụng. Quy tắc dùng verdict và xử lý trường hợp kết quả bị cập nhật/rejudge cần được xác minh để tránh đưa kết quả chưa biết tại `t` vào hồ sơ.
- Rating người dùng dùng cho một mốc quá khứ phải lấy từ rating history đã cập nhật trước mốc đó; không dùng current rating, max rating hoặc thống kê tương lai thay thế.
- Rating/tags bài tập từ snapshot hiện tại chưa chứng minh được đã khả dụng ở mốc quá khứ. Cách cung cấp metadata hợp lệ theo thời gian là vấn đề quan trọng tại mục 12; policy v1 đã được duyệt ngày 25/10/2026 (dùng snapshot lưu trữ trước cutoff, [Architecture §7.5](ARCHITECTURE.md#evidence-policy-v1)) và còn phải audit trên pilot. Không dùng metadata biết là thuộc tương lai để huấn luyện hoặc xây hồ sơ.

## 6. Bài toán mô hình hóa

Với lịch sử Contest + Practice của người dùng trước thời điểm `t`, xếp hạng các bài đã có thể luyện tập tại `t`, chưa được người dùng Accepted trước `t` ở bất kỳ loại submission nào. Xếp hạng hướng tới cân bằng Solvability và Appropriate Challenge, đồng thời phản ánh sở thích và hồ sơ kỹ năng theo chủ đề.

Các đối chứng tối thiểu:

1. **Popularity-based Recommendation:** xếp theo số người giải khác nhau trong dữ liệu huấn luyện được phép dùng; không dùng `solvedCount` hiện tại để đánh giá quá khứ.
2. **Content-based Recommendation:** dùng metadata bài tập và hồ sơ chủ đề/độ khó từ lịch sử trước thời điểm dự đoán; không dùng điểm Collaborative Filtering. Công thức cụ thể còn cần chốt.
3. **BPR-MF (Collaborative Filtering):** dùng phản hồi ngầm user–problem từ lịch sử được phép dùng, với Accepted làm tín hiệu dương.

**Difficulty-aware Hybrid Recommendation** kết hợp điểm BPR-MF, thành phần Topics và thành phần Difficulty. Topics cần phân biệt tín hiệu sở thích với hồ sơ kỹ năng theo chủ đề. Difficulty biểu diễn mức phù hợp với khoảng thử thách dựa trên năng lực ước lượng, không mặc định xếp bài theo xác suất giải thành công giảm dần.

Cách kết hợp, chuẩn hóa điểm, trọng số và dùng tương tác Contest/Practice là lựa chọn kỹ thuật chưa chốt. Phương pháp ước lượng **User Proficiency**, cách tổng hợp **Skill Profiles** và khoảng độ khó thử thách phải được xây dựng bằng Train, điều chỉnh/chọn bằng Validation. Người không có lịch sử rating hoặc ít lịch sử cần fallback rõ ràng. Không dùng Test để chọn công thức, ngưỡng, trọng số, khoảng thử thách hoặc cách xử lý thiếu dữ liệu.

Trước khi đánh giá Test, cố định bộ ước lượng năng lực và cách xác định khoảng thử thách dùng chung để đánh giá các mô hình. Sau khi chọn cấu hình bằng Validation, có thể ước lượng lại trên Train + Validation theo quy trình đã khóa; không dùng tương tác Test để cập nhật hồ sơ tại mốc dự đoán.

Điểm Hybrid, BPR hoặc mức phù hợp độ khó không tự động là **Predicted Solvability** dưới dạng xác suất được hiệu chuẩn. Cách biểu diễn khả năng giải thành công còn cần xác nhận; không yêu cầu xây thêm bộ dự đoán xác suất như một đầu ra bắt buộc của MVP.

Bài chưa tương tác là dữ liệu chưa quan sát, không phải nhãn âm đã xác nhận. Nếu lấy mẫu âm để học BPR, mô tả đó là giả định phục vụ huấn luyện và chỉ dùng thông tin khả dụng trong tập train.

Giải thích dựa trên thành phần điểm thực tế. Không suy ra “yếu chủ đề X” chỉ từ việc người dùng chưa thử chủ đề đó.

## 7. Câu hỏi nghiên cứu và đánh giá

### Câu hỏi nghiên cứu đề xuất

Việc bổ sung thông tin chủ đề và độ khó vào Collaborative Filtering tạo ra sự đánh đổi như thế nào giữa chất lượng xếp hạng các bài có Accepted đầu tiên thuộc Practice trong tương lai và mức độ thử thách phù hợp với năng lực ước lượng của người dùng, đặc biệt với người có ít lịch sử?

Câu hỏi bổ sung, nếu đủ thời gian: dùng Contest + Practice History có cải thiện khuyến nghị Practice so với Practice-only History hay không? Thí nghiệm này không thay thế ablation các thành phần và không thay đổi ground truth chính.

### Protocol đánh giá

- Ưu tiên Historical Temporal Split với các mốc thời gian chung để chia train, validation và test; chọn mốc sau pilot và cố định trước khi so sánh mô hình. Chỉ tiếp tục protocol chính khi Feasibility Gate đã đạt theo các tiêu chí được review; protocol thay thế/bổ sung phải được phê duyệt riêng, không tự động chuyển hoặc chấp nhận leakage.
- Sau khi chọn tham số bằng validation, có thể huấn luyện lại trên train + validation rồi đánh giá test đúng một quy trình đã ghi nhận.
- Tại mỗi mốc dự đoán `t`, tạo User Proficiency, Topic Preferences, Skill Profiles, popularity và lịch sử đã giải chỉ từ dữ liệu có trước `t`. Các thống kê được học và mô hình toàn cục cũng phải tuân thủ mốc huấn luyện tương ứng.
- **Ground truth chính:** các bài mà sự kiện Accepted đầu tiên của người dùng trên tất cả loại submission nằm trong cửa sổ tương lai được đánh giá, có `participantType = PRACTICE`, và bài thuộc tập ứng viên hợp lệ tại `t`.
- Xác định Accepted đầu tiên trên toàn bộ lịch sử thu thập được trước khi lọc sự kiện Practice. Bài từng Accepted trong Contest rồi Accepted lại trong Practice không phải nhãn dương mới. Sự kiện Contest trong tương lai trước lần Accepted Practice cũng làm bài không đủ điều kiện ground truth, nhưng chỉ được dùng để xác định nhãn, không được đưa ngược vào hồ sơ tại `t`.
- Nếu không xác định được thứ tự/thể loại của Accepted đầu tiên, không tự gán nhãn Practice; ghi nhận và loại trường hợp không đủ bằng chứng khỏi đánh giá chính theo quy tắc cố định.
- Chỉ cho bài **đã có thể luyện tập tại `t`** vào tập ứng viên. Loại bài còn trong contest hoặc chưa mở Practice; sự kiện bài được công bố trước `t` không tự đáp ứng điều kiện này. Nguồn và quy tắc xác minh thời điểm sẵn sàng Practice còn cần chốt; trường hợp không xác minh được không đủ điều kiện vào đánh giá chính.
- Tập ứng viên tại `t` loại bài đã Accepted trước `t` ở mọi loại submission. Không dùng Accepted sau `t` để lọc ứng viên, vì điều đó làm lộ tương lai.
- Đánh giá chính trên toàn bộ tập ứng viên hợp lệ của từng người; mọi mô hình dùng cùng điều kiện ứng viên và ground truth. Không lấy mẫu âm để làm metric chính.
- Bài chưa có tương tác train được xử lý theo quy tắc cố định: BPR thuần dùng điểm dự phòng từ popularity train; hybrid có thể dùng metadata. Báo cáo riêng nhóm bài này.
- Tách nhóm theo số bài đã giải trước mốc dự đoán, bao gồm nhóm ít lịch sử; cách chia nhóm được khóa trước Test. Báo cáo số người đủ điều kiện và số người bị loại vì không có ground truth hợp lệ.
- Với lịch sử API có dấu hiệu thiếu hoặc không tải hết, loại người dùng khỏi bộ đánh giá chính và ghi lý do; không gọi Accepted đầu tiên quan sát được là Accepted đầu tiên thực sự khi chưa kiểm tra lịch sử.
- Đánh giá chính dùng điều kiện ứng viên chung, không dựng bộ lọc chủ đề/rating theo hành vi tương lai của từng người. Nếu dùng lựa chọn sở thích để đánh giá, lựa chọn đó phải đã có trước mốc dự đoán và dùng giống nhau cho mọi mô hình.

### Metrics và so sánh

| Chỉ số/phân tích | Mục đích và nguyên tắc diễn giải |
| --- | --- |
| **NDCG@10** | Đo Ranking Quality theo thứ tự các nhãn dương Practice trong top 10; không đo trực tiếp tiến bộ học tập |
| **Recall@10** | Đo tỷ lệ bài ground truth tìm được trong top 10 |
| **Precision@10 — bổ sung được chốt 16/11/2026** | Số bài trúng ground truth trong top 10 chia cố định 10; macro trên cùng nhóm user có nhãn của Recall/NDCG, báo riêng Solved/Attempted. NDCG@10 vẫn là tiêu chí chọn cấu hình |
| **Hit Rate@10 — bổ sung được chốt 21/11/2026** | Tỷ lệ user có ít nhất một hit trong top 10; mẫu số là cùng nhóm user có nhãn như Recall/NDCG của từng relevance |
| **MRR@10 — bổ sung được chốt 21/11/2026** | Trung bình `1 / vị trí hit đầu tiên` trong top 10; user có nhãn nhưng không hit nhận 0, không nhãn là N/A. Không thay tiêu chí chọn cấu hình NDCG@10 |
| **Difficulty Gap** | Đo chênh lệch giữa Problem Difficulty của bài gợi ý và User Proficiency ước lượng trước mốc dự đoán; cần nêu chiều chênh lệch để phân biệt bài dễ và bài khó hơn năng lực |
| **Challenge-Band Ratio** | Tỷ lệ bài gợi ý nằm trong khoảng thử thách phù hợp đã cố định theo năng lực ước lượng; khoảng này không được chọn lại trên Test |
| **Ranking–Challenge Trade-off** | Phân tích đồng thời chất lượng xếp hạng và mức thử thách, dựa trên NDCG/Recall cùng Difficulty Gap/Challenge-Band Ratio; không mặc định gộp thành một điểm tổng duy nhất |

- NDCG@10 và Recall@10 dùng nhãn Accepted đầu tiên thuộc Practice; Difficulty Gap và Challenge-Band Ratio dùng toàn bộ bài được gợi ý đủ dữ liệu độ khó/năng lực, không chỉ các bài thuộc ground truth.
- Công thức tổng hợp Difficulty Gap, dùng năng lực toàn cục hay theo chủ đề và cách gộp bài nhiều tags **chưa chốt**. Yêu cầu các đại lượng phải cùng thang đo hoặc có phép quy đổi được chọn từ Train/Validation.
- Difficulty Gap không mặc định càng nhỏ càng tốt: mục tiêu là phù hợp khoảng thử thách. Cách báo cáo phải tránh để chênh lệch âm/dương triệt tiêu nhau rồi che khuất danh sách gồm bài quá dễ và quá khó.
- Challenge-Band Ratio lấy số bài trong khoảng chia cho số bài được gợi ý có đủ dữ liệu để xác định khoảng; báo cáo kèm độ dài danh sách, số bài/người đủ dữ liệu và tỷ lệ thiếu. Không tự gán giá trị 0 khi không có mẫu hợp lệ hoặc ngầm coi đã trả đủ 10 bài.
- Dùng chung bộ ước lượng năng lực tham chiếu, khoảng thử thách và tập người đủ điều kiện cho các so sánh Difficulty Suitability. Không cho mỗi mô hình tự đổi bộ đo để làm kết quả thuận lợi hơn; công bố khác biệt mẫu so với đánh giá ranking nếu có.
- Quy tắc chọn cấu hình cân bằng ranking/challenge còn cần chốt bằng Validation trước khi xem Test. Không mở rộng khoảng thử thách chỉ để tăng Challenge-Band Ratio; không chọn cấu hình thắng bằng kết quả Test.
- Báo cáo macro-average theo người dùng, số người đánh giá và số sự kiện ground truth; mô tả cách tổng hợp và xử lý trường hợp không xác định cho từng metric.
- Giữ catalog coverage và độ đa dạng tags là thống kê bổ trợ, không thay thế bộ chỉ số ranking/challenge đã thống nhất.
- **Ablation Study bắt buộc:** Collaborative Filtering; Collaborative Filtering + Topics; Collaborative Filtering + Difficulty; Collaborative Filtering + Topics + Difficulty. Giữ nguyên split, lịch sử đầu vào, điều kiện ứng viên và ngân sách chọn tham số để tách tác dụng của từng thành phần.
- Trước ablation, xác định rõ feature thuộc Topics và Difficulty, nhất là khi Skill Profiles có dùng độ khó. Nếu tín hiệu còn xuất hiện qua thành phần khác, phải mô tả đúng phần thực sự đã loại bỏ, không diễn giải là loại bỏ hoàn toàn mọi thông tin độ khó/chủ đề.
- **Thí nghiệm lịch sử tùy thời gian:** Practice-only History so với Contest + Practice History trên cùng tập người đánh giá, mốc thời gian, mô hình và ground truth Practice. Tính năng tương tác và huấn luyện của nhánh Practice-only không dùng Contest; vẫn kiểm tra Accepted trên tất cả loại submission để loại bài đã giải và tạo nhãn đúng. Không thay đổi tập ứng viên hay mẫu đánh giá để ưu ái một nhánh. Ảnh hưởng của rating lịch sử từ contest tới định nghĩa Practice-only còn cần chốt tại mục 12.
- Với mô hình ngẫu nhiên, chạy ít nhất 3 seed. Báo cáo độ biến động giữa seed và khoảng tin cậy của chênh lệch metric bằng bootstrap theo người dùng.
- Không đặt điều kiện đồ án phải có mức tăng metric dương. Kết quả không cải thiện vẫn phải được báo cáo và phân tích.

### Giới hạn phải công bố

Phân biệt bốn khái niệm khi viết báo cáo/paper:

- **Ranking Quality:** khả năng xếp hạng đúng các bài người dùng sẽ có Accepted đầu tiên thuộc Practice trong dữ liệu quan sát.
- **Difficulty Suitability:** mức phù hợp độ khó so với năng lực và khoảng thử thách ước lượng; phụ thuộc chất lượng bộ ước lượng và định nghĩa khoảng.
- **Predicted Solvability:** khả năng giải thành công được ước lượng; điểm xếp hạng hoặc Difficulty Gap không phải xác suất đã được hiệu chuẩn nếu chưa có phương pháp và kiểm chứng phù hợp.
- **Actual Learning Improvement:** tiến bộ thực tế của người học. Bộ thực nghiệm offline hiện tại không xác lập được quan hệ nhân quả hoặc chứng minh năng lực lập trình tăng lên.

Rating/tags của bài lấy ở thời điểm crawl có thể phản ánh cập nhật sau mốc đánh giá. Nếu chưa bảo đảm metadata đã khả dụng tại thời điểm tương ứng, chưa thể tuyên bố protocol tuân thủ đầy đủ ràng buộc không dùng thông tin tương lai. Cần chốt nguồn metadata hoặc thiết kế mốc dữ liệu phù hợp trong pilot; không mặc nhiên cho phép đưa metadata tương lai vào mô hình chỉ bằng cách ghi một disclaimer.

Dữ liệu không có log đầy đủ bài đã được nhìn thấy, thời gian học hoặc hỗ trợ từ editorial. Accepted không chứng minh người dùng giải độc lập; bài chưa làm không chứng minh không thích hoặc không đủ năng lực. Ground truth Practice vẫn phản ánh lựa chọn và mức độ tiếp xúc bài, không phải nhãn đầy đủ về bài phù hợp sư phạm.

Nếu cùng một proxy độ khó được dùng để xây mô hình và để đo Challenge-Band Ratio, kết quả cao có thể chỉ cho thấy mô hình tuân thủ proxy đó. Cần công bố tính phụ thuộc này, xem xét cùng metric ranking và không diễn giải thành bằng chứng độc lập về Solvability hoặc học tập. Contest và Practice cũng khác nhau về bối cảnh, nên tác dụng của việc gộp lịch sử phải được kiểm chứng, không được giả định sẵn.

## 8. Cấu trúc hệ thống đề xuất

1. **Thu thập:** collector gọi API theo batch để chuẩn bị dataset, lưu dữ liệu thô và checkpoint; không phải live sync trong demo.
2. **Xử lý dữ liệu:** chuẩn hóa Contest + Practice, giữ nguồn `participantType`, tạo chỉ mục Accepted trên mọi loại submission, snapshot, hồ sơ và các tập chia theo thời gian.
3. **Huấn luyện/đánh giá:** chạy ba Baseline và Difficulty-aware Hybrid, xuất cấu hình, metric ranking/challenge và bảng kết quả; tách dữ liệu tạo nhãn tương lai khỏi đầu vào mô hình.
4. **Phục vụ gợi ý:** API Python cục bộ nạp model/dataset bundle đã chuẩn bị, gọi shared candidate/ranking service và tạo giải thích theo cutoff.
5. **Demo:** frontend React + Vite để nhập/chọn handle có dữ liệu, lọc và xem kết quả; handle ngoài dataset đi theo fallback đã phân biệt. Frontend không trực tiếp đọc model/raw dataset hoặc gọi Codeforces.

Ưu tiên làm pipeline offline trước, demo sau. Mỗi lần chạy cần lưu snapshot, seed, cấu hình, phiên bản mã nguồn, mốc chia thời gian, quy tắc nhãn/ứng viên, bộ ước lượng năng lực và khoảng thử thách. Stack đề xuất ở [Architecture](ARCHITECTURE.md) sẽ được kiểm tra tương thích trong pilot; không yêu cầu triển khai dịch vụ phân tán.

MVP không gọi Codeforces khi xếp hạng, không tự xác minh hoặc đồng bộ handle ngoài dataset. Giao diện hiển thị cutoff/thời điểm snapshot và trạng thái fallback. Thiết kế giữ hook tái sử dụng collector cho live sync mở rộng; việc triển khai hook hoặc sync thành công không là điều kiện nghiệm thu MVP.

API cục bộ và các static assets của frontend được phục vụ trên cùng máy ở chế độ demo đã build; không cần thêm microservices, cloud hoặc dịch vụ database. Chế độ phát triển có Vite dev server, tách khỏi cấu hình chạy demo đã build như Architecture mô tả.

## 9. Lộ trình 6–7 tuần

Các tuần tính tương đối từ thời điểm thực sự bắt đầu. Số giờ dành cho đồ án mỗi tuần sẽ được xác nhận trước khi coi đây là cam kết tiến độ.

| Tuần | Trọng tâm | Đầu ra và điều kiện chuyển bước |
| --- | --- | --- |
| 1 | Chốt yêu cầu, đọc related work, pilot API | PRD đã review; related work; pilot Contest + Practice, EDA User Proficiency, Candidate Coverage và temporal audit; review ngưỡng/điều kiện Feasibility Gate và giới hạn dữ liệu |
| 2 | Thu thập và pipeline dữ liệu | Snapshot gốc giữ `participantType`; xử lý lỗi/phân trang; nhãn Practice đúng trên lịch sử mọi loại submission; chốt tập chia và policy sau khi gate đạt. Nếu chưa đạt thì dừng phần thực nghiệm chính để review, không tự thay protocol |
| 3 | Bộ đánh giá và baseline | Popularity-based, Content-based, BPR-MF chạy trên cùng protocol; xác lập bộ đo ranking/challenge và phương án ước lượng năng lực từ Train/Validation |
| 4 | Hybrid và ablation | Các biến thể Topics/Difficulty; chọn cấu hình trên Validation; khóa bộ ước lượng, khoảng thử thách và quy tắc chọn cân bằng trước Test |
| 5 | Thực nghiệm cuối và demo | Bảng Test, Ranking–Challenge Trade-off, phân tích nhóm/khoảng tin cậy; thí nghiệm nguồn lịch sử nếu đủ thời gian; đóng gói model/dataset, frontend React + Vite build và API cục bộ, kiểm tra demo không cần Internet; bản thảo phương pháp/kết quả |
| 6 | Báo cáo, paper và chuẩn bị nộp | Repo có hướng dẫn; slide/demo; paper hoàn chỉnh và submit nếu đã chốt nơi nhận bài phù hợp; lưu bằng chứng nộp theo yêu cầu môn học |
| 7 | Dự phòng | Sửa lỗi, xử lý trễ dữ liệu hoặc phản hồi; hoàn tất submission nếu lịch nhận bài cho phép; không bổ sung nhánh mô hình mới |

Việc có thể làm dần ngay: thu thập rubric môn học, lập danh sách related work và kiểm tra dữ liệu pilot sau khi duyệt phạm vi. Viết ghi chú phương pháp và dữ liệu trong suốt quá trình, không dồn toàn bộ paper vào tuần cuối.

Giữ khung 6–7 tuần; live sync không bắt buộc và không làm chậm đầu ra MVP. Gate chưa đạt là rủi ro tiến độ cần review phương án, không phải lý do tự nới ràng buộc thời gian hoặc chất lượng dữ liệu.

## 10. Rủi ro và phương án thu gọn

| Rủi ro | Cách xử lý |
| --- | --- |
| Crawl lâu hoặc API gián đoạn | Pilot trước; checkpoint/cache; giảm số người dùng và giữ nguyên tính tái lập của mẫu |
| Ground truth Practice quá thưa sau khi kiểm tra Accepted mọi loại submission | Đo ở tuần 1; điều chỉnh quy mô hoặc cửa sổ dữ liệu trong nguồn lực cho phép trước khi khóa protocol; không tự đổi ground truth sang Contest hoặc nới điều kiện Accepted đầu tiên |
| Lịch sử thiếu hoặc phân loại hoạt động chưa rõ | Giữ raw submissions và `participantType`; loại trường hợp không đủ bằng chứng khỏi đánh giá chính, công bố tỷ lệ và khả năng thiên lệch mẫu |
| Không xác minh được metadata/verdict/Practice quá khứ hoặc Candidate Coverage/nhãn còn quá ít | Feasibility Gate chưa đạt; báo tác động theo nguyên nhân và đề xuất nguồn chính thức/phạm vi hoặc protocol thay thế để review. Không tự chuyển protocol, dùng metadata hiện tại thay quá khứ hoặc nới Practice Availability |
| Năng lực và khoảng thử thách chỉ là proxy | Xây dựng/chọn bằng Train/Validation, dùng bộ đo tham chiếu chung, công bố giới hạn; không tối ưu riêng Challenge-Band Ratio rồi suy ra hiệu quả học tập |
| Contest làm lệch tín hiệu Practice | Mô tả khác biệt bối cảnh và trọng số còn mở; so sánh Practice-only với Contest + Practice nếu đủ thời gian, không giả định bổ sung Contest luôn có lợi |
| Hybrid không cải thiện | Kiểm tra chất lượng dữ liệu, phân tích ablation và nhóm; báo cáo trung thực thay vì đổi test để tìm kết quả đẹp |
| Chậm tiến độ | Giữ Baseline, Hybrid/ablation, evaluation và demo offline; hoãn live sync và thí nghiệm bổ sung, không cắt kiểm tra leakage hoặc tái lập |
| Hướng nghiên cứu trùng công trình có trước | Hoàn thành related work ở tuần 1; chốt đóng góp dựa trên bằng chứng, không coi tên đề tài hoặc ghép các thành phần là tính mới |
| Không tìm được venue kịp hạn | Chốt lựa chọn chính và dự phòng từ tuần 2; xác nhận với giảng viên loại submission được tính điểm |

## 11. Đầu ra và tiêu chí hoàn thành

- PRD và quyết định phạm vi được review.
- Collector có thể tiếp tục sau gián đoạn; snapshot gốc giữ Contest + Practice và `participantType`; thống kê dữ liệu và các biến đổi có thể truy vết.
- Có báo cáo Candidate Coverage và Feasibility Gate với bằng chứng, giả định, ngưỡng đã review và trạng thái tại các cutoff. Chưa đạt gate thì chưa đủ điều kiện chạy/khẳng định hoàn tất thực nghiệm chính; mọi protocol thay thế cần phê duyệt trước.
- Có ba Baseline, Difficulty-aware Hybrid và bốn biến thể ablation với cùng protocol và điều kiện đánh giá. Thí nghiệm Practice-only/Contest + Practice là bổ sung, không phải điều kiện hoàn thành bắt buộc.
- Có NDCG@10, Recall@10, Difficulty Gap, Challenge-Band Ratio và phân tích Ranking–Challenge Trade-off; ghi rõ mẫu số, độ dài danh sách, dữ liệu thiếu và phương pháp tổng hợp.
- Có bộ ước lượng năng lực và quy tắc khoảng thử thách đã được chọn bằng Train/Validation, khóa trước Test; không yêu cầu Hybrid phải thắng Baseline hoặc mọi metric cùng tăng.
- Có kiểm tra dữ liệu cho trùng khóa, thứ tự thời gian, Accepted đầu tiên trên mọi loại submission, nhãn Practice tương lai, thời điểm khả dụng Practice, nguồn thời gian metadata và rò rỉ qua tập chia.
- Có lệnh hoặc hướng dẫn tái lập kết quả từ snapshot được ghi nhận; demo dùng model/dataset bundle đã chuẩn bị với manifest/mappings tương thích và kịch bản handle đủ/ít lịch sử, thiếu embedding, ngoài dataset.
- Demo React + Vite/API Python đáp ứng FR-01 đến FR-07 và NFR-01 đến NFR-05 với frontend build/bundle chuẩn bị trước, chạy không cần Internet nhưng cần API cục bộ; báo số bài, cutoff/thời điểm model/dataset và fallback. Handle ngoài dataset không được trình bày như tài khoản/lịch sử Accepted đã được xác minh; danh sách chung không được tính là kết quả cá nhân hóa FR-02.
- Xác minh/live sync handle mới qua API là mở rộng, không phải điều kiện hoàn thành MVP; không bắt buộc retrain trong request, coordinator hoặc hạ tầng mới.
- Báo cáo và slide phân biệt Ranking Quality, Difficulty Suitability, Predicted Solvability và Actual Learning Improvement; trình bày kết quả lẫn giới hạn, không khẳng định cải thiện năng lực từ đánh giá offline.
- Với mục tiêu điểm cộng: có paper đã submit và bằng chứng theo quy định đã xác nhận của giảng viên. Chỉ hoàn thành bản thảo chưa đáp ứng đầu ra này.

## 12. Trạng thái quyết định và những vấn đề cần xác nhận

### Các quyết định đã thống nhất, kế thừa v0.2–v0.3 và cập nhật v0.4

1. Cân bằng Solvability với Appropriate Challenge; đề xuất tối đa 10 bài chưa giải thành công, dựa trên User Proficiency, Topic Preferences, Skill Profiles, Problem Difficulty và Historical Interactions.
2. Thu thập và dùng cả Contest + Practice cho mô hình chính; giữ raw submissions và `participantType`, không loại Contest ở bước thu thập.
3. Ground truth chính là Accepted đầu tiên thuộc Practice trong tương lai, kiểm tra Accepted đầu tiên trên tất cả loại submission; bài phải đã có thể Practice tại mốc khuyến nghị.
4. Giữ Popularity-based, Content-based và BPR-MF; phương pháp đề xuất là Difficulty-aware Hybrid, chưa khẳng định vượt Baseline.
5. Dùng NDCG@10, Recall@10, Difficulty Gap, Challenge-Band Ratio và Ranking–Challenge Trade-off; năng lực và khoảng thử thách được xây dựng/chọn bằng Train/Validation, không chọn bằng Test.
6. Giữ bốn biến thể ablation; thí nghiệm nguồn lịch sử là tùy thời gian. Không khẳng định Actual Learning Improvement từ kết quả offline.
7. Giữ Reproducibility, Data Governance, Chronological Split, phòng tránh Data Leakage và lịch 6–7 tuần.
8. MVP dùng model/dataset chuẩn bị trước, hỗ trợ nhập handle trong dataset và fallback thiếu dữ liệu; handle ngoài dataset không được coi là đã xác minh tài khoản hoặc lịch sử Accepted. Live synchronization là mở rộng.
9. Ưu tiên Historical Temporal Split, pilot báo Candidate Coverage và qua Feasibility Gate trước thực nghiệm chính; không tự đổi protocol hoặc nới ràng buộc khi chưa được review/phê duyệt.
10. Demo dùng React + Vite gọi API Python cục bộ; giữ model/dataset chuẩn bị trước và phạm vi offline theo cutoff, không thêm chức năng khuyến nghị hoặc hạ tầng phân tán.

### Chưa chốt — lựa chọn kỹ thuật

Các vấn đề dưới đây cần quyết định trước khi triển khai phần liên quan và khóa trước khi đánh giá Test; không phải quyền tự thay đổi các quyết định đã thống nhất.

| Mã | Vấn đề cần quyết định | Ràng buộc đã chốt |
| --- | --- | --- |
| T-01 | Bộ ước lượng User Proficiency; năng lực toàn cục/theo chủ đề; fallback khi ít lịch sử hoặc chưa có rating | Chỉ xây dựng/chọn bằng Train/Validation; đại lượng so với độ khó phải cùng thang đo hoặc quy đổi hợp lệ |
| T-02 | Cách phân biệt Topic Preferences và Skill Profiles; xử lý bài nhiều tags, lượt thử thất bại và sở thích tự chọn | Chỉ dùng lịch sử trước mốc dự đoán; không suy ra yếu kỹ năng hoặc không thích từ dữ liệu thiếu |
| T-03 | Biên khoảng thử thách; định nghĩa/tổng hợp Difficulty Gap; quy tắc chọn cân bằng ranking/challenge | Dùng bộ đo tham chiếu chung giữa mô hình; không chọn biên chỉ để làm đẹp metric hoặc dùng Test để chọn cấu hình |
| T-04 | Công thức Content-based, cách kết hợp Hybrid, chuẩn hóa điểm, trọng số Contest/Practice, tham số BPR và ranh giới feature cho ablation | Giữ đúng ba Baseline và hướng Difficulty-aware Hybrid; không mở rộng nhánh mô hình |
| T-05 | Phân loại Contest từ `participantType`, xử lý Virtual/Out-of-competition/đội, thứ tự sự kiện và mốc khả dụng verdict/rejudge | Giữ raw data; Accepted trên mọi loại submission vẫn tham gia kiểm tra đã giải/Accepted đầu tiên; ground truth phải là Practice; không dùng kết quả chưa biết tại mốc dự đoán làm feature |
| T-06 | Nguồn và quy tắc xác minh metadata/verdict/Practice quá khứ; mức độ tái dựng catalog và Candidate Coverage | Kiểm tra trong pilot và áp dụng Feasibility Gate ở Architecture 7.4; không thay Practice bằng “đã công bố”, không dùng feature tương lai; nguồn bổ sung phải được kiểm chứng |
| T-07 | Quy mô/cửa sổ dữ liệu, cutoffs, điều kiện đủ lịch sử, nhóm người dùng và giá trị ngưỡng định lượng của gate | Chốt/review sau pilot và trước thực nghiệm chính; báo mẫu/nhãn bị loại và thiên lệch. Gate còn thiếu bằng chứng hoặc chưa chốt ngưỡng không được coi là đạt |
| T-08 | Có thực hiện so sánh nguồn lịch sử; Practice-only có loại rating history từ Contest hay chỉ giới hạn lịch sử submission | Đây là thí nghiệm bổ sung; định nghĩa rõ phạm vi của kết luận; kiểm tra Accepted mọi loại vẫn bắt buộc ở cả hai nhánh |
| T-09 | Cách biểu diễn Predicted Solvability: proxy hay xác suất cần kiểm chứng riêng | Không gọi điểm ranking là xác suất đã hiệu chuẩn; không thêm mô hình dự đoán riêng thành yêu cầu MVP khi chưa được duyệt |
| T-10 | Xác minh stack đề xuất trong Architecture, chính sách lưu giữ/chia sẻ dữ liệu nghiên cứu; live sync nếu triển khai mở rộng | Giữ MVP offline nhẹ và Data Governance; kiểm tra tương thích trong pilot. Live sync không là điều kiện nghiệm thu |

### Chưa xác nhận — tổ chức thực hiện

1. Số thành viên và số giờ dự kiến mỗi tuần để điều chỉnh khối lượng.
2. Hạn nộp cụ thể, rubric và yêu cầu về số thuật toán/thí nghiệm của môn học.
3. Quy định paper: loại venue được tính điểm, mốc tính submission, tác giả/người hướng dẫn và các ràng buộc chi phí.

Các quyết định nghiên cứu đã chốt được giữ nguyên. Yêu cầu tiếp tục theo PRD v0.5 và Architecture v0.7; tiến độ/bằng chứng theo PLAN v0.10, nguồn tham khảo theo References v0.13. P01 hoàn thành kỹ thuật; P02 có Smoke Test 10 users, kiểm tra temporal và hai vòng tìm nguồn lịch sử được người dùng giao ngày 25/10. Người dùng đã duyệt evidence policy v1 cho metadata/Practice/verdict/team (Architecture §7.5); cần hiện thực P03/P04 tối thiểu và kiểm tra trên mẫu trước khi mở rộng pilot, đồng thời review lịch. Phase 2 chưa hoàn thành; chưa có thực nghiệm chính hoặc Feasibility Gate PASS, không thay yêu cầu/protocol để vượt trở ngại dữ liệu.

## 13. Tài liệu tham khảo ban đầu

- [Codeforces API — Introduction](https://codeforces.com/apiHelp): cách truy cập và giới hạn request.
- [Codeforces API — Methods](https://codeforces.com/apiHelp/methods): các endpoint dữ liệu.
- [Codeforces API — Return objects](https://codeforces.com/apiHelp/objects): trường của problem, submission, user và rating history.
- [BPR: Bayesian Personalized Ranking from Implicit Feedback](https://arxiv.org/abs/1205.2618): tài liệu gốc cho baseline BPR.
- [Danh mục tài liệu và Related Work](REFERENCES.md): nguồn ưu tiên đọc, bảng so sánh, xếp hạng venue và trạng thái kiểm chứng; danh sách ban đầu này chưa thay thế khảo sát tài liệu.
