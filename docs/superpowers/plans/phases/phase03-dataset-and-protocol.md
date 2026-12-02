# Phase 3 — Dataset chính và khóa Historical Temporal Split

[← PLAN tổng](../../../PLAN.md) · [Phase 2](phase02-pilot-and-feasibility.md) · [Phase 4](phase04-profiles-and-baselines.md)

## Các task

<a id="p06"></a>

### P06 — Freeze dataset và khóa protocol Temporal

**Trạng thái.** Hoàn thành cho bộ 1.000 và 5.000 user. Hai bộ có protocol Temporal v2 với Gate PASS. Pipeline dùng feature views trước cutoff và giữ nhãn tương lai trong evaluator.

[Protocol 1.000](../../../../configs/protocols/cf1000-historical-v2/protocol.yaml) · [Protocol 5.000](../../../../configs/protocols/cf5000-historical-v2/protocol.yaml) · [Kiểm soát đầu vào](#consumer-guards) · [Checklist gốc](#p06-checklist)

## Để tiếp nhận

Khi tiếp nhận artifact hoặc kiểm tra lại một split, chọn đúng dataset và phiên bản trong [chỉ mục dữ liệu](../../../../data/README.md), rồi đối chiếu manifest và checksum đã ghim.

## Checklist và bằng chứng

<details>
<summary>Mở kế hoạch, checklist và ghi chép gốc</summary>

Các trạng thái trong phần này phản ánh thời điểm ghi nhận.

**Đã tiếp nhận freeze cf5000 v2.** Manifest `data/frozen/cf5000-historical-v2/manifest.json` có trạng thái `complete`, Gate `PASS`, SHA-256 `dc7623be884382b1aab4d3c6bb459eab24964d8bdd1e0b05d4250819b7f469f2`. Đã kiểm checksum metadata, protocol và đầu vào ghim, gồm nhãn Validation sau replay. Lệnh `python -m pers.cli check-run-inputs --config configs/protocols/cf5000-historical-v2/validation-run.yaml` trả đủ 5.000 user, context `f81312f3eb0c82714cb6bcd4a6e246fa73c5516535650d2567b9ef4307d380e7`, chưa nạp mô hình hoặc nhãn. Nhãn Test vẫn đóng.

**G2 cf5000 v2 đã được người dùng duyệt, chờ freeze.** Khóa Validation 7 tháng, Test 6 tháng và cohort 5.000 user. Lượt kiểm tra 01/07/2025 đạt 97,45% độ phủ catalog và tối thiểu 7.225 ứng viên/user. Kết hợp với kết quả 01/12/2024 và nhãn Validation sau replay, các ngưỡng đều đạt. Hai bản ghi phê duyệt ghim SHA-256 của protocol `54b2230c5a69d1a81ec42ec0365aa8e697c5d2d5615eef83f0054b1cb739eb3c` và freeze recipe `9ad1e1535326ca695c9b25fc3831cf96ba2199d5a76d6de8f1d9ffcb63472456`. Đã kiểm sáu đầu vào và loader phê duyệt. Chưa freeze hoặc mở nhãn Test. [Hồ sơ review và lệnh freeze](../../../../configs/preparation/cf5000/temporal-v2/REVIEW.md)

**Đã tiếp nhận replay acmsguru trên Validation cf5000 v2.** [Recipe replay](../../../../configs/preparation/cf5000/temporal-v2/validation-acmsguru.yaml) áp dụng quy tắc định danh đã thử trên cf1000 cho cửa sổ 7 tháng. Đã đối chiếu báo cáo, số đếm theo user, checksum cohort frozen và checksum ghi trong hai manifest của đủ 5.000 tập ứng viên. Replay xác minh 1.724 quan sát. Solved tăng từ 2.303 user/98.838 cặp lên 2.405 user/106.743 cặp. Attempted tăng từ 2.401 user/105.570 cặp lên 2.505 user/114.074 cặp. Không user nào giảm số nhãn ở cả hai nhánh. Độ phủ catalog 97,52% và số ứng viên tối thiểu 7.150 giữ nguyên. Manifest có SHA-256 `c9d6ad48694c36adb379653a460debba8af3cd5996c0ba53e9d23b060c60ecfb`. G2 còn PENDING và nhãn Test chưa mở. [Báo cáo replay](../../../../output/preparation/cf5000/cf5000-historical-v2-validation-acmsguru/report.md)

**Đã tiếp nhận audit Validation 7 tháng của cf5000 v2.** Cùng 5.000 user và normalized snapshot với lượt 2 tháng. Solved tăng từ 1.312 user/24.602 cặp lên 2.303 user/98.838 cặp, gồm 1.290 user chung, 1.013 chỉ có nhãn ở v2 và 22 chỉ có nhãn ở v1. Attempted tăng từ 1.370 user/26.306 cặp lên 2.401 user/105.570 cặp. Độ phủ trên catalog tại cutoff tăng từ 97,23% lên 97,52%, với 9.693/9.939 bài đủ điều kiện ở v2. Số candidates thấp nhất giảm từ 7.239 xuống 7.150, và cặp AC Train cá nhân có rating giảm từ 1.006.828 xuống 821.190. Bốn ngưỡng dự thảo ở Validation đều đạt. Đã kiểm checksum các báo cáo nhỏ và cộng lại số đếm từ per-user; manifest có SHA-256 `30d97d1200ee72bcfe37da6c8a28ca14707aef0f8407c75a36825ddb8c6b0ae9`. G2 vẫn PENDING và chưa mở nhãn Test. [Báo cáo Validation](../../../../output/preparation/cf5000/cf5000-historical-v2-validation/report.md)

**Đã tiếp nhận view Train cf5000 v2.** `cf5000-historical-v2-train-asof` hoàn tất ở cutoff 01/12/2024 UTC. Catalog lịch sử 16/11/2024 có 9.939 bài, 246 bài thiếu rating. View giữ 2.171.281 sự kiện user–submission, gồm 2.015.472 sự kiện đủ điều kiện về loại hoạt động Train. Đã kiểm SHA-256 của recipe, normalized parent và temporal audit, cùng sự hiện diện của các tệp output. Manifest có SHA-256 `f8793d44bd0034876bfddf813055141d1023a7ec38bb0787f13a388b7596193d`. Chờ audit Validation 7 tháng; G2 còn PENDING.

**Khắc phục lỗi bộ nhớ khi dựng view cf5000 v2.** Lượt đầu dừng tại truy vấn nối và sắp xếp sự kiện, chạm giới hạn DuckDB 512 MB trước khi tạo output. Truy vấn nay lưu các cột cần thiết vào bảng tạm trên đĩa trước khi sắp xếp và dùng một thread. Kiểm thử bằng fixture tái hiện kế hoạch `HASH_JOIN` trong bước sắp xếp trước khi sửa; giữ nguyên recipe và cutoff. Lệnh `python -B -m pytest -q tests/data/test_temporal.py tests/data/test_merge.py tests/data/test_multi_source_freeze.py --tb=short` đạt 78 test. Chờ chạy lại trên dữ liệu thật.

**Đề xuất temporal Validation 7 tháng và Test 6 tháng cho bộ 5.000.** Người dùng yêu cầu kéo dài cả hai cửa sổ. [Protocol dự thảo](../../../../configs/preparation/cf5000/temporal-v2/protocol-draft.yaml) giữ mốc phân cách 01/07/2025 UTC, với Train trước 01/12/2024, Validation từ 01/12/2024 đến trước 01/07/2025, Test từ 01/07 đến trước 01/01/2026. Dùng lại normalized snapshot đã ghim và cùng cohort. Snapshot catalog 16/11/2024 là bản mới nhất trước cutoff Train mới. View 01/07 có cùng normalized parent và ranh giới quan sát sau ngày kết thúc Test. [Recipe view Train](../../../../configs/preparation/cf5000/temporal-v2/train-asof.yaml) và [recipe audit Validation](../../../../configs/preparation/cf5000/temporal-v2/validation.yaml) tạo output mới. Audit ban đầu giữ xử lý định danh của cf5000 hiện tại; việc đồng bộ replay acmsguru với cf1000 cần được kiểm chứng trước review G2. Dự thảo giữ `PENDING`; chờ dựng view và audit Validation dữ liệu thật trước khi xét G2. Test temporal chưa mở.

<a id="cf5000-source-reader"></a>

### Tiếp nhận merge và reader đa nguồn — 16/11/2026

Gói tiếp theo được giao sau khi người dùng báo reader thật trả đúng: tích hợp `read_normalized_sources` vào temporal và label reader; ghim toàn bộ provenance trước publication; fixture merged chứng minh future outcomes không vào cutoff/candidates và hai ground truth khác nhau; runner chuẩn bị Validation ghi theo user để giới hạn RAM; config riêng Train 01/05/2025, Validation đến 01/07/2025, observed boundary 16/11/2026. Chạy fixture/CLI-help và review trước bàn giao lệnh thật. Không chạy trên dữ liệu thật, không train, không cấp G2 hoặc mở Test.

Người dùng đã chạy merge hoàn tất; audit `cf5000-merge-audit-v1` complete/staged, 9 nguồn/5.000 users, 3.368.187 submission IDs, 7.275.888 observations, blockers rỗng. Manifest staging SHA-256 `c94d4a211774463fe3eeea014ca7254e687689c5b8eaa8729e9272ef5b242908`. Đã kiểm các JSON/report nhỏ theo checksum và đủ file Parquet; agent không quét/hash lại Parquet thật. Có 1.844 observations thiếu problem ID, 126 users có missing identity trước reference cutoff; không tự loại cohort. Gate vẫn PENDING.

Phạm vi được giao: bổ sung reader đa nguồn, chưa dựng temporal/labels. Kế hoạch thực hiện: fixture RED cho provenance đứt/thiếu nguồn → reader xác minh parent/output/raw/audit và coverage theo observation boundary → fixture chín nguồn + lỗi payload + recheck trước publication → CLI/hướng dẫn, review. Không sửa artifact cũ, không thay policy hoặc mở Test.

- Reader mới `src/pers/data/sources.py` hỗ trợ single-source và merged; giữ tất cả nguồn, checksum streaming, kiểm audit backlink, user completeness/cohort trùng, danh sách observed IDs hợp lệ; đối chiếu membership dựa trên audit gộp đã ghim. Không tải Parquet rows/nhãn vào Python.
- `complete` là hoàn tất phạm vi collector quan sát, không bảo đảm toàn lịch sử nền tảng. `observed_until` chỉ lấy request user.status thành công trước/đúng observation boundary, không bù coverage thiếu bằng request tương lai. Không dùng future labels để chọn cohort.
- API trả bảng và provenance pins, consumer cần `verify_unchanged()` trước publication. Reader chưa được nối vào temporal/label consumers cũ; đó là gói tiếp theo, không tuyên bố staging đã feature-ready.
- TDD: 8 tests RED vì module chưa tồn tại; sau hiện thực, 35 merge/reader tests pass; bổ sung fixture chín nguồn và lỗi raw response/archive sau review, **16 reader tests pass (29,49 giây)**. Review độc lập xác nhận đã sửa thiếu kiểm raw payload; không còn blocker trong scope reader.
- Regression cuối: `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/data/test_merge.py tests/data/test_datasets.py tests/core/test_paths.py -q` — **77 pass (62,13 giây)**. CLI `pers.data.sources --help` và `git diff --check` thành công.
- [Lệnh người dùng kiểm chứng reader trên dữ liệu thật](../../../../configs/preparation/cf5000/expansion-v1/README.md#cf5000-source-reader); sau bàn giao người dùng xác nhận “ok ra đúng r á”. Đây là xác nhận từ người dùng, agent không tự chạy checksum dữ liệu thật. G2 mới vẫn PENDING.

<a id="cf5000-temporal-validation"></a>

### Tích hợp temporal và chuẩn bị nhãn Validation — 16/11/2026

**Freeze thật đã tiếp nhận — 16/11/2026:** người dùng chạy xong `freeze-data`; `data/frozen/cf5000-historical-v1/manifest.json` complete/PASS, created_at `2026-11-16T14:47:27.968171+00:00`, SHA `627a04fa8a8c7fce4f47aaa5d987fdce0a257f4cec61b97f96e8caccf90fd9c2`. Agent kiểm manifest và sáu bản metadata đều khớp checksum, cohort 5.000, đủ chín normalized/raw parents; không hash lại raw/Parquet. Đã tạo [Validation run config riêng](../../../../configs/protocols/cf5000-historical-v1/validation-run.yaml) và chạy `.\.venv\Scripts\python.exe -B -m pers.cli check-run-inputs --config configs/protocols/cf5000-historical-v1/validation-run.yaml` thành công: context `c250ce61b33fc099de0de8a22eae17ed10a0a59c4a88b65a31d6fe572f5479b1`, users=5000, no models or labels loaded. Test seal vẫn `labels_loaded: false`; chưa train/evaluate bộ mới. Bước tiếp theo là chuẩn bị recipe Train/Validation riêng cho 5.000; không tự chuyển tham số đã chọn từ 1.000, G3/analysis plan còn mở. Các đoạn “chưa freeze” dưới đây ghi trạng thái tại thời điểm phê duyệt trước khi người dùng chạy.

**G2 bộ 5.000 được phê duyệt thực tế — 16/11/2026:** người dùng xác nhận **“ok mình duyệt”** sau gói review cuối, chấp thuận `cf5000-historical-v1`, cohort toàn bộ 5.000, cutoffs UTC 01/05–01/07–01/09/2025, ngưỡng 0,95 coverage/100 candidates mỗi user/200 user Solved/1.000 cặp Solved trên cửa sổ Validation đã trình bày, policy/giới hạn current-observation/catalog/history và phạm vi train AC/Solved chính/Attempted + Precision bổ sung. Không phải tự suy approval từ số liệu hoặc câu đồng ý chạy audit trước đó.

Đã tạo bản reviewed riêng tại `configs/protocols/cf5000-historical-v1/`: protocol **locked/PASS** SHA `ccbda4b8b22651f019f4d5aa8cd6ec99917fe889aba33bbd2937c71f7ec97116`, freeze-inputs SHA `c296b9440b94394410706a06529fad37fdfc810d4bc865785c7f3bd7e7cb1b62`. `artifacts/reviews/cf5000-g2-approval-v1/{gate-review.json,g2-review.json}` có reviewed_by=user, timestamp thật và đúng hai SHA; `approval-scope.json` lưu nguồn/phạm vi quyết định. Đã kiểm `ProtocolConfig.require_main_experiment_ready`, schema recipe và `_review` bindings, xác nhận recipe resolve đúng root và packet/base protocol giữ nguyên bytes. Đây chỉ là kiểm metadata, **chưa freeze thật**, chưa có frozen manifest/run-input-check của bộ 5.000; không train hoặc mở Test. [Lệnh freeze](../../../../configs/protocols/cf5000-historical-v1/README.md). Tham số/analysis plan/G3 còn mở; không tự chuyển cấu hình đã chọn của bộ 1.000 sang bộ mới.

**Tiếp nhận gói G2 candidate thật:** `artifacts/reviews/cf5000-g2-candidate-v1/manifest.json` complete, SHA `03de2d408245765f7b08bb6247e6a4490d8faaa574b16fe1fd89e18a4b679f82`. Đã tái dựng/đối chiếu toàn bộ 5.000 users; cả bốn điều kiện định lượng trong proposal đều true, Solved 1.312 users/24.602 cặp, Attempted 1.370 users/26.306 cặp, coverage 0,972289 và min candidates 7.239. Sáu output metadata của packet đều khớp checksum. Agent chỉ tiếp nhận metadata, không chạy lại replay/hash payload; `research_gate: REVIEW_REQUIRED`, `approval_records_created: false`, `test_labels_loaded: false`, chưa có approval records. Đề xuất review cuối dataset `cf5000-historical-v1`, giữ cutoffs 01/05–01/07–01/09/2025, cohort toàn bộ, policy/giới hạn current-observation proxy và ngưỡng đã trình bày cho phạm vi 5.000; chờ xác nhận G2 cụ thể trước promotion/freeze. Không sửa packet hoặc protocol 1.000 đã khóa.

**Gói freeze/guards đa nguồn được giao:** mở rộng freeze theo kind merged, kiểm đủ mọi parent/raw, cohort toàn bộ không lọc bằng nhãn, hai cutoff views và Validation JSON nén. Feature adapter tiếp tục không mở nhãn/normalized/Test views; evaluator mặc định Solved, Attempted chỉ opt-in. Fixture RED → adapter đọc/đối chiếu contract/count/parent/thresholds → fixture tamper/boundary/replay legacy → chuẩn bị công cụ đóng gói review pending với audit tái dựng candidates/nhãn từ input đã ghim → review/regression/lệnh thật. Giữ approval records bound SHA, không tự cấp G2; gói thật để người dùng chạy theo quy định lệnh nặng.

Đã triển khai nhánh merged trong `data.freeze`, adapter `evaluation.prepared` cho gzip candidates/Solved/Attempted, opt-in relevance ở `evaluation.run_inputs`, và đường đọc đa nguồn cho dual evaluator. `data.run_inputs` giữ nguyên feature-only contract/schema frozen; fixture chặn mở Validation, normalized/raw hoặc Test-cutoff files ở nhánh feature và chặn mở nhãn trước rankings. Freeze giữ cohort toàn bộ raw, đối chiếu ngưỡng bằng Solved, recheck inputs/source/lockfile trước publication. Root resolver nhận thêm packet YAML ngoài configs khi có cả AGENTS.md và pyproject.toml ở checkout root; standalone fixtures giữ fallback cũ.

`data.g2_candidate` + `g2-preparation.yaml` tái dựng toàn bộ candidates/Solved/Attempted và đối chiếu export, rồi tạo gói draft/REVIEW_REQUIRED riêng. Cohort lấy từ raw complete, không lấy user có nhãn; study policy kế thừa rules cũ và ghi rõ scope bổ sung. Đây là consistency replay dùng cùng domain functions, không phải independent implementation. Không copy approval hoặc sửa packet draft sau publication; promotion được kiểm chứng bằng bản sao reviewed trong fixture. Output thật chưa được tạo bởi agent. [Lệnh/hướng dẫn](../../../../configs/preparation/cf5000/expansion-v1/README.md#cf5000-g2-candidate).

TDD: fixture merged freeze RED tại kind single-source cũ, sau adapter/boundary/legacy fixes **57 tests pass**; gói mới 10 tests pass. Review chỉ ra source pin race và Validation parent binding, đã capture/recheck source/lockfile/inputs, thêm conflict-checking pin merge và parent checks. Root packet ngoài configs có fixture RED→GREEN. Regression cuối `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/data/test_multi_source_freeze.py tests/data/test_freeze.py tests/integration/test_validation_boundary.py tests/integration/test_dual_evaluation.py tests/integration/test_relative_paths.py tests/core/test_paths.py -q` — **89 pass (122,17 giây)**. Sau bổ sung environment/lockfile metadata cho packet, **12 tests gói merged freeze/review pass (34,80 giây)**; thêm kiểm dual evaluator gzip/all-parent pins **1 pass (4,94 giây)**. Review độc lập xác nhận các finding đã xử lý, không còn blocker trong scope. CLI help/diff check thành công; bảy metadata refs của config thật khớp checksum, không chạy hash payload/Parquet, replay hoặc freeze thật.

**Tiếp nhận view cutoff 01/07 thật:** `data/processed/p06-cf5000-test-cutoff-asof-v1/manifest.json` complete, SHA `937681c2df8a63cd09a83607b3d2c097fed04f28b1f3135a0ab8ed990d5b0a65`, cùng parent merged SHA `c94d4a211774463fe3eeea014ca7254e687689c5b8eaa8729e9272ef5b242908`, đủ 9 nguồn normalized/raw và boundary 16/11/2026. Catalog historical 20/06/2025 có 10.480 bài (267 thiếu rating); giữ 2.781.614 user–submission events trước cutoff, không phải số cặp AC. Agent kiểm manifest/audit nhỏ và đủ file output, không quét Parquet; audit khớp checksum. Đây là features tại cutoff 01/07, không phải nhãn hoặc metrics Test. Hai views đã đủ; phần freeze/input guards đa nguồn, audit độc lập và gói review/khóa riêng vẫn còn trước G2 mới.

**Tiếp nhận Validation thật và review sơ bộ G2:** manifest `p06-cf5000-validation-v1` complete SHA `719bc2233fe7b629cabe1dcf58024fe385274fedc1d19f99b6b1591d9ffb28c8`, 9 nguồn/5.000 users. Solved 1.312 users/24.602 cặp, Attempted 1.370 users/26.306 cặp; 58 users chỉ Attempted. Cohort không loại user không nhãn; min candidates 7.239, coverage 10.105/10.393. Thống kê Train AC cá nhân có rating: 4.946 users, 8.139 bài, 1.006.828 cặp distinct. Report/summary/per-user khớp checksum; agent không quét Parquet hoặc 15.000 JSON nén thật. Người dùng đồng ý tiếp tục review; [gói review sơ bộ](../../../../artifacts/reviews/cf5000-g2-preparation-v1/review.md) ghi ngưỡng tham chiếu/phạm vi, giới hạn và phần thiếu. G2 vẫn REVIEW_REQUIRED/PENDING: chưa có view cutoff 01/07, freeze/input guards chưa hỗ trợ format mới, thiếu audit độc lập/gói khóa và review cuối. Config view cutoff chỉ chứa features trước 01/07, không mở nhãn Test.

**Follow-up lỗi catalog khi chạy thật:** người dùng chạy Train as-of gặp `missing or duplicate historical problem ID`, chưa tạo thư mục output. Agent chỉ đọc manifest nhỏ: cả chín nguồn cùng ghim snapshot historical; chưa quét Parquet để kết luận chính xác dòng lỗi thật. Đã tái hiện cùng lỗi bằng fixture có hai dòng cùng ID/snapshot/nội dung nhưng khác `source_reference` sau exact union. Sửa giới hạn ở consumer merged: collapse chỉ khi mọi trường schema ngoài `source_reference` bằng nhau, chọn reference đại diện theo thứ tự xác định; metadata hoặc timestamp/digest khác vẫn fail, ID thiếu vẫn fail riêng. Không sửa nguồn/staging, không thay cutoff/catalog policy. Audit ghi `collapsed_equivalent_historical_rows`, toàn bộ parent pins giữ nguyên. TDD 3 RED/1 GREEN trước sửa; sau sửa **64 merge/temporal tests pass (46,30 giây)**, thêm xác nhận catalog một dòng và provenance đại diện **4 E2E pass (6,38 giây)**. Review độc lập không còn blocker; vẫn cần người dùng chạy lại để xác định tình trạng thực tế. Nếu khác metadata sẽ báo ID và tên trường xung đột, không tự hòa giải.

- Đã nối merged reader vào `data.temporal` và `evaluation.labels`, giữ checksums/provenance cả chín nguồn. Manifest as-of ghi inputs/parent/raw; label context kiểm lại inputs sau xử lý. Legacy single-source temporal vẫn giữ giao diện/validation hiện có để tái lập fixture cũ; không sửa artifact đã công bố.
- Thêm `data.validation_preparation`: stream candidates và hai ground truth theo user ra JSON nén, report/summary riêng Solved/Attempted; báo candidate/catalog coverage, dữ liệu AC cá nhân có rating trước cutoff, sensitivity, số user/cặp nhãn. Đây là audit cho G2, không model metrics hoặc training data đã freeze.
- Candidate builder tiếp tục chỉ nhận cutoff views; lịch sử tương lai ở nhánh label-only. Chuyển aggregate candidate history sang DuckDB trên đĩa, checksum Parquet streaming để tránh giữ toàn bộ cohort hoặc file Parquet trong RAM Python.
- Fixture RED vì thiếu runner → GREEN: cùng candidates cho hai users, một AC Practice và một WA Practice trong Validation cho Solved 1 user/1 pair, Attempted 2 users/2 pairs; Train AC trước cutoff bằng 0. Thêm kiểm raw bị sửa không có completed manifest và không ghi đè run cũ; semantic calendar conflicts vẫn fail.
- Review phát hiện race ghim config sau đọc và collection phân trang vượt observation boundary: đã ghim trước load, recheck, thêm test mutation; consumers từ chối dùng final-complete khi request thành công cuối vượt boundary hoặc thiếu request. Cùng thời điểm calendar chỉ khác provenance path nhưng feature giống nhau được chọn đại diện xác định; nội dung khác nhau không tự hòa giải.
- Config/lệnh tại [hướng dẫn Train/Validation](../../../../configs/preparation/cf5000/expansion-v1/README.md#cf5000-temporal-validation). Chưa chạy pipeline thật hoặc có report mới trên 5.000; không suy G2 PASS, không mở Test.
- Kiểm chứng cuối: `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/data/test_merge.py tests/data/test_temporal.py tests/integration/test_candidates_labels.py tests/evaluation/test_relevance.py tests/integration/test_dual_evaluation.py tests/integration/test_relative_paths.py -q` — **120 pass (104,10 giây)**. Sau review bổ sung guard manifest thay đổi giữa initial read và verified read, test riêng `-k manifest_change_between` **1 pass (4,09 giây)**. CLI prepare/validation-preparation `--help` và `git diff --check` thành công. Không chạy dữ liệu thật.

- Phiên bản bộ kế hoạch: **0.12**; cập nhật tiến độ 09/11/2026.
- **Trạng thái:** Hoàn thành P06 cho bộ 1.000. Người dùng duyệt G2 ngày 09/11/2026, Gate PASS; protocol chính locked, dataset freeze `cf1000-historical-v1`, `check-run-inputs` thành công. Phạm vi G2 này không bao gồm thu thêm hoặc mở Test. Gói raw mở rộng được người dùng giao riêng 14/11/2026 ở dưới; chưa thay dataset chính hoặc làm dataset mới đạt Gate. Chi tiết bộ cũ tại [G2](#g2-approved).
- **Cơ sở:** [PRD](../../../PRD.md), [Architecture](../../../ARCHITECTURE.md), [References](../../../REFERENCES.md). Đọc cùng [AGENTS.md](../../../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## 1. Mục tiêu và điều kiện bắt đầu

### Mở rộng bổ sung lên mục tiêu 5.000 user — người dùng duyệt phạm vi 14/11/2026

Đây là gói thu bổ sung độc lập: tối đa 4.000 handle mới, chia 8 batch tối đa 500; không thay `cf1000-historical-v1`, G2 hiện tại, nguồn grid đang chạy hoặc nhãn Test. Dữ liệu bổ sung chưa có Gate PASS; normalize/audit/review G2 cho snapshot mới là bước sau thu, không gộp tự động.

Kế hoạch triển khai trong `pers.data.expansion`: chọn mẫu offline từ raw `contest.ratingChanges` contest 2000 và `contest.list` đã lưu của bộ 1.000, kiểm tra contest/rating-update trước cutoff 01/05/2025, loại known handles không phân biệt hoa/thường; seed 42 và chia cohort một lần. Không chọn theo rating hiện tại, nhãn Validation/Test hoặc kết quả model. Có thiên lệch cohort rated-contest/current visibility và giới hạn alias/đổi handle cần audit riêng.

Ngân sách vận hành cấu hình riêng: 2,1 giây/request ([API chính thức](https://codeforces.com/apiHelp) kiểm tra 14/11/2026: tối đa 1 request/2 giây), tối đa 4.000 request và 10.800 giây elapsed được ghi nhận/batch; không quá 8 batch, không chạy song song hoặc tự renew budget. Hai full scans ID ổn định vẫn bắt buộc để đánh dấu user complete. Batch giữ trạng thái partial và lỗi từng user nếu chưa đầy đủ; cho phép thu tiếp user khác khi còn budget. Chưa gọi API trong gói chuẩn bị.

- [x] Fixture RED→GREEN: loại trùng/chia batch/cutoff, integrity raw, giới hạn 500 riêng với legacy vẫn 300; thu lỗi từng user và elapsed/request budget không reset khi resume.
- [x] Config/script độc lập, private plan tại `data/collection-plans/`, raw tại `data/raw/cf5000-expansion-v1/`, khóa một network collector; không sửa các source/config/data mà grid BPR ghim.
- [x] Kiểm chứng collector cũ/mới, ghi nguồn API và chuẩn bị lệnh offline-plan/thu batch theo `.claude/rules/heavy-commands.md`, tại [config index](../../../../configs/README.md#cf5000-expansion).
- [x] Người dùng chạy plan và thu các batch; tiếp nhận ngày 15/11/2026: 8/8 batch complete, 4.000 handle mới, không partial/chưa xử lý trong queue summary cuối. Cộng bộ cũ là 5.000 handle raw; chưa kết luận chất lượng hoặc tích hợp dữ liệu mở rộng.

**Tiếp nhận crawl và tổ chức thư mục — 15/11/2026:** checkpoint cả tám batch có 500 user complete; [queue summary cuối](../../../../data/raw/cf5000-expansion-v1/queue-summary-f2b4257d105d418c916a7f9637b14efc.json) ghi complete lúc 06:13:37 UTC (13:13 giờ Việt Nam), không error, không còn user partial/chưa xử lý. Lỗi interrupted cũ ở batch 6 được giữ như lịch sử resume. Đây là kiểm tra metadata/checkpoint/log, chưa quét responses để audit nội dung. Hướng dẫn vận hành được tách sang [configs/collection](../../../../configs/collection/README.md); raw, plan, checkpoint và manifests giữ nguyên đường dẫn/bytes. Bước normalize/audit/G2 cho bộ mở rộng còn mở.

**Điều phối qua đêm — lịch sử triển khai 15/11/2026:** từng thêm `pers.data.expansion_queue`, chỉ điều phối 8 batch đã có, không sửa `ingestion.py`/`expansion.py` hoặc descriptor/plan đang dùng khi batch 1 chạy. Chờ collector hiện tại, kiểm manifest/cùng plan rồi bỏ qua batch đã thử; mỗi batch mới gọi `collect_batch(..., resume=False)` một lần. Partial được ghi rồi đi tiếp khi có user complete; không auto-resume/renew budget hoặc thay cohort. Lỗi source/config, mất checkpoint, batch không có user complete, stale lock quá budget+600 giây hoặc Ctrl+C thì dừng. Có queue lock, log JSON lines và summary UUID tại raw namespace; vẫn raw/G2 mới chưa review. Sau crawl hoàn tất, người dùng yêu cầu gỡ module và test riêng; [trạng thái ngừng sử dụng](../../../../configs/README.md#cf5000-queue). Bản source đúng SHA-256 `6f77d63b…` giữ tại `artifacts/archive/expansion-queue-v1.py`; log, raw và summary không đổi. Các số test queue bên dưới là bằng chứng tại thời điểm triển khai, không phải suite hiện hành.

Kiểm chứng queue: fixture RED→GREEN cho chờ batch hiện tại, skip complete, partial không resume, stale lock, interrupted, hai queue và báo cáo dữ liệu chưa công bố. Integration dùng collector thật với MockTransport giữ nguyên manifest batch 1 và chỉ gọi batch 2. Review phát hiện thư mục cũ thiếu checkpoint có thể bị coi là batch mới; đã tái hiện lỗi, thêm guard dừng trước collector, fixture GREEN và review lại **9 tests pass**. Regression cuối `test_expansion_queue.py`, `test_expansion.py`, `test_ingestion.py`, `test_nested_configs.py`, `test_environment_cli.py`, `test_validation_boundary.py`: **78 pass** trong 32,25 giây. Không gọi queue/API thật trong kiểm chứng; config/plan/cohort và hai source collector đang ghim được giữ nguyên.

**Bằng chứng chuẩn bị:** partition fixture RED→GREEN, sau đó test raw integrity/cutoff, partial-user continuation, resume-budget và legacy cap. Review phát hiện race checkpoint xuất hiện trước khi lấy global lock và mô tả elapsed chưa đúng; đã tái hiện hai fixture thất bại, sửa kiểm tra resume bên trong lock và ghi cumulative elapsed trong manifest, cả hai GREEN. Review kiểm tra lại không còn findings đã nêu; expansion + legacy **44 tests pass**. Regression cuối `.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/data/test_expansion.py tests/data/test_ingestion.py tests/data/test_nested_configs.py tests/integration/test_environment_cli.py tests/integration/test_validation_boundary.py`: **68 pass** trong 30,07 giây, hoàn toàn fixture/MockTransport. `--help`, `git diff --check` và `check-run-inputs` pass; context cũ `ef434367…`/1.000 users. Đã kiểm tra cả 9 source hashes trong run-plan grid BPR vẫn nguyên; sửa collector chỉ thêm adapter hooks ngoài những file grid ghim. Config thực giữ CRLF và pin raw manifest nguồn; chưa chạy plan thật, chưa giải nén/quét responses thực hoặc gọi API thu mới. Các thư mục plan/raw mới chưa được tạo. Trần config 3 giờ/4.000 request mỗi batch là giới hạn vận hành cần đọc trước khi chạy; không tuyên bố user đã hoàn tất thu hoặc Gate mới PASS.

**Mục tiêu:** Đóng băng dữ liệu/protocol đủ tin cậy cho so sánh mô hình, đồng thời giữ Test ngoài quá trình chọn thiết kế.

**Điều kiện bắt đầu:** G1 đã review tính khả thi và cho phép kế hoạch thu thập tiếp với quy mô/nguồn evidence có cơ sở từ pilot. Nếu Gate chưa PASS, chỉ thực hiện phần thu thập bổ sung/audit để kiểm chứng trong phạm vi được duyệt; chưa khóa dataset/protocol như đã đạt Gate và chưa chạy thực nghiệm chính.

**Công việc:** P06. Chi tiết và đầu ra từng gói ở dưới.

<a id="cf5000-normalization"></a>

### Chuẩn bị xử lý raw mở rộng — 15/11/2026

Người dùng giao xử lý bộ raw sau khi thu hoàn tất. Bước đầu dùng normalizer hiện có, một manifest mỗi lần: thêm tám recipes tại `configs/preparation/cf5000/expansion-v1/b01.yaml`–`b08.yaml`, trỏ manifest complete theo queue summary cuối và output IDs riêng `p06-cf5000-bXX-normalized-v1`. Metadata snapshots/evidence policy/reference cutoff giữ đúng recipe normalize bộ cũ; dùng lại snapshot 1.000 user đã có, không sửa frozen bundle hoặc tạo nhãn Test.

Kiểm chứng: thêm integration fixture collector expansion qua MockTransport → normalizer hiện có → Parquet/manifest complete, đủ hai user fixture và raw manifest không đổi. Test ban đầu dùng sai thuộc tính của `SnapshotManifest`; sửa test đọc output theo `snapshot_id`, không đổi production code. `python -B -m pytest -p no:cacheprovider -q tests/data/test_expansion.py tests/data/test_datasets.py tests/data/test_nested_configs.py tests/integration/test_environment_cli.py --tb=short`: **40 pass, 9,97 giây**. CLI `prepare --help` xác nhận command có thật. Chưa chạy normalize/gộp/audit trên raw thật; người dùng chạy [lệnh, output và giới hạn](../../../../configs/preparation/cf5000/expansion-v1/README.md) theo quy định lệnh nặng. Sau kết quả mới tiếp nhận chất lượng và chuẩn bị audit/gộp; G2 bộ mở rộng vẫn chưa được duyệt.

**Tiếp nhận kết quả chuẩn hóa 15/11/2026:** người dùng đã chạy đủ tám batch; manifest complete công bố lần lượt 22:00–22:13 giờ Việt Nam, snapshot IDs `p06-cf5000-b01-normalized-v1`–`p06-cf5000-b08-normalized-v1`, code revision `4debd3a`. Mỗi batch có 500 user và đủ sáu Parquet, quality và manifest. Gate của snapshots mới vẫn `PENDING`; không sửa bộ G2 cũ.

| Batch | Users | ID submission duy nhất trong batch | Observations | Observations thiếu problem ID | Unsuccessful requests |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 500 | 358.802 | 773.404 | 132 | 0 |
| 2 | 500 | 289.956 | 622.304 | 88 | 0 |
| 3 | 500 | 299.885 | 645.058 | 38 | 0 |
| 4 | 500 | 336.464 | 725.628 | 422 | 0 |
| 5 | 500 | 309.748 | 666.196 | 114 | 0 |
| 6 | 500 | 372.137 | 805.671 | 296 | 2 |
| 7 | 500 | 393.091 | 850.082 | 140 | 0 |
| 8 | 500 | 326.676 | 704.162 | 156 | 2 |
| Tổng các batch | 4.000 | 2.686.759 | 5.792.505 | 1.386 | 4 |

Tổng cột ID là **cộng các số đếm trong từng batch**, chưa phải unique toàn bộ 5.000 handle; không cộng với 685.948 ID bộ cũ để khẳng định số distinct sau gộp. Observations giữ các lượt quan sát/version từ raw, không phải số submissions độc lập hoặc cặp tương tác train. 1.386 observations thiếu problem ID không tương ứng 1.386 user/bài riêng biệt; chưa xác định tác động tại cutoff. Bốn unsuccessful requests là lịch sử thu được giữ lại trong hai batch complete, không suy thành bốn user thiếu dữ liệu.

Kiểm chứng tiếp nhận chỉ đọc metadata nhỏ: tám `contract.config_hash` khớp recipe YAML, policy khớp, raw manifest IDs khớp batch công bố, SHA-256 quality khớp manifest và đủ file outputs. Tổng output mới 1.324.932.651 bytes (~1,23 GiB). **Chưa quét/checksum lại nội dung Parquet**, chưa audit trùng danh tính/submission giữa chín nguồn, chưa dựng temporal views/nhãn cho bộ mở rộng. Tiếp theo cần chuẩn bị audit/gộp có provenance và giữ xử lý bảo thủ missing problem identity; không xóa observations thiếu trường hoặc cấp normalized history trực tiếp cho trainer. Không đọc Test hoặc kết luận G2 mới PASS.

<a id="cf5000-merge-audit"></a>

### Audit và gộp chín snapshot — phạm vi được giao

Mục tiêu: gộp observation của bộ 1.000 cũ và tám batch mới vào namespace riêng, giữ nguồn/checksum và phiên bản. Giữ nguyên `_user(handle)` cùng policy hiện có; chỉ gỡ dòng trùng hoàn toàn, không chọn một verdict thay toàn bộ lịch sử, không suy alias/đổi tên hoặc tự loại cohort. Input hashes phải khớp, schema/policy/metadata phải tương thích. Không xây nhãn Test hoặc chạy mô hình.

Các bước triển khai tại `src/pers/data/merge.py`, tests `tests/data/test_merge.py`, recipe `configs/preparation/cf5000/expansion-v1/merge.yaml`:

- [x] Fixture RED: nguồn đúng/sai checksum, raw completeness guard, duplicate/casefold identity, version/observation link/immutable submission identity conflicts, repeated verdict versions và team overlap hợp lệ, unknown problem identity, output bất biến.
- [x] Hiện thực reader xác minh normalized manifests/outputs/raw manifests; union/deduplicate bằng DuckDB có spill; audit identity, overlap, missing/attribution và event identity. Conflict nghiêm trọng → audit báo blocked, không công bố dataset gộp; không tự sửa dữ liệu để qua audit.
- [x] Chuẩn bị xuất `output/preparation/cf5000/cf5000-merge-audit-v1/{report.md,summary.json,per_user.json,manifest.json}`; nếu không có blocker thì thêm sáu Parquet và manifest staging tại `data/processed/p06-cf5000-merged-v1/`. Kiểu artifact riêng `merged_normalized_observations_not_as_of` để consumer một nguồn cũ không hiểu nhầm provenance; chưa dùng trực tiếp làm feature hoặc dataset G2.
- [x] Kiểm chứng fixture/CLI/config/diff, review và chuẩn bị lệnh nặng để người dùng chạy. Sau output thật mới tiếp nhận audit và nối provenance đa nguồn vào temporal adapter/review G2. Không tự đổi consumer/manifest/frozen dataset cũ trong bước này.
- [ ] Người dùng chạy audit/gộp thật và tiếp nhận các số distinct/conflicts/coverage. Chưa có output gộp hoặc Gate mới.

**Bằng chứng triển khai:** 14 fixtures RED vì module chưa hiện thực → GREEN. Review phát hiện cần kiểm pin manifest trước xử lý và membership lịch sử theo từng nguồn/user; tái hiện fixture RED cho pin sai vẫn vào union, tráo user và mất lịch sử. Bổ sung source views và SQL EXCEPT hai chiều với `raw.users[*].observed_ids` được stream ra JSONL; giữ nguyên version observations và team sharing. Bổ sung guard không ghi output trong source đã công bố, audit publication failure không tạo marker dataset, và fixture Windows phát hiện hash precompute lệch do newline → metadata ghi UTF-8 bytes canonical. 21 merge fixtures pass; regression merge + datasets + temporal + nested configs + candidates/labels: **83 pass, 66,21 giây**. Follow-up review không còn blocker; chỉ fixture tổng hợp, không quét Parquet/raw thật. Recipe có 9 normalized-manifest refs được ghim, cohort kỳ vọng 1.000+8×500; source collector/consumer đã công bố giữ nguyên. [Lệnh và giới hạn](../../../../configs/preparation/cf5000/expansion-v1/README.md#cf5000-merge).

**Tổ chức raw bàn giao — yêu cầu người dùng 15/11/2026:** đã chuyển nguyên `data/external/cf1000-handoff-v1/` sang `data/raw/cf1000-handoff-v1/`, giữ junction ở vị trí cũ để bảo toàn tham chiếu/checksum đã công bố. Kiểm kê trước–sau khớp 5.153 file / 92.061.807 bytes; xác nhận không có pipeline Python đang đọc dữ liệu trước khi chuyển. `check-run-inputs --config configs/protocols/cf1000-historical-v1/validation-run.yaml` vẫn trả context `ef434367f80d6dfae8247a7123e7bc85801876249c2e36b7a228e4314a6cb3f8`, 1.000 user, không đọc nhãn hoặc chạy mô hình. Đây là kiểm tra metadata và compatibility, không quét/checksum lại toàn bộ raw. Người dùng sau đó xác nhận bỏ luôn ZIP và các export lịch sử: đã xóa 304.961.798 bytes (~290,83 MiB), gỡ thư mục archives trống; không giữ bản sao bảy Parquet export trong ZIP. Raw và snapshots hiện hành giữ nguyên, check-run-inputs sau xóa vẫn pass; các manifests lịch sử giữ nguyên nội dung và không còn cam kết khôi phục ZIP/export đã bỏ. Không sửa recipe/manifest đã khóa để đổi đường dẫn raw.

**Gỡ hẳn `external/` theo yêu cầu tiếp theo:** thêm mapping riêng `configs/path-relocations.json` và phân giải đường dẫn trong `core.paths`/`datasets._path`; giữ nguyên config/manifest dữ liệu đã ghim. Mapping chỉ nhận prefix dữ liệu tương đối an toàn, target trong workspace, không chồng lấn/chaining; đường dẫn đang tồn tại hoặc ngoài checkout giữ semantics cũ và mọi checksum guard vẫn được áp dụng. Registry được ghim trong provenance của normalized snapshot, merge và dual evaluation mới. Collector `ingestion.py`/`expansion.py` cùng private plan cũ không sửa.

Fixture RED xác nhận legacy raw path chưa được ánh xạ và registry không an toàn chưa bị chặn → GREEN; integration dựng normalized/as-of/labels trước di chuyển rồi đọc nhãn sau di chuyển không dùng junction cho kết quả giữ nguyên. Review phát hiện chain qua target là ancestor của source khác; tái hiện RED, sửa kiểm tra chồng lấn hai chiều và thêm idempotence fixture. Nhóm paths/datasets/relative-paths cuối **43 pass, 8,59 giây**; trước đó nhóm paths/relative-paths/Validation boundary/merge/dual evaluation **77 pass, 105,32 giây**. Đã gỡ junction bằng `.NET Directory.Delete` không đệ quy sau xác minh target đúng raw hiện hành, rồi gỡ parent rỗng; `data/external/` không còn, raw vẫn 5.153 file / 92.061.807 bytes. `check-run-inputs` sau xóa pass, context `ef434367…`/1.000 user, không đọc nhãn Test hoặc chạy model. Các source hashes lịch sử giữ trong manifest là phiên bản code cũ; không sửa chúng để giả vờ resolver mới chưa thay đổi. Khi tái lập bằng source cũ cần layout tại thời điểm đó trong workspace riêng.

**Sửa OOM từ lần chạy thật:** người dùng báo 9/9 nguồn đã verified, union `user_aliases` 25.474 dòng rồi `SELECT DISTINCT *` trên bảng lớn bị `OutOfMemoryException` tại ~488 MiB. Chưa có hai thư mục output cuối nên không xóa/gia hạn hoặc ghi đè dữ liệu khi retry. Runtime xác minh DuckDB **1.5.6**. Tái hiện bằng 120.000 dòng synthetic có VARCHAR rộng và LIST ở cap 64 MB: global DISTINCT vẫn OOM dù 1 thread/insertion-order=false. Bản mới đọc mỗi bảng một lượt ra 32 hash buckets trên đĩa, DISTINCT đầy đủ từng bucket rồi INSERT, chỉ dùng hash để chia I/O; null/list-order và hash collisions không thay equality. Bộ đệm writer giảm qua row group 2.048 và flush 32.768; 1 thread, cap 512 MB giữ nguyên. Hai EXCEPT lịch sử chạy tuần tự để giảm blocking operators cùng lúc; resource profile ghi trong manifests mới.

Hai regression fixtures ban đầu RED vì chưa có helper → GREEN: fixture rộng/list 120.000 dòng hoàn tất ở 64 MB; fixture ép một bucket xác nhận full-row equality/null/list-order giữ nguyên, không dedup bằng hash. Regression merge/datasets/temporal/nested configs/candidates-labels **85 pass, 72,78 giây**; sau tách EXCEPT kiểm lại **23 merge tests pass, 28,47 giây**. Read-only review không còn blocker nhưng lưu ý fixed bucket count không chứng minh mọi truy vấn audit hoặc dữ liệu thật vừa RAM. CLI/config/diff và output-absence đã kiểm tra, chưa chạy lại merge trên dữ liệu thật bởi agent. [Lệnh chạy lại, disk/runtime và tài liệu DuckDB 1.5](../../../../configs/preparation/cf5000/expansion-v1/README.md#cf5000-merge). Chưa có snapshot gộp/G2 mới hoặc nhãn Test.

## 2. Các gói việc

<a id="p06-checklist"></a>

### P06 — Dataset chính, khóa protocol và bảo vệ Test

**Thời điểm/phụ thuộc:** Phase 3, mục tiêu tuần 2 và điều chỉnh theo G1; phần thu thập tiếp cần kế hoạch được G1 review. Chỉ hoàn tất khóa dataset/protocol và sang thực nghiệm chính sau khi điều kiện Gate được đáp ứng và G2 review đầy đủ.

**Files:** `data/freeze.py`, CLI và `tests/data/test_freeze.py`; tiếp tục hoàn thiện `data/ingestion.py`, `data/datasets.py`, `data/temporal.py`, `evaluation/pilot.py` và `tests/evaluation/test_pilot.py` cho các phần P06 còn lại. `configs/protocols/cf1000-historical-v1/protocol.yaml`; subcommand `freeze-data`.

**Giao diện:** `freeze_protocol(snapshot: SnapshotManifest, config_path: Path, gate: GateDecision, *, inputs_path: Path | None = None) -> SnapshotManifest`. `config_path` là protocol, `inputs_path` là recipe ghim nguồn; khi protocol đủ điều kiện thì recipe là bắt buộc. Manifest tham chiếu split IDs, policy versions, evidence/gate review và phạm vi nhãn được niêm phong.

Consumer API: `load_validation_features(config_path) -> ValidationFeatures`; `require_main_run_ready(config_path) -> None`; `execute_validation(config_path, train_and_score, evaluator)` tiêu thụ hết iterable ranking trước khi gọi `load_validation_labels` và evaluator. Đây là hợp đồng input, không triển khai thêm mô hình hoặc hệ phân quyền filesystem.

- [x] Triển khai riêng **bước 1 — freeze-data** và kiểm chứng bằng fixtures; có kiểm tra review/nguồn và công bố bất biến. Không đồng nghĩa đã freeze dataset thật, hoàn tất các guards của bước 2 hoặc G2.
- [x] Triển khai **bước 2 — consumer guards** và runner kiểm chứng bằng callbacks tổng hợp; hai tests bắt buộc `test_unreviewed_gate_blocks_main_run`, `test_validation_inputs_exclude_test_label_paths` đã có. P07/P08 phải gắn consumer thật vào API này trước main experiment; chưa chạy hoặc hiện thực models trong P06.

- [x] Quyết định quy mô chính từ tốc độ/request/RAM và độ đầy đủ đã đo; lấy mẫu reproducible, thu bổ sung/mở rộng theo kế hoạch được G1 review. Mốc 1.000–3.000 user là mục tiêu có điều kiện, không là dữ liệu sẵn có, quota bắt buộc hoặc ngưỡng áp lên pilot 50–100 user.
- [x] Khóa nguồn dữ liệu, scope catalog, mapping participant/team, verdict/rejudge/alias policy, quy tắc loại, cohort theo lịch sử trước cutoff và các mốc `t_train < t_test < t_end`. Ghi thiên lệch chọn mẫu/mất mẫu và review G2 trước main experiment.
- [x] Dùng các cửa sổ phát triển thuộc Train/Validation cho EDA/tuning/gate. Phần sẽ là Test không được dùng để chọn cutoff/cohort/ngưỡng; nếu dữ liệu phát triển đã được dùng để quyết định, không gọi phần đó là Test giữ lại. Ngày 05/11 đã audit **toàn bộ 1.000 users** trong cửa sổ 01/01–01/07/2025: G2 phải giữ Test ngoài cửa sổ đã xem hoặc loại users đã audit khỏi Test tương ứng; không chỉ áp dụng cho 10/50 users pilot. Không chọn ranh giới từ lượng nhãn đã thấy. Ranh giới này đã được người dùng duyệt và khóa tại G2 ngày 09/11/2026.
- [x] Tách đầu vào qua `ValidationFeatures` chỉ chứa as-of/cohort/version, adapter evaluator riêng và config Validation strict không có Test labels; Test stage bị chặn tới G3/P10. Feature loader không mở artifacts nhãn Validation, Test-cutoff view hoặc normalized history; CLI không log nhãn/metric. Kiểm tra catalog/metadata không cho phép dùng tương tác tương lai chọn cấu hình. Việc tích hợp models/service thật vẫn thuộc P07/P08/P11.
- [x] Chạy lại audit/coverage/gate trên snapshot chính theo policy/ngưỡng đã duyệt, không suy PASS từ pilot sang mọi dữ liệu mới. Kiểm tra quy mô nhãn trên cửa sổ phát triển; audit nhãn Test theo quy tắc cố định chỉ thực hiện sau khóa cấu hình ở P10, không dùng nó điều chỉnh gate/protocol.
- [x] Freeze dataset thật bằng `python -m pers.cli freeze-data --config configs/protocols/cf1000-historical-v1/protocol.yaml --inputs configs/protocols/cf1000-historical-v1/freeze-inputs.yaml` sau phê duyệt G2 và kiểm tra `check-run-inputs`. Các tests P02–P05/consumer guards đã được chạy bằng fixtures; G2 đã duyệt và bản freeze thật đã công bố ngày 09/11/2026. Không suy G2 PASS từ tests hoặc bước chuẩn bị.

**Đầu ra/G2 — Main Dataset/Protocol Review:** review snapshot/split/cohort/cutoffs/policy, lượng mẫu/nhãn hợp lệ và audit/coverage của dataset chính theo các ngưỡng có phạm vi đã duyệt. Chỉ công bố snapshot/split/policy đã khóa và phê duyệt thực nghiệm chính khi điều kiện Feasibility Gate được đáp ứng, trạng thái PASS có bằng chứng và review đầy đủ. Nếu chưa đạt, tiếp tục thu thập/kiểm chứng trong phạm vi được duyệt hoặc đề xuất để review; không âm thầm đổi mốc, hạ ngưỡng hay bỏ user dựa trên Test.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 3:** G2 xác nhận dataset/protocol và Feasibility Gate PASS trên bằng chứng/phạm vi được duyệt trước thực nghiệm chính; quyết định cho phép thu thêm ở G1 không thay điều kiện này. Train/Validation truy cập đúng input, nhãn Test được tách và chưa dùng chọn protocol.

**Nếu chưa đạt:** Audit dữ liệu mở rộng không đạt thì quay lại kiểm chứng phần dữ liệu/policy bị ảnh hưởng. Nếu cần đổi phạm vi/cửa sổ/protocol, đề xuất review; không lấy PASS pilot thay cho kiểm tra dataset chính. Trước khi kéo dài thu thập hoặc cam kết lịch Baselines từ tuần 3, áp dụng review tại [quy trình Gate](../../../PLAN.md#gate-recovery); chưa đạt Gate/G2 thì Phase 4 chưa được chạy thực nghiệm chính.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `configs/archive/smoke/pilot.yaml`, `configs/protocols/cf1000-historical-v1/protocol.yaml`, `configs/templates/profiles.yaml`, `configs/templates/experiments.yaml` | Sampling, evidence policy/cutoffs/gate, estimator và ngân sách thực nghiệm | P01–P09; giá trị nghiên cứu chỉ khóa sau pilot/Validation |
| `src/pers/data/datasets.py`, `src/pers/data/temporal.py`, `tests/data/test_temporal.py` | Raw → versioned snapshot → views as-of và temporal audit | P03/P06 |
| `src/pers/evaluation/pilot.py`, `tests/evaluation/test_pilot.py` | EDA, coverage và kiểm tra gate theo cấu hình đã review | P05/P06 |
| `src/pers/data/freeze.py`, `tests/data/test_freeze.py`, `configs/templates/freeze_data.yaml` | Khóa metadata/tham chiếu dataset/protocol sau review, kiểm tra integrity và công bố manifest cuối | P06 bước 1 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../../../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../../../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

**Bàn giao hiện tại 09/11:** G2 đã được người dùng phê duyệt, Gate PASS; `configs/protocols/cf1000-historical-v1/protocol.yaml` khóa version `cf1000-historical-v1`, dataset thật freeze cùng ID. Raw/metadata/views/Validation giữ nguyên và được kiểm lại integrity khi freeze; consumer inputs đã kiểm chứng. Không có Test labels/models/crawl mới. Xem [bản ghi khóa G2](#g2-approved).

<a id="post-handoff-paths"></a>

**Bảo trì sau bàn giao — 10/11/2026.** Người tiếp nhận nhận gói `pers-g2-d98ce36-v1` (SHA-256 ZIP khớp file `.sha256`; `verify_handoff.py` PASS 7.340 files) và chép `data/`, `artifacts/runs/`, `artifacts/reviews/` vào checkout ở thư mục khác máy công bố. Code tại `d98ce36` chặn `check-run-inputs` với lỗi `live protocol path does not match reviewed freeze` vì frozen manifest và publication Validation ghi đường dẫn tuyệt đối `C:\Users\callm\CODE\...`. Theo yêu cầu người dùng, đã đổi cách ghi/đọc đường dẫn theo [Architecture §5](../../../ARCHITECTURE.md#portable-paths): publication mới ghi đường dẫn tương đối với gốc repository; manifest cũ giữ nguyên bytes và được quy về gốc checkout hiện tại khi đọc. Không sửa manifest, config, review records hoặc dữ liệu đã khóa; G2/Gate PASS và protocol giữ nguyên.

- Tests: `.venv/Scripts/python.exe -m pytest -q` — **198 passed** (183 trước đó + 15 tests mới về tái định vị checkout và publication không chứa đường dẫn tuyệt đối; các tests mới RED trước khi sửa code).
- Dữ liệu thật trong checkout mới: `python -m pers.cli check-run-inputs --config configs/protocols/cf1000-historical-v1/validation-run.yaml` → 1.000 users, context `ef434367f80d6dfae8247a7123e7bc85801876249c2e36b7a228e4314a6cb3f8`; nhánh evaluator qua `execute_validation` với ranker rỗng nạp 1.000 label sets, 4.239 nhãn/255 users (chỉ đếm, không phân tích nhãn). Không train mô hình hoặc mở Test.
- Review độc lập (agent) không thấy guard bị nới về nội dung; giới hạn còn lại: chạy lại freeze/P04/pilot trên manifest cũ ở thư mục khác vẫn có thể bị chặn; chưa có fixture cho khóa `inputs` tuyệt đối của publication Validation từ máy khác (đã kiểm bằng dữ liệu thật).
- `configs/**/*.yaml` được ghim checksum ở dạng CRLF (ví dụ `configs/protocols/cf1000-historical-v1/protocol.yaml` 516 bytes trên đĩa, 499 bytes trong Git); thêm `.gitattributes` `eol=crlf` để clone khác giữ đúng bytes.

G1 ngày 29/10: người dùng duyệt đề xuất kiểm chứng metadata trước, sau đó mở đợt 300 users nếu có cơ sở, với cap 2.500 requests và một invocation 90 phút. Quy mô này là một đợt thu mở rộng, không tự thay mục tiêu có điều kiện 1.000–3.000 users hoặc chốt dataset chính. Khóa dataset/protocol và xác minh Gate tại G2 trước Phase 4.

<a id="collection-300"></a>

### Metadata audit và đợt thu 300 users — 29/10/2026

- Evidence run: `artifacts/runs/p06-metadata-evidence-v1/`; `g1-approval.json` ghi phạm vi được duyệt, `fetch-manifest.json` và `metadata-audit.json` ghi nguồn/checksums/kết quả. Dùng 3 requests trong giới hạn kỹ thuật 6 requests cho exact CDX và hai snapshot API, không tìm nguồn mở rộng hoặc thu submissions ở bước evidence.
- CDX xác nhận các snapshot gần nhất trước **hai mốc khảo sát metadata** 01/05 và 01/07/2025 lần lượt là 28/04 và 20/06/2025. Các mốc dựa trên archive/lịch, **chưa phải `t_train/t_test/t_end` được khóa**; không dùng nhãn Test để chọn. Snapshot đầu có 10.393 bài/10.105 rated, snapshot sau 10.480 bài/10.213 rated; coverage trong catalog ghim ≈97,23%/97,45%, theo Practice policy P2.
- Đã đo drift snapshot → catalog pilot hiện tại theo P5: không ghi nhận đổi giá trị rating ở bài có rating tại cả hai đầu; 29/8 bài từ thiếu sang có rating; 15/5 bài đổi tags. Metadata tại cutoff tiếp tục lấy snapshot, không lấy giá trị hiện tại. Gap tới hai mốc khảo sát khoảng 2,04/10,39 ngày; 0/13 bài hiện còn thấy từ contest kết thúc trong gap chưa có ở snapshot là ước lượng membership có giới hạn, không chứng minh catalog quá khứ đầy đủ.
- Kiểm tra P2 trên lịch sử phát triển pilot trước 01/07/2025: 3.315 bài có Practice, 3.249 có lịch contest, **0 bài có Practice trước contest end**. Không đọc verdict để chọn cutoff hoặc tạo nhãn Test. Bằng chứng này hỗ trợ tiếp tục đợt thu có giới hạn dưới policy v1, **không xác nhận Gate PASS**.
- Config `configs/archive/collection300/collection_300.yaml`, run mới `p06-collection300-v1`: 300 users từ contest 2000/seed 42; tối đa 2.500 requests, `max_elapsed_seconds=5400`, đúng một invocation. Giữ interval 2,1 giây, timeout 30 giây, 3 attempts, page 500/overlap 50, 100 pages/scan, 3 scans và hai stable scans. Khi hết cap/lịch sử không ổn định/lỗi kéo dài: lưu partial và báo review; không tự resume hoặc bỏ user để báo complete.
- Collector được mở giới hạn kỹ thuật từ 100 lên 300 bằng regression test RED→GREEN; không đổi sampling, paging, evidence policy hoặc mô hình. **133 tests pass** trước request đầu tiên. Trường scope `development_smoke_only` là nhãn lịch sử của collector; run/config/G1 record xác định phạm vi thu mở rộng, không dùng nhãn đó chứng nhận dataset chính.

Lệnh collector đã chạy một invocation: `python -m pers.cli collect --config configs/archive/collection300/collection_300.yaml`. Lần này dừng với `WinError 5` khi thay `checkpoint.tmp` → `checkpoint.json`, trước khi công bố RawManifest. Không normalize/audit nhãn cohort 300 hoặc mở Test; các artifacts pilot 50 users giữ nguyên.

**Bằng chứng gián đoạn:** `artifacts/runs/p06-collection300-interruption-v1/report.json`; 65 raw responses đều HTTP 200/checksum PASS, 13 users có hai stable scans, 8.273 submission IDs duy nhất. `checkpoint.json` ghi 64 requests, `checkpoint.tmp` ghi 65; 64 records đầu khớp và response bổ sung là `user.rating`. Đã lưu nguyên bytes cả hai checkpoints trong artifact, không tự promote hoặc sửa raw; không còn writer/process. Cả 50 users pilot thuộc cohort được chọn 300, tổng cohort duy nhất là 300, không phải 350. Đây là trạng thái gián đoạn, không phải dataset complete; checkpoints gốc còn ghi `running` nên không được coi là manifest công bố.

**Chẩn đoán/sửa:** Tái hiện cùng WinError 5 bằng file scratch khi một reader Windows không cho delete-sharing; thao tác thành công sau khi nhả handle. Chưa xác định tiến trình giữ file trong lần chạy thật. `_save` bổ sung tối đa 5 attempts cho atomic replace khi gặp Windows errors 5/32/33, nghỉ tổng tối đa 1,5 giây; không retry API hoặc invocation. Regression transient/persistent lock RED→GREEN, suite **135 tests pass**. Khi lỗi kéo dài, checkpoint cũ và temp vẫn được giữ, lỗi được trả ra; không ghi giả complete.

**Đề xuất resume, CHƯA DUYỆT:** Sau khi đối chiếu lại checksum/prefix và xác nhận không có writer, phục hồi checkpoint từ bản temp 65 requests đã được bảo toàn; tiếp tục cùng config/cohort/run đúng **một invocation bổ sung tối đa 90 phút**, cap vẫn **2.500 requests cộng dồn cả run**. Không thu lại users đã complete, nhưng resume vẫn phải kiểm chứng raw/cache và các biên lịch sử theo collector policy. Lượt bổ sung có ngân sách thời gian riêng; không giả định 90 phút cũ tự được gia hạn. Nếu tiếp tục lỗi/hết cap thì dừng, lưu bằng chứng và review; không vòng lặp resume tự động. Chưa được chạy đề xuất này trước phê duyệt theo PLAN §4.4.

<a id="external1000"></a>

### Tích hợp bộ dữ liệu bên ngoài 1.000 users — 05/11/2026

Người dùng cung cấp ZIP `data/external/archives/drive-download-20261105T091505Z-1-001.zip` và duyệt tích hợp sau inspection. Đã nhập nguyên gói vào `data/external/cf1000-handoff-v1/`, không sửa ZIP/manifests gốc hoặc chạy/merge code đi kèm. Có 1.000 users complete trong phạm vi API quan sát, 685.948 submission IDs, 5.149 raw responses. Checksum 5.191 files nội bộ, raw/body/Parquet và hai stable scans đã được kiểm tra; SHA của ZIP Drive khác SHA của ZIP gốc được ghi trong gói vì là container khác, nên kiểm chứng nội dung dùng checksums nội bộ. Nguồn có 16 network errors được giữ trong lịch sử run; mọi users cuối cùng đều complete theo collector policy. Cohort này bao gồm cả 50 pilot và toàn bộ cohort chọn 300; không cộng thành 1.350 users.

Processed handoff có kind `observed_snapshot_not_training_ready`, không được đổi nhãn thành SnapshotManifest. Pipeline hiện tại đã normalize lại từ **raw đã xác minh**, xuất một snapshot mới kèm metadata archive/provenance; không dùng bảng observed trực tiếp cho train. Config/reference cutoff chỉ mô tả dữ liệu phát triển, không khóa protocol nghiên cứu.

| Bước / config đã chạy | Đầu ra bất biến / kết quả |
| --- | --- |
| `prepare --config configs/preparation/cf1000/external1000-v1/normalization.yaml` | `data/processed/p06-external1000-normalized-v1/manifest.json`; 1.483.383 version/observation rows, 685.948 IDs; current metadata và ba archive 16/11/2024, 28/04/2025, 20/06/2025 được giữ tách nguồn |
| `prepare --as-of --config configs/archive/external1000/temporal_external1000.yaml` | `data/splits/p06-external1000-asof-dev-v1/manifest.json`; cutoff phát triển 01/01/2025, boundary `2026-11-05T04:19:08.921915Z`; 464.014 user–submission events (463.985 IDs), toàn bộ verdict là proxy; chỉ dùng catalog 16/11/2024 |
| `audit-practice --config configs/archive/external1000/candidates_labels_external1000.yaml` | `artifacts/runs/p06-external1000-practice-dev-v1/`; 9.513.322 user–candidate pairs, 7.175–9.693 candidates/user; **15.207 nhãn Practice/436 users** trong `[01/01,01/07/2025)`; sensitivity 9.512.418 candidate pairs/15.201 nhãn |
| `pilot --config configs/archive/external1000/analysis_external1000.yaml` | `artifacts/runs/p06-external1000-eda-dev-v1/{report.json,review.md,manifest.json}`; scope `dataset_development_review`, Gate PENDING, không tự phê duyệt G2 |

Coverage ở cutoff phát triển vẫn **9.693/9.939 ≈97,52% trong catalog snapshot**; 246 bài thiếu rating. Current catalog 11.488 bài và các archive sau cutoff không được dùng để tăng candidates ngày 01/01/2025. Metadata không có trong snapshot gây thiếu metadata ở 43.542 events; không diễn giải toàn bộ là lỗi crawl hoặc tất cả là bài mới trong gap.

EDA trước cutoff: 215.104 cặp đã thử, 196.318 cặp AC; problem-level AC micro ≈91,27%, macro theo user ≈82,85%; submissions/cặp ≈2,1572. Phạm vi cá nhân hợp lệ có 428.880 submissions. Có 10/1.000 users không có AC cá nhân kèm rating lịch sử; 990 có ít nhất một bằng chứng, chưa khẳng định đủ Proficiency. Các mức ≥1/5/10/20 bài lần lượt có 990/944/887/803 users, chỉ phục vụ chẩn đoán, chưa chọn minimum evidence/q/band.

Trong cửa sổ phát triển, **35 users có submission thiếu problem ID**, làm lịch sử first-AC không đủ xác minh; nhánh nhãn loại bảo thủ thay vì tự tạo positives. 564 users không có nhãn không đồng nghĩa tất cả không hoạt động: còn có mất nhãn do lịch sử không rõ, first AC không phải Practice và metadata/candidates. Nhãn nhiều nhất/user = 525; top 5 users chiếm 1.707/15.207 ≈11,23%, không dùng tỷ lệ này làm ngưỡng hoặc lọc cohort theo tương lai.

**Thay đổi kỹ thuật trong P06:** normalization ghi JSONL trên đĩa và dedup bằng DuckDB; temporal join/sort trong DuckDB rồi xử lý từng nhóm user–submission; candidates đọc as-of theo lô; nhánh labels xác minh nguồn một lần, index trên đĩa rồi đọc từng user. Các bước DuckDB lớn giới hạn 512 MB và 2 threads; không cam kết toàn bộ Python process ≤512 MB (một mẫu quan sát working set của EDA khoảng 3 GB). Không thay công thức, mô hình, metrics hoặc quy tắc temporal/first AC.

**Kiểm chứng:** 141 tests pass; reviewer độc lập chạy thêm suite liên quan 76 tests pass, không có Critical/Important. Sáu bảng normalize của pilot 50 so bằng `EXCEPT ALL` đều khớp; toàn bộ JSON candidates/labels của 50 users và report counts/reasons khớp chính xác bản cũ. Verifier độc lập từ raw từng user kiểm tra toàn bộ 1.000 candidate/label/sensitivity sets và số đếm as-of; SQL EDA, output/input hashes, lockfile chain và Proficiency evidence đều PASS tại `artifacts/reviews/external-cf1000-import-v1/`. Không phát sinh request mạng/crawl trong tích hợp.

**Điểm nhỏ còn mở:** khi nhiều observation có cùng user/submission/version và observed time, SQL chưa cố định tie-break theo request ID cho provenance. Verdict/nội dung không đổi; kiểm tra riêng bộ hiện tại có **0 trường hợp tie** nên không ảnh hưởng các outputs đã công bố. Bổ sung deterministic provenance ở lần hoàn thiện sau, giữ artifacts cũ bất biến.

**Cần review G2:** scope catalog/proxy và participant/identity policy, tác động 35 users không rõ lịch sử, ngưỡng Gate có đơn vị/phạm vi, quy mô cuối, cutoffs/refit và ranh giới Test. Toàn bộ 1.000 users trong cửa sổ phát triển đã được audit; không gọi phần đó là Test giữ lại hoặc chọn protocol theo nhãn Test. G2 chưa duyệt, Gate PENDING, `freeze-data` và test chặn main/Validation–Test isolation của P06 còn phải hoàn thiện sau khi protocol được review. Chưa đánh dấu P06/Phase 3 hoàn thành hoặc mở Baselines/Hybrid/Test.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../../../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.

<a id="g2-verification"></a>

### Phương án kiểm chứng G2 được duyệt — 08/11/2026

Người dùng đồng ý phương án chuẩn bị G2 trên bộ 1.000 users hiện có, thay vì mở đợt crawl mới. Đây là phê duyệt phương án kiểm chứng, **chưa phải phê duyệt G2 cuối cùng, khóa protocol hoặc Gate PASS**. Giữ nguyên artifacts phát triển cũ; chạy bằng configs/run IDs mới.

| Thành phần | Phạm vi đã đồng ý để kiểm chứng |
| --- | --- |
| Dataset | Bộ 1.000 users đã xác minh, giữ Contest + Practice và `temporal-evidence-v1`; không chọn cohort train bằng nhãn tương lai |
| Train / Validation cutoff | `t_train = 2025-05-01T00:00:00Z`; metadata snapshot 28/04/2025 |
| Validation | `[2025-05-01, 2025-07-01)`; candidates/profile cố định tại `t_train` |
| Test cutoff | `t_test = 2025-07-01T00:00:00Z`; metadata snapshot 20/06/2025 |
| Test dự kiến | `[2025-07-01, 2025-09-01)`; chưa dựng/đọc nhãn hoặc metric Test; refit và analysis plan khóa trước Test theo G3 |
| `coverage_min` | 0,95 tại **cả hai cutoff**: số bài global candidates / toàn bộ catalog snapshot được chọn, trước lọc user; không là độ phủ toàn nền tảng |
| `candidates_per_user_min` | 100 bài/user tại cutoff; báo toàn bộ cohort và lịch sử không rõ riêng, không âm thầm loại user không đạt |
| `users_min` | 200 users có ít nhất một nhãn Practice hợp lệ trong **Validation** |
| `practice_labels_min` | 1.000 cặp user–problem dương hợp lệ trong **Validation** |

Ngưỡng là tiêu chí vận hành đề xuất cho đồ án được đồng ý đưa vào kiểm chứng, không phải chuẩn từ paper hoặc bảo đảm power thống kê. Nếu không đạt, báo nguyên nhân và review; không tự hạ ngưỡng, đổi mốc hoặc đọc Test để khắc phục.

Config review: `configs/protocols/cf1000-historical-v1/development/protocol.yaml`, trạng thái `draft/PENDING`, phiên bản khóa và review references còn trống. `configs/protocols/cf1000-historical-v1/protocol.yaml` vẫn là placeholder protocol chính; chỉ đồng bộ/khóa sau review đầy đủ. Cấu hình as-of: `configs/preparation/cf1000/external1000-v1/train-asof.yaml`, `configs/preparation/cf1000/external1000-v1/test-cutoff-asof.yaml`; nhánh nhãn duy nhất ở bước này là `configs/preparation/cf1000/external1000-v1/validation.yaml`, EDA là `configs/experiments/cf1000/temporal/g2-analysis-v1/analysis.yaml`. Không có config tạo nhãn Test.

Train/profile chỉ nhận lịch sử cá nhân hợp lệ `CONTESTANT` + `PRACTICE` theo mapping hiện tại; giữ các loại khác và Accepted team cho kiểm tra solved/first-AC. Thiếu lịch sử không tự đồng nghĩa loại khỏi cohort. 35 users có lịch sử problem ID không rõ trong cửa sổ phát triển cũ không tự trở thành danh sách loại toàn bộ train/Test; xử lý theo bằng chứng đúng nhánh/thời điểm.

**Trình tự kiểm chứng:** dựng as-of tại cả hai cutoff → audit candidates bằng input cutoff-only → chỉ dựng nhãn Validation tháng 5–6 → đối chiếu raw/SQL, nguồn và ranh giới Test → review ngưỡng/giới hạn cùng kết quả. Những điều kiện P06 về `freeze-data`, chặn main run và Validation–Test isolation vẫn phải hoàn thiện trước khi công bố hoàn tất G2. Phương án này không cho phép tự bắt đầu Phase 4 hoặc viết code mô hình.

**Kết quả kiểm chứng 08/11:**

| Kiểm tra | Tại 01/05 / Validation | Tại 01/07 — chỉ cutoff |
| --- | --- | --- |
| Catalog snapshot | 10.393 bài | 10.480 bài |
| Practice confirmed / unknown / excluded trong catalog | 10.393 / 0 / 0 | 10.480 / 0 / 0 |
| Thiếu rating; global candidates | 288; 10.105 bài | 267; 10.213 bài |
| Candidate Coverage | 10.105 / 10.393 ≈97,23%, đạt ≥95% | 10.213 / 10.480 ≈97,45%, đạt ≥95% |
| Candidates/user, min–max trên cả 1.000 users | 7.317–10.105, đạt ≥100 | 7.346–10.213, đạt ≥100 |
| Tổng user–candidate pairs | 9.888.807 | 9.986.381 |
| Nhãn / users có nhãn | 4.239 cặp / 255 users, đạt ≥1.000 / ≥200 | **Không tạo hoặc đọc nhãn Test** |
| Sensitivity `SKIPPED` | 4.236 nhãn; 9.887.661 candidate pairs | 9.985.183 candidate pairs; không có nhãn |

Verifier độc lập từ raw đối chiếu toàn bộ 1.000 candidate sets tại hai cutoff (tại 01/07 so cả hash sorted sets), first-AC mọi loại và sensitivity Validation: PASS. Có 537.964/564.429 user–submission events trước hai cutoff; Validation còn 745 users không có nhãn, phải báo mẫu số thay vì suy tất cả không hoạt động. 35 users có problem identity không rõ trước hết Validation, nhãn xử lý bảo thủ; 10 users chưa có AC cá nhân rated tại cutoff Train, không tự chọn ngưỡng Proficiency hoặc loại khỏi train.

Audit metadata đối chiếu lại với catalog hiện tại của gói 1.000 users: 10.374/10.461 bài chung, 0 thay đổi giá trị rating ở các bài rated tại cả hai đầu; 15/5 bài đổi tags. Không dùng giá trị hiện tại thay snapshot. Trên Practice trước cutoff, 0/7.502 và 0/7.683 bài có lịch contest ghi nhận Practice trước contest end; còn bài không có calendar, không tự xác nhận chúng đã mở Practice. Coverage vẫn có điều kiện trên catalog ghim, khoảng trống snapshot và proxy lịch/verdict vẫn phải công bố.

Artifacts mới: `data/splits/p06-g2-train-asof-v1/`, `data/splits/p06-g2-test-cutoff-asof-v1/`, `artifacts/runs/p06-g2-validation-practice-v1/`, `artifacts/runs/p06-g2-test-cutoff-candidates-v1/`; hồ sơ phê duyệt phạm vi, rà soát lịch sử chạy, kiểm tra thời điểm contest chọn cohort, verifier/raw và metadata tại `artifacts/reviews/p06-g2-review-v1/`. Audit cutoff Test chỉ nhận as-of đã lọc, không gọi label reader; nhánh Validation kết thúc loại trừ tại 01/07. Các kiểm tra raw integrity/schema/tổng số sự kiện toàn lịch sử trước đây được công bố riêng, không trình bày như chưa từng đọc bytes raw của Test.

EDA `artifacts/runs/p06-g2-validation-eda-v1/` và verifier SQL độc lập xác nhận trước cutoff Train: 249.361 cặp đã thử, 228.116 cặp AC, problem-level AC micro ≈91,48%, 32.842 events thiếu metadata trong catalog ghim. Đây là mô tả dữ liệu, không là metrics chất lượng mô hình. `artifacts/reviews/p06-g2-review-v1/gate-threshold-checks.json` ghim kết quả so ngưỡng, inputs/checksums và các điều kiện còn thiếu; trạng thái `quantitative_checks_pass_pending_G2`, Gate PENDING, không cho phép main experiments.

Suite kiểm chứng hiện có **141 tests pass (48,54 giây)**. Không sửa production code, cài dependency, chạy mô hình hoặc truy cập mạng trong đợt này. P04/P05 còn một số tên scope/placeholder lịch sử; các `open_decisions` trống trong template không thay thế giá trị/phạm vi đã đồng ý tại config review và báo cáo G2, không cấp quyền main run hoặc tự khóa protocol. Kết quả đạt ngưỡng định lượng cần được review cùng giới hạn, `freeze-data` và các tests isolation còn thiếu trước quyết định G2 cuối cùng.

<a id="freeze-data"></a>

### Bước 1 — triển khai freeze-data, 09/11/2026

Phạm vi người dùng giao chỉ là triển khai lệnh khóa dữ liệu/protocol. `src/pers/data/freeze.py` và `tests/data/test_freeze.py` đã có; chưa triển khai trainer/scorer hoặc mở rộng sang các consumer guards của bước 2. Các kết quả 141 tests ở gói G2 phía trên là bằng chứng lịch sử, không phải số test hiện hành của checkout.

```powershell
python -m pers.cli freeze-data --config configs/protocols/cf1000-historical-v1/protocol.yaml --inputs <freeze-inputs.yaml>
```

`configs/templates/freeze_data.yaml` là template chưa có dữ liệu/hash được phê duyệt, không phải config để khóa bộ 1.000 users. Recipe yêu cầu `schema_version`, `freeze_id`, `output_root` và sáu tham chiếu `{path, sha256}`: `normalized_manifest`, `train_as_of_manifest`, `test_as_of_manifest`, `validation_manifest`, `cohort`, `study_policy`. Đường dẫn tương đối theo gốc repository nếu recipe nằm trong `configs/` hoặc các thư mục con; trường hợp khác theo thư mục recipe. Đường dẫn review theo gốc tương ứng của protocol. Không nhận trường nhãn Test.

- **Điều kiện trước khi khóa:** protocol đã `locked`, có version, cutoffs/ngưỡng hợp lệ và trạng thái PASS; `GateDecision` cho phép, hai bản ghi review Gate/G2 hiện hữu và gắn đúng SHA-256 của protocol/recipe. Lệnh không tự điền, duyệt hoặc sửa protocol.
- **Hợp đồng review JSON:** đúng các trường `schema_version: "0.1"`, `kind` (`gate_review` hoặc `g2_review`), `decision` (`PASS` hoặc `APPROVED` tương ứng), `reviewed_by`, `reviewed_at` UTC, `protocol_sha256`, `freeze_inputs_sha256`. Hai hash tính trên bytes của YAML tương ứng. Bản ghi do quy trình review cung cấp; đây không phải hệ thống xác thực người duyệt.
- **Cohort JSON:** `schema_version: "0.1"`, `cohort_id`, `user_ids` duy nhất và có raw complete, `selection_basis` đã review. Không tự chọn cohort từ nhãn tương lai. **Study policy JSON:** `schema_version: "0.1"`, `policy_id`, `rules` ghi các quy tắc đã duyệt; freeze không tự quyết định participant/identity hoặc công thức mới.
- **Kiểm tra dữ liệu:** checksum tất cả outputs và raw sources đã ghim; contract/snapshot/parent, cutoff, observation boundary, policy versions và cohort phải nhất quán. Validation kết thúc tại `t_test`, liên kết đúng as-of Train; không tạo hoặc đọc nhãn Test. Các bytes raw/Parquet có thể được đọc để hash integrity, không dùng kết quả sau cutoff để xây feature.
- **Output mới:** `<output_root>/<freeze_id>/` gồm bản sao protocol/recipe/reviews/cohort/study policy và `manifest.json` công bố cuối. Manifest khóa cutoffs UTC, split IDs, policy versions, refs/checksums, source/code/lockfile/runtime; tách `feature_inputs`, `evaluation_inputs`, `provenance_inputs` và `sealed_test_scope` chỉ mô tả khoảng Test. Trả `SnapshotManifest` giữ source snapshot ID, dùng freeze ID làm manifest ID.
- **Bất biến:** từ chối output đã tồn tại, kể cả partial; lỗi không ghi giả complete. Không ghi đè manifests nguồn hoặc đổi trạng thái Gate. Đây là khóa metadata/tham chiếu, không sao chép toàn bộ dataset hoặc tự tạo nhãn Test.

Đã kiểm chứng 16 cases mới bằng dữ liệu tổng hợp: thành công, Gate/protocol chưa duyệt, review thiếu/không khớp, checksum thay đổi, cutoff/Validation parent lệch, output path vượt phạm vi, output đã có và công bố bị gián đoạn. Dataset thật vẫn chưa freeze vì `configs/protocols/cf1000-historical-v1/protocol.yaml` và `configs/protocols/cf1000-historical-v1/development/protocol.yaml` còn draft/PENDING. Bước 2 và review G2 cuối vẫn còn mở.

Toàn bộ suite **158 tests pass (66,51 giây)**; reviewer độc lập không phát hiện Critical/Important trong phạm vi bước 1. Lệnh với hai config thật đều trả exit code 2/`not ready`, không thay file protocol hoặc output freeze thật. Bằng chứng tại `artifacts/maintenance/p06-freeze-data-implementation-v1/`; không dùng review giả lập trong fixtures làm phê duyệt dataset thật. Không chạy mô hình, crawl, cài dependency hoặc mở nhãn Test.

**Sau tổ chức configs/data ngày 09/11:** đường dẫn thao tác hiện tại theo [config index](../../../../configs/README.md); lịch sử theo [data index](../../../../data/README.md). 22 YAML gốc giữ bytes, dữ liệu cũ lưu ZIP lossless và nguồn/raw/normalize/hai views G2 hiện hành giữ nguyên. Recipe `configs/experiments/cf1000/temporal/g2-analysis-v1/analysis.yaml` là bản dẫn xuất trỏ protocol mới với run ID mới, chưa chạy; báo cáo G2 cũ không bị đổi. Suite hiện tại **165 tests pass (70,28 giây)**. Bằng chứng di chuyển, archive, 7.173 checksums hiện hành và phần trùng đã gỡ ở `artifacts/maintenance/config-data-layout-v1/`. Không hoàn thành thêm consumer guards/G2 hoặc thay Gate PENDING từ việc tổ chức file.

<a id="consumer-guards"></a>

### Bước 2 — main-run guard và ranh giới input, 09/11/2026

| Thành phần | Vai trò và giới hạn |
| --- | --- |
| `src/pers/data/run_inputs.py` | Config chỉ có `schema_version`, `stage: validation`, `protocol_path`, `frozen_manifest: {path, sha256}`. Không nhận Test label fields hoặc Test stage. Yêu cầu live protocol locked/PASS **và** frozen bundle/review records thật gắn đúng hashes; khai PASS bằng config đơn lẻ không đủ |
| `ValidationFeatures` ở `core/contracts.py` | Chỉ trả as-of Train tại `t_train`, cohort đầy đủ và IDs/versions; không trả label paths, normalized history hoặc Test-cutoff view. Fingerprint dựa protocol/Train/cohort/policy, không dựa payload nhãn Validation |
| `src/pers/experiments/execution.py` | `execute_validation` kiểm tra Gate/input trước callback, materialize hết iterable ranking, kiểm tra config không đổi rồi mới nạp nhãn và gọi evaluator. Có regression tests cho generator và mutation config khi generator chạy |
| `src/pers/evaluation/run_inputs.py` | Nhánh riêng nạp/kiểm checksum nhãn Validation, đối chiếu cohort/window/parent/context. Không tạo hoặc đọc Test labels |
| `check-run-inputs --config ...` | CLI read-only kiểm tra feature context, không train/profile/score, không nạp nhãn hoặc in metrics |

Frozen writer bổ sung `source_context` (protocol/recipe/reference root) để guard đối chiếu đúng nguồn và đường dẫn. Việc này không sửa artifacts đã công bố; chưa có dataset thật được freeze nên không cần nâng cấp bản freeze cũ. Các tests thành công dùng review/dataset **tổng hợp trong pytest temp**, không là bằng chứng G2 đã được duyệt.

Các trường hợp chặn gồm Gate PENDING/REVIEW_REQUIRED, thiếu freeze, hash sai, metadata bị sửa, review bị thu hồi, role Train bị đổi sang cutoff Test, manifest ID không khớp recipe và config đổi giữa ranking/evaluation. Khi payload nhãn Validation bị hỏng, feature context không đổi và evaluator báo integrity error; không dùng nhãn để lọc lại training/candidates. Callback là Python code có quyền filesystem của process; bảo đảm này là hợp đồng orchestration/input, không phải sandbox cho code tùy ý.

P07/P08 phải dùng feature context/runner này cho các run chính; chưa có implementation models/evaluator để tuyên bố toàn bộ consumer tương lai đã tích hợp. Test stage chỉ được thêm theo G3/P10, không bật bằng field trong config Validation.

Kiểm chứng cuối: **183 tests pass (94,60 giây)** bằng `.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q`. Review độc lập phát hiện lỗi lazy generator có thể chạy sau khi nạp nhãn; đã sửa bằng materialize ranking trước nhãn, hai regression tests đã xác nhận RED → GREEN. Config thật vẫn bị chặn trước callbacks, không có bản freeze hoặc approval records thật. Bằng chứng tại `artifacts/maintenance/p06-consumer-guards-v1/` (không có trong gói bàn giao `pers-g2-d98ce36-v1`; xem máy công bố gốc).

Ghi chú lịch sử trước G2: chuỗi `limitations` cũ do freeze writer phát ra còn mô tả consumer checks như task P06 trong tương lai. Các adapters đã triển khai như mục này; vẫn còn tích hợp models thật ở P07/P08. Wording này đã sửa trước freeze thật; manifest hiện ghi rõ guards đã có và P07/P08 phải tích hợp consumers.

<a id="final-g2-review"></a>

### Gói review G2 cuối — bản chuẩn bị trước phê duyệt

Các file cụ thể: `configs/protocols/cf1000-historical-v1/development/protocol_candidate.yaml`, `configs/protocols/cf1000-historical-v1/freeze-inputs.yaml`, `configs/protocols/cf1000-historical-v1/validation-run.yaml`, `data/protocol-drafts/g2-v1/cohort.json`, `data/protocol-drafts/g2-v1/study-policy.json`. Bản tóm tắt để duyệt tại `artifacts/reviews/g2-final-preparation-v1/review.md`, dữ liệu máy tại `proposal.json`; trạng thái REVIEW_REQUIRED/PENDING, chưa có bản ghi approval.

Đề xuất giữ bộ 1.000 users, cutoffs 01/05–01/07–01/09/2025 và các ngưỡng đã đồng ý kiểm chứng; giữ evidence policy v1. Chốt rõ training activity chỉ cá nhân CONTESTANT/PRACTICE; all-type/team/ghost AC vẫn giữ cho solved history, explicit ghost không train/không là positive first-AC; không đoán rename/fuzzy merge. Missing problem identity xử lý nhãn bảo thủ theo cửa sổ, không loại cohort train theo tín hiệu tương lai. q/band/minimum evidence và các tham số mô hình còn theo Train/Validation/G3, không tự điền tại G2.

EDA bổ sung trước cutoff Train xác nhận 537.964 events đều có ghost=False trong view, 496.602 events eligible theo mapping hiện tại; không suy đó là số AC problems hoặc calibrated solvability. Proposal vẫn công bố giới hạn current-visibility/contest bias, proxy verdict/calendar, catalog gaps, 35 users mất nhãn bảo thủ và 745 users không có Validation labels. Nhãn/metrics Test chưa mở.

Sau phê duyệt G2 thực tế mới ghi quyết định, chuyển candidate đã duyệt vào protocol chính, lập hai review records bound SHA, freeze dataset và điền checksum frozen manifest cho run config; sau đó mới bắt đầu P07/P08. Không tự ghi reviewed/approved chỉ vì đã đạt ngưỡng hoặc tests pass.


<a id="g2-approved"></a>

### G2 đã phê duyệt và khóa dữ liệu — 09/11/2026

Người dùng xác nhận **“ok vậy mình duyệt”** sau review gói G2 cuối. Quyết định chấp thuận cohort 1.000 users, cutoffs UTC 01/05–01/07–01/09/2025, ngưỡng coverage 0,95/candidates 100/Validation users 200/positive pairs 1.000 và policy/giới hạn đã trình bày. Đây là phê duyệt thực tế, không suy từ tests hoặc pilot.

- Protocol chính `configs/protocols/cf1000-historical-v1/protocol.yaml`: **locked/PASS**, version `cf1000-historical-v1`. Bản draft/candidate và các packets cũ giữ nguyên như lịch sử.
- Review records: `artifacts/reviews/g2-approval-v1/gate-review.json`, `g2-review.json`, gắn SHA-256 của protocol/recipe. `approval-scope.json` giữ nguồn phê duyệt, phạm vi/giới hạn và các việc còn dành cho G3.
- Đã chạy `python -m pers.cli freeze-data --config configs/protocols/cf1000-historical-v1/protocol.yaml --inputs configs/protocols/cf1000-historical-v1/freeze-inputs.yaml`. Output `data/frozen/cf1000-historical-v1/manifest.json`, status complete; ghim metadata, nguồn, reviews, cohort/policy và checksums. Snapshot/as-of/raw hiện hành giữ nguyên; không tái định nghĩa nhãn.
- `configs/protocols/cf1000-historical-v1/validation-run.yaml` đã điền hash frozen manifest. Đã chạy `python -m pers.cli check-run-inputs --config configs/protocols/cf1000-historical-v1/validation-run.yaml`, thành công với 1.000 users; CLI không nạp nhãn hoặc chạy mô hình.
- Audit/coverage/Gate dựa trên snapshot chính đã được kiểm chứng độc lập tại gói G2 trước đó, không lấy PASS pilot. Freeze kiểm lại toàn bộ inputs/output checksums và các quan hệ cohort/cutoffs/Validation; không cần ghi đè các run audit bất biến.
- Các unit tests về protocol chưa duyệt dùng fixture draft riêng, không mặc định protocol chính phải luôn PENDING. Thay đổi này giữ các kiểm tra fail-closed khi dự án chuyển sang protocol đã duyệt.

Kiểm chứng sau khóa protocol: `.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q` — **183 tests pass (106,80 giây)**. CLI feature check trả context `ef434367f80d6dfae8247a7123e7bc85801876249c2e36b7a228e4314a6cb3f8`, 1.000 users, không nạp nhãn hoặc chạy models. Source revision tại lúc freeze là `885e565` cùng source/config/test checksums của working tree chưa commit; các thay đổi G2 này sau đó được commit tại `d98ce36`. Hash config run trong source provenance phản ánh trạng thái trước khi điền hash frozen manifest, tránh vòng tự tham chiếu; run config đã hoàn thiện được ghim riêng trong gói nghiệm chứng G2.

Giới hạn được chấp nhận: cohort contest/current visibility, proxy verdict/participant/calendar, coverage có điều kiện trên catalog ghim và snapshot gaps, 35 users mất nhãn bảo thủ, 745 users không có Validation labels. Không suy 1.000 users đều tham gia ranking evaluation, không bảo đảm power thống kê hoặc khái quát toàn Codeforces.

P07/P08 tiếp theo phải dùng guarded runner cho consumers thật. Quantile/band/config/fallback/analysis plan còn theo Train/Validation/G3. Test labels và metrics vẫn chưa mở, chỉ audit/evaluate sau G3 tại P10; không đổi cửa sổ hoặc cohort bằng Test. Không chạy mô hình, thu thêm hoặc công bố dataset trong bước khóa này.

</details>
