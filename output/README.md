# Kết quả để đọc nhanh

`output/` lưu kết quả Validation P08/P09 trên dataset **1.000 user đã khóa**. Mở [chỉ mục Validation](validation/README.md) hoặc [bảng tổng hợp sáu nhánh](validation/hybrid-selection/p09-validation-comparison-v1/report.md). Raw bổ sung lên 5.000 handle nằm ở `data/`, chưa có kết quả mô hình tương ứng. G3 chưa hoàn tất, Test chưa mở.

`data-preparation/` dành cho báo cáo audit dữ liệu mở rộng, tách khỏi kết quả mô hình trong `validation/`. [Bước audit/gộp 9 snapshot](../configs/datasets/cf5000-expansion-v1/README.md#cf5000-merge) đã được chuẩn bị; chưa có kết quả chạy thật.

| Bạn cần | Mở |
| --- | --- |
| So sánh sáu nhánh và hiểu giới hạn của endpoint trọng số 0 | [Tổng hợp P09](validation/hybrid-selection/p09-validation-comparison-v1/report.md) |
| Tra cấu hình CF và factors đã chọn trên Validation | [BPR selection](validation/bpr-selection/p09-bpr-grid-v1/report.md) |
| Tra estimator và challenge band | [Proficiency](validation/proficiency-band/p09-proficiency-band-v1-profiles/report.md), [band](validation/proficiency-band/p09-proficiency-band-v1-band/report.md) |
| Tra grid trọng số/transform hoặc ablation | [Hybrid](validation/hybrid-selection/p09-hybrid-grid-v1-hybrid/report.md), [ablation](validation/hybrid-selection/p09-hybrid-grid-v1-ablations/report.md) |
| Điều tra kết quả Baselines ban đầu | [Baselines và các audit](validation/README.md) |
| Xem cả Solved và Attempted trên mỗi model/config | [Bước đánh giá kép](../configs/experiments/p09-main-models-dual-v1/README.md) — đã chuẩn bị, chưa chạy dữ liệu thật |

```text
output/
├── README.md
├── export-manifest.json       # Nguồn, checksum và cách xuất từng file
├── relocations.json           # Đường dẫn cũ → mới và checksum gốc
├── relocation-original-reports-v1.zip # Bản gốc báo cáo trước điều chỉnh liên kết
└── validation/
    ├── README.md             # Chỉ mục kết quả hiện có
    ├── baselines/
    │   └── p08-validation-baselines-v1/
    ├── analyses/             # Audit P08, tái lập factors/scores và Attempted bổ sung
    ├── bpr-selection/        # Grid CF, configs, factors và rankings từng seed
    ├── proficiency-band/     # Hai stage profiles/band và configs đã xuất
    └── hybrid-selection/     # Grid Hybrid, ablation và tổng hợp sáu nhánh
```

Mỗi gói có `report.md` để đọc, `summary.json` và kết quả từng user nếu có; `source.md` liên kết tới vị trí hiện hành của từng file. Bản tổng hợp Baselines trích report của từng model từ manifest gốc, không tính lại metrics. Báo cáo, summary, per-user và các đầu ra phân tích P08 đã chuyển khỏi `artifacts/`; không còn giữ bản trùng tại đó. Những báo cáo đã điều chỉnh liên kết được giữ thêm bản gốc nén để đối chiếu checksum lịch sử.

`artifacts/` giữ manifests, nhãn, policy, scripts/tests và `per_user.json` Baselines mà các audit đang đọc làm đầu vào. Manifests lịch sử giữ nguyên; dùng `relocations.json` để đối chiếu các output đã chuyển. Scripts lịch sử vẫn mô tả layout lúc chạy, không tự đổi thành runner cho layout mới. Khi tái lập cần khôi phục các đường dẫn theo mapping trong một workspace riêng; không chạy ghi đè run đã công bố.

Không chỉnh số liệu trực tiếp trong `output/`. Runner P09 ghi trực tiếp vào các thư mục theo run ID và có manifest riêng; các bản xuất P08 dùng export/relocation manifest. **Chỉ mục README không tự cập nhật** khi chạy pipeline. Run mới cần vị trí/run ID mới. Không gộp seed thành model mới hoặc coi Attempted là kết quả Solved chính.

Giữ nguyên nhóm run đã công bố để không gãy đường dẫn/checksums; bảng tổng hợp P09 là gói dẫn xuất nằm cùng nguồn Hybrid, không phải lần train thứ ba. Factors, rankings, per-user và generated configs là đầu vào tái lập/phân tích tiếp, không phải file tạm để xóa sau khi xem report. Dùng chỉ mục để đọc nhanh thay vì di chuyển riêng report ra khỏi manifest của run.

Riêng runner chẩn đoán BPR bước 2–3 ghi trực tiếp vào `output/validation/analyses/p08-bpr-reproduction-v1/`; xem [lệnh chạy và dấu hiệu hoàn thành](../configs/README.md#bpr-diagnostics). Người dùng đã chạy và kết quả đã được tiếp nhận ngày 14/11/2026; top 10/metrics khớp P08 cả ba seed. Run này có `diagnostics-manifest.json` riêng, không phải bản sao của export ban đầu.

Lượt chọn cấu hình P09 đã hoàn tất tại `output/validation/bpr-selection/p09-bpr-grid-v1/`; xem [báo cáo](validation/bpr-selection/p09-bpr-grid-v1/report.md) và [hướng dẫn/provenance](../configs/README.md#bpr-selection). Ứng viên CF được chọn là 128/0,01/0,05 trên Validation; chưa khóa G3. Run có manifest riêng; factors reuse được tham chiếu bằng đường dẫn/checksum, giữ run nguồn khi các run sau còn dùng.

Chỉ README này được đưa vào Git. Báo cáo/số liệu xuất và export manifest giữ cục bộ như artifacts; chúng không đi kèm một checkout mới. Đợt xuất đầu: 14/11/2026, chỉ gồm kết quả Validation P08 đã có, không chạy lại mô hình hoặc mở Test.
