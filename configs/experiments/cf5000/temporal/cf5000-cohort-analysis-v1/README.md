# Tách cohort gốc và bổ sung — cùng run 5.000

**Đã chạy hoàn tất ngày18/11/2026**, `status=complete`, từ09:27:50 đến09:27:56 UTC, khoảng **6,33 giây** theo manifest. Không chạy lại vào output hiện có; không train/rescore hoặc mở Test temporal.

Người dùng giao bước 1 ngày 18/11/2026: phân tích riêng 1.000 user gốc và 4.000 bổ sung trên các rankings Validation đã có. Không train/chấm lại model, không thay nhãn/candidates, không mở Test hoặc chọn lại tham số.

`analysis.yaml` ghim hai frozen cohort và hai manifest Popularity/Content, BPR ba seed. Nhóm `original` lấy toàn bộ IDs trong frozen cohort 1.000, `expansion` là phần bù trong cohort 5.000; giữ cả user không nhãn. `all` giữ kết quả chính toàn cohort. Không dựng nhóm bằng Accepted tương lai.

Runner chỉ đọc cohort, manifest và `dual_per_user.json`, không đọc raw/Parquet, factors, full scores hoặc xây nhãn mới. Trước khi chia nhóm, aggregate toàn bộ phải khớp từng report nguồn. Ranking macros dùng số user có nhãn của từng nhóm/ground truth; challenge dùng mẫu số hợp lệ riêng. BPR báo từng seed và mean/sample SD; không ghép seed hoặc coi SD là CI theo user. Không lấy trung bình hai nhóm theo tổng user để tái dựng macro ranking.

Theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md), người dùng chạy từ gốc repo:

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.cohorts --config configs/experiments/cf5000/temporal/cf5000-cohort-analysis-v1/analysis.yaml
```

Runtime của lượt đã hoàn tất ghi phía trên, peak RAM chưa đo. Hai JSON per-user đầu vào tổng khoảng38,4 MB, Python cần thêm RAM khi parse; chỉ đọc/hash inputs đã ghim, không có lượt train. Output tại `output/cf5000/temporal/validation/analyses/cohort-analysis-v1/`:

- `report.md`: coverage và hai bảng Solved/Attempted theo ba nhóm, đủ ba phương pháp.
- `summary.json`: từng seed/nhóm, mẫu số và tổng hợp mean/SD; không xuất lại danh sách user IDs.
- `manifest.json`: xuất cuối khi thành công, context, input/source checksums và môi trường. Thư mục tồn tại sẽ bị từ chối ghi đè; input thay đổi hoặc replay khác nguồn chặn complete marker.

Đây là mô tả nhóm trên cùng run 5.000, không phải thí nghiệm nhân quả về hiệu ứng tăng dữ liệu hoặc đối chiếu cùng nhãn/lịch sử giữa hai frozen dataset. Người dùng đã chạy và kết quả complete được tiếp nhận ngày 18/11/2026; report/summary khớp checksum, không train/rescore hoặc mở Test. Không chạy lại vào cùng output. [Kết quả và diễn giải](../../../../../docs/superpowers/plans/phases/phase05-hybrid-and-ablation.md#cf5000-cohort-analysis): BPR nhóm gốc cũng giảm so với run cũ; cần chẩn đoán thêm trước khi quy nguyên nhân cho dữ liệu bổ sung.
