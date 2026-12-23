# EDA dữ liệu Codeforces — 1.000 và 5.000 user

Dùng toàn bộ lịch sử submission đã chuẩn hóa để mô tả hai bộ dữ liệu trong **chương 3 của báo cáo**. Phạm vi là dữ liệu quan sát được từ các đợt crawl, trước khi chia Train, Validation và Test theo cutoff. Bộ 5.000 bao gồm 1.000 user của bộ gốc. [Chỉ mục dữ liệu](../../data/README.md)

## 1. Dữ liệu đầu vào

Clone repo để lấy code và tài liệu. Nhận riêng các tệp Parquet và danh sách ID từ người bàn giao, rồi đặt chúng theo các đường dẫn dưới đây hoặc cấu hình đường dẫn tương ứng ở đầu notebook.

| Bộ | Thư mục Parquet | Danh sách user |
| --- | --- | --- |
| 1.000 | `data/processed/cf1000/normalized-v1/` | `data/frozen/cf1000-historical-v1/cohort.json` |
| 5.000 | `data/processed/cf5000/normalized-v1/` | `data/frozen/cf5000-historical-v1/cohort.json` |

Chỉ cần ba bảng `submission_observations.parquet`, `submission_versions.parquet` và `problem_versions.parquet` của mỗi bộ (thêm `contest_versions.parquet` của bộ 5.000 cho mốc t0), cùng mảng `user_ids` trong `cohort.json`. Đọc trực tiếp Parquet bằng DuckDB và đưa dữ liệu đã tổng hợp vào notebook để vẽ. [Schema các bảng](../../src/pers/data/datasets.py) · [Quy ước chạy dữ liệu thật](../../.claude/rules/heavy-commands.md)

## 2. Chuẩn bị dữ liệu để đếm

1. **Nối bảng và khử trùng.** Nối `submission_observations` với `submission_versions` qua `version_id` và `submission_id`. Dùng `observed_time` của observation để chọn bản ghi mới nhất. Nếu nhiều phiên bản cùng thời điểm, dùng `version_id` để chọn ổn định và báo số trường hợp có verdict khác nhau ở thời điểm đó.
2. **Giữ hai đơn vị phân tích.** Bảng submission có một dòng cho mỗi `submission_id`, dùng để đếm tổng, verdict và hoạt động theo thời gian. Bảng theo user giữ một dòng cho mỗi `(user_id, submission_id)` đã xác minh `attribution_verified`, dùng để đếm submission theo user và dựng cặp user–bài. Một submission team có thể được ghi nhận cho nhiều user. EDA mô tả mọi loại hoạt động quan sát được. Đếm riêng Team, loại hoạt động thiếu và bản ghi chưa xác minh.
3. **Dựng cặp user–bài.** Từ bảng theo user, mỗi cặp có `problem_id` xác định được là một cặp **Attempted**. Nếu có ít nhất một verdict `OK`, cặp đó thuộc nhóm **AC**. Các cặp Attempted còn lại là **đã thử, chưa thấy AC**. Submission thiếu `problem_id` vẫn được đếm trong thống kê submission và dữ liệu thiếu.
4. **Chọn metadata chung.** Từ `problem_versions.parquet` của bộ 5.000, chọn lần lấy catalog `current_api` mới nhất theo `observed_time`, dùng `source_reference` để nhận diện đúng lần lấy. Giữ một dòng cho mỗi `problem_id` và ghép với các bài đã tương tác của từng bộ. Đếm riêng bài ngoài catalog, bài có trong catalog nhưng thiếu rating, và bài có tags rỗng hoặc thiếu. Ghi thời điểm catalog trong notebook.
5. **Kiểm tra thời gian.** Dùng `event_time` (UTC) để mô tả lịch sử submission và vẽ theo tháng. Dùng `observed_time` để mô tả khoảng thời gian crawler quan sát bản ghi. Báo số bản ghi thiếu `event_time` trước khi loại chúng khỏi biểu đồ thời gian.

## 3. Bảng so sánh

Làm một bảng có hai cột kết quả `cf1000` và `cf5000`, kèm cột định nghĩa hoặc mẫu số. Giữ cả user có 0 submission hoặc 0 bài AC khi lấy trung bình trên toàn bộ cohort.

| Chỉ số | Cách tính |
| --- | --- |
| Users, problems, submissions | Số `user_ids` trong cohort, số `problem_id` phân biệt đã tương tác, số `submission_id` phân biệt. Ghi riêng số bài trong catalog tham chiếu. |
| Cặp user–bài phân biệt | Số cặp Attempted, số cặp AC và số cặp đã thử chưa thấy AC. Hai nhóm cuối cộng lại bằng Attempted. |
| Submission trung bình mỗi user | Số cặp `(user_id, submission_id)` đã xác minh chia cho số user trong cohort. |
| Bài đã thử và bài đã AC trung bình mỗi user | Số cặp Attempted hoặc AC chia cho số user trong cohort. |
| Số lần submit trung bình đến AC đầu tiên | Với mỗi cặp AC có đủ timestamp, sắp submission theo `event_time`, rồi `submission_id`. Đếm đến `OK` đầu tiên, tính cả lần nộp đó. Lấy trung bình trên các cặp tính được và báo riêng số cặp thiếu timestamp hoặc chưa thấy AC. |
| Tỷ lệ Accepted submissions | Số submission `OK` chia cho tổng submission đã khử trùng. Giữ verdict thiếu thành nhóm `UNKNOWN` trong mẫu số. |
| Tỷ lệ Contest và Practice | Số submission `CONTESTANT` hoặc `PRACTICE` chia cho tổng submission đã khử trùng. Báo thêm tỷ lệ các loại còn lại để tổng bằng 100%. |
| Tags và metadata thiếu | Đếm số tag phân biệt trong tập bài đã tương tác. Báo số lượng và tỷ lệ bài thiếu rating hoặc tags trên toàn bộ tập bài đã tương tác, gồm cả các bài ngoài catalog. Ghi số lượng bài có tags rỗng riêng. |
| Mật độ và độ thưa của hai ma trận | Dùng hàng là toàn bộ user của từng cohort và cột là hợp các `problem_id` đã tương tác ở hai bộ, cùng thứ tự cột. Mật độ bằng `số cặp Attempted hoặc AC / (số user × số cột)`. Độ thưa bằng `1 − mật độ`. |
| Khoảng thời gian lịch sử và thu thập | Báo `min` và `max` của `event_time` sau khi khử trùng, kèm khoảng `observed_time` của các observation để phân biệt thời gian nộp với thời gian thu thập. |

## 4. Biểu đồ cần vẽ

Vẽ đủ **15 mục cho mỗi bộ**. Dùng chung cách chia bin, đơn vị, màu và thang trục cho các biểu đồ đối chiếu. Khi có giá trị cực đoan, ghi rõ nếu dùng trục log hoặc giới hạn vùng hiển thị. Mỗi hình kèm **2–3 câu nhận xét** nêu mẫu hình quan sát được, số liệu minh họa và điểm giống hoặc khác giữa hai bộ nếu có.

| STT | Biểu đồ | Chi tiết |
| --- | --- | --- |
| 01 | Histogram số submission mỗi user | Đếm từ bảng theo user, gồm cả user có 0 submission. |
| 02 | Histogram số bài AC mỗi user | Mỗi bài đóng góp tối đa một AC cho mỗi user. Giữ user có 0 bài AC. |
| 03 | Histogram Problem Rating | Dùng rating của các bài đã tương tác. Ghi số bài thiếu rating bên cạnh hình. |
| 04 | Bar chart top 10 tags | Mỗi bài đóng góp một lượt cho mỗi tag phân biệt của bài. |
| 05 | Pie chart verdict | Dùng bảng submission đã khử trùng. Có thể gom verdict hiếm vào `Other` theo cùng quy tắc ở hai bộ. |
| 06 | Histogram số lần thử đến AC đầu tiên | Dùng các cặp có lần AC xác định được theo quy ước ở bảng trên. |
| 07 | Bar chart tỷ lệ cặp đã AC và chưa thấy AC | Mẫu số là số cặp Attempted. Ghi cả tỷ lệ và số cặp. |
| 08 | Line chart Contest và Practice theo tháng | Hai đường cùng trục thời gian UTC, đếm submission sau khử trùng. Ghi chú các tháng chỉ quan sát được một phần. |
| 09 | Spy plot User–Problem | Vẽ hai panel Attempted và AC từ ma trận sparse. Nếu cần lấy mẫu để hiển thị, ghi quy tắc lấy mẫu. Tính mật độ từ ma trận đầy đủ. |
| 10 | Scatter plot Problem Rating và Acceptance Rate | Mỗi điểm là một bài có rating. Acceptance rate của bài bằng `số user đã AC / số user đã thử`. Ghi số bài đủ điều kiện và cho biết nếu dùng ngưỡng số user đã thử. |
| 11 | Line chart Monthly Active Users | User có submission trong tháng, tách Contest, Practice và mọi loại. |
| 12 | User Retention | Tỷ lệ cohort hoạt động trong `[t0+k, t0+k+1 tháng)`, k = 1, 3, 6, 12, 18; t0 là giờ bắt đầu contest 2000 (contest dùng để lấy mẫu). |
| 13 | Histogram Activity Lifespan | Khoảng cách submission đầu–cuối quan sát được, chỉ user có submission. |
| 14 | Line chart Submissions per Active User | Cặp user–submission chia cho user hoạt động trong tháng. |
| 15 | Line chart Monthly First AC Practice | `OK` đầu tiên của cặp user–bài trên mọi loại submission là `PRACTICE`; chưa lọc candidates. |

## 5. Bàn giao kết quả

- Mở [notebook EDA](eda.ipynb), chọn kernel `.venv` có các thư viện ghi ở đầu notebook, rồi chọn **Restart Kernel → Run All**.
- Bản biểu đồ cập nhật ghi bảng so sánh tại `output/eda-v3/summary.csv` và 30 PNG **300 DPI** tại `output/eda-v3/figures/cf1000/` và `output/eda-v3/figures/cf5000/` (bản 10 hình cũ giữ ở `output/eda-v2/`). Hình 01, 02 và 06 dùng tỷ lệ phần trăm và nhóm đuôi riêng. Hình 10 thêm đường trung vị theo rating. Kiểm tra chữ và chú giải còn đọc rõ khi chèn vào báo cáo.
- Đặt nhận xét dưới từng hình trong notebook hoặc tổng hợp trong một file Markdown. Bàn giao bảng, PNG và nhận xét cùng link source code để nhóm đưa vào chương 3.
- Trước khi bàn giao, kiểm tra cohort đủ **1.000** và **5.000** user. Dùng **685.948** và **3.368.187** submission ID duy nhất trong hồ sơ nguồn làm mốc đối chiếu. Nếu số liệu lệch do lọc hoặc chọn phiên bản, ghi rõ lý do và số bản ghi bị ảnh hưởng. [Hồ sơ bộ 1.000](../../docs/superpowers/plans/phases/phase03-dataset-and-protocol.md#external1000) · [Hồ sơ bộ 5.000](../../configs/preparation/cf5000/expansion-v1/README.md)
