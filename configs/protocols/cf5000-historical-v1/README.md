# G2 đã duyệt — cf5000-historical-v1

**Trạng thái 21/11/2026:** freeze đã hoàn tất, `data/frozen/cf5000-historical-v1/manifest.json` có `status=complete`, Gate PASS. Popularity/Content, BPR ba seed và phân tích cohort đã chạy trên Validation; [chỉ mục thực nghiệm](../../experiments/README.md). G3 chưa hoàn tất, Test temporal chưa mở. Không chạy lại lệnh freeze bên dưới vào cùng ID.

Người dùng xác nhận **“ok mình duyệt”** ngày 16/11/2026 sau review gói `artifacts/reviews/cf5000-g2-candidate-v1/`. Đây là phê duyệt cho bộ 5.000 riêng, không ghi đè `configs/protocols/cf1000-historical-v1/protocol.yaml` hoặc freeze bộ 1.000.

- `protocol.yaml`: locked/PASS; cutoffs UTC 01/05–01/07–01/09/2025, cohort toàn bộ 5.000, train AC và policy/giới hạn đã trình bày. Precision@10 bổ sung, NDCG@10 vẫn là tiêu chí chọn cấu hình.
- `freeze-inputs.yaml`: giữ nguyên bytes recipe trong candidate, ghim snapshots/cohort/study policy đã review.
- Review records tại `artifacts/reviews/cf5000-g2-approval-v1/`, bind SHA protocol/recipe. `approval-scope.json` ghi lời xác nhận/phạm vi và phần còn dành cho G3/P10. Gói candidate vẫn bất biến.

Lệnh freeze đã dùng, giữ để tái lập với config/ID phù hợp. Đây là [lệnh nặng người dùng chạy](../../../.claude/rules/heavy-commands.md), không phải bước còn chờ:

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli freeze-data --config configs/protocols/cf5000-historical-v1/protocol.yaml --inputs configs/protocols/cf5000-historical-v1/freeze-inputs.yaml
```

Freeze kiểm lại checksums/parents, cohort, views, nhãn và approval bindings rồi tạo `data/frozen/cf5000-historical-v1/manifest.json` cuối cùng. Chỉ manifest complete mới được dùng; không ghi đè output đã tồn tại, kể cả dở. Không train hoặc mở nhãn Test trong lệnh này. Chưa đo runtime/đĩa thực tế; cần đọc/hash dữ liệu thật, RAM Python ngoài cap DuckDB.

Đã tiếp nhận freeze thật ngày 16/11/2026: manifest complete/PASS, SHA `627a04fa8a8c7fce4f47aaa5d987fdce0a257f4cec61b97f96e8caccf90fd9c2`; sáu bản metadata khớp checksum, cohort 5.000 và đủ chín nguồn. Không chạy lại freeze vào cùng output.

`validation_run.yaml` đã ghim checksum thật. Lệnh kiểm tra đã pass, context `c250ce61b33fc099de0de8a22eae17ed10a0a59c4a88b65a31d6fe572f5479b1`, users=5000, không nạp model hoặc nhãn:

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli check-run-inputs --config configs/protocols/cf5000-historical-v1/validation-run.yaml
```

Đây là config đầu vào, không phải recipe train/grid. BPR đã train mới trên Train bộ 5.000 với tham số chuyển từ bộ 1.000 theo quyết định 16/11: 128 factors, regularization 0,01, learning rate 0,05, 20 epochs, một thread, seeds 0/1/2. Không tái sử dụng factors bộ cũ hoặc tuyên bố tối ưu riêng cho bộ mới. Các run ban đầu dùng q=0,8/band [0,200]; estimator/band/Hybrid và analysis plan cuối còn chốt ở G3 trước Test. Xem [recipe BPR](../../experiments/cf5000/temporal/cf5000-bpr-fixed-v1/README.md) và [Phase 5](../../../docs/superpowers/plans/phases/phase05-hybrid-and-ablation.md).
