# CLAUDE.md

@AGENTS.md

AGENTS.md ở trên là nguồn ràng buộc nghiên cứu, Gate G1–G4, stack, quản lý dữ liệu và Git; file này không lặp lại, chỉ bổ sung cách làm việc. Quyết định mới nhất của người dùng thắng mọi tài liệu và skill.

## 1. Dự án trong 5 dòng

- Đồ án Hệ khuyến nghị: gợi ý tối đa 10 bài Codeforces chưa Accepted, cân bằng Solvability và Appropriate Challenge.
- Pipeline offline: Contest + Practice → views tại cutoff → candidates → Popularity / Content / BPR-MF / Difficulty-aware Hybrid (+ ablation) → evaluator.
- Nhãn: Accepted đầu tiên trên mọi loại submission thuộc Practice trong cửa sổ tương lai. Metrics: NDCG@10, Recall@10, Difficulty Gap, Challenge-Band Ratio, Ranking–Challenge Trade-off.
- Demo: React + Vite gọi FastAPI localhost, nạp bundle chuẩn bị trước; không crawl/retrain/live sync trong request.
- Mọi chỉ số độ khó/năng lực là proxy; không tự tạo kết quả, trạng thái Gate hoặc tuyên bố khoa học.

## 2. Đọc tài liệu tiết kiệm context

Trạng thái hiện tại nằm ở `docs/PLAN.md` §1 và file Phase đang làm, không ghi ở đây. Không đọc nguyên file dài: grep heading rồi đọc đúng mục.

| Cần | Đọc |
| --- | --- |
| Đang ở đâu, làm gì tiếp | [Mục lục Phase](docs/PLAN.md#phase-index) → `docs/superpowers/plans/phases/` |
| Yêu cầu, FR/NFR, nghiệm thu | `docs/PRD.md` §3, §7, §11, §12 |
| Module và hợp đồng dữ liệu/API | `docs/ARCHITECTURE.md` §4 |
| Thời gian, leakage, candidates, nhãn | Architecture §7–§8 |
| Proficiency, mô hình, thực nghiệm, metrics | Architecture §9–§12 |
| Demo | Architecture §13 |
| Citation, Related Work, nhận định khoa học | `docs/REFERENCES.md` (giữ mã R/M/E/D/T và mức đọc) |
| Config, dữ liệu, bằng chứng chạy | `configs/README.md`, `data/README.md`, `artifacts/README.md` |

## 3. Lệnh (Windows, PowerShell, từ gốc repo)

```powershell
uv sync --locked --no-managed-python
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pers.cli --help
.\.venv\Scripts\python.exe -m pers.cli check-run-inputs --config configs/protocols/cf1000-historical-v1/validation-run.yaml
```

- `configs/**/*.yaml` được ghim checksum theo CRLF: không đổi xuống dòng; không chạy config trong `configs/archive/`.
- Run/snapshot đã công bố là bất biến: tái chạy dùng config và run ID mới.
- `collect` cần mạng và ngân sách đã duyệt; không tự chạy.

## 4. Ranh giới code

`src/pers/`: `core` (contracts, config, paths, guarded execution) · `data` (ingestion, datasets, temporal, freeze, feature-only run inputs) · `recommendation` (candidates dùng chung) · `evaluation` (labels, pilot, nhãn chỉ cho evaluator) · `cli.py`. Tests theo cùng nhóm trong `tests/`, fixture chung ở `tests/conftest.py`.

- Nhãn tương lai chỉ đi qua `evaluation`; trainer, profile builder, scorer, `recommendation` không import hoặc nhận chúng. Test chưa mở trước G3/P10.
- Consumer mới (profiles, models, evaluator) tích hợp qua `load_validation_features` / `execute_validation`, không đọc thẳng file nhãn hay frozen data.
- `__init__.py` không import module con; không tạo file rỗng cho module chưa triển khai.
- Mọi scorer nhận cùng candidate IDs, trả điểm + cờ khả dụng/fallback. Frontend không triển khai lại scoring.

## 5. Nguyên tắc viết code

1. **Nghĩ trước khi code.** Nêu giả định; nếu có nhiều cách hiểu hoặc điểm chưa rõ thì trình bày và hỏi, không chọn ngầm. Có cách đơn giản hơn thì nói.
2. **Đơn giản trước.** Code tối thiểu giải đúng việc được giao: không thêm tính năng, abstraction dùng một lần, tùy chọn cấu hình hay xử lý lỗi cho tình huống không thể xảy ra.
3. **Sửa đúng chỗ.** Mỗi dòng thay đổi phải truy được về yêu cầu. Không refactor, đổi format hay "cải thiện" code lân cận; giữ style hiện có. Chỉ dọn import/biến do chính thay đổi của mình làm thừa; code chết có sẵn thì báo, không xóa.
4. **Làm theo mục tiêu kiểm chứng được.** Đổi việc thành tiêu chí: test thất bại đúng lý do → hiện thực → test pass. Việc nhiều bước thì nêu plan ngắn dạng `bước → kiểm chứng`. Chỉ báo "xong" khi đã chạy lệnh và thấy kết quả.

## 6. Khi dùng `superpowers:subagent-driven-development`

Luật này thắng hướng dẫn "làm liên tục" của skill.

1. Mỗi task đi đủ vòng: implementer → review → sửa hết góp ý review → kiểm chứng lại.
2. Sau đó **DỪNG**. Không dispatch, không chuẩn bị trước task kế tiếp.
3. Báo cáo ngắn cho người dùng:
   - Task nào, mục tiêu gì.
   - File tạo/sửa và thay đổi chính.
   - Lệnh đã chạy và kết quả thật (số test pass/fail).
   - Review nêu gì, đã sửa thế nào, điểm nào không sửa và vì sao.
   - Lệch so với plan, rủi ro, vấn đề còn mở.
   - Task tiếp theo sẽ làm gì.
4. Chỉ làm tiếp khi người dùng xác nhận rõ. Xác nhận cho một task không áp dụng cho task sau.

## 7. Báo cáo cuối Phase

Khi xong task cuối của một Phase, cập nhật mục bàn giao trong file kế hoạch Phase tương ứng. Ghi ngắn bằng tiếng Việt, dựa trên bằng chứng đã có.

1. **Phạm vi:** Pxx đã làm, phần chưa làm hoặc bị chặn.
2. **Đã làm gì:** tóm tắt theo task.
3. **Module:** một dòng cho mỗi module tạo/sửa.

   | Module (đường dẫn) | Input | Output | Trách nhiệm | Test |
   | --- | --- | --- | --- | --- |

4. **Kiểm chứng:** lệnh đã chạy, kết quả, run/artifact IDs, config dùng.
5. **Lệch plan và vấn đề mở:** kèm việc cần người dùng review.

Viết report không đổi trạng thái Phase: checkbox và "Hoàn thành" vẫn theo bằng chứng và review G1–G4. Report chỉ tóm tắt và trỏ tới artifacts, không chép log/số liệu đầy đủ, không chứa handle hay raw data.
