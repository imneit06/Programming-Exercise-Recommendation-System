# Phase 7 — Prepared Bundle, API và demo React + Vite

[← PLAN tổng](../../../PLAN.md) · [Phase 6](phase06-test-and-analysis.md) · [Phase 8](phase08-report-and-handoff.md)

- Phiên bản bộ kế hoạch: **0.12**; cập nhật 26/10/2026.
- **Trạng thái:** P11 và P12 chưa bắt đầu. P08 đã bàn giao luồng xếp hạng và P10 đã có hồ sơ Test cho hai bộ Temporal v2. [Luồng xếp hạng P08](phase04-profiles-and-baselines.md#p08) · [Hồ sơ P10](phase06-test-and-analysis.md#p10)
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

**Files:** `bundles.py`, `demo_api.py`, `tests/integration/test_demo_api.py`; subcommand `package-demo` và `serve-demo`.

**Giao diện:** `package_demo(bundle: ModelBundle, as_of: AsOfDataset, output_dir: Path) -> PreparedDemoBundle`; API giữ hai endpoint Architecture §4.1: `GET /api/demo`, `POST /api/recommendations`.

- [ ] Đóng gói model, mappings, profiles/as-of history, catalog, evidence/fallback policy và handle mẫu đủ/ít lịch sử/thiếu embedding. Không đóng gói labels Test cho backend demo; nếu tạo bundle mới hơn để trình bày thì tách ID, không thay kết quả nghiên cứu đã khóa.
- [ ] Viết/chạy `test_incompatible_bundle_is_rejected`, `test_api_and_offline_ranking_match` và `test_requests_never_call_codeforces_or_train`: checksums/mappings lệch không nạp; cùng request/input cho cùng danh sách; không crawl/retrain/live sync trong request.
- [ ] Hiện thực FastAPI adapter read-only gọi shared recommendation, request k trong 1–10, tags/rating filters; invalid request 422, bundle chưa sẵn sàng/không tương thích 503. Endpoint không nhận đường dẫn file/cutoff tùy ý.
- [ ] Viết/chạy `test_unknown_handle_returns_offline_domain_state` và `test_generic_fallback_never_claims_accepted_filtering`: handle ngoài dataset trả unavailable hoặc generic đúng mode, không 404 để nói không tồn tại, không giả lập năng lực/lịch sử.
- [ ] Kiểm chứng bằng `python -m pytest tests/integration/test_demo_api.py -q`, `python -m pers.cli package-demo --config configs/templates/experiments.yaml` và `python -m pers.cli serve-demo --bundle artifacts/demo/prepared`; manifest chỉ được công bố khi bundle hợp lệ.

**Đầu ra:** bundle có thể mang sang demo và hai endpoint hoạt động cục bộ; chưa nghiệm thu giao diện cho đến P12.

<a id="p12"></a>

### P12 — Frontend React + Vite và kiểm chứng demo offline

**Thời điểm/phụ thuộc:** Phase 7, có thể chuẩn bị giao diện bằng fixture sau hợp đồng P11; build/tích hợp/nghiệm thu tuần 5. Không đưa live synchronization vào gói này.

**Files:** nhóm `frontend/` ở mục 4, static serving trong `demo_api.py`, cập nhật `tests/integration/test_demo_api.py`.

**Giao diện:** `frontend/src/types.ts` đối chiếu JSON API; `api.ts` chỉ gọi `/api/demo` và `/api/recommendations`. Backend phục vụ Vite build cùng origin, route API đăng ký trước static mount; Vite dev proxy chỉ dùng khi phát triển.

- [ ] Scaffold đúng React + Vite/TypeScript, kiểm tra phiên bản Node theo stack đã chọn và khóa dependency; thêm script `typecheck`/`build`. Không thêm framework full-stack, thư viện state riêng hoặc backend frontend thứ hai.
- [ ] Xây một luồng nhập/chọn handle, tags/rating filters và kết quả tối đa 10 bài có tên/tags/rating/link/lý do, cutoff/timestamps và fallback. Không gọi đó là lịch sử hiện tại hoặc xác suất giải đúng.
- [ ] Quản lý loading, empty, invalid input, ít lịch sử, ngoài dataset, thiếu rating/năng lực và lỗi API/bundle; chỉ áp response của request mới nhất. Xóa/đánh dấu kết quả cũ khi request đổi hoặc lỗi, không hiển thị sai bộ lọc.
- [ ] Chạy `npm --prefix frontend run typecheck` và `npm --prefix frontend run build`; kiểm tra API/static routing bằng tests P11. Không cần viết unit test chỉ để xác nhận nhãn giao diện tĩnh.
- [ ] Với browser, cố ý cho response A chậm hơn B rồi đổi bộ lọc: màn hình phải giữ B; thử backend tắt, bundle lỗi, không có candidates và handle ngoài dataset. Ghi checklist/input/kết quả thực tế vào artifacts nghiệm thu.
- [ ] Ngắt Internet, chạy frontend build qua backend cục bộ với assets/fonts/bundle đã chuẩn bị: nhập/chọn handle, lọc và fallback vẫn hoạt động. Kiểm tra không có request Codeforces/CDN, không cần Vite dev server/Node lúc trình bày; link Codeforces chỉ mở được khi có mạng.

**Đầu ra:** demo FR-01–FR-07, gồm fallback đúng nghĩa, cần localhost API nhưng không cần Internet. Không có latency cam kết trước khi đo.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 7:** P11/P12 kiểm chứng bundle/mappings, API chung scoring, frontend build, FR-01–FR-07 và fallback. Chạy thử khi ngắt Internet, đổi bộ lọc, API lỗi và response về sai thứ tự; không thêm review gate riêng ngoài nghiệm thu kỹ thuật.

**Nếu chưa đạt:** Sửa adapter/UI/bundle bị ảnh hưởng; không dùng Codeforces trực tiếp để che thiếu dữ liệu offline, không đưa live sync thành điều kiện hoàn thành. Lỗi chỉ ở UI không tự cho phép thay model/protocol Test.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `src/pers/bundles.py`, `src/pers/demo_api.py`, `tests/integration/test_demo_api.py` | Đóng gói/kiểm tra bundle, JSON adapter và phục vụ frontend build | P11 |
| `frontend/package.json`, `frontend/index.html`, `frontend/vite.config.ts`, `frontend/tsconfig.json` | Cấu hình React + Vite/TypeScript và proxy phát triển | P12 |
| `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/api.ts`, `frontend/src/types.ts`, `frontend/src/styles.css` | Form/request state, JSON contract, danh sách/lỗi/fallback | P12 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../../../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../../../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

Bắt đầu từ fixture của P11. Sau khi đầu ra API ổn định, dùng cùng hợp đồng cho P12 và ghi kết quả chạy với bundle thật vào hồ sơ bàn giao.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../../../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.
