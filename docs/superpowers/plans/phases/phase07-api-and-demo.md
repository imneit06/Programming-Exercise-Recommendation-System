# Phase 7 — Prepared Bundle, API và demo React + Vite

[← PLAN tổng](../../../PLAN.md) · [Phase 6](phase06-test-and-analysis.md) · [Phase 8](phase08-report-and-handoff.md)

- Phiên bản bộ kế hoạch: **0.12**; cập nhật 03/12/2026.
- **Trạng thái:** Hoàn thành theo xác nhận của người dùng ngày 03/12/2026. Bundle thật `cf5000-demo-v1` đã tạo, frontend đã build và `serve-demo` chạy được; người dùng quyết định không ghi số đo hiệu năng. Còn mở cho G4: biên bản diễn tập khi ngắt Internet và kiểm tra response về sai thứ tự trên trình duyệt (hai mục chưa tick ở P12). P08 đã bàn giao luồng xếp hạng và P10 đã có hồ sơ Test cho hai bộ Temporal v2. [Luồng xếp hạng P08](phase04-profiles-and-baselines.md#p08) · [Hồ sơ P10](phase06-test-and-analysis.md#p10)
- **Cơ sở:** [PRD](../../../PRD.md), [Architecture](../../../ARCHITECTURE.md), [References](../../../REFERENCES.md). Đọc cùng [AGENTS.md](../../../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## Thứ tự thực hiện

| Bước | Việc thực hiện | Bằng chứng cần bàn giao |
| --- | --- | --- |
| 1. P11 — Bundle và hợp đồng API | Dùng fixture để kiểm tra tương thích manifest, mappings và policy. Sau đó nối hai endpoint FastAPI với dịch vụ xếp hạng dùng chung. | Kiểm thử từ chối bundle lỗi, đối chiếu danh sách API với xếp hạng offline và phân biệt handle ngoài dataset. [Checklist P11](#p11) |
| 2. P12 — Giao diện | Dùng hợp đồng JSON của P11 để làm form, bộ lọc, danh sách và các trạng thái thiếu dữ liệu/lỗi. | `typecheck` và `build` thành công, kèm kết quả kiểm tra bộ lọc, API lỗi và response về sai thứ tự. [Checklist P12](#p12) |
| 3. Tích hợp và nghiệm thu | Nạp bundle tạo từ artifacts đã kiểm chứng ở P10, phục vụ frontend build từ API localhost rồi ngắt Internet để diễn tập. | Manifest bundle, kết quả kiểm tra FR-01–FR-07 và biên bản demo offline dùng cho G4. [Tiêu chí nghiệm thu](#3-điều-kiện-hoàn-thành-và-xử-lý-khi-chưa-đạt) |

## 1. Mục tiêu và điều kiện bắt đầu

**Mục tiêu:** Có demo cá nhân hóa từ model/dataset chuẩn bị trước, hoạt động qua localhost khi không có Internet.

**Điều kiện bắt đầu:** Chuẩn bị fixture/API/UI sau P08 khi contract ổn định; nghiệm thu cuối cần cấu hình khóa ở G3 và artifacts phù hợp đã kiểm chứng tại P10.

**Công việc:** P11 → P12. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p11"></a>

### P11 — PreparedDemoBundle và API Python cục bộ

**Thời điểm/phụ thuộc:** Phase 7, chuẩn bị bằng fixture sau P08 khi hợp đồng ổn định; tích hợp/nghiệm thu tuần 5 với artifacts đã khóa và kiểm chứng từ P10.

**Files:** `src/pers/demo/bundle.py`, `src/pers/demo/runtime.py`, `src/pers/demo/api.py`, `tests/integration/test_demo_bundle.py`, `tests/integration/test_demo_runtime.py`, `tests/integration/test_demo_api.py`, `configs/demo/cf5000-demo-v1.yaml`; subcommand `package-demo` và `serve-demo` trong `src/pers/cli.py`. Thiết kế: [spec demo](../../specs/2026-12-03-demo-design.md).

**Giao diện:** `package_demo(config_path: Path) -> Path` (trả đường manifest của bundle dưới `artifacts/demo/<bundle_id>/`), `load_bundle(directory) -> DemoBundle`, `create_app(bundle_dir, static_dir) -> FastAPI`; API giữ hai endpoint Architecture §4.1: `GET /api/demo`, `POST /api/recommendations` (thêm `context`, `model`, `sample_id`, `proficiency_estimate`, `challenge_band`, `band_position`).

- [x] Đóng gói model, mappings, profiles/as-of history, catalog, evidence/fallback policy và mẫu ẩn danh đủ/ít lịch sử/thiếu embedding. Không đóng gói labels Test cho backend demo; nếu tạo bundle mới hơn để trình bày thì tách ID, không thay kết quả nghiên cứu đã khóa. Bằng chứng: người dùng chạy `package-demo` với `configs/demo/cf5000-demo-v1.yaml`; `artifacts/demo/cf5000-demo-v1/manifest.json` có `status: complete` (03/12/2026), hai tab có mốc dữ liệu 01/07/2025, band Temporal [0, 200], Random AC [0, 400], mỗi tab đủ ba user mẫu A/B/C.
- [x] Viết/chạy kiểm thử bundle lệch không nạp (`test_tampered_bundle_is_rejected`, `test_unexpected_file_is_rejected`, `test_incomplete_bundle_is_rejected`, `test_incompatible_bundle_is_503`), `test_api_and_offline_ranking_match` và `test_requests_never_call_network_or_train`: checksums/mappings lệch không nạp; cùng request/input cho cùng danh sách; không crawl/retrain/live sync trong request. Bằng chứng: pytest trên fixture tổng hợp, xem mục Bằng chứng bên dưới.
- [x] Hiện thực FastAPI adapter read-only gọi shared recommendation, request k trong 1–10, tags/rating filters; invalid request 422, bundle chưa sẵn sàng/không tương thích 503. Endpoint không nhận đường dẫn file/cutoff tùy ý. Bằng chứng: `test_invalid_requests_are_422`, `test_incompatible_bundle_is_503`, `test_static_mount_does_not_shadow_api` (fixture).
- [x] Viết/chạy `test_unknown_handle_returns_offline_domain_state` (API) và `test_generic_list_has_no_band_and_no_accepted_claim` (runtime): handle ngoài dataset trả unavailable hoặc generic đúng mode, không 404 để nói không tồn tại, không giả lập năng lực/lịch sử. Bằng chứng: fixture.
- [x] Kiểm chứng bằng `python -m pytest tests/integration/test_demo_api.py -q` (pass trên fixture), `python -m pers.cli package-demo --config configs/demo/cf5000-demo-v1.yaml` và `python -m pers.cli serve-demo --bundle artifacts/demo/cf5000-demo-v1`; manifest chỉ được công bố khi bundle hợp lệ. Hai lệnh sau do người dùng chạy ngày 03/12/2026 và xác nhận demo chạy ổn.

**Đầu ra:** bundle có thể mang sang demo và hai endpoint hoạt động cục bộ; chưa nghiệm thu giao diện cho đến P12.

**Bằng chứng (fixture, chưa có dữ liệu thật):** `python -m pytest tests/integration/test_demo_bundle.py tests/integration/test_demo_runtime.py tests/integration/test_demo_api.py tests/integration/test_environment_cli.py -q` → 62 passed (ngày 03/12/2026). Checksum 14 tham chiếu trong `configs/demo/cf5000-demo-v1.yaml` được tính lại bằng `sha256sum`, bốn file factor `.npz` khớp digest ghi trong manifest ba run nguồn.

**Chạy thật (người dùng, 03/12/2026):** `uv lock` + `uv sync --locked --no-managed-python` (thêm uvicorn, `uv.lock` cập nhật), `package-demo`, `npm --prefix frontend run build`, `serve-demo`. Người dùng xác nhận chạy ổn và quyết định không ghi số đo thời gian/RAM/độ trễ. Manifest bundle ghi `working_tree_dirty: true` vì lúc đóng gói working tree còn thay đổi chưa commit ngoài phạm vi demo (`uv.lock`, các file `data/`/`output/` bị xóa).

<a id="p12"></a>

### P12 — Frontend React + Vite và kiểm chứng demo offline

**Thời điểm/phụ thuộc:** Phase 7, có thể chuẩn bị giao diện bằng fixture sau hợp đồng P11; build/tích hợp/nghiệm thu tuần 5. Không đưa live synchronization vào gói này.

**Files:** nhóm `frontend/` ở mục 4, static serving trong `src/pers/demo/api.py`, cập nhật `tests/integration/test_demo_api.py`.

**Giao diện:** `frontend/src/types.ts` đối chiếu JSON API; `api.ts` chỉ gọi `/api/demo` và `/api/recommendations`. Backend phục vụ Vite build cùng origin, route API đăng ký trước static mount; Vite dev proxy chỉ dùng khi phát triển.

- [x] Scaffold đúng React + Vite/TypeScript, kiểm tra phiên bản Node theo stack đã chọn và khóa dependency; thêm script `typecheck`/`build`. Không thêm framework full-stack, thư viện state riêng hoặc backend frontend thứ hai.
- [x] Xây một luồng nhập/chọn handle, tags/rating filters và kết quả tối đa 10 bài có tên/tags/rating/link/lý do, cutoff/timestamps và fallback. Không gọi đó là lịch sử hiện tại hoặc xác suất giải đúng.
- [x] Quản lý loading, empty, invalid input, ít lịch sử, ngoài dataset, thiếu rating/năng lực và lỗi API/bundle; chỉ áp response của request mới nhất. Xóa/đánh dấu kết quả cũ khi request đổi hoặc lỗi, không hiển thị sai bộ lọc.
- [x] Chạy `npm --prefix frontend run typecheck` và `npm --prefix frontend run build`; kiểm tra API/static routing bằng tests P11. Không cần viết unit test chỉ để xác nhận nhãn giao diện tĩnh.
- [ ] Với browser, cố ý cho response A chậm hơn B rồi đổi bộ lọc: màn hình phải giữ B; thử backend tắt, bundle lỗi, không có candidates và handle ngoài dataset. Ghi checklist/input/kết quả thực tế vào artifacts nghiệm thu.
- [ ] Ngắt Internet, chạy frontend build qua backend cục bộ với assets/fonts/bundle đã chuẩn bị: nhập/chọn handle, lọc và fallback vẫn hoạt động. Kiểm tra không có request Codeforces/CDN, không cần Vite dev server/Node lúc trình bày; link Codeforces chỉ mở được khi có mạng.

**Đầu ra:** demo FR-01–FR-07, gồm fallback đúng nghĩa, cần localhost API nhưng không cần Internet. Không có latency cam kết trước khi đo.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 7:** P11/P12 kiểm chứng bundle/mappings, API chung scoring, frontend build, FR-01–FR-07 và fallback. Chạy thử khi ngắt Internet, đổi bộ lọc, API lỗi và response về sai thứ tự; không thêm review gate riêng ngoài nghiệm thu kỹ thuật.

**Nếu chưa đạt:** Sửa adapter/UI/bundle bị ảnh hưởng; không dùng Codeforces trực tiếp để che thiếu dữ liệu offline, không đưa live sync thành điều kiện hoàn thành. Lỗi chỉ ở UI không tự cho phép thay model/protocol Test.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `src/pers/demo/bundle.py`, `src/pers/demo/runtime.py`, `src/pers/demo/api.py`, `tests/integration/test_demo_{bundle,runtime,api}.py`, `configs/demo/cf5000-demo-v1.yaml` | Đóng gói/kiểm tra bundle, runtime xếp hạng dùng chung, JSON adapter và phục vụ frontend build | P11 |
| `frontend/package.json`, `frontend/index.html`, `frontend/vite.config.ts`, `frontend/tsconfig.json` | Cấu hình React + Vite/TypeScript và proxy phát triển | P12 |
| `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/api.ts`, `frontend/src/types.ts`, `frontend/src/styles.css` | Form/request state, JSON contract, danh sách/lỗi/fallback | P12 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../../../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../../../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

**Bàn giao 03/12/2026.** P11 và P12 hoàn thành theo xác nhận của người dùng, trên nhánh `demo-ui` (commit `44f1caa`…`71e79db` cho P11, `447a318` cho khung giao diện, cùng commit đóng Phase). Thiết kế: [spec demo](../../specs/2026-12-03-demo-design.md); kế hoạch: [P11 backend](../2026-12-03-demo-p11-backend.md).

- **Đã làm:** bundle `cf5000-demo-v1` (hai tab Temporal/Random AC, ba model Hybrid/ALS/BPR seed 0, không train lại, không có file nhãn; bundle chỉ dùng cục bộ, không chia sẻ hay xuất như artifact nghiên cứu vì `random_ac/history.parquet` trừ `random_ac/view/events.parquet` tái dựng được cặp Test của Random AC, tương đương nhãn Test), runtime chấm điểm qua dịch vụ xếp hạng dùng chung, FastAPI hai endpoint, lệnh `package-demo`/`serve-demo`, giao diện React có đánh dấu vùng thử thách theo `gap`.
- **Kiểm chứng:** test fixture demo/CLI 62 passed; cả bộ 879 passed ở commit `5913f6b`; typecheck sạch; người dùng chạy bundle thật và demo.
- **Launcher Windows (11/12/2026).** `demo.cmd -NoBrowser` đã nhận diện server đang chạy với bundle `cf5000-demo-v1`. Kiểm tra trên fixture tổng hợp xác nhận launcher tạo bundle khi thiếu, phục vụ HTML và hai bối cảnh qua `/api/demo`, dùng lại server khi mở lần nữa và báo lỗi khi cổng bị tiến trình khác chiếm. `python -m pytest tests/integration/test_demo_bundle.py tests/integration/test_demo_runtime.py tests/integration/test_demo_api.py -q` đạt 66 test trên fixture. [demo.cmd](../../../../demo.cmd)
- **Còn mở:** biên bản diễn tập ngắt Internet và kiểm tra response sai thứ tự trên trình duyệt (cho G4); số đo hiệu năng không ghi theo quyết định người dùng; một số góp ý nhỏ từ review được ghi trong ledger cục bộ, review toàn nhánh cuối đã chạy ngày 03/12/2026 và các sửa đổi từ review đã được áp dụng (kiểm chứng ghi ở commit sửa, không ghi lại ở đây).

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../../../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.
