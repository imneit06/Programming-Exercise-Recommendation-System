# Review G2 cho phương án Validation 5 tháng

Đề xuất protocol v2 dùng Train trước 01/02/2025, Validation từ 01/02 đến trước 01/07 và Test từ 01/07 đến trước 01/11 (UTC). Giữ cohort 1.000 user. Khi so sánh, dùng first-AC Practice trên các bài đủ điều kiện tại từng cutoff. Lượt chạy phát triển đã kiểm tra định danh acmsguru trong nhánh nhãn. Cần chốt cách tạo artifact nhãn tái lập có định danh này trong gói freeze mới. [Cấu hình dự thảo](protocol-draft.yaml)

| Kiểm tra | Ngưỡng G2 cũ, đề xuất dùng lại | Bằng chứng hiện có |
| --- | ---: | --- |
| Candidates toàn cục trên catalog snapshot tại 01/02 | ≥95% | 9.693/9.939 (97,52%) |
| Candidates thấp nhất trên một user tại 01/02 | ≥100 | 7.142 |
| User có nhãn trong Validation | ≥200 | 419 sau xử lý acmsguru |
| Cặp Practice hợp lệ trong Validation | ≥1.000 | 13.449 sau xử lý acmsguru |
| Candidates toàn cục trên catalog snapshot tại 01/07 | ≥95% | 10.213/10.480 (97,45%). Đã đối chiếu checksum báo cáo candidates và manifest view trong gói v2 |
| Candidates thấp nhất trên một user tại 01/07 | ≥100 | 7.346, trên đủ 1.000 user |

Snapshot 16/11/2024 cách cutoff 01/02 khoảng 76 ngày. Audit ghi 8.728 cặp first-AC Practice ngoài catalog. Tỷ lệ 97,52% dùng số bài trong snapshot làm mẫu số. Bằng chứng tháng 2–6 và lịch sử G2 v1 có phạm vi riêng. [Audit độ phủ](README.md) · [G2 v1](../../../../../docs/superpowers/plans/phases/phase03-dataset-and-protocol.md#g2-verification)

**Quyết định cần review:** dùng các mốc dự thảo, giữ ngưỡng G2 cũ ở cả hai cutoff và chấp nhận giới hạn của snapshot tháng 11. Nếu thống nhất, hoàn thiện bằng chứng view 01/07, ranh giới quan sát đến 01/11, artifact nhãn Validation và freeze riêng trước khi huấn luyện. G3 tiếp tục là bước khóa cấu hình mô hình và kế hoạch phân tích trước khi mở Test.

Phép so Validation dự kiến dùng sáu phương pháp hiện có với cấu hình cố định. Đối chiếu 01/02 và 01/05 trên toàn bộ cohort có nhãn của từng cửa sổ và báo riêng **268 user có nhãn chung**. Ở mốc 01/05, trước tiên chấm lại rankings cũ bằng nhãn đã xử lý acmsguru để hai bên dùng cùng cách nhận diện. Chênh lệch điểm phản ánh cả cutoff, lịch sử Train, catalog và độ dài cửa sổ. Dự thảo giữ trạng thái `draft/PENDING` trong khi chờ review và freeze.

## Chuẩn bị đầu vào freeze sau khi đồng ý với phương án

Đã kiểm tra metadata hai view. Cả hai tham chiếu cùng manifest normalized với SHA-256 `5a93a52bb07344de6513b34bc923eb70b60dfafdc56362b4e2ab688829e2b48d`, cùng mốc quan sát 05/11/2026 và audit metadata khớp checksum. View 01/07 có hash manifest khớp freeze recipe v1 và dùng snapshot 20/06/2025.

Tạo candidates và bộ nhãn Solved/Attempted trên Validation tháng 2–6 bằng recipe sau. Tùy chọn cohort chỉ áp dụng cách nhận diện acmsguru cho nhánh tạo nhãn. Candidates được dựng từ view 01/02. Kỳ vọng bộ Solved khớp audit trước đó với 419 user và 13.449 nhãn. Theo [quy định lệnh nặng](../../../../../.claude/rules/heavy-commands.md), người dùng chạy từ gốc repo.

```powershell
.\.venv\Scripts\python.exe -B -m pers.evaluation.validation_preparation --config configs/experiments/cf1000/temporal/cf1000-february-coverage-v1/validation-preparation.yaml --acmsguru-cohort data/frozen/cf1000-historical-v1/cohort.json
if ($LASTEXITCODE -ne 0) { throw 'February Validation preparation failed.' }
```

Điểm kiểm tra bàn giao là `output/preparation/cf1000/p09-cf1000-february-validation-prepared-v1/manifest.json` với trạng thái `complete`, nguồn cohort và chính sách replay được ghi nhận. Recipe freeze v2 ghim hash của manifest này.

## Bằng chứng đã tiếp nhận để duyệt G2

Bộ Validation đã xuất xong. Solved có **419 user và 13.449 cặp**, Attempted có **439 user và 14.458 cặp**. Các số đếm Solved và candidates của từng user khớp audit. Manifest ghi nhận 434 bản ghi quan sát được xử lý bằng định danh acmsguru. Đã đối chiếu checksum ba báo cáo nhỏ, tổng số theo user và danh mục file cho đủ 1.000 user. Freeze sẽ kiểm tra nội dung và checksum toàn bộ file theo từng user.

Đã ghim sáu đầu vào vào recipe có ID `cf1000-historical-v2`. Người dùng đã duyệt G2 trên bộ đầu vào này. Protocol v2 đã khóa và hai bản ghi review ghim checksum của protocol cùng freeze recipe. Freeze đang chờ lượt chạy của người dùng theo quy định lệnh nặng. [Protocol khóa](../../../../../configs/protocols/cf1000-historical-v2/protocol.yaml) · [Recipe freeze](../../../../../configs/protocols/cf1000-historical-v2/freeze-inputs.yaml)

```powershell
.\.venv\Scripts\python.exe -B -m pers.cli freeze-data --config configs/protocols/cf1000-historical-v2/protocol.yaml --inputs configs/protocols/cf1000-historical-v2/freeze-inputs.yaml
if ($LASTEXITCODE -ne 0) { throw 'Freeze cf1000-historical-v2 failed.' }
```

Manifest dự kiến là `data/frozen/cf1000-historical-v2/manifest.json`. Freeze kiểm checksum toàn bộ artifact nhãn đã chuẩn bị, hai view và các nguồn ghim. Bản ghi phạm vi Test tháng 7–10 sẽ ở chế độ đóng theo G3.
