# Chạy lại bốn phương pháp trên bộ 1.000 với toàn bộ metrics

Người dùng yêu cầu ngày21/11/2026: chạy mới Popularity, Content, BPR và Difficulty-aware Hybrid, không chỉ replay rankings cũ. Dataset `cf1000-historical-v1`, Train trước01/05/2025 UTC, Validation `[01/05/2025,01/07/2025)` UTC. **Test temporal vẫn đóng.** Recipe này chỉ temporal; [random A](../../random-ac/cf1000-random-ac-v1/README.md) là run riêng đã hoàn tất sau đó.

**Đã tiếp nhận kết quả thật — 21/11/2026:** đủ tám models records, ba bộ factors, Solved 255 user/4.239 nhãn và Attempted 267 user/4.531 nhãn; không có danh sách ngắn hoặc candidates rỗng. [Report đầy đủ](../../../../../output/cf1000/temporal/validation/runs/cf1000-four-methods-full-v1/report.md), [summary](../../../../../output/cf1000/temporal/validation/runs/cf1000-four-methods-full-v1/summary.json). Không chạy lại lệnh mặc định vì output đã tồn tại.

Mean Solved BPR/Hybrid: NDCG 0,05851203/0,06065734; Recall 0,03643606/0,03499968; Hit Rate 22,35%/22,88%; MRR 0,10467372/0,10870682; Band Ratio 28,92%/51,48%. Hybrid có NDCG/MRR/Hit Rate cao hơn và Recall thấp hơn trong lượt này; chưa có bootstrap/CI để kết luận cải thiện chắc chắn. Khoảng started_at–finished_at của manifest là 1.992,907 giây (≈33 phút 13). Peak process-lifetime lớn nhất ghi sau các model là 430.592.000 bytes (≈410,64 MiB), không phải số đo peak toàn CLI sau evaluator.

Đã kiểm checksum report/summary, sáu config references và 44 source files khớp manifest, đủ tám output khai báo; aggregate mean/SD replay đúng từ từng model record. Agent không hash lại các JSON lớn/NPZ hoặc đọc raw/Parquet khi tiếp nhận. Source reports/rankings và lần chạy cũ giữ nguyên; G3/Test không đổi. Các hướng dẫn bên dưới mô tả recipe và điều kiện trước khi chạy.

## Cấu hình cố định

| Phần | Giá trị |
| --- | --- |
| Reference profile/band | P09 q09-all-n5: q=0,9, toàn lịch sử, tối thiểu 5 AC hợp lệ, band [0,400] |
| Popularity | Số user AC train khác nhau |
| Content | Topics/Difficulty = 0,5/0,5, tau100 |
| BPR | 128 factors, regularization 0,01, learning rate 0,05, 20 epochs, 1 thread, seeds 0/1/2 |
| Hybrid | CF/Topics/Difficulty = 0,8/0,1/0,1; min–max, tau200 |

Các điểm đại diện giữ như recipe main-models trước; không dò grid hoặc tự chọn weights mới. G3 chưa khóa; không gọi đây là cấu hình cuối/Test. Profiles dùng cùng reference estimator/band giữa bốn phương pháp.

BPR được fit mới đúng một lần mỗi seed (ba lần), lưu factors cùng mappings. Baseline BPR có Content fallback; Hybrid nhận raw CF không kèm fallback và chia sẻ đúng arrays vừa học, không fit BPR thêm. Các đường fallback, normalizer và tie-break dùng shared scorer/service hiện hành. Popularity/Content mỗi phương pháp một lượt; BPR/Hybrid mỗi phương pháp ba seed: tổng tám lượt ranking. Cả tám hoàn tất trước nhánh nạp/xây nhãn Validation.

## Chạy từ gốc repo bằng PowerShell

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli validate --config configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/experiments.yaml
```

Đây là lệnh train/Validation trên dữ liệu thật, người dùng chạy theo `.claude/rules/heavy-commands.md`. Số đo của lượt đã chạy ở phần tiếp nhận phía trên không là cam kết cho máy/lượt khác. CPU BPR dùng một thread; Python/NumPy/DuckDB có bộ nhớ và chi phí I/O riêng. Không cài dependency, gọi mạng hoặc mở Test trong recipe.

Progress thông báo từng BPR seed: training → factors saved → scoring complete. Nhãn Attempted bộ 1.000 được dựng trong nhánh evaluator từ raw-normalized đã ghim sau rankings; Solved được tái dựng và đối chiếu nhãn đã freeze. Không ghi nhãn tương lai vào feature/trainer/scorer.

## Output mới và kiểm tra hoàn tất

`output/cf1000/temporal/validation/runs/cf1000-four-methods-full-v1/`:

- `report.md`: hai bảng Solved/Attempted theo từng lượt và mean ± SD giữa seed cho Precision@10, Recall@10, NDCG@10, Hit Rate@10, MRR@10, Challenge-Band Ratio và Mean Gap.
- `summary.json`: tổng hợp theo bốn phương pháp/từng ground truth; `manifest.json` còn giữ gap quantiles và mẫu số/thiếu dữ liệu/fallback theo lượt.
- `per_user.json`, `dual_per_user.json`, `rankings.json`: từng user và top 10 để tái lập/chẩn đoán.
- `seed-{0,1,2}-factors.npz`: ba bộ factors mới dùng chung BPR/Hybrid, không chép lại từ run cũ.
- `manifest.json`: publication marker cuối, `stage=validation`, `test_labels_loaded=false`, đủ tám models records và checksums đầu ra.

Không nhãn thì macro ranking N/A, không tính 0; user có nhãn nhưng không hit/ranking rỗng nhận 0. MRR dùng first hit trong top10, Hit Rate dùng any-hit. Các metric độ khó dùng toàn bộ items đủ rating/Proficiency, không chỉ hit. NDCG vẫn là tiêu chí ranking; không tạo composite trade-off mới hoặc chọn seed tốt nhất. SD giữa seed không phải CI theo user.

Không ghi đè các run cũ. Nếu lệnh lỗi sau khi đã lưu factors thì giữ partial output để điều tra, không coi đó là kết quả hoàn tất và không xóa để chạy lại; cần run ID/output mới. Chỉ tiếp nhận số liệu sau khi có manifest cuối; lượt thật do người dùng chạy, agent chỉ tiếp nhận output.
