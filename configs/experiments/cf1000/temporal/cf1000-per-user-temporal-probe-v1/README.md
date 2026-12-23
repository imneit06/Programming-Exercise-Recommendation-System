# Audit thăm dò Per-User Temporal 70/15/15

Đo số user có đủ lịch sử để chia theo thời gian, phân bố cutoff cá nhân theo tháng và độ phủ bằng chứng Practice Availability trên bộ `cf1000`. Audit dùng cohort đã freeze và lịch sử trước **01/07/2025 00:00 UTC**, tức mốc kết thúc Validation của Historical Temporal v2. `test_proxy` là phần cuối của lịch sử phát triển dùng cho audit.

Với từng user, audit sắp xếp cặp Accepted theo thời điểm Accepted đầu tiên trên tất cả loại submission. Hai mốc thử nghiệm lấy từ vị trí 70% và 85%, làm tròn xuống, với các cặp cùng timestamp cùng thuộc một tập. Audit đếm riêng user có tập bị rỗng do trùng timestamp, user có dưới ba cặp và user có định danh bài chưa giải được. Bước này dùng phiên bản verdict đã quan sát mới nhất trước cuối Validation nếu có, hoặc proxy đã thu thập trong giới hạn quan sát của nguồn. Định danh chưa giải được dùng quy tắc bảo thủ của P04 trong audit này.

Ở mỗi cutoff cá nhân, audit tra view đã xuất bản gần nhất có mốc nhỏ hơn hoặc bằng cutoff đó, rồi đếm first-AC Practice cá nhân có trong catalog hợp lệ của view. Đây là độ phủ của **ba view có sẵn**, chưa phải tập candidates được dựng tại từng cutoff. Một cặp thiếu bằng chứng có thể do thiếu view, thiếu metadata, rating hoặc Practice Availability. Audit chưa đánh giá mức độ đầy đủ của catalog tại từng cutoff và chưa train hay chấm điểm mô hình.

Chạy từ gốc repo bằng PowerShell khi các artifact cục bộ đã sẵn sàng:

```powershell
.\.venv\Scripts\python.exe -m pers.experiments.analysis.per_user_temporal_probe --config configs/experiments/cf1000/temporal/cf1000-per-user-temporal-probe-v1/probe.yaml
```

Lệnh in đường dẫn `output/cf1000/temporal/validation/analyses/cf1000-per-user-temporal-probe-v1/summary.json` khi hoàn tất. Báo cáo gồm số đếm, kỳ quan sát, các view, checksums và môi trường chạy. Các nhóm thiếu hoàn toàn có số đếm bằng 0. Mỗi lượt audit công bố một file mới. Chưa đo thời gian chạy trên dữ liệu thật.

Đã đối chiếu sáu checksum của các tham chiếu manifest/cohort trong recipe. Lệnh `python -m pytest tests/evaluation/test_per_user_temporal_probe.py tests/integration/test_candidates_labels.py -q` đạt 29 test trên fixture tổng hợp, gồm kiểm tra giới hạn lịch sử, trùng timestamp và đầu ra tổng hợp.
