# Thiết kế demo: bundle, API cục bộ và giao diện React (P11–P12)

- Ngày: 03/12/2026. Trạng thái: đã được người dùng duyệt (03/12/2026).
- Phạm vi: Phase 7 (P11, P12) trong [PLAN](../../PLAN.md#phase-index) và [kế hoạch Phase 7](../plans/phases/phase07-api-and-demo.md).
- Cơ sở: [PRD](../../PRD.md) FR-01–FR-07, NFR-01–NFR-05; [Architecture](../../ARCHITECTURE.md) §4.1, §10.3, §13.

## 1. Mục đích

Demo chạy trên laptop trước hội đồng chấm đồ án, cho người xem tự thấy hệ khuyến nghị hoạt động: chọn hoặc nhập handle, lọc theo tags/rating, nhận tối đa 10 bài chưa Accepted kèm lý do gợi ý. Demo còn phải cho thấy trade-off cốt lõi của đồ án: model đoán trúng nhiều hơn (ALS, BPR) và model đẩy bài vào vùng thử thách vừa sức (Hybrid) cho ra danh sách khác nhau thế nào với cùng một user.

Báo cáo dùng Random AC @50 làm kết quả chính, Temporal làm tham chiếu. Vì vậy demo cho xem cả hai bối cảnh. Phần demo vẫn chỉ hiển thị tối đa 10 bài; K=50 là mốc đánh giá, không phải số bài hiển thị.

## 2. Mục tiêu, không làm, phải tránh

**Mục tiêu**
- Một màn hình, hai tab: **Temporal** và **Random AC**, cùng bộ dữ liệu **5.000 user**.
- Mỗi tab có ô chọn model: **Hybrid (mặc định), ALS, BPR**.
- Đáp ứng FR-01–FR-07: handle mẫu/nhập tay, lọc tags/rating, tối đa 10 bài có tên, tags, rating hoặc trạng thái thiếu rating, link Codeforces, lý do, mốc dữ liệu và cờ fallback.
- Chạy không cần Internet: frontend đã build được FastAPI phục vụ cùng origin với `/api`.

**Không làm**
- Không crawl, train lại, live sync hay gọi Codeforces trong request.
- Không đánh dấu bài trúng nhãn, không hiển thị metric từng user, không đóng gói file nhãn Validation/Test vào bundle. Bundle chỉ dùng cục bộ, không chia sẻ hay xuất như artifact nghiên cứu: `random_ac/history.parquet` (lịch sử chưa che) trừ `random_ac/view/events.parquet` (đã che) tái dựng được cặp Test của Random AC, tương đương nhãn Test.
- Không thêm model ngoài ba model trên (ItemKNN, CF + Topics, CF + Difficulty, Popularity, Content không có trong ô chọn; Popularity chỉ dùng cho danh sách chung, xem §5.4).
- Không responsive cho mobile; desktop/máy chiếu là đủ.
- Không hiện metric hay xếp hạng model; phần đánh dấu độ khó (§5.5) mô tả từng bài, không phải điểm số của model.

**Phải tránh (dù chạy được vẫn tính là hỏng)**
- Gợi ý bài user đã Accepted trong lịch sử mà tab đó biết.
- Gọi điểm xếp hạng là xác suất giải được, hứa hẹn tiến bộ, hay nói danh sách phản ánh tài khoản hiện tại.
- Trình bày năng lực ước lượng như trình độ thật của user, hoặc tự điền năng lực/vùng thử thách khi thiếu dữ liệu.
- Nói handle ngoài dataset là "không tồn tại"; giả lập năng lực hay lịch sử cho handle đó.
- Kết quả demo khác với những gì dịch vụ xếp hạng dùng chung trả về cho cùng input (frontend tự xếp hạng, hoặc API tự cài lại scoring).
- Hiển thị kết quả của request cũ sau khi bộ lọc đã đổi.

## 3. Ràng buộc

- Stack theo AGENTS §5: FastAPI cục bộ + React + Vite/TypeScript trong `frontend/`; không framework full-stack, không thư viện state riêng, không CDN (font/icon tự host).
- API và evaluator gọi cùng `pers.recommendation` (`recommend`/`recommend_many`, candidate policy). Frontend không chấm điểm.
- Lệnh nặng do người dùng chạy (`.claude/rules/heavy-commands.md`): `uv sync`, `npm install`, `npm run build`, `package-demo` trên dữ liệu thật, `serve-demo` với bundle thật.
- `uvicorn` chưa có trong môi trường; cần thêm dependency (FastAPI đã khai báo) và người dùng chạy `uv sync`. Node 24.19 / npm 11.17 đã có trên máy.
- Bundle chứa handle (dữ liệu cá nhân) nên nằm ngoài Git. Run/artifact đã công bố là bất biến: bundle mới có ID mới, không ghi vào thư mục `output/` của các run Test.
- Định danh trong code tiếng Anh; nội dung giao diện tiếng Việt, giữ thuật ngữ tags, rating, Accepted.

## 4. Các cách đã cân nhắc

| Cách | Mô tả | Đánh đổi | Quyết định |
| --- | --- | --- | --- |
| 1. Chấm điểm trực tiếp khi request | `package-demo` gom trọng số đã lưu, catalog, lịch sử tại mốc dữ liệu, cấu hình, handle mẫu và manifest/checksum. Server dựng lại scorer lúc khởi động, mỗi request gọi `recommend()` với bộ lọc | Đúng Architecture §4.1/§13, lọc chính xác trên toàn bộ ứng viên, cùng code với evaluator. Thời gian khởi động, RAM và độ trễ chưa đo | **Người dùng chọn** (03/12/2026) |
| 2. Tính sẵn top 200 mỗi user, API chỉ lọc | Server rất nhẹ | Lọc hẹp có thể thiếu bài dù thực tế đủ; API không gọi dịch vụ dùng chung lúc request, lệch thiết kế | Không chọn; chỉ xem lại nếu số đo của cách 1 không chấp nhận được |
| Đọc thẳng `output/` không đóng gói | — | Không manifest, không kiểm tra tương thích, trái NFR-01 | Loại |
| Train model riêng cho demo | — | Không cần: trọng số đã lưu cho cả hai lượt Test | Loại |

Các quyết định người dùng đã chốt trong buổi thảo luận 03/12/2026: bộ 5.000; hai tab Temporal và Random AC; tab Random AC **không** đánh dấu bài trúng; mỗi tab có ô chọn model; cách 1; chép view lịch sử từ máy đang giữ dữ liệu sang máy này; không hiện handle thật trong danh sách mẫu.

## 5. Thiết kế

### 5.1. Hai bối cảnh (tab)

| | Temporal | Random AC |
| --- | --- | --- |
| Nguồn | Lượt Test Temporal v2 bộ 5.000: `output/cf5000/temporal/test/cf5000-historical-v2-top50-v1/`, khóa G3 `configs/protocols/cf5000-historical-v2/g3-test-lock.yaml` | Lượt Random Test 5.000: `output/cf5000/random-ac/test/cf5000-random-ac-v1-test/test/` (BPR, Hybrid) và `cf5000-itemknn-als-random-v1-test/test/` (ALS); recipe `configs/experiments/cf5000/random-ac/`. Các manifest ghi checksum `seed-0`/`als-seed-0` trùng với lượt `cf5000-random-top50-test-v1-test` tạo số liệu @50 của báo cáo, nên dùng nguồn nào cũng ra cùng model; manifest bundle ghi cả hai |
| Mốc dữ liệu hiển thị | `t_test` = 01/07/2025 UTC (refit trên lịch sử trước mốc này) | Đọc từ manifest của view lịch sử Random (bộ `cf5000-historical-v1`); catalog theo manifest catalog của recipe. Hiển thị đúng giá trị manifest, không tự suy |
| Trọng số | `bpr-seed-0`, `als-seed-0` đã lưu | `seed-0-factors.npz` (BPR), `als-seed-0-factors.npz` |
| Hybrid | Dựng từ BPR seed 0 + hồ sơ năng lực theo cấu hình đã khóa (trọng số 0,8/0,1/0,1, `hybrid.yaml` trong khóa G3) | Dựng từ BPR seed 0 + hồ sơ theo cấu hình Hybrid của recipe Random |
| Ứng viên | Như evaluator Temporal: có Practice Availability tại cutoff, chưa Accepted theo lịch sử đã biết trước cutoff | Catalog của recipe trừ **mọi** bài user đã Accepted trong toàn bộ lịch sử chưa che của view Random, gồm cả 15% bị giữ lại khi đánh giá |

- Seed 0 cho mọi model: lựa chọn của người viết thiết kế; demo không trình bày biến động theo seed.
- Mỗi tab dùng đúng cấu hình đã tạo ra số liệu của tab đó, nên Hybrid hai tab có thể có trọng số khác nhau.
- Tab Random AC: model được train trên lịch sử đã che 15%, còn tập ứng viên lọc theo lịch sử đầy đủ. Đây là quy tắc riêng của demo, không thay đổi kết quả đánh giá Random AC đã công bố, và phải ghi trong manifest bundle. Hiện `recommend_many` yêu cầu candidate set và model cùng `view_id`; cách đáp ứng quy tắc này mà không nới kiểm tra đó cho evaluator thuộc phần builder quyết định (§6), nhưng phải có test chứng minh không bài Accepted nào lọt vào danh sách.

### 5.2. Bundle (P11)

- Lệnh `python -m pers.cli package-demo --config <config demo>` tạo thư mục bundle bất biến dưới `artifacts/demo/<bundle-id>/` (ngoài Git). Chỉ công bố manifest khi mọi kiểm tra pass.
- Nội dung: cho mỗi tab, trọng số BPR/ALS seed 0, cấu hình profiles/content/hybrid đã dùng, dữ liệu cần để dựng ứng viên và hồ sơ tại mốc dữ liệu, catalog (tên, tags, rating, contest/index để tạo link), danh sách tags/rating hiển thị được, handle mẫu.
- Không chứa: file nhãn Validation/Test, raw submissions, kết quả per-user của evaluator. Bundle chỉ dùng cục bộ, không chia sẻ hay xuất như artifact nghiên cứu: `random_ac/history.parquet` (lịch sử chưa che) trừ `random_ac/view/events.parquet` (đã che) tái dựng được cặp Test của Random AC, tương đương nhãn Test. Khi đóng gói, bundle còn kiểm tra từng file factor khớp với view chấm điểm của tab (users/items bằng các cặp Accepted đủ điều kiện train của view đó).
- Manifest: bundle ID, nguồn (đường dẫn + sha256 của run/config/view đã dùng), mốc dữ liệu từng tab, seeds, code revision, môi trường, checksums mọi file trong bundle, mô tả quy tắc ứng viên của tab Random AC.
- Handle mẫu: mỗi tab vài user đại diện cho các nhóm lịch sử nhiều, lịch sử ít, thiếu user factor (dùng fallback). Chọn tự động theo quy tắc ghi trong manifest, không chọn bằng nhãn hay metric. **Giao diện và `GET /api/demo` không hiện handle thật của user mẫu**: chỉ trả mã ẩn danh ổn định kèm nhãn nhóm (ví dụ "User A, lịch sử nhiều"); request gửi mã này thay cho handle. Ánh xạ mã → user nội bộ nằm trong bundle, ngoài Git. Ô nhập tay vẫn nhận handle thật (FR-01) và chỉ hiển thị lại đúng chuỗi người dùng đã nhập.
- Server khi khởi động kiểm tra checksum và tương thích (model ↔ view ↔ mapping); lệch thì không nạp và API trả 503 có cấu trúc.

### 5.3. API (P11)

Giữ hai endpoint của Architecture §4.1, mở rộng input/output cho tab và model:

- `GET /api/demo`: bundle ID, danh sách tab (tên, mốc dữ liệu, model khả dụng kèm một câu mô tả mỗi model), handle mẫu theo tab, tags và khoảng rating chọn được. Không trả raw submissions hay nhãn.
- `POST /api/recommendations`: `{context: "temporal" | "random_ac", model: "hybrid" | "als" | "bpr", handle hoặc sample_id, k (1–10), tags?, rating_min?, rating_max?}`. Trả `result_mode` (personalized, fallback, unavailable_offline, generic_fallback), tối đa `k` bài với tên, ID, tags, rating hoặc thiếu, link Codeforces, nguồn điểm, lý do, mốc dữ liệu, cờ fallback, số ứng viên còn lại sau lọc.
- Request không có cả `handle` lẫn `sample_id` nghĩa là xin danh sách chung (§5.4). Mỗi tab trong `GET /api/demo` có `default_model` và danh sách `samples` gồm `sample_id`, nhãn ẩn danh và nhóm lịch sử. Kiểu TypeScript đầy đủ ở `frontend/src/types.ts`.
- Response có thêm `proficiency_estimate` (số hoặc `null`) và `challenge_band` (`{low, high}` là biên của gap = rating − năng lực, không phải rating tuyệt đối; hoặc `null`) của user, và mỗi bài có `band_position`: `below` | `within` | `above` | `null`. Backend tính các trường này; frontend chỉ hiển thị (xem §5.6).
- Response có thêm `profile` (hoặc `null` với danh sách chung và handle ngoài dataset): `global_proficiency`, `counts` (`accepted`, `attempted`, `attempted_not_accepted`, `accepted_rated`, `accepted_unrated`), `skills` (`tag`, `value`, `evidence`, `sufficient`; tối đa 12 tag đủ bằng chứng và 6 tag thiếu bằng chứng), `skill_tags`, `topic_preferences` (`tag`, `share`; top 10) và `topic_other_share`, `rating_distribution` (`bucket_size`, `buckets`), `estimator` (tham số công bố) và `flags`. Số liệu lấy từ cùng view và bộ lọc train-eligible với `build_profiles`, nên ở Random AC không lộ cặp AC bị giữ lại; whitelist trường, không có user ID. Frontend chỉ vẽ, không tính lại điểm.
- Mỗi item có thêm `breakdown` (`null` với danh sách chung): `{model, score, components}`. Hybrid: ba thành phần `cf` (phân vị hoặc min–max trong danh sách ứng viên), `topics` (cosine với Topic Preferences, kèm `matched`) và `difficulty` (`exp(−khoảng lệch ngoài vùng / τ)`, kèm `gap`, `band_low`, `band_high`, `tau`, `distance`); mỗi thành phần có `value` (0–1 hoặc `null` khi thiếu), `weight`, `applied_weight` (sau khi bỏ thành phần thiếu và chia lại) và `contribution = applied_weight × value`. ALS/BPR chỉ có `cf` ở điểm thô; user không có vector rơi về Content với `topics` và `difficulty`. Item mà tổng tính lại lệch `score` thì không có breakdown thay vì hiển thị sai.
- Request sai kiểu/khoảng: 422. Bundle chưa sẵn sàng/không tương thích: 503. Handle ngoài dataset: 200 với `unavailable_offline` hoặc danh sách chung, không 404.
- Không nhận đường dẫn file hay cutoff từ client. Không gọi mạng ngoài, không train trong request.
- FastAPI đăng ký route `/api` trước static mount của frontend build.

Thay đổi này mở rộng hợp đồng tối thiểu ở Architecture §4.1 (thêm `context`, `model`). Cần cập nhật Architecture §4.1/§13 và kế hoạch Phase 7 cho khớp khi triển khai.

### 5.4. Fallback và lý do gợi ý

- Handle trong dataset thiếu user factor: dùng fallback Content như evaluator đã dùng, gắn cờ và nêu nguồn điểm.
- Handle ngoài dataset: báo "chưa có dữ liệu offline cho handle này", gợi ý chọn handle mẫu hoặc xem **danh sách chung** theo tags/rating xếp bằng Popularity của tab đang mở. Danh sách chung không gọi là gợi ý cá nhân hóa và không tuyên bố đã lọc bài Accepted.
- Lý do gợi ý lấy từ thành phần điểm thực tế (Architecture §13.4): CF (người có lịch sử tương tự đã giải), Topics (khớp chủ đề user hay làm), Difficulty (độ chênh rating so với Proficiency nằm trong band). ALS/BPR chỉ có lý do CF. Không sinh câu đánh giá điểm yếu; không dùng LLM.
- Hết ứng viên sau lọc: trả số bài thực có và gợi ý nới bộ lọc.

### 5.5. Giao diện (P12)

```
┌ Hệ khuyến nghị bài tập Codeforces ─────────── bundle <id> ┐
│ [ Temporal ]  [ Random AC ]                               │
│ Dữ liệu tính đến 01/07/2025 · Model: [Hybrid ▾]           │
│ Handle: [ chọn mẫu ▾ ] hoặc [ nhập handle ] [Gợi ý]       │
│ Tags: [dp] [greedy] [+]   Rating: [1200] – [1800]         │
├───────────────────────────────────────────────────────────┤
│ 1. 1520D – Tên bài     rating 1600   dp, greedy   ↗       │
│    Lý do: hợp chủ đề · độ khó trong vùng thử thách        │
│ ... tối đa 10 bài                                         │
│ ⚑ Fallback: chưa có user factor, dùng Content             │
└───────────────────────────────────────────────────────────┘
```

- Bộ lọc tags theo kiểu any-of: một bài khớp khi có ít nhất một tag đã chọn, cùng chính sách với ứng viên dùng chung.
- Một luồng: chọn tab → chọn model → chọn/nhập handle → lọc → danh sách. Đổi tab, model, handle hoặc bộ lọc thì gửi lại request; chỉ áp response của request mới nhất, xóa hoặc đánh dấu kết quả cũ.
- Trạng thái: loading, handle sai định dạng, ngoài dataset, ít lịch sử/fallback, thiếu rating, không còn ứng viên, lỗi API/bundle kèm nút thử lại.
- Mỗi model có một dòng mô tả trung lập trên giao diện, ví dụ ALS/BPR "ưu tiên bài người có lịch sử tương tự đã giải", Hybrid "cân bằng khả năng giải được với độ khó vừa thử thách". Không đưa metric hay xếp hạng model lên giao diện.
- Phong cách hình ảnh: xem §5.7.

### 5.6. Đánh dấu độ khó so với vùng thử thách

Mục đích: người xem thấy ngay khi đổi model, danh sách dịch giữa bài dưới vùng và bài trong vùng thử thách, không phải tự so rating. Người dùng duyệt ngày 03/12/2026.

```
Năng lực ước lượng (proxy): 1650 · Vùng thử thách: chênh rating 0 đến +200 so với kỹ năng ở các tag của từng bài.

1. 1520D  Tên bài   [Rating 1600 · dưới vùng, -80]   dp, greedy  ↗
2. 1385C  Tên bài   [Rating 1800 · trong vùng, +120]  math        ↗
```
(Số trong sketch chỉ minh họa.)

- **Năng lực ước lượng:** hiển thị như một con số tham khảo chung, không dùng để tính vị trí từng bài. Proficiency của user theo đúng estimator/profiles config mà tab đó đã dùng khi đánh giá, tính trên cùng view lịch sử mà model của tab được train (tab Random AC: view đã che, như evaluator). Không có đủ bằng chứng thì `null`.
- **Vùng thử thách:** hiển thị dưới dạng chênh rating (gap) so với kỹ năng ở các tag của từng bài, không đổi thành khoảng rating tuyệt đối: vị trí từng bài tính theo kỹ năng theo tag (trung bình đã làm mượt), thường thấp hơn năng lực chung (phân vị P80/P90), nên khoảng tuyệt đối từ năng lực chung sẽ mâu thuẫn với nhãn từng bài. Band tham chiếu mà evaluator dùng để tính Band Ratio của tab đó, đọc từ config đã ghim, không hardcode. Một vùng cho cả ba model trong cùng tab, nếu không phép so sánh giữa model mất nghĩa. Hai tab có thể có vùng khác nhau; mỗi tab hiện vùng của nó. Builder phải xác định đúng band nào ứng với Band Ratio đã báo cáo của từng tab và ghi nguồn vào manifest bundle.
- **`band_position` và `gap`:** gap = rating bài − kỹ năng theo tag của user (API trả `gap` cho từng bài, giao diện hiện cạnh nhãn vùng, ví dụ "trong vùng, +120"); `within` khi low ≤ gap ≤ high, `below` khi gap < low, `above` khi gap > high, khớp cách evaluator xếp một Gap vào band. Bài thiếu rating hoặc user thiếu năng lực: `gap` và `band_position` đều `null`.
- **Hiển thị:** nhãn có cả chữ ("dưới vùng", "trong vùng", "trên vùng") lẫn màu, không chỉ màu. Dòng năng lực luôn có chữ "ước lượng (proxy)". `null` thì ẩn dòng năng lực và nhãn, hiện một câu "Chưa đủ dữ liệu để ước lượng năng lực", không thay bằng 0.
- **Danh sách chung** cho handle ngoài dataset không có năng lực, nên không hiện nhãn vùng.

### 5.7. Hướng hình ảnh

Đề xuất từ skill `ui-ux-pro-max`, đã chỉnh theo ràng buộc dự án:

- Phong cách Minimalism / Swiss: nền sáng, lưới rõ, tương phản cao, ít trang trí. Chỉ chế độ sáng; chữ cơ sở 18px vì trình chiếu bằng máy chiếu.
- Màu (semantic tokens CSS): primary `#1E3A5F`, accent cho nút "Gợi ý" `#B45309` (chữ trắng), background `#F8FAFC`, card `#FFFFFF`, foreground `#0F172A`, muted foreground `#475569`, border `#CBD5E1`, destructive `#DC2626`. Màu ba trạng thái vùng chọn khi làm, phải đạt tương phản 4.5:1 với chữ.
- Font: Be Vietnam Pro (tiêu đề) + Noto Sans (nội dung), tải về và tự host trong `frontend/`, có subset tiếng Việt; không dùng link Google Fonts.
- Bố cục: cột điều khiển bên trái (tab, model, handle, bộ lọc), danh sách kết quả bên phải. Hai tab trình bày như "bối cảnh dữ liệu" với một dòng giải thích dưới tab.
- Chuyển động: chỉ CSS transition 150–250 ms, tôn trọng `prefers-reduced-motion`; không GSAP hay thư viện animation.
- Request: mỗi request mới hủy request cũ (`AbortController`) và mang số thứ tự; response không phải mới nhất bị bỏ. Kết quả cũ mờ đi khi đang tải.
- Fallback, thiếu dữ liệu, lỗi: thông báo nằm trong khung kết quả (không toast tự biến mất); lỗi dùng `role="alert"`; trạng thái rỗng luôn có gợi ý bước tiếp theo.
- Điều hướng đủ bằng bàn phím, focus luôn hiện; icon SVG tự host có nhãn, không emoji.

## 6. Phần để builder quyết định

- Cấu trúc file trong bundle, định dạng lưu (Parquet/NPZ/JSON) và cách dựng lại scorer từ trọng số đã lưu, miễn là gọi cùng scorer/service mà evaluator dùng.
- Cách đáp ứng quy tắc ứng viên của tab Random AC (§5.1) mà không nới kiểm tra `view_id` cho đường evaluator.
- Cách khôi phục đường dẫn dữ liệu của recipe Random sau khi dữ liệu đã được sắp xếp lại (theo `configs/README.md`, `data/README.md`); không chạy config trong archive.
- Quy tắc định lượng chọn handle mẫu, miễn ghi vào manifest và không dựa vào nhãn/metric.
- Cách tổ chức component React và CSS.

## 7. Kiểm chứng

- Test trên fixture tổng hợp (theo kế hoạch Phase 7): bundle lệch checksum/mapping bị từ chối; API và `recommend()` offline trả cùng danh sách cho cùng input; request không gọi mạng hay train; handle ngoài dataset trả đúng mode; danh sách chung không tuyên bố đã lọc Accepted; tab Random AC không trả bài đã Accepted trong lịch sử đầy đủ; 422/503 đúng trường hợp.
- Test §5.6: `band_position` đúng ở hai biên của band (gap = low, gap = high) và ngoài band; cùng user và tab thì `proficiency_estimate` và `challenge_band` giống nhau với cả ba model; thiếu rating hoặc thiếu năng lực trả `null`, không trả 0.
- `npm --prefix frontend run typecheck` và `build` (người dùng chạy lần đầu vì cần `npm install`).
- Đo trên bundle thật (người dùng chạy): thời gian `package-demo`, thời gian khởi động và RAM của `serve-demo`, độ trễ một request có và không có bộ lọc. Không cam kết latency trước khi đo; nếu quá chậm thì quay lại xem xét cách 2.
- Diễn tập offline theo P12: ngắt Internet, chạy frontend build qua backend, thử đổi bộ lọc khi response cũ về chậm, tắt backend, bundle lỗi, handle ngoài dataset.

## 8. Rủi ro và việc còn mở

- Hiệu năng cách 1 trên 5.000 user × 2 tab chưa đo.
- **View lịch sử tại cutoff Test của bộ 5.000 (`p06-cf5000-test-cutoff-asof-v1`, sha `937681…`) không có trên máy này** (kiểm tra 03/12/2026: `data/processed/cf5000/` chỉ có `normalized-v1` và `normalized-batches-v1`; view catalog `p06-cf5000-train-asof-v1` cũng vắng). Cả hai tab cần view này: tab Temporal để dựng ứng viên, hồ sơ, Content/Popularity và catalog; tab Random AC để lấy lịch sử đầy đủ cho quy tắc ứng viên. Manifest các run ghi đường dẫn trên một máy khác. `package-demo` trên dữ liệu thật bị chặn cho tới khi có view với đúng checksum. **Người dùng chọn (03/12/2026): chép hai view `p06-cf5000-test-cutoff-asof-v1` và `p06-cf5000-train-asof-v1` từ máy đang giữ dữ liệu vào `data/processed/`**, rồi kiểm tra sha256 manifest khớp giá trị đã ghim trong recipe trước khi đóng gói. Phần fixture, API và frontend làm được độc lập.
- **Cập nhật 03/12/2026:** hai view đã có trên máy tại `data/splits/cf5000/temporal/as-of-2025-07-01/` (sha256 manifest `937681c2…`, khớp) và `data/splits/cf5000/temporal/as-of-2025-05-01/` (`f009deb2…`, khớp). Đường dẫn khác recipe cũ; `package-demo` xác định view theo `view_id` + checksum, không di chuyển thư mục.
- `data/README.md` đang bị xóa trong working tree (chưa commit), trong khi CLAUDE.md và các recipe vẫn trỏ tới nó.
- Tài liệu (Architecture §4.1/§13, Phase 7, PRD nếu cần) chưa phản ánh hai tab, ô chọn model, phần đánh dấu độ khó và quyết định Random AC @50; cập nhật khi triển khai.
- Hai tab có thể dùng band khác nhau (ví dụ cấu hình Hybrid Temporal 5.000 khai báo [0, 200], cấu hình Hybrid của recipe Random lấy từ bộ 1.000 khai báo [0, 400]). Cần xác nhận band tham chiếu của evaluator cho từng tab trước khi đóng gói; nếu khác nhau, giao diện phải hiện rõ vùng của từng tab.
