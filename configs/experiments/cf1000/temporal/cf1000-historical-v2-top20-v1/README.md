# Top 10 và Top 20 trên temporal Validation v2

Lượt thử bổ trợ dùng bộ 1.000 user, Train trước 01/02/2025 và Validation từ 01/02 đến trước 01/07. Recipe dùng freeze v2 và tham số của lượt sáu mô hình trước. Vì artifact cũ dừng ở hạng 10, lượt này fit lại các mô hình với cùng seed và tính điểm trên toàn bộ candidates một lần cho mỗi model/seed. Top 10 là phần đầu của cùng ranking Top 20. Giới hạn API/demo vẫn là 10.

Báo riêng Solved và Attempted với Precision, Recall, NDCG, Hit Rate, MRR, Band Ratio và Mean Gap ở cả hai độ dài. Báo cáo có số bài trúng thêm mỗi user có nhãn và số user có hit đầu tiên ở hạng 11–20. Precision chia cho độ dài K đã chọn. Test temporal vẫn đóng.

Chạy từ gốc repo theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md).

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli validate --config configs/experiments/cf1000/temporal/cf1000-historical-v2-top20-v1/experiments.yaml
```

Run đã hoàn tất trong 72 phút 18 giây. Trên Solved, Top 20 đưa Recall của BPR lên 6,25% và Hybrid lên 5,60%. Hybrid giữ Band Ratio 50,22%. Output `output/cf1000/temporal/validation/runs/cf1000-historical-v2-top20-v1/` chứa `top20-report.md`, `top20-summary.json` và `rankings-top20.json`, cùng bộ artifact Top 10 thông thường. Đã kiểm checksum báo cáo nhỏ và các số trung bình theo seed. Lệnh trên ghi lại cách chạy đã dùng.
