# Thử nghiệm Weighted Feedback với ALS và BPR trên Codeforces 1.000 user

Tài liệu bàn giao để triển khai thực nghiệm bổ trợ. Mục tiêu là kiểm tra liệu tín hiệu từ bài đã thử nhưng chưa Accepted (AC) có cải thiện thứ hạng so với baseline chỉ học từ AC của từng mô hình. Phạm vi gồm **Temporal Validation v2** và **Random AC Validation**, báo **Top 10, 20 và 50**. Hai biến thể weighted và các lệnh chạy tương ứng cần được hiện thực theo hướng dẫn dưới đây.

## 1. Đầu vào và nhãn đánh giá

| Protocol | Đầu vào cho trainer | Nhãn dùng bởi evaluator |
| --- | --- | --- |
| Temporal Validation v2 | As-of view của `cf1000-historical-v2`, lịch sử trước **01/02/2025 UTC** | **Solved** là kết quả chính. AC đầu tiên của cặp trên mọi loại submission phải xảy ra trong Practice, trong khoảng **01/02–01/07/2025 UTC**, và bài phải thuộc candidates. Chấm thêm **Attempted** trên cùng ranking theo định nghĩa hiện hành. |
| Random AC Validation | Train view đã che holdout của `cf1000-ac-pair-v1`, seed chia **42**, khoảng **70/15/15 theo từng user**. Dùng đúng view của lượt Validation với toàn bộ submission của cặp Validation và Test đã được che. | `Random_AC_Holdout`, gồm các cặp AC cá nhân Contest + Practice được giữ ra cho Random Validation. |

Lấy cùng cohort, toàn bộ candidates đủ điều kiện, bộ lọc AC, reference Proficiency, challenge band và chính sách fallback như recipe tương ứng. Random AC dùng đúng tập candidates của benchmark. Đọc nhãn sau khi đã tạo rankings. Trainer, profile builder và scorer chỉ nhận dữ liệu feature của lượt chạy. Lịch sử Random AC chưa che chỉ dành cho đường xử lý được phép trong benchmark hoặc demo, nằm ngoài đầu vào Weighted Feedback.

[Temporal Validation v2 Top 50](../temporal/cf1000-historical-v2-six-methods-v1/README.md) · [Random AC Validation Top 50](../random-ac/cf1000-random-top50-v1/README.md) · [Quy tắc chia Random AC](../random-ac/cf1000-random-ac-v1/README.md) · [Architecture](../../../../docs/ARCHITECTURE.md)

## 2. Tạo tín hiệu dùng chung

1. Đọc `events` từ feature view tương ứng. Dùng điều kiện train hiện hành để xác định cặp AC dương, gồm AC cá nhân Contest và Practice đủ điều kiện. Giữ cách xác định user và bài qua ID của view.
2. Thêm tín hiệu yếu cho cặp có ít nhất một submission cá nhân `PRACTICE` đủ điều kiện train, có verdict thất bại đã xác định và chưa có AC trong lịch sử mà feature view cho phép dùng. Nếu có AC ở bất kỳ loại hoạt động nào nhưng AC đó không đủ điều kiện train, cặp cũng không được hạ xuống nhóm tín hiệu yếu.
3. Gộp theo cặp user–problem. Nộp sai nhiều lần vẫn tạo một tín hiệu. Loại `SKIPPED`, verdict thiếu hoặc mơ hồ khỏi tín hiệu yếu. Khi dựng Temporal, dùng đúng policy khả dụng tại cutoff của as-of view. Candidate eligibility vẫn do pipeline hiện hành xử lý.
4. Ghi số cặp AC, số cặp tín hiệu yếu, số user/item có embedding và số user fallback theo protocol. Các nhóm dùng để đối chiếu warm/cold giữa mô hình nên được xác định từ baseline AC chung, đồng thời báo riêng độ phủ embedding thực tế của từng biến thể.

## 3. Các cấu hình để chạy

| Cấu hình | Quy tắc |
| --- | --- |
| **ALS nhị phân** | Baseline hiện hành. Ma trận AC lưu `1` với `alpha=20`, tương đương confidence AC bằng `20`. |
| **Weighted ALS** | Lưu trực tiếp confidence **`20` cho AC** và **`4` cho đã thử nhưng chưa AC**. Đặt **`alpha=1`** để backend dùng đúng các giá trị đã ghi. Giữ các tham số ALS, scorer và fallback theo baseline của từng protocol. |
| **BPR nhị phân hiện hành** | Baseline dùng adapter `implicit`. Dùng để đối chiếu với các báo cáo đã có. |
| **BPR đối chứng cùng trainer** | Trainer thực nghiệm dùng cặp AC và bài chưa có AC đủ điều kiện train, với trọng số **`1`** cho loss chính và **`λ=0`** cho loss bổ sung. Các bài ở vế sau vẫn có thể gồm bài từng thử. |
| **Weighted BPR** | Cùng trainer và loss AC như lượt đối chứng. Thêm loss xếp một bài đã thử nhưng chưa AC cao hơn một bài chưa có tương tác quan sát được của chính user đó. Dùng **`λ=0,2`** làm ứng viên ban đầu. |

Đối với Weighted BPR, tính riêng trung bình loss của bộ ba AC và bộ ba bổ sung, rồi dùng `mean(loss_AC) + λ × mean(loss_attempt) + regularization`. Giữ seed, lịch lấy mẫu, số lượt cập nhật của loss AC và cấu hình tối ưu hóa đồng nhất giữa hai lượt cùng trainer. Dùng luồng seed riêng cho lấy mẫu bộ ba bổ sung để lượt đối chứng và lượt weighted có thể dùng cùng chuỗi mẫu AC. Nếu user thiếu một trong hai nhóm để dựng bộ ba bổ sung, chỉ dùng loss AC khi có mẫu hợp lệ. Xây các tập lấy mẫu từ feature view, kể cả khi bài ứng viên có AC trong tương lai.

`implicit.cpu.bpr` đọc ô khác 0 như tín hiệu nhị phân. Thay giá trị ma trận thành `20/4` trong backend đó sẽ gộp hai loại tương tác thành cùng một tín hiệu dương. Phép so chính cho BPR là **Weighted BPR so với BPR cùng trainer ở `λ=0`**, vì so trực tiếp với `implicit` còn trộn ảnh hưởng của trainer. Với cả hai mô hình, `4` và `0,2` là cấu hình thử đề xuất. Ghi chúng vào recipe trước khi chạy và báo kết quả dù tăng hay giảm.

[Adapter ALS](../../../../src/pers/models/als.py) · [Adapter BPR](../../../../src/pers/models/bpr.py) · [Implicit ALS](https://benfred.github.io/implicit/api/models/cpu/als.html) · [Implicit BPR](https://benfred.github.io/implicit/api/models/cpu/bpr.html) · [BPR gốc](https://arxiv.org/abs/1205.2618)

## 4. Chạy và báo cáo

1. Tạo recipe và output ID mới cho từng protocol. Ghim manifest và checksums đầu vào theo runner hiện hành. Có thể dùng lại báo cáo hoặc factors baseline khi kiểm tra được cùng snapshot, feature view, tập ứng viên, tham số và seed.
2. Dùng seed mô hình **`0, 1, 2`**. Mỗi cấu hình × seed xếp hạng đến 50 trên toàn bộ candidates. Tính K = **10, 20, 50** từ ba tiền tố của cùng ranking.
3. Báo **Precision, Recall, NDCG, Hit Rate, MRR, Challenge-Band Ratio và Difficulty Gap**, kèm số user có nhãn và số nhãn. Báo mean ± SD giữa seed và mức thay đổi so với baseline của chính mô hình. Ưu tiên **Solved NDCG@10** khi đọc kết quả Temporal. Với Temporal Solved, báo thêm số nhãn và Recall theo hai nhóm **đã thử trước cutoff** và **chưa quan sát lần thử trước cutoff** trên cùng ranking. Với Random AC, dùng nhãn holdout AC.
4. Bàn giao `manifest.json`, `top-k-report.md` và `top-k-summary.json` cho từng run. Manifest cần ghi dataset/split/view IDs, cutoff UTC, quy tắc tín hiệu và lấy mẫu, config/checksums, seeds, môi trường, code revision và thời gian chạy. Giữ các artifact lớn và định danh user trong lưu trữ nội bộ theo quy định repo.

Hai phép so là thực nghiệm bổ trợ trên Validation sau khi các kết quả Test gốc đã có. Giữ nguyên khóa G3 và các artifact đã công bố. Mọi run trong hướng dẫn này có phạm vi Validation. Chênh lệch giữa hai mô hình được đọc trong từng protocol vì Temporal và Random AC dùng nhãn khác nhau.

## 5. Kiểm chứng trước khi chạy dữ liệu thật

- Dùng fixture có AC, nhiều lần nộp sai, AC thuộc hoạt động ngoài phạm vi train, `SKIPPED`, sự kiện phía sau cutoff và cặp holdout bị che. Kiểm tra chỉ các cặp đủ điều kiện sinh tín hiệu, AC có ưu tiên và cặp holdout không xuất hiện trong ma trận hoặc mẫu train từ lịch sử bị che.
- Xác nhận ALS ở chế độ chỉ AC tái tạo đúng confidence của baseline. Với BPR, xác nhận `λ=0` tắt loss bổ sung và một bộ ba fixture cho ra thay đổi loss khi `λ>0`. Kiểm tra trainer hoạt động khi thiếu cặp tín hiệu yếu.
- Kiểm tra hai runner tạo cùng tập ứng viên với baseline tương ứng, dùng đúng stage Validation, và báo đủ ba mức K. Kiểm tra thứ tự Top 10 và Top 20 là tiền tố của Top 50.
- Khi đã hiện thực, ghi vào recipe lệnh PowerShell đã kiểm tra trên fixture và output dự kiến. Người thực hiện chạy lệnh trên dữ liệu thật theo [quy định lệnh nặng](../../../../.claude/rules/heavy-commands.md).
