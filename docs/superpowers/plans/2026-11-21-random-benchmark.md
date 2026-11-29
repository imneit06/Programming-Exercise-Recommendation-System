# Kế hoạch benchmark random A

## Bàn giao Random AC

Bộ chia Random AC và runner đã được triển khai. Hệ thống giữ lại ngẫu nhiên các cặp user–bài đã AC theo từng user, dùng Train cho Validation và refit bằng Train + Validation cho Test. Lượt đầu có bốn mô hình. Các lượt sau đã bổ sung ItemKNN, ALS và hai nhánh ablation. Cả bộ 1.000 và 5.000 user đều có đủ tám cấu hình ở Top 10/20/50.

- **Tìm code** trong [preparation.py](../../../src/pers/experiments/random_ac/preparation.py), [runner.py](../../../src/pers/experiments/random_ac/runner.py) và [ablations.py](../../../src/pers/experiments/random_ac/ablations.py).
- **Đọc kết quả** ở [Random Test 1.000](../../../output/cf1000/random-ac/test/cf1000-random-test-ablations-v1/top-k-report.md) và [Random Test 5.000](../../../output/cf5000/random-ac/test/cf5000-random-test-ablations-v1/top-k-report.md). Recipe hiện hành nằm trong [chỉ mục thực nghiệm](../../../configs/experiments/README.md).
- **Khi sửa code**, giữ ranh giới giữa feature và nhãn holdout. Các lượt Random đo khả năng tìm lại cặp AC giữ lại. Kết quả chính của đồ án dùng Temporal Test. [Kiểm thử ranh giới chia tập](../../../tests/integration/test_random_runner.py)

<details>
<summary>Kế hoạch và checklist lúc triển khai</summary>

> **For agentic workers:** dùng superpowers:executing-plans, thực hiện từng bước và kiểm chứng bằng fixture.

**Goal:** So sánh bốn phương pháp với random holdout AC Contest + Practice đã được người dùng chọn A, tách khỏi protocol temporal.

**Architecture:** Chỉ lấy lịch sử trước 01/07/2025, dùng catalog hợp lệ tại 01/05/2025 của temporal. Chia các cặp AC cá nhân hợp lệ trong catalog theo từng user; loại toàn bộ submissions của cặp holdout khỏi feature views. Validation dùng Train, random Test refit Train + Validation; cấu hình bốn phương pháp cố định từ run cf1000-four-methods-full-v1.

**Tech Stack:** Python, DuckDB, NumPy, implicit, pytest, YAML/JSON.

**Spec:** Quyết định A của người dùng trong phiên này; đây là thí nghiệm bổ trợ cho P09, không thay G2/G3 hoặc mở Test temporal.

## Ràng buộc

- Tỷ lệ 70/15/15, split seed 42; SHA-256 xếp hạng cặp độc lập thứ tự input. Làm tròn largest remainder, n>=3 có ít nhất một cặp mỗi tập; n=2 Train/Test, n=1 Train, n=0 giữ user không nhãn.
- Failed-only pairs và cặp ngoài catalog ở Train làm ngữ cảnh; AC không đủ điều kiện train vẫn là bằng chứng đã giải trong phần lịch sử giữ lại. Mọi sự kiện của cặp holdout đều bị loại.
- Không giả lập cửa sổ thời gian cho nhãn random. Full candidates = catalog cố định trừ AC thuộc lịch sử giữ lại, không lọc bằng nhãn holdout.
- Seed mô hình 0/1/2, shared raw CF factors giữa BPR/Hybrid; không tuning. Macro loại user không nhãn, báo counts, mean/std cùng toàn bộ metric hiện tại.
- Artifact mới bất biến, manifest xuất cuối; không đọc dữ liệu sau horizon, không đổi artifact temporal. Người dùng chạy prepare/run dữ liệu thật theo `.claude/rules/heavy-commands.md`.

## Review focus

User ít cặp; cặp có cả AC/WA/nhiều loại submissions; metadata về sau; tamper checksum; labels chỉ vào evaluator sau toàn bộ rankings của stage.

## Công việc

- [x] Tạo fixture RED cho chia deterministic, các cỡ cohort nhỏ, loại tất cả submissions holdout và candidate/label parity.
- [x] Hiện thực preparation và manifest riêng; random feature view có kind/policy riêng, temporal loader vẫn từ chối.
- [x] Hiện thực runner bốn phương pháp, refit, all metrics và provenance; fixture kiểm tra boundary trước đọc nhãn.
- [x] Chạy fixture regression, review code, cập nhật Phase/config README và bàn giao hai lệnh nặng cho người dùng.

</details>
