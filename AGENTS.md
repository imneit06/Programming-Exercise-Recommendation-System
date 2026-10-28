# Hướng dẫn agent — Programming Exercise Recommendation System

Áp dụng cho toàn bộ repository. Mục tiêu là triển khai đồ án theo từng gói việc, giữ đúng thiết kế nghiên cứu và tạo đầu ra có thể kiểm chứng trong khung 6–7 tuần đã đề xuất.

## 1. Đọc tài liệu và xác định phạm vi

| Tài liệu | Vai trò |
| --- | --- |
| [PRD](docs/PRD.md) | Mục tiêu sản phẩm, phạm vi MVP, FR/NFR và tiêu chí nghiệm thu |
| [Architecture](docs/ARCHITECTURE.md) | Thiết kế dữ liệu, temporal protocol, mô hình, evaluation và demo |
| [PLAN](docs/PLAN.md) | Tổng quan 8 Phase, P01–P13, tiến độ, phụ thuộc và review G1–G4 |
| [Kế hoạch từng Phase](docs/PLAN.md#phase-index) | Checklist, giao diện, kiểm chứng và bàn giao tại `docs/phases/PHASE-01.md`–`PHASE-08.md`; chọn Phase từ PLAN |
| [References](docs/REFERENCES.md) | Nguồn tham khảo, Related Work, mức kiểm chứng và giới hạn so sánh |

- Trước khi triển khai, đọc PRD/Architecture/PLAN và file Phase chứa Pxx được giao theo liên kết ở PLAN; đọc References khi dùng phương pháp, thư viện hoặc viết nhận xét khoa học. Checklist chính và bằng chứng bàn giao cập nhật tại file Phase; PLAN chỉ đồng bộ trạng thái tổng thể, blocker và review. Kiểm tra phiên bản thực tế trong file, không dựa vào trí nhớ từ phiên làm việc cũ.
- Yêu cầu và quyết định mới nhất của người dùng xác định phạm vi công việc. PRD là nguồn yêu cầu, Architecture cụ thể hóa thiết kế, PLAN tổ chức thực hiện; References không tự tạo thêm yêu cầu MVP.
- Nếu tài liệu mâu thuẫn và ảnh hưởng mô hình, protocol, dữ liệu hoặc nghiệm thu, nêu rõ vị trí và đề xuất để review trước khi làm phần phụ thuộc. Vẫn tiếp tục phần độc lập đã được giao.
- Tài liệu dự án viết bằng tiếng Việt, giữ thuật ngữ chuyên ngành khi cần; định danh trong code dùng tiếng Anh theo cấu trúc hiện có. Chỉnh đúng phần liên quan, tránh sao chép toàn bộ thiết kế vào file hướng dẫn này.

## 2. Cách thực hiện một gói việc

1. Kiểm tra `git status`, trạng thái Phase/Pxx, điều kiện bắt đầu, quyết định review và artifact đã có. Giữ các thay đổi đang tồn tại của người dùng.
2. Xác định đầu ra và kiểm chứng của Pxx theo PLAN. Thực hiện trong phạm vi được giao; không tự coi việc duyệt tài liệu là yêu cầu viết code, cài dependency, crawl hoặc chạy thực nghiệm.
3. Với logic dữ liệu/domain, tạo fixture, xác nhận test thất bại đúng lý do rồi hiện thực và kiểm chứng theo PLAN. Với sửa tài liệu/cấu hình đơn giản, dùng kiểm tra phù hợp với thay đổi.
4. Ghi bằng chứng đầu ra, lệnh thực sự đã chạy, run/artifact IDs và vấn đề còn mở. Chỉ đánh dấu checkbox hoàn thành khi đã đủ bằng chứng; không đánh dấu cả Phase nếu còn thiếu điều kiện hoặc review.
5. Báo ngắn gọn phần đã làm, kết quả kiểm chứng, rủi ro/phần bị chặn và bước tiếp theo trong phạm vi đã giao. Thao tác kỹ thuật thông thường không cần thêm vòng phê duyệt ngoài các mốc và thay đổi cần review đã quy định.

Giữ nguyên 8 Phase, P01–P13 và G1–G4. Quyết định còn mở ở PLAN §4.3 phải được chốt bằng đúng dữ liệu/quy trình; không tự điền tham số hoặc tuyên bố phương án đã được duyệt. Đề xuất thay đổi stack, mô hình, công thức Proficiency, metrics, ground truth, protocol hoặc phạm vi bắt buộc để người dùng review trước khi áp dụng.

## 3. Những ràng buộc nghiên cứu phải giữ

- **Mục tiêu:** đề xuất tối đa 10 bài chưa Accepted, cân bằng Solvability và Appropriate Challenge. Không đặt điều kiện Hybrid phải thắng Baseline.
- **Lịch sử:** thu cả Contest + Practice, giữ raw submissions và `participantType`. Mapping train cá nhân và xử lý team/loại hoạt động khác theo policy được review; không xóa bằng chứng Accepted chỉ vì loại submission đó không được dùng train.
- **Ground truth:** Accepted đầu tiên của cặp user–problem trên mọi loại submission phải thuộc Practice trong cửa sổ đánh giá, và bài thuộc candidates hợp lệ tại cutoff. Practice AC sau một Contest AC không trở thành nhãn dương mới.
- **Temporal protocol:** ưu tiên Historical Temporal Split với các mốc chung. Tách event/observed/available time; không dùng snapshot rating/tags/verdict hiện tại để mặc định tái dựng quá khứ. Prospective Evaluation chỉ là phương án thay thế/bổ sung được review riêng.
- **Candidates và labels:** bài phải có bằng chứng Practice Availability trước cutoff và chưa Accepted theo lịch sử đã biết tại cutoff. Future labels chỉ đi vào nhánh xây/audit nhãn và evaluator; trainer, profile builder, scorer và recommendation service không nhận chúng. Không dùng Accepted tương lai để lọc candidates hoặc negative samples BPR.
- **Proficiency:** giữ Quantile-based Proficiency từ các bài Accepted khác nhau có rating hợp lệ làm công thức ứng viên; skills/preferences theo Architecture §9. Attempts và problem-level acceptance rate hiện chỉ phục vụ EDA. Không tự thêm chúng vào estimator hoặc scoring.
- **Mô hình:** giữ Popularity-based, Content-based, BPR-MF và Difficulty-aware Hybrid. Bốn nhánh ablation là CF, CF + Topics, CF + Difficulty, CF + Topics + Difficulty; BPR-MF chính là CF, tổng cộng sáu cấu hình scoring. Bỏ Topics scorer không loại hết tags vì Difficulty còn dùng skill theo tag.
- **Evaluation:** giữ NDCG@10, Recall@10, Difficulty Gap, Challenge-Band Ratio và Ranking–Challenge Trade-off; kết quả chính dùng toàn bộ candidates hợp lệ với cùng protocol. Chọn tham số bằng Train/Validation, khóa trước Test; dùng chung reference estimator/band, ít nhất 3 seed cho mô hình ngẫu nhiên và bootstrap theo user theo analysis plan.
- **Diễn giải:** Proficiency và Difficulty Suitability là proxy. Điểm ranking không phải xác suất giải đúng đã hiệu chuẩn; kết quả offline không chứng minh Actual Learning Improvement. Báo cả kết quả không cải thiện và giới hạn của dữ liệu.

P09/G3 phải có phân tích Validation về độ nhạy/độ phủ Proficiency, tính khả dụng/độ nhạy challenge band và warm-user/warm-item/fallback theo Architecture §11.4–11.5. P10 thực hiện analysis plan đã khóa; kết quả trên tập warm là phân tích bổ trợ, không thay kết quả chính hoặc trở thành lý do tuning lại bằng Test.

## 4. Gate và quyết định review

| Mốc | Điều kiện/ý nghĩa |
| --- | --- |
| G1 — Pilot Review | Đánh giá tính khả thi và duyệt bước thu thập tiếp. Pilot 50–100 user không phải đạt quy mô dataset chính; cho phép thu thêm không đồng nghĩa Feasibility Gate PASS |
| G2 — Main Dataset/Protocol Review | Review dataset/protocol chính và Gate PASS có bằng chứng trước thực nghiệm chính. Ngưỡng phải ghi đơn vị, phạm vi dataset/cohort/cửa sổ; không suy PASS từ pilot |
| G3 | Review phân tích Validation, khóa estimator/band/config/fallback/nhóm và analysis plan trước mở Test |
| G4 | Review FR/NFR, kết quả/giới hạn, demo, tái lập, báo cáo/slides và trạng thái paper |

- Thứ tự thu thập: Smoke Test 10–20 user → kiểm tra temporal feasibility trên mẫu nhỏ bằng phần tối thiểu P03/P04 → mở rộng pilot khi có cơ sở → G1 → dữ liệu chính/G2. Smoke Test không xác nhận Gate PASS.
- Gate `PENDING` hoặc `REVIEW_REQUIRED`, kể cả PASS mất hiệu lực, chặn các run chính phụ thuộc. Chỉ tiếp tục kiểm chứng/thu bổ sung có mục tiêu trong phạm vi và ngân sách được duyệt, fixture hoặc công việc độc lập; không tự hạ ngưỡng, nới Practice Availability, đổi ground truth hay protocol.
- Thực hiện đường xử lý và mốc review ảnh hưởng lịch tại [PLAN §4.4](docs/PLAN.md#gate-recovery), gồm báo ngay trở ngại chặn protocol và review cuối tuần 1/2 khi chưa đủ điều kiện. Không tự gia hạn crawl hoặc chuyển sang tuần dự phòng để bỏ qua review.
- Nhãn Test chỉ được audit theo quy tắc khóa sau G3 tại P10. Không dùng Test để chọn ngưỡng, cohort, cutoffs hoặc sửa thiết kế; lỗi sau khi xem Test phải được ghi nhận và review theo PLAN.

## 5. Stack và phạm vi MVP

- Backend Python modular monolith; HTTPX, raw JSON nén, Parquet/DuckDB, NumPy/SciPy sparse, BPR CPU qua adapter `implicit`, YAML/JSON và pytest theo Architecture. Kiểm chứng tương thích trên Windows và khóa dependency; lỗi backend không tự cho phép thay thuật toán.
- Ưu tiên offline pipeline, Baselines, Hybrid/ablation và evaluation. Demo dùng React + Vite/TypeScript gọi FastAPI cục bộ, cùng shared candidate/ranking service; frontend không triển khai lại scoring Python.
- Demo nạp model/dataset đã chuẩn bị, frontend build và assets cục bộ; chạy không cần Internet nhưng cần API localhost. Không crawl, retrain hoặc live sync trong request MVP; không thêm microservices, Redis, GPU hay cloud bắt buộc.
- Handle trong dataset dùng lịch sử tại cutoff và fallback có cờ khi thiếu dữ liệu. Handle ngoài dataset chỉ nhận trạng thái chưa có dữ liệu offline hoặc generic fallback; không tuyên bố tài khoản không tồn tại, đã xác minh hoặc đã lọc lịch sử Accepted.
- Live synchronization và thí nghiệm Practice-only so với Contest + Practice là phần mở rộng/bổ sung theo tài liệu, không điều kiện hoàn thành MVP.

## 6. Kiểm chứng và quản lý dữ liệu

- Các lệnh trong PLAN là mục tiêu triển khai. Trước khi dùng, kiểm tra file, môi trường và subcommand/script thực sự tồn tại; báo rõ phần chưa thể chạy, không coi lệnh dự kiến là đã thành công.
- Chạy kiểm chứng phù hợp với Pxx/thay đổi: pytest cho dữ liệu, temporal rules, metric, scoring và API; `typecheck`/`build` khi có frontend; kiểm tra demo offline theo P11/P12. Không cài dependency hay scaffold chỉ để xác minh một thay đổi tài liệu.
- Với tài liệu, kiểm tra diff, liên kết nội bộ, tham chiếu phiên bản và `git diff --check`. Không cần tạo test chỉ để xác nhận câu chữ tĩnh.
- Giữ raw và provenance; snapshot/artifact đã công bố là bất biến. Manifest cần đủ snapshot/split/policy IDs, cutoffs UTC, mappings, config, seeds, môi trường, code revision và checksums để tái lập.
- Không đưa raw data, ánh xạ handle, artifact lớn hoặc thông tin xác thực vào Git theo mặc định. Bản xuất nghiên cứu ưu tiên internal IDs; quyền chia sẻ/lưu giữ phải được xác nhận trước khi công bố dữ liệu.
- Không tự tạo kết quả thực nghiệm, mức tăng metric, trạng thái Gate, bằng chứng submit paper hoặc tuyên bố khoa học. Dữ liệu tổng hợp phải được ghi rõ là fixture.

## 7. Nguồn tham khảo và Git

- Kiểm tra nguồn gốc khi bổ sung citation hoặc nhận định kỹ thuật. Phân biệt đã đọc toàn văn, đọc từng phần và metadata/abstract; “chưa xác minh” không có nghĩa nghiên cứu trước không thực hiện. Ghi hệ/năm/ngành khi dùng venue ranking; không dùng hạng venue để suy chất lượng từng paper hoặc novelty của đồ án.
- Kiểm tra diff trước khi kết thúc, giữ thay đổi ngoài phạm vi. Không tự reset/clean/ghi đè dữ liệu hoặc sửa lịch sử Git để dọn workspace.
- Commit/push khi người dùng yêu cầu hoặc đã giao quy trình đó cho phạm vi công việc hiện tại. Stage đúng file liên quan, kiểm tra staged diff và dùng commit message mô tả thay đổi; không force-push hoặc amend commit đã push khi chưa được yêu cầu.
- Không tự tạo thêm tài liệu thiết kế, mô hình hoặc hạ tầng ngoài phần được giao. Cập nhật tài liệu liên quan khi hành vi được duyệt thay đổi, giữ các quyết định còn mở và trạng thái tiến độ đúng với bằng chứng.
