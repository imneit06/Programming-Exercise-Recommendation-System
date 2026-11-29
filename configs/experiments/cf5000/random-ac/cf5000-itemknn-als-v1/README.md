# ItemKNN và implicit ALS — random Test bộ 5.000

[← Thực nghiệm](../../../README.md) · [Bốn phương pháp random 5.000](../cf5000-random-ac-v1/README.md) · [Tham số hai phương pháp](../../../cf1000/temporal/cf1000-itemknn-als-v1/README.md)

Người dùng yêu cầu chạy tiếp hai phương pháp sau khi đã xem random Test của bốn phương pháp bộ 5.000. Đây là so sánh bổ trợ sau khi Test đã được xem; dùng nguyên cấu hình ItemKNN/ALS đã có, không tuning từ kết quả Test. Không thay protocol/G3 hoặc mở Test temporal.

`random.yaml` ghim manifest split `cf5000-ac-pair-v1` hiện có; không prepare/crawl lại. `models.yaml` chỉ chọn ItemKNN và ALS: K100 cosine; ALS128/reg0,01/alpha20/20iterations/1thread, seeds0/1/2. Cùng profiles/Content fallback và reference q0,9/all/n5/band[0,400] như bốn phương pháp random 5.000; các config tham số được ghim checksum. Content chỉ dùng fallback, reference BPR giữ để đáp ứng schema, không chạy lại hai baseline này.

Chạy từ gốc repository bằng PowerShell:

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.random_ac.runner run --config configs/experiments/cf5000/random-ac/cf5000-itemknn-als-v1/random.yaml --stage test
```

Refit trên Train + Validation của split đã chuẩn bị. Có bốn lượt scoring: ItemKNN một lần, ALS ba seed. Output mới: `output/cf5000/random-ac/test/cf5000-itemknn-als-random-v1-test/`; hoàn tất khi có `manifest.json` với `status=complete`, report/summary và stage Test. Không ghi đè output cũ.

Đây là [lệnh nặng người dùng chạy](../../../../../.claude/rules/heavy-commands.md). Chưa đo thời gian/RAM của hai adapter trên bộ 5.000; giới hạn 1 thread cho ALS không giới hạn toàn bộ RAM của candidate/scoring. Không sửa source/config trong khi chạy. Agent chỉ kiểm loader, tham số, năm config references và checksum manifest split nhỏ; chưa train/evaluate hoặc tạo metrics của recipe này.
