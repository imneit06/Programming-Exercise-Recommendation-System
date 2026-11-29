# Thu thập dữ liệu bổ sung

[← Chỉ mục cấu hình](../README.md) · [Dữ liệu](../../data/README.md)

**Cập nhật 21/11/2026:** đã hoàn thành 8/8 batch, 4.000 handle mới; báo cáo queue cuối không còn partial/chưa xử lý. Crawl kết thúc ngày 15/11 lúc 13:13 giờ Việt Nam. Sau đó bộ cũ và tám batch đã normalize/audit/gộp thành 5.000 user, được duyệt G2 và freeze riêng. Xem [preparation](../preparation/cf5000/expansion-v1/README.md) và [G2 bộ 5.000](../protocols/cf5000-historical-v1/README.md). [Queue summary cuối](../../data/raw/cf5000-expansion-v1/queue-summary-f2b4257d105d418c916a7f9637b14efc.json) giữ nguyên như bằng chứng crawl.

Các lệnh bên dưới giữ để tra cứu vận hành/tái lập. **Không chạy lại plan/collect cho batch đã complete.** Không xóa checkpoint, response hoặc các manifest cũ khi đã kết thúc crawl; chúng giữ provenance và lịch sử resume.

<a id="cf5000-queue"></a>

**Queue đã ngừng sử dụng:** theo yêu cầu người dùng sau khi hoàn tất crawl, module `pers.data.expansion_queue` và các test riêng đã được gỡ khỏi source/tests. Không còn lệnh queue để chạy. Source đúng checksum lúc crawl được giữ tại `artifacts/archive/expansion-queue-v1.py` để đối chiếu `queue_source_sha256`; không nằm trong package hiện hành. `queue.log` và `queue-summary-*.json` trong raw giữ nguyên để audit. Collector từng batch `pers.data.expansion` vẫn được giữ.

<a id="cf5000-expansion"></a>

### Lịch sử chuẩn bị thu bổ sung ngày 14/11/2026

Phần bên dưới mô tả quyết định/ngân sách tại lúc chuẩn bị, không phải yêu cầu crawl lại hoặc trạng thái G2 hiện tại. Các số ước tính là dự toán cũ; không phải số đo của dataset sau xử lý.

[expansion.yaml](cf5000-expansion-v1/expansion.yaml) ghim raw manifest của 1.000 user hiện tại. Mục tiêu chọn thêm 4.000 handle, seed 42, 8 batch × 500 từ nguồn `contest.ratingChanges` contest 2000 đã lưu. Nguồn gốc có 27.828 handle theo manifest; số đủ điều kiện sau kiểm tra timestamp/loại trùng chỉ biết khi chạy plan. Không lọc theo current rating, nhãn Validation/Test hoặc điểm model. Chọn dựa vào nguồn contest/rating-update trước 01/05/2025; điều đó chưa chứng minh lịch sử submission sau thu đủ chất lượng.

Tại lúc chuẩn bị, đây là **snapshot bổ sung chưa có Gate PASS**, không sửa `cf1000-historical-v1` hoặc tích hợp vào grid bộ cũ. Collector cũ giữ giới hạn300 và fail-fast; luồng bổ sung riêng cho500, giữ overlap và hai full ID scans ổn định. Người dùng chạy lệnh dữ liệu thật theo `.claude/rules/heavy-commands.md`; mọi batch hiện đã complete, không chạy lại lệnh bên dưới vào cùng output.

**Bước 1 — tạo cohort offline, chưa gọi API:**

```powershell
.\.venv\Scripts\python.exe -B -m pers.data.expansion plan --config configs/collection/cf5000-expansion-v1/expansion.yaml
```

Mong đợi `status: selection_planned`, `new_handles: 4000`, `target_handles: 5000`, `batches: 8`, `network_requests: 0`. Private plan và manifest nằm tại `data/collection-plans/cf5000-expansion-v1/`; có handles nên không đưa vào Git. Script xác minh compressed/body checksums, contest đã kết thúc/rating-update trước cutoff, loại known handles không phân biệt hoa/thường, chia batch không giao nhau và ghim code/config/nguồn. Alias đổi tên chưa được giải quyết hoàn toàn; phải audit sau thu. Plan hoàn tất không có nghĩa crawl xong hoặc G2 mới PASS. Không chạy lại để ghi đè plan đã công bố.

**Bước 2 — thu một batch:**

```powershell
.\.venv\Scripts\python.exe -B -m pers.data.expansion collect --config configs/collection/cf5000-expansion-v1/expansion.yaml --batch 1
```

Raw tại `data/raw/cf5000-expansion-v1/cf5000-expansion-v1-b01/`, gồm response gzip, checkpoint, manifest UUID bất biến. CLI in path manifest và số user complete/partial/chưa thử. Exit 0 chỉ khi mọi handle của batch được xác minh hai lượt ID ổn định; exit 2 nếu partial. Đây là độ đầy đủ quan sát được, chưa là khả dụng Train/nhãn hoặc chứng minh toàn bộ lịch sử nền tảng. Lỗi riêng user được giữ và thu tiếp user khác khi còn budget; budget/cản trở catalog toàn cục dừng batch. Không loại raw Contest/Practice/team/ghost, không tải code hoặc toàn văn đề.

**Ngân sách cần xem trước khi chạy:** tối đa 4.000 request và 3 giờ active elapsed được ghi nhận/batch; 8 batch tối đa 32.000 request/24 giờ active. Bộ 1.000 nguồn ghi 5.149 request; nếu chi phí tương tự, 4.000 user bổ sung khoảng 20.600 request, riêng khoảng chờ 2,1 giây/request gần 12 giờ, cộng thời gian mạng/I/O/retry. Đây là ước tính, không bảo đảm đủ 4.000 user complete trong budget. Chưa đo dung lượng thực tế; có hai lượt quét lịch sử và checkpoint nên cần theo dõi đĩa. Khoảng cách 2,1 giây kế thừa collector và nằm trên mức tối thiểu 2 giây trong [API chính thức](https://codeforces.com/apiHelp), kiểm tra 14/11/2026. Chỉ một collector mạng chạy tại một thời điểm; không chạy đồng thời 8 batch hoặc với crawler khác. Grid offline có thể tiếp tục trên bộ cũ.

Sau batch 1, kiểm tra completeness/lỗi/request/time trước khi tiếp tục `--batch 2` đến `--batch 8`, chạy tuần tự. Không tự lặp/resume để gia hạn ngân sách. Nếu batch partial còn ngân sách và đã xem lỗi, resume rõ ràng:

```powershell
.\.venv\Scripts\python.exe -B -m pers.data.expansion collect --config configs/collection/cf5000-expansion-v1/expansion.yaml --batch 1 --resume
```

Request và elapsed cộng dồn qua resume. Batch complete bất biến; hết budget phải review, không sửa config/plan/checkpoint để renew. Giữ manifest và raw khi retry. Khóa `.codeforces-expansion-network.lock` hoặc `writer.lock` còn sau sự cố chỉ xử lý khi đã xác minh không có collector chạy. Code/config/nguồn đổi sau plan sẽ bị chặn. Các bước sau thu hiện đã hoàn tất; tra [preparation](../preparation/cf5000/expansion-v1/README.md) thay vì chạy lại collector. Chưa mở nhãn Test temporal.
