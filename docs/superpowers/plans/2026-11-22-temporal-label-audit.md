# Audit phễu nhãn temporal Validation — cf1000

## Bàn giao audit phễu nhãn

Audit đã chạy trên Temporal Validation bộ 1.000 ở cửa sổ ban đầu. Nó giải thích vì sao một cặp first-AC Practice có thể bị loại trước bước đánh giá. Báo cáo ghi nhận **7.594 cặp first-AC Practice**, trong đó **4.239 cặp** trở thành nhãn hợp lệ. Các số này thuộc lượt audit ban đầu. [Báo cáo audit](../../../output/cf1000/temporal/validation/analyses/p09-temporal-label-funnel-v1/report.md)

- **Để đọc hoặc chạy lại**, mở [recipe phễu nhãn](../../../configs/experiments/cf1000/temporal/cf1000-label-funnel-v1/README.md) và [module audit](../../../src/pers/experiments/analysis/temporal_label_audit.py).
- **Để truy nguyên hai nhóm bị loại**, xem kế hoạch [audit định danh và catalog](2026-11-22-label-evidence-audit.md).
- **Để lấy kết quả cho báo cáo hiện tại**, dùng [chỉ mục Temporal v2](../../../output/README.md). Giữ mẫu số và cutoff của từng lượt khi trích số liệu.

<details>
<summary>Kế hoạch và checklist lúc triển khai</summary>

**Phạm vi được duyệt:** bước 1 của đề xuất chẩn đoán: giải thích các bước mất user/nhãn, không sửa split, ground truth, candidates, mô hình hoặc mở Test.

**Thiết kế:** module `pers.experiments.analysis.temporal_label_audit`; ghim guarded Validation run và label policy. Bắt buộc window end bằng frozen t_test trước khi mở normalized rows. Dùng production candidate builder/label reader, tái dựng và so toàn bộ positives/sensitivity/candidate IDs với frozen Validation labels. Reader cấp observed rows trong cùng DB đã bounded; rows chỉ vào nhánh audit/evaluator. Deduplicate versions theo `_choose` giống production.

Phễu: hoạt động trong window → verified Practice → Practice cá nhân → Practice AC → first-AC Practice cá nhân trong window → labels hợp lệ → labels có ≥1 eligible AC trong Train (bước cuối chỉ mô tả warm-item, không sửa ground truth). Đếm user và distinct user–problem pairs; activity còn đếm submission IDs và rows thiếu định danh riêng. No-label reasons là phân hoạch mutually exclusive theo bước đầu rơi khỏi phễu. Lý do loại pairs báo riêng từng transition; không dùng tất cả exclusions của nhãn trên toàn lịch sử làm mẫu số Validation.

**Stack:** DuckDB/JSON/YAML và các provenance helpers hiện có. Config mới dưới `configs/experiments/cf1000/temporal/cf1000-label-funnel-v1/`; không sửa config/source artifacts cũ hoặc registry di chuyển của người dùng. Output mới immutable manifest-last.

- [x] Viết fixture pure funnel: first Contest AC, AC trước cutoff, retry, duplicate versions, candidate exclusion, unknown/team/ghost, cold/warm, no-label partition.
- [x] Chạy RED; hiện thực pure audit và bounded reader hook, GREEN; thêm raw activity types/Contest-only bằng RED→GREEN, không đổi phân hoạch.
- [x] Fixture run: parity, config checksum, Test-window guard trước label reader, output không overwrite; regression labels/boundary/catalog audit/source layout: 96 pass/147,10giây.
- [x] Config pin, README, Phase 5 evidence, review độc lập hai lượt không blocker; hai config references, CLI help, 172link paths và diff check đạt.
- [x] Lệnh audit thật đã ghi trong recipe để bàn giao. Theo `.claude/rules/heavy-commands.md`, người dùng chạy; agent không quét raw/Parquet thật hoặc tự tạo kết quả. Audit thật đang chờ người dùng chạy.

</details>
