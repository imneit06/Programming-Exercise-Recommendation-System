# Kết quả, review và bằng chứng cục bộ

[← Repository](../README.md) · [Dữ liệu](../data/README.md) · [P06/G2](../docs/phases/PHASE-03.md#g2-verification)

Chỉ README này được đưa vào Git. Các gói bên dưới giữ cục bộ; không phải cache có thể xóa hàng loạt. Đợt tổ chức ngày 09/11 bảo toàn toàn bộ báo cáo/manifest và chỉ gỡ các bản dữ liệu trùng có nguồn khôi phục đã xác minh.

**Từ P09:** kết quả chọn BPR, Proficiency/band, Hybrid và ablation được runner ghi trực tiếp trong [output/validation](../output/validation/README.md), kèm manifests/factors/rankings cần tái lập. Không chuyển chúng về `artifacts/` hoặc xóa đầu ra P08 đang được các audit tham chiếu. `artifacts/` tiếp tục giữ bằng chứng, đầu vào đánh giá và lịch sử; `data/` giữ raw/snapshot/splits/frozen. Đợt dọn sau crawl ngày 15/11 chỉ tách hướng dẫn cấu hình, cập nhật chỉ mục và gỡ cache Python/pytest; không di chuyển các gói dữ liệu/run đã ghim.

Bằng chứng đợt dọn hiện tại: [post-crawl-layout-v1](maintenance/post-crawl-layout-v1/report.md).

Sau đó người dùng yêu cầu gỡ queue đã dùng xong: module/test queue được bỏ khỏi package/test suite và hướng dẫn không còn command queue. Bản source lúc crawl giữ tại `archive/expansion-queue-v1.py` (SHA-256 `6f77d63b5bd9e01685cd5c6459443db749cf79b856fb513a9f48ee9be2923ccc`) để đối chiếu queue summary; không phải module được cài đặt hiện hành. Collector từng batch và raw/log/summary giữ nguyên.

## 1. Cấu trúc

Để đọc kết quả P08, dùng [output/](../output/README.md): báo cáo, summary và kết quả từng user của bốn phân tích đã chuyển hẳn sang đó; bản trùng tại `artifacts/` đã xóa sau đối chiếu checksum. Ở đây giữ manifests, scripts/tests, nhãn/policy và `per_user.json` Baselines đang là đầu vào của audit. Đường dẫn cũ → mới và checksum gốc nằm trong `output/relocations.json`; manifests lịch sử không sửa. Scripts lịch sử không tự nhận layout mới; khi tái lập cần khôi phục đường dẫn theo mapping trong workspace riêng. Output không tự đồng bộ với lần chạy mới.

```text
artifacts/
├── runs/                       # Kết quả G2 hiện hành + nguồn metadata giữ nguyên vị trí
├── reviews/                    # Gói review G2 và audit intake dữ liệu
├── maintenance/                # Bằng chứng dọn sau P08; các gói cũ đã nén trong archive
├── archive/
│   ├── legacy-pre-g2-v1.zip
│   ├── legacy-pre-g2-v1.manifest.json
│   ├── maintenance-pre-p09-v1.zip
│   └── handoff-d98ce36-preserved-v1.zip
└── relocations.json            # Đường dẫn cũ → mới/archive; không tự redirect lúc chạy
```

**Gói bàn giao `pers-g2-d98ce36-v1`** chỉ chứa `runs/` và `reviews/`; `maintenance/`, `archive/` và `relocations.json` không được chép và chỉ có trên máy công bố gốc. Các đường dẫn tới chúng trong tài liệu là bằng chứng lịch sử, không cần cho luồng Validation hiện hành.

**Dọn cục bộ sau P08 — 14/11/2026:** đã bỏ ZIP bàn giao dư sau khi đối chiếu từng member: 7.256 file khớp dữ liệu/bằng chứng đang giữ; 86 file còn lại và sidecars gốc nằm trong `archive/handoff-d98ce36-preserved-v1.zip`. Bảy gói bảo trì cũ và scratch lịch sử `.superpowers/sdd/PLAN` (259 file) giữ lossless trong `archive/maintenance-pre-p09-v1.zip`; các thư mục giải nén và cache đã xóa. Giảm ròng khoảng **888 MiB**. Bản đồ khôi phục, checksums và báo cáo ở [maintenance/post-p08-cleanup-v1/report.md](maintenance/post-p08-cleanup-v1/report.md). Các member của handoff được bảo toàn; không cam kết tái tạo byte-identical vỏ ZIP bàn giao cũ bằng cách nén lại. Raw, processed, frozen, splits, configs, reviews và các runs hiện hành giữ nguyên.

## 2. Đang dùng

| Đường dẫn dưới `artifacts/` | Vai trò |
| --- | --- |
| `runs/p06-g2-validation-practice-v1/` | Candidates tại 01/05 và nhãn Validation tháng 5–6; giữ nguyên đường dẫn/bytes để pipeline tiếp tục đọc |
| `runs/p06-g2-validation-eda-v1/` | EDA Validation đã công bố; không phải kết quả mô hình |
| `runs/p06-g2-test-cutoff-candidates-v1/` | Số đếm/hash candidates trước cutoff 01/07; không có nhãn Test |
| `runs/p02-temporal-evidence-02/` | Snapshot Wayback 16/11/2024 cùng bằng chứng; giữ nguyên vì normalization/raw provenance đã ghim đường dẫn |
| `runs/p06-metadata-evidence-v1/` | Hai snapshot 28/04 và 20/06/2025, CDX/audit; giữ nguyên vì pipeline đang tham chiếu |
| `runs/p08-validation-baselines-v1/` | Manifest và kết quả từng user của ba Baseline trên Validation, BPR seeds 0/1/2 |
| `runs/p08-unlabelled-validation-audit-v1/` | Phân tích 745 user không có nhãn Validation; giữ script, báo cáo và provenance |
| `runs/p08-top10-hit-audit-v1/` | Chẩn đoán user có hit, vị trí hit và mức tập trung giữa các seed |
| `runs/p08-bpr-train-coverage-audit-v1/` | Đối chiếu Train mappings/AC, coverage nhãn và nguồn điểm BPR giữa nhóm có hit/không hit |
| `runs/p08-bpr-rank-support-audit-v1/` | Script/test/manifest ghép rank với support Train từ JSON đã có; báo cáo và số liệu ở `output/validation/analyses/p08-bpr-rank-support-audit-v1/` |
| `runs/p08-attempted-evaluation-v1/` | Đánh giá Attempted bổ sung trên rankings train AC cố định, kèm Solved trên user chung; không thay protocol chính |
| `reviews/p06-g2-review-v1/` | Review packet, kiểm tra ngưỡng và điều kiện còn thiếu; chưa phải phê duyệt G2 cuối |
| `reviews/g2-approval-v1/` | Quyết định G2/Gate thật, scope/giới hạn, protocol trước duyệt và bằng chứng freeze/input check |
| `reviews/g2-final-preparation-v1/` | Đề xuất cohort/policy/cutoffs/ngưỡng cụ thể để duyệt G2 cuối; REVIEW_REQUIRED/PENDING, không phải approval |
| `reviews/p06-g2-review-v1.final-verification.json` | Kiểm tra bổ sung được công bố riêng, không sửa packet gốc |
| `reviews/external-cf1000-import-v1/` | Audit intake/raw và đối chiếu pilot của bộ 1.000 users |

Một số checkout có thêm `runs/p01-foundation/`, `runs/p02-smoke-02/`, `runs/p02-smoke-audit-01/`, `runs/p02-temporal-evidence-01/`: bằng chứng Phase 1–2 được tham chiếu từ [PHASE-01](../docs/phases/PHASE-01.md) và [PHASE-02](../docs/phases/PHASE-02.md), không cấp dữ liệu cho pipeline hiện hành và không có trong gói bàn giao.

Sau phê duyệt người dùng ngày 09/11, G2 đã duyệt và Gate **PASS** cho protocol/dataset được khóa; các packets PENDING cũ giữ nguyên như lịch sử. Việc chuyển vị trí hoặc lưu trữ file không chốt protocol, không freeze dataset thật và không cho phép mở nhãn Test hoặc main experiments.

## 3. Bằng chứng bảo trì

Từ đợt dọn 14/11/2026, các đường dẫn trong bảng dưới là **vị trí khôi phục**, không còn là thư mục giải nén. ZIP `archive/maintenance-pre-p09-v1.zip` lưu từng file với đường dẫn gốc `artifacts/maintenance/...`; chỉ khôi phục phần cần dùng, kiểm tra checksum và không ghi đè file hiện có. Gói dọn hiện tại `maintenance/post-p08-cleanup-v1/` giữ trực tiếp để tra nhanh.

| Đường dẫn dưới `maintenance/` | Nội dung |
| --- | --- |
| `source-layout-before-v1/` | Source/config/tests và lockfile trước khi nhóm package; dùng khi cần import/source hashes cũ |
| `source-layout-after-v1/` | Đối chiếu logic/import/tests sau nhóm source |
| `p06-freeze-data-implementation-v1/` | Kiểm chứng triển khai bước 1 và protocol thật còn PENDING bị chặn |
| `p06-consumer-guards-v1/` | Fixtures, regression tests, review và kiểm tra main run thật bị chặn; không chứa kết quả mô hình |
| `config-data-layout-v1/` | Source trước thay đổi, mapping config/data, checksum archive và các bản sao đã gỡ |
| `artifact-layout-v1/` | Kiểm kê gốc, kế hoạch phân loại, checksum, đối chiếu sau di chuyển và review đợt tổ chức artifacts |
| `data-cleanup-post-g2-v1/` | Kiểm kê sau freeze, nguồn khôi phục và kiểm chứng gỡ ba file đóng gói/upload trùng; không xóa nguồn dữ liệu đã ghim |

Đây là bằng chứng lịch sử, không mặc định là script có thể chạy lại ngay. Verifier có thể có output ID cố định hoặc import/layout cũ; xem phạm vi và source version trước khi chạy.

## 4. Đã lưu trữ và phần đã xóa bản sao

- **2.354 files** từ 21 thư mục lịch sử nằm lossless trong `archive/legacy-pre-g2-v1.zip`, khoảng **55,29 MiB**. Bao gồm smoke/pilot, các lần công bố cũ, development Jan–Jul, sự cố thu 300, đối chiếu equivalence và metadata inspection. Kiểm tra từng SHA-256/CRC trước khi xóa các bản materialized.
- **7 Parquet copies** trong gói inspection, khoảng **330,71 MiB**, đã xóa bản trùng sau khi đối chiếu ZIP nguồn. Ngày 15/11/2026 người dùng xác nhận xóa luôn ZIP và các export lịch sử bên trong; bảy members này không còn nguồn khôi phục cục bộ được giữ. Report/script/checksum inspection vẫn nằm trong archive lịch sử; chúng không thay thế các Parquet đã bỏ và không tái tạo packet inspection đầy đủ.
- Tại thời điểm dọn trước đây, toàn bộ **4.549 files gốc** đã được đối chiếu: 2.030 giữ tại chỗ, 158 chuyển nhóm, 2.354 trong archive và 7 bản trùng trong ZIP nguồn. Việc xóa ZIP theo xác nhận mới làm mất nguồn khôi phục của bảy export, không sửa các manifests/checksums lịch sử để che thay đổi lưu giữ này. Raw và các normalized/frozen/splits hiện hành vẫn giữ.

## 5. Tái lập lịch sử

Đọc `relocations.json` và manifest archive để tra đường dẫn/SHA-256 cũ. Với đợt dọn sau P08, đọc thêm `maintenance/post-p08-cleanup-v1/cleanup-plan.json` và `handoff-member-recovery.json`; mapping lịch sử cũ không bị ghi đè. Khôi phục các members dưới gốc `artifacts/` đúng tên `runs/...`, không ghi đè file đang tồn tại. Review/maintenance packets chỉ đổi prefix nên có thể cần khôi phục prefix cũ trước khi chạy script có đường dẫn tuyệt đối đã ghim. Báo cáo và manifest vẫn mô tả thời điểm công bố, không được sửa để giả vờ layout chưa thay đổi.

Verifier dùng tên import flat như `pers.datasets` cần source đã ghim tại `maintenance/source-layout-before-v1/src` qua `PYTHONPATH` của process kiểm chứng riêng. Các config/data cũ có thể còn cần khôi phục theo `configs/archive/relocations.json` và `data/archive/relocations.json`. Đây là thao tác chuẩn bị tái lập, không phải phê duyệt chạy lại thí nghiệm hoặc nhãn Test.

Các tài liệu/source ở checkout có thể thay đổi sau một run. Hash trong manifest là phiên bản tại lúc công bố; đối chiếu bản snapshot tương ứng thay vì yêu cầu mọi tài liệu hiện tại giữ nguyên. Tiến độ nghiên cứu theo [PLAN](../docs/PLAN.md), không suy từ tên hoặc vị trí thư mục.
