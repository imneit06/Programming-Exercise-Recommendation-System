# Chẩn đoán Train coverage và nguồn điểm BPR — Validation P08

Ngày 14/11/2026. Run `p08-bpr-train-coverage-audit-v1`.

## Kết luận trong phạm vi audit

**Thiếu mapping user/item đã được huấn luyện và fallback không giải thích
được phần lớn kết quả BPR thấp.** 254/255 user có nhãn có tương tác AC
train và nằm trong mapping của mô hình; 4.175/4.239 cặp nhãn (98,49%) có
cả user và item trong mappings đã dùng train. Phần lớn user không có hit
vẫn có mapping cho user và cho mọi bài ground truth của họ.

Đây là kết luận về coverage và đường tính điểm, không chứng minh embedding
được học tốt hoặc mô hình đã hội tụ. P08 không lưu factor arrays nên audit
không thể kiểm tra trực tiếp chất lượng/độ hữu hạn của toàn bộ vectors.

## 1. Train có gì?

Nạp feature qua guarded loader tại cutoff **01/05/2025 UTC**, dựng lại đúng
`_interaction_matrix` hiện dùng trong BPR: các cặp user–problem khác nhau
với `train_activity_eligible AND verdict='OK'`. AC lặp không tăng trọng số.
Không đọc nhãn để dựng ma trận, không gọi `model.fit`.

| Thống kê | Giá trị |
| --- | ---: |
| User trong ma trận train | 990 |
| Item trong ma trận train | 9.091 |
| Cặp AC train nhị phân | 211.644 |
| Mật độ ma trận 990 × 9.091 | 2,35% |
| Trung vị số bài AC train trên toàn bộ 1.000 user | 109 |
| Trung vị số bài AC train trên 255 user có nhãn | 221 |
| P10/P90 số bài AC train trên 255 user có nhãn | 49,2 / 683 |
| Trung vị số user train AC trên mỗi item train | 4 |

Shape, nnz, số lượng và SHA-256 mappings khớp **cả ba seed P08**:

- User mapping: `30d1125687be19343bb6590e1bfc52947cda6066dfa48a50926c6b8026a64e6d`.
- Item mapping: `b4b2929bb56d823493e5c220f9c89391ca0e6609ad19f693a0316b9fc2c40012`.

Mật độ và item support cho thấy nhiều bài có ít người giải trong cohort;
không dùng riêng những số này để kết luận cần tăng crawl hoặc thay mô hình.

## 2. Coverage trên user có nhãn và ground truth

| Phạm vi | Có mapping/tương tác train | Thiếu mapping train |
| --- | ---: | ---: |
| Toàn bộ 1.000 user | 990 | 10 |
| 255 user có nhãn | 254 | 1 |
| 4.239 cặp nhãn, xét item tương ứng | 4.177 (98,54%) | 62 (1,46%) |
| 4.239 cặp nhãn, xét cả user và item | 4.175 (98,49%) | 64 (1,51%) |

Đơn vị ở hàng nhãn là **cặp user–problem**, không phải 4.239 bài khác nhau.
User thiếu mapping có 2 nhãn mà item có mapping; đây là chênh lệch 4.177
so với 4.175. Có 1 user chỉ có nhãn cold-item và 25 user có cả nhãn
train-supported lẫn cold-item. Các user này không bị loại khỏi metrics chính.

Từ đây, không có căn cứ quy phần lớn lỗi ranking cho user hoàn toàn mới
hoặc bài chưa có tương tác train. Có nhiều mapping không đồng nghĩa mọi
factor đều đã được học đủ mạnh; audit chỉ xác minh membership/tín hiệu
train và đối chiếu với artifact đã chạy.

## 3. Top 10 có thực sự dùng CF?

Các số dưới giống nhau ở cả ba seed:

| Phạm vi | Điểm BPR | Content fallback | Cold-item floor trong top 10 |
| --- | ---: | ---: | ---: |
| Top 10 của toàn bộ 1.000 user | 9.900 vị trí | 100 vị trí / 10 user | 0 |
| Top 10 của 255 user có nhãn | 2.540 vị trí / 254 user | 10 vị trí / 1 user | 0 |

Fallback toàn cohort: 90 vị trí `user_fallback_content_topic_only`, 10 vị trí
`user_fallback_content_no_evidence`. User có nhãn cần fallback thuộc loại
topic-only và không có hit ở cả ba seed. Các user fallback còn lại không
có nhãn, không nằm trong mẫu số ranking.

Tổng hit 135/123/121 của seeds 0/1/2 đều dùng nguồn `bpr`; không có hit
nào từ fallback hoặc cold floor. Nguồn điểm từng item top 10 đã đối chiếu
với mappings train, đồng thời tổng sources khớp manifest P08.

Policy hiện tại: cold-item nhận mức sàn dưới mọi warm candidate của cùng
user, không dùng popularity cho cold-item. 62 nhãn cold-item đều bị bỏ lỡ
ở cả ba seed, nhưng chỉ chiếm 1,46% toàn bộ nhãn. User không có mapping
dùng Content fallback theo cấu hình đã lưu.

## 4. Đối chiếu có hit và không hit

Chỉ xét 255 user có nhãn; cùng tập nhãn/candidates ở cả ba seed.

| Thống kê | Seed 0 | Seed 1 | Seed 2 |
| --- | ---: | ---: | ---: |
| User có hit | 60 | 53 | 54 |
| User không hit | 195 | 202 | 201 |
| Trung vị bài AC train — nhóm có hit | 217,5 | 187 | 189 |
| Trung vị bài AC train — nhóm không hit | 221 | 222 | 222 |
| Trung vị số nhãn — nhóm có hit | 24 | 25 | 28 |
| Trung vị số nhãn — nhóm không hit | 6 | 6 | 6 |
| Không hit dù user và mọi item nhãn có mapping train | 175 | 181 | 181 |
| Không hit dù user và ít nhất một item nhãn có mapping train | 193 | 200 | 199 |
| Cặp nhãn có cả hai mappings nhưng không vào top 10 | 4.040 | 4.052 | 4.054 |

Nhóm không hit không có trung vị lịch sử train ngắn hơn nhóm có hit;
không thể giải thích đơn giản bằng ít bài AC train/user. Ở nhóm có hơn
500 bài AC train (59 user), số người có hit chỉ 13/11/9 tùy seed.

Nhóm có hit có nhiều nhãn tương lai hơn, nên có nhiều cơ hội khớp top 10
hơn. Đây là yếu tố cần giữ trong diễn giải; không được dùng số nhãn tương
lai để chọn cohort, lọc user hoặc xây feature.

Ở cấp cặp nhãn, item trúng có trung vị **121/128/118 user train đã AC**;
item bị bỏ lỡ có trung vị **59** ở cả ba seed. Có dấu hiệu mô tả rằng item
trúng được nhiều người trong train giải hơn. Chưa có đối chiếu đã kiểm soát
độ khó, thời điểm, số nhãn hoặc lịch sử user; không kết luận quan hệ nhân
quả hoặc xác nhận popularity bias chỉ từ chênh lệch này.

## 5. Việc tiếp theo có cơ sở

Ưu tiên kiểm tra hội tụ và chọn cấu hình BPR trên Validation trong lưới/
ngân sách đã duyệt của P09; audit hiện tại chưa chạy phần đó và chưa có
bằng chứng rằng đổi iterations/regularization sẽ cải thiện. Giữ kết quả
P08 làm mốc; không tự thay thuật toán hoặc ngân sách.

Coverage cao chưa đủ để kết luận cần crawl thêm. Có thể phân tích lỗi xếp
hạng, item support/popularity và difficulty theo kế hoạch đã duyệt, sau đó
đánh giá Hybrid/ablation. Giữ ground truth, candidates, cohort, cutoffs và
Test đóng cho đến sau G3.

Audit này không phải toàn bộ đối chiếu warm-user × warm-item ở Architecture
§11.5: không xếp hạng lại trên candidates thu hẹp, không thay kết quả chính
bằng warm-only metrics, không chốt G3 hoặc hoàn thành checklist P09.

## Kiểm chứng và provenance

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q artifacts/runs/p08-bpr-train-coverage-audit-v1/test_audit.py tests/integration/test_models_experiments.py
.\.venv\Scripts\python.exe -B artifacts/runs/p08-bpr-train-coverage-audit-v1/audit.py > artifacts/runs/p08-bpr-train-coverage-audit-v1/run-output.json
```

- Fixture audit đã chạy RED → GREEN: AC lặp không tăng support, nhãn không
  thay đổi support maps, tách nhãn warm/cold/hit/miss, từ chối nguồn điểm
  mâu thuẫn với mappings, giữ user thiếu mapping và loại user không nhãn
  khỏi nhóm ranking.
- Lệnh kiểm chứng cuối: **149 tests pass**, 104,95 giây, gồm 4 fixture audit
  và các tests mô hình/Validation runner hiện có. Chỉ chạy trên fixture.
- Audit exit 0; ma trận/mappings khớp P08, hit/positive counts và nguồn
  điểm từng item khớp kết quả đã lưu. Các input SHA-256 không đổi trước/sau.
- Chỉ dùng guarded Train features và Validation labels; nhãn được nạp sau
  khi đã dựng ma trận và support maps. Không có future labels vào builder.
- Không đọc normalized history rộng hoặc Test labels, không train lại,
  scoring lại hoặc điều chỉnh config. Không gọi mạng, không bootstrap.
- Factor arrays/full candidate scores không được lưu trong gói P08; không
  suy ra giá trị vector, loss curve hoặc thứ hạng sau top 10 từ audit này.
- `summary.json`, `per_user.json`, `manifest.json` lưu kết quả, internal IDs,
  hashes, context ID, code revision, command và source script. Không có handle.
