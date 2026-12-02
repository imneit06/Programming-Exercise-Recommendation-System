# Audit catalog lịch sử và metadata lúc crawl — bộ 1.000

[← Thực nghiệm](../../../README.md) · [Tiền xử lý dữ liệu](../../../../../data/README.md) · [P09](../../../../../docs/superpowers/plans/phases/phase05-hybrid-and-ablation.md)

Người dùng đồng ý audit trước khi cân nhắc chạy lại bốn phương pháp. **Đã chạy dữ liệu thật ngày21/11/2026**, manifest complete sau **11 phút20,25giây**. Không train, scoring, tuning, crawl thêm hoặc mở Test temporal. **Không chạy lại cùng recipe/ID vì output đã tồn tại.**

Kết quả: catalog API lúc crawl có11.488bài so10.393bài lịch sử, chung10.374bài. Trong các bài chung, 29bài được bổ sung rating trước đây thiếu, không có cặp rating đã biết nào đổi giá trị; 15bài đổi tags. Giữ bằng chứng Practice Availability hiện hành, global candidates tăng10.105→10.115; Validation tăng4.239→4.471nhãn (+232;5,47%), user có nhãn255→273 (+18;1,8điểm phần trăm toàn cohort). API-only1.114bài vẫn ở nhóm mô tả, không tự đưa vào nhãn.

[Report](../../../../../output/cf1000/temporal/validation/analyses/p09-catalog-metadata-audit-v1/report.md) và [summary](../../../../../output/cf1000/temporal/validation/analyses/p09-catalog-metadata-audit-v1/summary.json) là kết quả thật. Đã xác minh checksum bốn output nhỏ/47source files và replay counts từ per-user khớp summary; không quét lại raw/Parquet khi tiếp nhận. Receipt `artifacts/maintenance/catalog-metadata-audit-v1/real-run-receipt.json`. Kết quả mô tả độ phủ, chưa có Recall/NDCG mới hoặc đánh giá tác động số học lên profile/scoring.

## Câu hỏi audit trả lời

- Metadata API đã crawl sẵn khác catalog lịch sử bao nhiêu bài? Bao nhiêu bài đổi rating/tags, mất hoặc có thêm rating?
- Với cùng cohort, history và bằng chứng Practice Availability trước cutoff, thay metadata làm candidates/nhãn Validation tăng hoặc giảm bao nhiêu?
- Có bao nhiêu user được thêm nhãn hoặc mất toàn bộ nhãn?

Audit không trả lời Recall/NDCG có tăng hay không. Mẫu số nhãn và candidates có thể cùng đổi; phải có thí nghiệm riêng sau review nếu cần đo ranking.

## Phạm vi và giữ protocol

Nguồn là freeze `cf1000-historical-v1`, cohort 1.000; Train cutoff **01/05/2025**, Validation **[01/05,01/07/2025)** UTC. Chọn dòng `current_api` mới nhất từng problem không vượt observation boundary đã freeze, từ Parquet hiện có; đây là **metadata lúc thu thập**, không gọi API hiện tại. Cùng timestamp nhưng rating/tags/identity mâu thuẫn bị chặn. So tags theo tập, không coi đổi thứ tự tags là thay đổi.

Trong protocol hiện tại, Practice Availability cần cả membership trong historical catalog và contest kết thúc trước cutoff. Vì vậy nhánh thay metadata vẫn giữ hai điều kiện này và loại bài thiếu rating; cùng lịch sử AC mọi loại được dùng để loại bài đã giải. Bài API nằm ngoài catalog lịch sử được đếm riêng, kể cả khi contest đã kết thúc, **chưa được tự đưa vào candidates/nhãn**. Nới membership/availability cần review riêng, không phải hệ quả tự động của việc thay rating/tags.

Tái dựng baseline bằng label builder first-AC Practice hiện có, phải khớp toàn bộ frozen labels và sensitivity trước công bố. Sau đó áp cùng builder lên candidates thay metadata. AC Contest trước rồi Practice AC sau không trở thành nhãn mới. User không nhãn vẫn giữ trong cohort và được báo riêng. Không ghi nhãn tương lai vào trainer/profile/scorer, không xuất feature view giả là historically available.

## Lệnh đã dùng — không chạy lại cùng ID

Từ gốc repo bằng PowerShell:

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.catalog_audit --config configs/experiments/cf1000/temporal/cf1000-catalog-audit-v1/audit.yaml
```

Theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md), người dùng đã chạy audit thật. Lệnh kiểm hashes nguồn và đọc Parquet/Validation; runtime của lượt này ghi phía trên, **peak RAM chưa đo**, không suy từ thời gian train. Label DB dùng DuckDB 512 MB/1 thread, Python giữ thêm candidates/metadata và nhãn; cap DuckDB không phải RAM toàn tiến trình. Có progress sau xác minh nguồn và mỗi100user, bước đầu có thể im lặng khi kiểm dữ liệu.

## Output và hoàn tất

Output mới: `output/cf1000/temporal/validation/analyses/p09-catalog-metadata-audit-v1/`.

| File | Nội dung |
| --- | --- |
| `report.md` | Bảng metadata và đối chiếu candidates/nhãn/user có nhãn |
| `summary.json` | Counts, selection observation times, baseline parity, nhãn/candidates thêm và mất |
| `per_user.json` | Internal ID và counts theo user, không xuất lại toàn bộ nhãn |
| `problem_changes.json` | Các bài thêm/mất hoặc đổi rating/tags và trạng thái eligibility |
| `manifest.json` | Ghi cuối: `status=complete`, input/source/output hashes, `new_training_runs=0`, `new_scoring_runs=0`, `test_labels_loaded=false` |

Thành công khi CLI in `Complete: ...manifest.json`. Output đã tồn tại sẽ bị từ chối; giữ partial folder khi lỗi để chẩn đoán, không ghi đè hoặc sửa artifact gốc. Không đưa outputs/internal IDs vào Git. Phải đọc kết quả thật rồi mới kết luận mức ảnh hưởng hoặc đề xuất thí nghiệm tiếp theo.

Kiểm chứng trước bàn giao bằng dữ liệu tổng hợp: 9 fixture mới, regression51test qua trong129,12giây; CLI help và hai config reference hashes đúng, review độc lập không có blocker. Sau đó người dùng đã chạy thật như phần tiếp nhận phía trên. Chi tiết tại [Phase5](../../../../../docs/superpowers/plans/phases/phase05-hybrid-and-ablation.md#catalog-metadata-audit).
