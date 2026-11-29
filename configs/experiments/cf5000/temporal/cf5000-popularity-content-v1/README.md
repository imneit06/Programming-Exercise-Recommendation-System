# Popularity và Content — bộ 5.000, Validation

**Đã chạy hoàn tất**, tiếp nhận/gom gói ngày17/11/2026. Run từ 16/11/2026 15:37:12 đến16:08:55 UTC, khoảng **31 phút43 giây** theo manifest. Không chạy lại lệnh dưới đây vào output hiện có. Test temporal chưa mở.

Người dùng yêu cầu chạy hai baseline trước. Recipe `experiments.yaml` ghim Validation run của `cf5000-historical-v1`, chỉ chọn `popularity` và `content`. Không train BPR, Hybrid, chạy grid hoặc mở Test. Hai mô hình này xác định nên mỗi mô hình chạy một lần; `seeds` và `bpr_config` vẫn là trường bắt buộc của schema cũ, không làm phát sinh lượt BPR.

Giữ cấu hình ứng viên P08 đã có: q=0,8, toàn bộ lịch sử Train, min_evidence=5, quantile linear, skill smoothing=5, tag_min_evidence=2; challenge band [0,200], Content topic/difficulty=0,5/0,5, tau=100. Đây là điểm ứng viên ban đầu cho bộ mới, không phải estimator/band tối ưu hoặc đã khóa G3. Không thay bằng q=0,9/band [0,400] khi chưa chọn lại hoặc được duyệt cho bộ mới. Popularity đếm distinct eligible AC users; trainer/profile/candidates không nhận nhãn tương lai.

Chạy từ gốc repo theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md):

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli validate --config configs/experiments/cf5000/temporal/cf5000-popularity-content-v1/experiments.yaml
```

Scoring đi qua toàn bộ candidates hợp lệ (khoảng49,46 triệu cặp user–problem cho mỗi mô hình). Thời gian thực tế của lượt đã chạy ghi phía trên, không phải cam kết cho máy/lượt khác; chưa có số đo peak RAM toàn CLI đáng tin cậy. Không train BPR không có nghĩa đây là lệnh nhẹ.

Output tại `output/cf5000/temporal/validation/runs/popularity-content-v1/`:

Đã chạy hoàn tất và gom lại ngày 17/11/2026. YAML giữ nguyên đường dẫn lúc chạy; resolver ánh xạ qua `configs/artifact-relocations.json`, không sửa recipe đã ghim hoặc chạy ghi đè.

- `report.md`: hai bảng Solved và Attempted, Precision@10/Recall@10/NDCG@10, Challenge-Band Ratio và mean Gap.
- `rankings.json`: rankings cố định gồm IDs/scores/rating/tags để kiểm tra/tái đánh giá, không chia sẻ mặc định.
- `per_user.json`: kết quả Solved tương thích runner cũ; `dual_per_user.json`: kết quả riêng của hai ground truth.
- `manifest.json`: xuất cuối cùng sau thành công, config/source hashes, context, hai model reports và checksums output. Thư mục tồn tại sẽ bị từ chối ghi đè; không xóa raw/frozen để chạy lại.

Rankings tạo xong trước khi evaluator nạp Solved/Attempted. Precision chia cố định10, macro ranking chỉ trên user có nhãn riêng của mỗi ground truth; so kèm mẫu số, không hiểu khác biệt hai bảng là model improvement. Run này có kết quả Validation thật, không có kết quả Test. HR/MRR được thêm vào evaluator sau lượt này; không tự coi report cũ đã có hai metrics đó. Muốn bổ sung cần run/replay output mới, giữ report nguồn bất biến.
