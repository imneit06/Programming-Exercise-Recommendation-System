# Audit 745 user không có nhãn Validation

Ngày thực hiện: 14/11/2026. Run: `p08-unlabelled-validation-audit-v1`.

## Kết quả chính

Cohort 1.000 user; cutoff `2025-05-01T00:00:00Z`, cửa sổ đánh giá
`[2025-05-01T00:00:00Z, 2025-07-01T00:00:00Z)`. Đối chiếu từng user,
candidate-set ID và số nhãn giữa artifact P08 của cả 5 model runs và nhãn
Validation đã công bố: 255 user có 4.239 nhãn; 745 user không có nhãn.

| Nhóm loại trừ nhau trong 745 user | User | Tỷ lệ trên 745 |
| --- | ---: | ---: |
| Không có submission quan sát được trong cửa sổ | 531 | 71,28% |
| Có submission nhưng không có submission Practice | 68 | 9,13% |
| Có Practice nhưng không có AC ở bất kỳ loại hoạt động nào | 11 | 1,48% |
| Có Practice, có AC ở loại khác, nhưng không có AC Practice | 4 | 0,54% |
| Có AC Practice nhưng không có nhãn hợp lệ | 131 | 17,58% |
| Tổng | 745 | 100% (sai số làm tròn) |

Như vậy 531/1.000 user không có submission trong cửa sổ này. Có 469 user
có submission: 255 có nhãn và 214 không có nhãn; trong 214 người đó, 83
không có AC Practice và 131 có AC Practice nhưng không thỏa protocol nhãn.
Không có submission không đồng nghĩa không đăng nhập, đọc bài hoặc hoạt động
ngoài dữ liệu submissions. Không gọi cả 745 user là không hoạt động.

## Vì sao 131 user có AC Practice vẫn không có nhãn?

Đếm 1.586 cặp user–problem khác nhau có ít nhất một AC Practice trong cửa sổ,
trên riêng 131 user này. AC lặp cùng bài không tăng số cặp. Dùng lý do loại
từ nhãn đã công bố; không tạo lại hoặc nới ground truth.

| Lý do nhãn ưu tiên | Cặp user–problem | User có lý do này |
| --- | ---: | ---: |
| `incomplete_or_ambiguous_history` | 1.059 | 26 |
| `metadata_unverified_at_cutoff` | 475 | 100 |
| `not_candidate_at_cutoff` | 52 | 20 |

Số user ở bảng này chồng lặp; không cộng thành 146 user độc lập. Số cặp
phân theo lý do ưu tiên là loại trừ nhau và cộng đúng 1.586.

- Cả 26 user có lý do lịch sử không đủ xác minh đều có submission thiếu
  problem ID trong lịch sử trước hết cửa sổ. Đã kiểm tra hai tập user bằng
  nhau, không chỉ bằng số lượng. Hàm `_labels_from_rows` đặt
  `unknown_user_history=True` khi gặp submission thiếu problem ID và loại
  bảo thủ nhãn của user đó: không thể chắc một AC của bài không rõ danh tính
  đã xảy ra trước AC đang xét hay chưa. Đây là quy tắc đã có, không phải
  lỗi vừa phát sinh trong audit. Toàn bộ 745 user có 35 người có vấn đề này;
  26 người trong số đó có AC Practice trong cửa sổ. Phần phát triển ở Phase 3
  cũng đã ghi nhận 35 user thiếu problem ID; audit này không đổi Gate G2.
- 475 cặp không có bài trong catalog đã ghim tại cutoff; không mặc định đó
  đều là bài mới, vì còn có thể là bài ngoài phạm vi catalog. Không bổ sung
  metadata hiện tại để hồi dựng lịch sử.
- Trong 52 cặp không thuộc candidates: 41 cặp bị loại vì `missing_rating`,
  11 cặp vì `already_accepted_before_cutoff`.
- Tổng cộng 41/1.586 cặp có bằng chứng AC trước cutoff. Đây là thống kê
  chồng lặp, không phải thêm 41 cặp ngoài bảng; lý do lịch sử không rõ hoặc
  metadata có thể được ưu tiên trước kiểm tra đã AC.
- 1.059 cặp bị loại do lịch sử không rõ không tương đương 1.059 nhãn dương
  có thể khôi phục: chúng còn có thể không thỏa các điều kiện khác.

Tất cả 745 user đều có submission trước cutoff. Không có event thiếu thời
gian hoặc attribution chưa xác minh trong lịch sử đầu vào của 745 user ở
phạm vi audit; không có participant type thiếu trên submissions trong cửa
sổ của họ. Các kết luận này không xác nhận lịch sử ngoài phạm vi đã crawl.

## Hàm ý cho bước tiếp theo

Nguyên nhân lớn nhất tính theo số user là ít hoạt động trong cửa sổ Validation,
không phải không crawl được 1.000 user. Crawl thêm lịch sử của chính 1.000
user không tự giải quyết được 531 người không có submission trong giai đoạn
này. Audit chưa cung cấp bằng chứng để quyết định tăng số user hoặc thay cửa sổ.

Tiếp tục P09 trên cohort/protocol đã khóa, báo rõ 1.000 user tổng và 255 user
có nhãn ranking. Giữ 745 người trong các phân tích coverage/challenge đủ dữ
liệu; không gán họ Recall=0. Nếu muốn phục hồi problem ID hoặc bổ sung bằng
chứng metadata, cần review khả năng và policy trước khi thay artifact đã khóa;
không tự phục hồi bằng suy đoán. Không lọc cohort theo việc có nhãn tương lai.

## Kiểm chứng, phạm vi và tái lập

Lệnh chạy từ gốc repo:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q artifacts/runs/p08-unlabelled-validation-audit-v1/test_audit.py tests/integration/test_candidates_labels.py
.\.venv\Scripts\python.exe -B artifacts/runs/p08-unlabelled-validation-audit-v1/audit.py
```

- Fixture phân nhóm, chống đếm submission lặp, UTC và chặn event ở cuối
  cửa sổ, giữ phiên bản verdict đã biết tại cutoff, cùng history thiếu ID:
  đã chạy RED → GREEN. Tổng lệnh kiểm chứng cuối: **28 tests pass**, 18,75 giây.
- Audit cuối hoàn thành exit code 0, 6,676 giây theo bộ đếm trong script.
- Không train lại, không gọi mạng, không đổi cutoff/cohort/policy, không
  đọc hoặc dựng nhãn Test. Parquet normalized có chứa event tương lai về
  mặt vật lý; truy vấn lọc `event_time < 2025-07-01` hoặc event time thiếu
  (chỉ để kiểm tra thiếu bằng chứng), và chặn observation quá boundary.
- Không sửa file source data hoặc kết quả P08/P06. SHA-256 hai Parquet đầu
  vào khớp normalized manifest. Mọi file tiêu thụ có hash đầu/cuối bằng nhau;
  đường dẫn và hashes được lưu trong `manifest.json` của audit.
- Chọn phiên bản submission theo cùng ưu tiên của `_choose`: giữ phiên bản
  quan sát trước cutoff nếu có, còn lại lấy quan sát mới nhất trong boundary.
  Hoạt động chỉ là thống kê mô tả; nhãn đã công bố là nguồn quyết định relevance.
- Verdict/participant type kế thừa giới hạn xấp xỉ của policy đã duyệt;
  không suy ra xác suất giải đúng hoặc tiến bộ học tập.
- Lần chạy thử audit đầu gặp lỗi DuckDB thiếu `pytz` khi xuất timestamp về
  Python; đã chuyển so sánh timestamp sang SQL, không cài dependency. Không
  dùng output của lần lỗi làm bằng chứng kết quả.

Các file cùng thư mục: `summary.json` (tổng hợp), `per_user.json` (1.000 internal
IDs và hoạt động), `excluded_practice_ac_pairs.json` (1.586 cặp và lý do),
`audit.py`, `test_audit.py`, `manifest.json`. Không công bố handle hoặc đưa
artifacts/data vào Git. Báo cáo này mô tả Validation, không thay kết quả chính
và không chốt lựa chọn nghiên cứu còn mở.
