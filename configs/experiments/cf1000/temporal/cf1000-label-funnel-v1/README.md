# Audit nhãn temporal Validation — bộ 1.000 user

Yêu cầu 22/11/2026: kiểm tra bước nào làm mất user/nhãn trong temporal, trước khi cân nhắc thay đổi thiết kế. **Đây là audit, không train lại mô hình hoặc tính Recall/NDCG mới. Đã tiếp nhận run thật complete ngày22/11/2026; chưa kết luận nguyên nhân điểm ranking thấp.**

## Kết quả đã tiếp nhận

Run `p09-temporal-label-funnel-v1` complete sau621,654giây (10phút21,65giây). Report/summary/per_user đã kiểm checksum và replay counts khớp; 58source files khớp manifest. Không quét lại raw/Parquet khi tiếp nhận. Giữ Test đóng, không train/scoring mới. Output đã tồn tại: lệnh bên dưới chỉ tra cứu, không chạy lại vào cùng run ID.

| Bước | User | Cặp user–problem |
| --- | ---: | ---: |
| Có hoạt động trong Validation | 469 | 12.966 |
| Practice xác minh/cá nhân | 401 | 8.428 |
| Practice AC cá nhân | 386 | 7.780 |
| First-AC Practice trong cửa sổ | 381 | 7.594 |
| Nhãn hợp lệ | 255 | 4.239 |
| Nhãn warm-item, chỉ bổ trợ | 254 | 4.177 |

745user không nhãn gồm531không hoạt động,68không Practice xác minh,15không Practice AC cá nhân,5không first-AC Practice mới,126có first-AC Practice nhưng tất cả bị loại. Có58user không nhãn chỉ có CONTESTANT được quan sát.

Transition first-AC Practice→nhãn hợp lệ mất3.355cặp (44,18%):2.092metadata_unverified_at_cutoff,1.026incomplete_or_ambiguous_history,237not_candidate_at_cutoff. Có35user có bản ghi thiếu problem ID trong lịch sử,25user trong số đó có first-AC Practice tại window và bị chặn toàn bộ1.026cặp theo policy hiện tại. Đây là missing-identity audit, chưa chứng minh lỗi split hoặc khả năng khôi phục tất cả1.026nhãn: một số cặp đồng thời ngoài candidates.

Chi tiết candidates ghi2.340cặp ngoài historical catalog và247thiếu rating; có overlap với lịch sử mơ hồ nên **không cộng hai bộ lý do**. Cold-item chỉ62/4.239nhãn (1,46%); 3.172nhãn (74,83%) có≥20user AC Train. Đây là độ phủ embedding, không chứng minh mô hình ranking đúng hoặc hội tụ. Bước tiếp theo đề xuất là audit nguồn missing problem ID và phân biệt bài ngoài catalog do ra sau cutoff với thiếu bằng chứng snapshot; không tự nới policy hoặc thêm các cặp bị loại vào nhãn.

Giữ freeze `cf1000-historical-v1`, Train trước **01/05/2025 UTC**, Validation **[01/05,01/07/2025)**. Dùng catalog, Practice Availability, lịch sử AC mọi loại và first-AC Practice theo policy hiện tại. Test temporal vẫn đóng; runner kiểm tra end bằng frozen `t_test` trước khi vào label reader. Không thay candidate/label artifacts cũ.

## Audit sẽ trả lời gì?

| Bước | Đếm gì? |
| --- | --- |
| Hoạt động trong cửa sổ | User có submission với event time trong Validation, bất kỳ loại hoạt động; cặp user–problem chỉ đếm ID bài đã biết |
| Practice xác minh | Practice có attribution, problem identity và timestamp hợp lệ sau version precedence production |
| Practice cá nhân | Bỏ team/ghost theo điều kiện cá nhân của label policy |
| Practice AC | Có ít nhất một AC cá nhân Practice trong cửa sổ; retry cùng bài không thành nhiều cặp |
| First-AC Practice | AC đầu tiên trên mọi loại hoạt động trong lịch sử quan sát phải là Practice cá nhân trong cửa sổ; không biến Practice sau Contest AC hoặc sau AC trước cutoff thành nhãn mới |
| Nhãn hợp lệ | Qua điều kiện candidates tại cutoff và lịch sử không mơ hồ; phải tái dựng khớp frozen labels, sensitivity và candidate IDs cho từng user |
| Nhãn warm-item | Nhãn hợp lệ có ≥1 user AC đủ điều kiện trong Train; chỉ mô tả độ phủ, không lọc lại ground truth |

Mỗi bước báo số user và số cặp user–problem riêng; không dùng số submissions làm mẫu số nhãn. Activity đầu phễu vẫn đếm user active nếu submission thiếu problem ID, và ghi số submissions không định danh riêng. Chẩn đoán rows có thể gồm nhiều observations/versions; counts cặp và submissions đã deduplicate theo đơn vị của chúng.

User không có nhãn được gán **đúng một lý do**, theo bước đầu tiên không còn dữ liệu: không hoạt động; không có Practice xác minh; không có Practice cá nhân; không có Practice AC cá nhân; không có first-AC Practice trong cửa sổ; hoặc mọi first-AC Practice bị loại. Các lý do loại cặp ở từng transition báo riêng, không cộng chúng như cùng mẫu số. Warm/cold user định nghĩa bằng có/không có binary eligible AC trong Train; label support chia 0, 1–4, 5–19, ≥20 user AC Train.

Thống kê bổ trợ tách user không nhãn chỉ có `CONTESTANT` được quan sát trong cửa sổ. `per_user.json` ghi activity types thô (cả attribution chưa xác minh), đếm distinct submission ID theo type; một submission đổi type giữa versions có thể nằm ở nhiều type. User có nhiều loại hoạt động được tính ở nhiều nhóm type, nên thống kê này không thay thế phân hoạch lý do không nhãn.

## Chạy từ gốc repo — PowerShell

Theo [quy tắc lệnh nặng](../../../../../.claude/rules/heavy-commands.md), **người dùng chạy audit thật**, agent chỉ kiểm thử fixture và đọc metadata nhỏ. Không cần crawl, prepare hoặc train lại. Run đã hoàn thành mất khoảng10phút22giây; chưa đo peak RAM. Có quét normalized/Train history, nên không coi là lệnh đọc report nhanh.

```powershell
.\.venv\Scripts\python.exe -B -m pers.experiments.analysis.temporal_label_audit --config configs/experiments/cf1000/temporal/cf1000-label-funnel-v1/audit.yaml
if ($LASTEXITCODE -ne 0) { throw 'Temporal label audit failed; stop here.' }
```

Output mới:

```text
output/cf1000/temporal/validation/analyses/p09-temporal-label-funnel-v1/
├── report.md
├── summary.json
├── per_user.json
└── manifest.json
```

Thành công khi CLI in `Complete: .../manifest.json` và manifest có `status=complete`, `test_labels_loaded=false`, `new_training_runs=0`, `new_scoring_runs=0`. Manifest ghi sau cùng; parity sai hoặc checksum/source thay đổi sẽ chặn publication. Thư mục đã tồn tại bị từ chối, không tự ghi đè/xóa bản dở.

Frozen baseline255user/4.239nhãn đã được tái dựng khớp trong audit thật. User không nhãn không nhận Recall=0 trong evaluator; tỷ lệ user có nhãn khác Candidate Coverage. Nhãn cold-item hoặc user ít lịch sử vẫn nằm trong kết quả chính. Audit mô tả độ phủ và các điều kiện loại, không tự chứng minh temporal sai hoặc việc nới policy sẽ tăng ranking.

Source: [temporal_label_audit.py](../../../../../src/pers/experiments/analysis/temporal_label_audit.py); [kế hoạch](../../../../../docs/superpowers/plans/2026-11-22-temporal-label-audit.md).
