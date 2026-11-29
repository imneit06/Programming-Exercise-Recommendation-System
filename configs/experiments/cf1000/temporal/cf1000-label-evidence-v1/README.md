# Audit nguồn missing identity và bài ngoài catalog — cf1000

Audit tiếp nối [audit phễu](../cf1000-label-funnel-v1/README.md) đã hoàn tất sau 10 phút 58 giây. Kết quả khớp với nhãn frozen và dân số phân tích của audit trước. Đã kiểm checksum bốn file đầu ra và tính lại số đếm từ hai file chi tiết.

Toàn bộ 434 observations thiếu problem ID thuộc problemset `acmsguru`, tương ứng 193 submissions của 35 user. Raw thiếu contest ID cả trong object problem lẫn ở cấp submission.

Trong 2.340 cặp ngoài catalog (399 bài), 1.974 cặp thuộc contest bắt đầu tại hoặc sau cutoff, 220 cặp có submission trước cutoff, 8 cặp chỉ có calendar xác nhận contest kết thúc trước cutoff và 138 cặp thiếu bằng chứng thời gian. Có 248 cặp ngoài catalog đồng thời bị đánh dấu lịch sử mơ hồ. Kết quả thuộc Validation.

Giữ freeze `cf1000-historical-v1`, Validation `[01/05,01/07/2025)` UTC. Config ghim guarded Validation run, label policy và manifest phễu đã hoàn thành. Runner tái dựng frozen labels/candidate IDs/sensitivity và đối chiếu số first-AC Practice, outside-catalog pairs, missing rows của từng user với phễu cũ; sai khác chặn publication.

## Hai nhánh audit

**Missing identity:** theo observation→version lấy source raw của đúng rows thiếu key, thuộc cohort frozen và event trước Validation end; event time chưa biết giữ uncertainty như policy cũ. Raw response phải được ghim checksum; submission ID và SHA256 payload phải khớp version. Chỉ chiếu problem identity/top-level contestId, không sao chép full submission hoặc author. Các nhóm gồm raw có khóa hợp lệ nhưng normalized mất; named problemset thiếu contestId; top-level contestId gợi ý; thiếu contestId/index/cả hai; hoặc raw key không hợp lệ. **Gợi ý không phải định danh đã xác minh**, không tự ghép theo tên/index hoặc sửa khóa. Observations, versions, submission IDs và user là các đơn vị riêng, không phải số nhãn có thể phục hồi.

**Outside catalog:** đúng tập first-AC Practice trước candidate filter của phễu cũ, gồm cả cặp đồng thời history ambiguous. Báo unique problems và số cặp user–problem riêng, theo các nhóm:

- Submission event trước cutoff hoặc membership ở archive cũ trước cutoff.
- Bằng chứng tồn tại trước cutoff xung đột với calendar start tại/sau cutoff.
- Contest start tại/sau cutoff, phù hợp giả thuyết bài mới nhưng chưa chứng minh ngày mở bài.
- Contest kết thúc trước cutoff nhưng thiếu membership trong catalog đang dùng.
- Contest bắc qua cutoff/chưa kết thúc, hoặc chưa đủ bằng chứng thời gian.

Submission/archive chỉ chứng minh hiện diện theo nguồn tái dựng, chưa đủ khẳng định Practice Availability. Contest end đơn lẻ không thay membership. Calendar chọn bản mới nhất trong observation boundary đã freeze, là bằng chứng hồi cứu; metadata API lúc crawl chỉ ghi nhận hiện diện, không thành feature lịch sử. Event evidence chỉ từ cohort frozen trước Validation end; không có event cũ không chứng minh bài chưa tồn tại. Không tự đưa nhóm nào vào candidates/labels.

## Chạy audit

Lệnh bên dưới ghi lại cách tái lập run đã có. Runner từ chối ghi vào thư mục run hiện hữu. Xem [quy tắc lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.label_evidence_audit --config configs/experiments/cf1000/temporal/cf1000-label-evidence-v1/audit.yaml
if ($LASTEXITCODE -ne 0) { throw 'Label evidence audit failed; stop here.' }
```

Output mới:

```text
output/cf1000/temporal/validation/analyses/p09-temporal-label-evidence-v1/
├── report.md
├── summary.json
├── missing_identity.json
├── problem_evidence.json
└── manifest.json
```

CLI in `Complete: ...manifest.json` và manifest `status=complete` mới là publication hoàn tất. Manifest ghi sau cùng, `test_labels_loaded=false`, `automatic_repair_applied=false`, `new_training_runs=0`, `new_scoring_runs=0`. Output đã tồn tại bị từ chối, không tự ghi đè/xóa. Artifacts **nội bộ** có submission IDs và source paths để kiểm chứng, không công bố mặc định.

Các phân loại trong báo cáo mô tả nguồn bằng chứng và độ phủ nhãn. Độ phù hợp của nhãn và hiệu quả xếp hạng cần được đánh giá bằng các phép kiểm riêng.

Source: [label_evidence_audit.py](../../../../../src/pers/experiments/analysis/label_evidence_audit.py); [kế hoạch](../../../../../docs/superpowers/plans/2026-11-22-label-evidence-audit.md).

## Tái tạo nhãn Validation với khóa acmsguru

Run `p09-acmsguru-label-replay-v1` đã hoàn tất trong 27 phút 40 giây. Khóa được xác minh cho cả 434 observations thuộc 193 submissions. Kết quả trên cùng candidates là **5.007 nhãn của 277 user**, tăng 768 nhãn và 22 user so với frozen Validation. Trong 258 cặp vẫn bị loại, 248 thiếu metadata được xác minh tại cutoff và 10 ngoài candidates. Đã kiểm checksum năm file kết quả và tính lại số đếm từ báo cáo theo user. Lệnh bên dưới ghi lại cách chạy đã dùng.

Recipe `acmsguru-replay.yaml` thử khóa `problemset:acmsguru/<index>` trên bản sao các dòng lịch sử trong bộ nhớ. Index phải là số và đi cùng một tên bài nhất quán trong raw đã đối chiếu. Submission có phiên bản mang khóa bài khác hoặc có các định danh raw mâu thuẫn được giữ ở trạng thái chưa xác định. Phạm vi kiểm tra tính nhất quán là dữ liệu quan sát được trong bộ 1.000 user.

Lượt chạy dùng bộ tạo nhãn hiện tại và candidates đã khóa. `summary.json` ghi số observations nhận được khóa, số nhãn và user có nhãn trước/sau, cùng lý do những cặp first-AC Practice vẫn bị loại. `replay_per_user.json` ghi số đếm theo user.

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.label_evidence_audit --config configs/experiments/cf1000/temporal/cf1000-label-evidence-v1/acmsguru-replay.yaml
```

Kết quả sẽ nằm trong `output/cf1000/temporal/validation/analyses/p09-acmsguru-label-replay-v1/`.

## So sánh độ phủ nhãn Practice và Contest + Practice

`contest-practice-comparison.yaml` dùng cùng lịch sử đã nhận diện acmsguru và candidates tại cutoff 01/05/2025 cho cả hai nhánh. Nhánh bổ trợ chấp nhận lần AC đầu tiên trong cửa sổ Validation nếu thuộc `PRACTICE` hoặc `CONTESTANT`. Lần AC đầu tiên vẫn xét trên tất cả loại hoạt động, theo các điều kiện về quy thuộc cá nhân, thời gian và candidates.

Run `p09-contest-practice-label-count-v1` hoàn tất trong 22 phút 22 giây. Cả hai nhánh có **5.007 nhãn hợp lệ của 277 user**. Đối chiếu từng dòng cho thấy 0/1.000 user có thêm nhãn khi chấp nhận Contest. Đã kiểm checksum năm file và đối chiếu với lượt tái tạo nhãn acmsguru trước đó. Lệnh bên dưới ghi lại recipe đã chạy.

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.label_evidence_audit --config configs/experiments/cf1000/temporal/cf1000-label-evidence-v1/contest-practice-comparison.yaml
```

Kết quả nằm trong `output/cf1000/temporal/validation/analyses/p09-contest-practice-label-count-v1/`. Runner ghi manifest sau cùng.
