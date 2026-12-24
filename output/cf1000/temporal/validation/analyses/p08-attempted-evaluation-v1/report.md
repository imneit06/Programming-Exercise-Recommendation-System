# Đánh giá Attempted bổ sung trên mô hình train AC — 14/11/2026

Run `p08-attempted-evaluation-v1`; nguồn rankings: `p08-validation-baselines-v1`.
Người dùng duyệt thêm relevance Attempted sau khi đã xem kết quả P08; đây
là phân tích bổ sung/exploratory, không phải thí nghiệm xác nhận độc lập.

## Phạm vi giữ nguyên

Không train/scoring lại. Dùng nguyên top 10 của Popularity, Content và BPR
seeds 0/1/2 đã được train bằng AC. Cohort 1.000 user, candidates tại cutoff
`2025-05-01T00:00:00Z` và cửa sổ `[01/05/2025, 01/07/2025)` UTC giữ nguyên.
Không dựng/đọc nhãn Test hoặc thay hyperparameters, Proficiency, band.

Solved chính giữ nguyên first-AC trên mọi loại phải là Practice trong cửa
sổ. Attempted bổ sung tính bài candidate có ít nhất một submission cá nhân
Practice hợp lệ trong cửa sổ, kể cả thất bại hoặc bài từng thử trước cutoff
nhưng chưa AC. Repeated submissions chỉ tạo một cặp nhãn.

Giữ xử lý bảo thủ của policy hiện có: thiếu problem identity trong lịch sử
đến hết cửa sổ làm user không đủ bằng chứng nhãn; event/verdict/attribution
thiếu hoặc mơ hồ loại theo từng problem; team hoặc explicit ghost=True
không thành nhãn cá nhân. Đây không phải nhãn first attempt hoặc bài chưa
từng xem/thử. Chi tiết máy đọc được nằm trong `policy.json`.

## Coverage

| Thống kê | Solved chính | Attempted bổ sung |
| --- | ---: | ---: |
| Cohort giữ nguyên | 1.000 | 1.000 |
| User có nhãn ranking | 255 | 267 |
| User không nhãn | 745 | 733 |
| Cặp user–problem dương | 4.239 | 4.531 |

Attempted tăng **292 cặp** và **12 user**, không tăng mạnh quy mô đánh giá.
Solved là tập con của Attempted cho từng user; 255 user có Solved cũng có
Attempted. Trong 255 user chung có 4.518 nhãn Attempted; 12 user mới có
tổng 13 nhãn và không có hit trong top 10 ở bất kỳ model run nào.

Có 165 cặp Attempted trên 90 user đã có submission trước cutoff (mọi loại
quan sát được, chưa AC theo candidates tại cutoff). Chúng được giữ đúng
định nghĩa đề xuất bài chưa AC; không gọi đây là dự đoán bài chưa từng thử.
35 user có lịch sử thiếu problem identity vẫn bị loại nhãn bảo thủ;
không loại ngược họ khỏi cohort train.

## Kết quả theo mẫu số riêng của từng relevance

Solved macro trên 255 user; Attempted macro trên 267 user. Những số này
thuộc hai nhiệm vụ và hai mẫu số khác nhau, không là mức cải thiện mô hình.

| Model run | Recall Solved | Recall Attempted | NDCG Solved | NDCG Attempted | Hit pairs Solved → Attempted | User có hit Solved → Attempted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0,011322 | 0,010552 | 0,022591 | 0,021931 | 50 → 51 | 26 → 27 |
| Content | 0,003197 | 0,002694 | 0,005246 | 0,004925 | 12 → 12 | 11 → 11 |
| BPR seed 0 | 0,036743 | 0,033864 | 0,057879 | 0,055692 | 135 → 137 | 60 → 61 |
| BPR seed 1 | 0,037245 | 0,034385 | 0,054821 | 0,052774 | 123 → 126 | 53 → 54 |
| BPR seed 2 | 0,034448 | 0,029879 | 0,056618 | 0,054163 | 121 → 123 | 54 → 54 |

Số hit BPR chỉ tăng 2–3 cặp; số nhãn và user mẫu số tăng, nên macro Recall
có thể giảm. Không chọn relevance hoặc seed chỉ vì metric cao hơn.

## Đối chiếu trên cùng 255 user

Giữ cùng người dùng để tách tác động của 12 user bổ sung; label sets vẫn
khác nhau nên không diễn giải chênh lệch như model improvement.

| Model run | Recall Solved | Recall Attempted trên user chung | NDCG Solved | NDCG Attempted trên user chung |
| --- | ---: | ---: | ---: | ---: |
| Popularity | 0,011322 | 0,011049 | 0,022591 | 0,022963 |
| Content | 0,003197 | 0,002820 | 0,005246 | 0,005156 |
| BPR seed 0 | 0,036743 | 0,035458 | 0,057879 | 0,058313 |
| BPR seed 1 | 0,037245 | 0,036003 | 0,054821 | 0,055258 |
| BPR seed 2 | 0,034448 | 0,031285 | 0,056618 | 0,056712 |

Ngay trên nhóm chung, thêm Attempted không làm Recall tăng. NDCG BPR tăng
nhẹ về số đo vì có thêm bài trúng; không kiểm định thống kê ở đây. Kết quả
chưa cho thấy thay relevance giải quyết được vấn đề bỏ lỡ phần lớn nhãn.

## SKIPPED và độ nhạy nhãn

Có 3 cặp Attempted có submission SKIPPED trong lịch sử được phép đọc đến
hết cửa sổ. SKIPPED thể hiện có hành động submit nên được tính cho
Attempted; không bao giờ được coi là Accepted. Đây không nhất thiết là
SKIPPED xảy ra trong cửa sổ: có thể là lịch sử trước cutoff của cùng bài.

Độ nhạy loại cặp có SKIPPED và giao với sensitivity candidate IDs còn
4.528 nhãn/267 user. Danh sách đề xuất vẫn cố định; đây là **label-only
sensitivity**, không phải reranking đầy đủ trên candidates sensitivity.
Kết quả đầy đủ trong `summary.json`, không thay bảng chính.

## Diễn giải và tham khảo

Attempted đo mức khớp với hành vi chọn/thử bài; Solved đo mức khớp với kết
quả giải quan sát được theo first-AC Practice. Cả hai đều chịu exposure và
selection bias, không phải nhãn trực tiếp về sở thích, năng lực hay hiệu
quả học tập. Bài không có nhãn không được xác nhận là không phù hợp.

Nguồn khởi đầu: [References R10](../../../../docs/REFERENCES.md#r10-attempted-solved),
Zhao et al., DOI 10.1145/3158670. Phần bổ sung dùng protocol temporal của
đồ án, không tái lập random split hoặc next-basket của paper.

Solved vẫn là ground truth chính; Attempted được báo riêng. Challenge
metrics của danh sách gốc không đổi vì không đổi lists/profiles/band.
Kế hoạch áp dụng ở Test cần khóa tại G3/P10; chưa được chạy trong gói này.

## Kiểm chứng và tái lập

Lệnh từ gốc repository đã chạy:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q artifacts/runs/p08-attempted-evaluation-v1/test_audit.py tests/integration/test_candidates_labels.py tests/evaluation/test_profiles_evaluation.py
.\.venv\Scripts\python.exe -B artifacts/runs/p08-attempted-evaluation-v1/audit.py
```

- **97 tests pass**, 35,76 giây; fixture Attempted đã có RED → GREEN.
- Audit hoàn thành exit 0; 90,827 giây theo timer của script, gồm xác minh
  nguồn, dựng nhãn và đánh giá rankings đã có.
- Tái lập chính xác label-set IDs, positives và sensitivity positives của
  **1.000 nhãn Solved gốc**; Recall/NDCG từng user và macro của đủ 5 model
  runs khớp P08 trong sai số `1e-12`.
- Mọi Attempted nằm trong candidates cũ; kiểm Solved ⊆ Attempted từng user.
- **7.166 input files** có SHA-256 trước/sau bằng nhau; provenance ở
  `manifest.json`, môi trường Python/DuckDB, seeds nguồn, source hashes và
  context ID được ghi. Không có model fit hoặc thay đổi artifact nguồn.
- Kiểm lại input/source/output hashes sau cập nhật tài liệu: PASS; liên kết
  nội bộ, anchors mới, mã R1–R10 và `git diff --check`: PASS.
- `python -B -m pers.cli check-run-inputs --config configs/g2/validation_run.yaml`
  exit 0, giữ context `ef434367…`, đúng 1.000 user, không nạp model/nhãn.
- Nhánh dữ liệu normalized chỉ vào audit/evaluator; lọc event trước
  `2025-07-01` và observation trước boundary, gồm trường hợp event thiếu để
  audit uncertainty. Không truyền snapshot rộng/future labels cho trainer.
- Fixture bổ sung bắt lỗi dùng lại generator: materialize một user để hai
  phép tính Solved/Attempted đọc cùng dữ liệu. Các lần thử lỗi chưa xuất
  kết quả thành công và không thay nhãn cũ.

Outputs gọn trong một gói: `labels.json` (1.000 bộ nhãn cùng file, không
tạo 1.000 file mới), `per_user.json` (metrics Attempted cho 5 runs),
`summary.json`, `policy.json`, `manifest.json`, script/test/plan và báo cáo.
Chỉ dùng internal IDs, không đưa raw data/artifacts vào Git.
