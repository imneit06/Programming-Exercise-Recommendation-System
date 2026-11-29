# Kế hoạch sắp xếp cấu hình

## Bàn giao cấu trúc cấu hình

Đã chuyển 56 YAML và 12 README sang bố cục hiện tại. Các YAML đã chuyển khớp checksum trước và sau. Các nhóm kiểm thử liên quan đạt 73 ca ở lượt kiểm chứng ngày 22/11/2026.

- **Chọn recipe** theo dataset, protocol và lượt chạy ở [chỉ mục thực nghiệm](../../../configs/experiments/README.md). Cấu hình thu thập, xử lý, protocol và thực nghiệm có thư mục riêng trong [chỉ mục cấu hình](../../../configs/README.md).
- **Khi gặp đường dẫn cũ trong manifest**, kiểm tra [registry chuyển vị trí](../../../configs/config-relocations.json). Khi chạy CLI, dùng đường dẫn hiện tại trong README của recipe.
- **Khi tạo lượt mới**, dùng config và run ID mới. Các config YAML đã ghim cần giữ nguyên bytes để lịch sử tái lập còn kiểm chứng được.

<details>
<summary>Kế hoạch và checklist lúc triển khai</summary>

**Phạm vi được duyệt:** cấu trúc đã đề xuất trong hội thoại, đổi `datasets/` thành `preparation/`. Thực hiện trực tiếp trong workspace để giữ các thay đổi chưa commit hiện có; không commit/push hoặc chạy pipeline dữ liệu thật.

**Thiết kế:** chia collection/preparation/protocols/experiments/templates/archive; preparation và experiments có tầng dataset, experiments tách temporal/random-ac. Giữ tên recipe/version đang có để không đổi run ID. YAML được chuyển nguyên bytes; tham chiếu cũ trong config/manifest bất biến được phân giải bằng registry riêng có checksum. Không đổi protocol, mô hình, tham số, Gate hoặc dữ liệu.

- [x] Thêm fixture cho ánh xạ config, đường dẫn ngoài phạm vi, checksum, chu trình và archive guard; xác nhận RED (11 fail do chưa hỗ trợ config aliases).
- [x] Thêm config relocation vào shared resolver; chuyển các file và quy tắc `.gitattributes`, giữ SHA256.
- [x] Cập nhật README/liên kết/lệnh hướng dẫn và fixture sử dụng recipe repository sang vị trí mới; giữ registry lịch sử nguyên bytes.
- [x] Chạy fixture liên quan, kiểm tra toàn bộ SHA256 đã chuyển, tham chiếu YAML và liên kết tài liệu bị ảnh hưởng; `git diff --check`.

**Điểm cần review:** không để draft G2 thành protocol locked; không cho archive chạy qua alias; không sửa YAML đã công bố; không làm mất các sửa đổi có sẵn; không hash/quét artifact dữ liệu lớn. Alias config chỉ phân giải tham chiếu nhúng; CLI dùng đường dẫn mới trong README.

## Bằng chứng 22/11/2026

- Chuyển 56 YAML nguyên bytes và 12 README; bổ sung chỉ mục mới. Giữ tên recipe/version; draft G2 ở `protocols/cf1000-historical-v1/development/` để phân biệt với protocol locked mà không đổi hành vi của recipe phát triển.
- Kiểm tra 56 SHA256, 38 tham chiếu config được pin, các đích liên kết config trong tài liệu bị ảnh hưởng và quy tắc checkout EOL: đạt. Registry raw/artifact/archive và manifests dữ liệu giữ nguyên.
- Lệnh fixture thực chạy: `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/core/test_config_relocations.py tests/core/test_paths.py tests/data/test_nested_configs.py tests/data/test_random_benchmark.py tests/integration/test_additional_cf_runners.py tests/integration/test_random_runner.py -q` — **73 pass, 53,28 giây**. Bao gồm nạp protocol/recipe đã freeze sau khi chuyển, giữ nguyên manifest và context ID, checksum mismatch, alias ngoài phạm vi, chu trình và archive guard.
- Lượt kiểm chứng trước có 70 pass/1 fail vì chỉnh source trong khi fixture runner đang chạy; guard source bất biến đã chặn đúng. Lượt cuối chạy với source ổn định và đạt toàn bộ.
- `git diff --check`: đạt. Bằng chứng nhỏ cục bộ: `artifacts/maintenance/config-layout-v1/moves.json`, `verification.json`. Không chạy pipeline dữ liệu thật, không mở Test, không commit/push hoặc đổi tiến độ P09/G3.

</details>
