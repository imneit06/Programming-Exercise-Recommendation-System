# Chỉ mục source Python

[← Repository](../../README.md) · [Architecture §4](../../docs/ARCHITECTURE.md#source-layout) · [Cấu hình](../../configs/README.md)

Cập nhật 22/11/2026. Backend giữ modular monolith; các thư mục là ranh giới trách nhiệm trong cùng package Python.

```text
pers/
├── cli.py, environment.py
├── core/                 # Contracts, config, paths, provenance
├── data/                 # Thu thập, normalize/merge, temporal views, freeze, feature inputs
├── profiles.py           # Profile cutoff-only
├── models/               # Scorers và training
├── recommendation/       # Candidates, ranking và fallback
├── evaluation/           # Labels, metrics, relevance và Validation preparation
└── experiments/
    ├── common.py         # Report/serialization và bookkeeping
    ├── execution.py      # Guarded dispatch: ranking trước, evaluator đọc nhãn sau
    ├── temporal/         # Runner Validation và dual evaluation
    ├── random_ac/        # Preparation và runner random AC bổ trợ
    ├── selection/        # Grid BPR và Hybrid/ablation
    └── analysis/         # BPR diagnostics, Proficiency/band, cohorts, catalog audit
```

## Ranh giới import

- `core/provenance.py` dùng chung checksum, reference, thông tin môi trường và inventory source; data không cần import runner để dùng helper.
- Trainer, profile và scorer nhận feature views; không import evaluator hoặc nhãn tương lai. Candidates và ranking dùng chung cho các model.
- `evaluation/validation_preparation.py` được chuyển từ `data/` vì dựng candidates/labels cho evaluator.
- `experiments/` nối các nhánh theo workflow. Package `__init__.py` không eager import module con.
- `models/hybrid.py` dùng `MAX_RECOMMENDATIONS` từ contracts, không import evaluator để lấy top-k.

## Entry point

CLI chính giữ `python -m pers.cli`. Các lệnh dữ liệu thật cần thực hiện theo [quy định workspace](../../.claude/rules/heavy-commands.md); bảng dưới chỉ tra cứu đường dẫn module, không yêu cầu chạy lại.

| Module hiện hành | Vai trò |
| --- | --- |
| `pers.experiments.temporal.runner` | `run_validation`, gọi qua CLI `validate` |
| `pers.experiments.temporal.dual_evaluation` | Đánh giá Solved/Attempted trên rankings cố định |
| `pers.experiments.random_ac.runner` | Chạy benchmark random AC |
| `pers.experiments.random_ac.preparation` | Chuẩn bị views cho random AC |
| `pers.experiments.selection.bpr` | Chọn cấu hình BPR |
| `pers.experiments.selection.hybrid` | Grid Hybrid và ablation |
| `pers.experiments.analysis.bpr_diagnostics` | Chẩn đoán/tái lập BPR |
| `pers.experiments.analysis.proficiency_band` | Phân tích Proficiency và challenge band |
| `pers.experiments.analysis.cohorts` | Phân tích cohort |
| `pers.experiments.analysis.catalog_audit` | Audit catalog/metadata |
| `pers.experiments.analysis.temporal_label_audit` | Audit phễu nhãn Validation |
| `pers.experiments.analysis.label_evidence_audit` | Audit nguồn raw/catalog, không sửa nhãn |
| `pers.evaluation.validation_preparation` | Chuẩn bị dữ liệu đánh giá Validation |
| `pers.experiments.execution` | Guarded Validation dispatch |

Theo yêu cầu dọn gọn source, đã xóa các wrapper và package-level legacy exports. Import trực tiếp module trong bảng; lệnh `python -m` dùng tên module mới. CLI `python -m pers.cli` giữ nguyên.

## Provenance sau khi chuyển

Runner ở thư mục sâu dùng `core.provenance.source_root()` để xác định source root. Những runner trước đây ghim toàn package tiếp tục ghim toàn package; source inventory bao gồm các implementation và helper hiện có. Không giới hạn checksum vào riêng thư mục con của runner.

Config, dữ liệu, review records và manifest cũ được giữ nguyên. BPR selection kiểm tra mọi source đã ghi khi reuse; source bị chuyển/thay đổi hoặc thiếu trong inventory hiện tại phải được review trước khi pooling trials, không tự bỏ qua vì tên file cũ không còn tồn tại. Tái lập chính xác run cũ cần đúng code revision và inputs đã ghim.
