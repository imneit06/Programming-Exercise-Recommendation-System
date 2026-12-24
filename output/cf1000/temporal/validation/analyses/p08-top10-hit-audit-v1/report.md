# Chẩn đoán bài trúng trong top 10 — Validation P08

Ngày: 14/11/2026. Run: `p08-top10-hit-audit-v1`.

Phạm vi: thống kê mô tả từ kết quả P08 đã có, không train lại hoặc chọn tham
số/seed. Dùng 255 user có nhãn, cùng 4.239 nhãn first-AC Practice trong cửa
sổ `[2025-05-01T00:00:00Z, 2025-07-01T00:00:00Z)`. 745 user không nhãn
không vào mẫu số tỷ lệ user có hit, Recall hoặc NDCG.

## Bao nhiêu user nhận được ít nhất một bài trúng?

Một hit là cặp user–problem có trong cả top 10 lưu trong `item_gaps` theo
thứ tự ranking và danh sách nhãn dương đã công bố của chính user đó.

| Cấu hình | User có ít nhất 1 hit / 255 | Tỷ lệ | User không hit | Tổng cặp trúng | Macro Recall@10 | Macro NDCG@10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 26 | 10,20% | 229 | 50 | 0,011322 | 0,022591 |
| Content | 11 | 4,31% | 244 | 12 | 0,003197 | 0,005246 |
| BPR seed 0 | 60 | 23,53% | 195 | 135 | 0,036743 | 0,057879 |
| BPR seed 1 | 53 | 20,78% | 202 | 123 | 0,037245 | 0,054821 |
| BPR seed 2 | 54 | 21,18% | 201 | 121 | 0,034448 | 0,056618 |

BPR có hit cho khoảng 1/5 đến gần 1/4 user có nhãn, còn khoảng 3/4 đến
4/5 không có hit. Không diễn giải Recall khoảng 3,4–3,7% thành tỷ lệ user
có hit. Các tỷ lệ hit chỉ là chẩn đoán bổ trợ theo yêu cầu, không thay bộ
metrics chính hoặc protocol và không có kiểm định ý nghĩa thống kê ở đây.

## Bài trúng nằm ở đâu trong top 10?

Mỗi ô là số user có ít nhất một hit trong prefix tương ứng, không phải
số bài trúng. Các cột lũy kế, không cộng với nhau.

| Cấu hình | Top 1 | Top 3 | Top 5 | Top 10 | Trung vị vị trí hit đầu tiên, chỉ trên user có hit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Popularity | 7 | 17 | 19 | 26 | 3 |
| Content | 0 | 5 | 6 | 11 | 4 |
| BPR seed 0 | 11 | 30 | 45 | 60 | 3,5 |
| BPR seed 1 | 11 | 24 | 36 | 53 | 4 |
| BPR seed 2 | 14 | 30 | 39 | 54 | 3 |

Ở BPR, chỉ 11–14/255 user (4,31–5,49%) có hit ngay vị trí đầu.
Trung vị hit đầu tiên 3–4 là thống kê có điều kiện trên số user đã trúng,
không đại diện cho 255 user. File `summary.json` lưu đầy đủ histogram hit
ở mỗi vị trí 1–10, histogram hit đầu tiên và số hit/user.

Artifact chỉ lưu top 10: không biết nhãn còn lại đứng thứ 11, thứ 1.000
hay không có điểm dùng được. Không tự gán thứ hạng ngoài top 10 hoặc
tính MRR toàn candidates từ file này.

## Số hit có tập trung vào ít user không?

Xếp user giảm dần theo số hit trong từng model run; đây là phân tích sau
khi xem kết quả, chỉ để mô tả tập trung, không dùng chọn cohort hoặc tuning.

| Cấu hình | Số hit của user trúng nhiều nhất | Tỷ trọng hit của 5 user trúng nhiều nhất | Tỷ trọng hit của 10 user trúng nhiều nhất | Tỷ trọng hit của 26 user trúng nhiều nhất |
| --- | ---: | ---: | ---: | ---: |
| Popularity | 10/50 | 46,00% | 66,00% | 100% |
| BPR seed 0 | 9/135 | 24,44% | 40,00% | 71,85% |
| BPR seed 1 | 9/123 | 27,64% | 43,90% | 76,42% |
| BPR seed 2 | 9/121 | 26,45% | 43,80% | 74,38% |

Số hit BPR có tập trung: 10/255 user đóng góp khoảng 40–44% tổng hit.
Tuy nhiên không phải một user duy nhất tạo phần lớn hit: user nhiều nhất
chiếm khoảng 6,7–7,4%. Đây là tỷ trọng số cặp trúng, không phải tỷ trọng
đóng góp vào macro Recall/NDCG; macro vẫn chia đều theo user.

Phân bố nhãn của 255 user: trung vị 8, lớn nhất 139; 5 người nhiều nhãn
nhất có 590/4.239 nhãn (13,92%). Trong 100 người chỉ có 1–5 nhãn, BPR có
hit cho 5–6 người tùy seed. Trong 20 người có trên 50 nhãn, BPR có hit cho
11–15 người. Các nhóm theo nhãn tương lai chỉ dùng mô tả trong evaluator;
user có nhiều nhãn có nhiều cơ hội khớp top 10 hơn. Chưa thể từ đây kết luận
CF ưu tiên user có nhiều tương tác train hoặc xác định nguyên nhân lỗi.

## Ổn định user có hit giữa các seed

| Số seed BPR mà user có hit | User |
| --- | ---: |
| Không seed nào | 174 |
| Đúng 1 seed | 27 |
| Đúng 2 seed | 22 |
| Cả 3 seed | 32 |

Có 81 user có hit ở ít nhất một seed; chỉ 32 user có hit ở cả ba, còn
174/255 (68,24%) không hit ở seed nào. Hợp của ba seed không phải danh
sách đề xuất của một mô hình: không báo 81/255 như hiệu năng top 10,
không gộp danh sách và không chọn seed tốt nhất từ kết quả này.

## Diễn giải và bước tiếp theo

Mối lo về ranking thấp có cơ sở: BPR vẫn bỏ lỡ toàn bộ nhãn trong top 10
ở phần lớn user có nhãn, và user nhận được hit còn thay đổi giữa seed.
Các số này xác định biểu hiện của vấn đề; chưa xác định nguyên nhân là
embedding coverage, dữ liệu train thưa, cấu hình BPR hay đặc tính nhãn.

Bước chẩn đoán tiếp theo hợp lý là kiểm tra dữ liệu train và warm/cold của
user–item, nguồn điểm/fallback trên cùng Validation. Cần đối chiếu cả user
có hit và không hit để tránh chỉ xem trường hợp thành công. Giữ nguyên
cohort, cutoff, protocol và Test đóng; việc đó chưa thực hiện trong audit này.

## Kiểm chứng và tái lập

Lệnh từ gốc repo đã chạy:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q artifacts/runs/p08-top10-hit-audit-v1/test_audit.py tests/evaluation/test_profiles_evaluation.py
.\.venv\Scripts\python.exe -B artifacts/runs/p08-top10-hit-audit-v1/audit.py > artifacts/runs/p08-top10-hit-audit-v1/run-output.json
```

- Fixture tổng hợp đã chạy RED → GREEN; lệnh kiểm chứng cuối **62 tests
  pass**, 20,51 giây. Fixture kiểm hit rank, chặn sau top 10, không đưa user
  không nhãn vào mẫu số, tập trung số hit, trường hợp không có hit và trùng bài.
- Audit exit 0; tính lại và đối chiếu Recall/NDCG từng user và macro với
  đủ 5 model runs của P08, sai số tối đa cho phép `1e-12`; đối chiếu cohort,
  candidate-set IDs, số nhãn và độ dài/thứ tự danh sách.
- Đầu vào chỉ là `manifest.json`/`per_user.json` P08 và 1.000 file nhãn
  Validation. Không đọc Parquet lịch sử, nhãn Test, không gọi mạng hoặc train lại.
- Mọi input SHA-256 giữ nguyên trước/sau; hashes, code revision và command
  ghi ở `manifest.json`. Không sửa artifact gốc, scoring hoặc metrics của repo.
- `per_user.json` của audit dùng internal IDs và lưu hit ranks/problem IDs;
  không có handle. Artifacts giữ cục bộ và Git ignore.
- Chẩn đoán không chứng minh xác suất giải đúng, độ phù hợp sư phạm hay
  tiến bộ học tập. Không có bootstrap hoặc kết luận thắng/thua thống kê.
