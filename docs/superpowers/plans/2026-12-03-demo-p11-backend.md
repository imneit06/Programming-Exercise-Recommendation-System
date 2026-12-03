# Demo backend (P11) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Đóng gói bundle demo bộ 5.000 user (hai tab Temporal, Random AC; ba model Hybrid/ALS/BPR) và phục vụ nó qua FastAPI cục bộ đúng hợp đồng JSON mà `frontend/src/types.ts` đang dùng.

**Architecture:** `package-demo` chép view, trọng số seed 0 đã lưu, config và lịch sử cần cho ứng viên vào một thư mục bundle bất biến có manifest/checksum. `serve-demo` nạp bundle, dựng lại scorer từ trọng số (không train), mỗi request đi qua `pers.recommendation.service.recommend` và candidate policy dùng chung, rồi gắn năng lực/vùng thử thách theo đúng cách evaluator tính Band Ratio.

**Tech Stack:** Python 3.10, FastAPI 0.162 (đã cài), uvicorn (cần thêm), DuckDB, NumPy, pytest + `fastapi.testclient`.

**Spec:** `docs/superpowers/specs/2026-12-03-demo-design.md` (đọc §5.1–§5.6 trước khi làm). Hợp đồng JSON: `frontend/src/types.ts`.

## Global Constraints

- Lệnh nặng không tự chạy (`.claude/rules/heavy-commands.md`, chép luật này vào prompt mọi subagent): `uv lock`, `uv sync`, `npm run build`, `package-demo`/`serve-demo` trên dữ liệu thật. Chỉ chạy pytest trên fixture tổng hợp và `npm --prefix frontend run typecheck`.
- Không đọc/chép file nhãn: `*-labels.json`, `assignments.json` của benchmark Random, nhãn Temporal Test. Bundle không chứa file nào có `label` hoặc `assignment` trong tên.
- Không train trong request; không gọi mạng (httpx, Codeforces) trong `src/pers/demo/`.
- Không sửa `src/pers/recommendation/`, `src/pers/models/`, `src/pers/profiles.py`, `src/pers/evaluation/`; chỉ import. `__init__.py` không import module con.
- `configs/**/*.yaml` lưu xuống dòng CRLF.
- Seed duy nhất: 0. `k` từ 1 đến 10 (`MAX_RECOMMENDATIONS`).
- Context IDs: `temporal`, `random_ac`. Model IDs: `hybrid`, `als`, `bpr`; mặc định `hybrid`.
- Bundle nằm dưới `artifacts/demo/<bundle_id>/` (đã gitignore). Không lưu handle dạng chữ: chỉ lưu `sha256(handle.casefold())`.
- Văn bản hiển thị tiếng Việt; định danh code tiếng Anh.

## Review Focus

- Handle gõ khác hoa/thường so với lúc thu thập (`Tourist` vs `tourist`) phải tìm ra cùng user → test trong Task 2 (`test_handle_lookup_ignores_case`).
- Chọn nhiều tag: candidate policy dùng chung lọc theo **bất kỳ** tag nào (giao khác rỗng), không phải đủ mọi tag; UI và mock đang ghi sai → test Task 2 (`test_tag_filter_is_any_of`), sửa chữ ở Task 4.
- Bộ lọc làm hết ứng viên: trả 200, `items=[]`, `candidates_after_filter=0`, không lỗi → test Task 2 (`test_filters_can_empty_the_list`).
- User trong cohort nhưng không có user factor và không đủ bằng chứng năng lực: Hybrid/ALS/BPR vẫn trả danh sách fallback, `proficiency_estimate=None`, không crash → test Task 2 (`test_cold_user_gets_fallback_without_band`).
- `sample_id` của tab này gửi sang tab kia, hoặc gửi cả `handle` lẫn `sample_id`: 422, không âm thầm dùng user khác → test Task 3 (`test_sample_from_other_context_is_422`).

---

### Task 1: Config demo và đóng gói/nạp bundle

**Files:**
- Create: `src/pers/demo/__init__.py` (docstring một dòng, không import)
- Create: `src/pers/demo/bundle.py`
- Modify: `tests/conftest.py` (thêm fixture `demo_sources`)
- Test: `tests/integration/test_demo_bundle.py`

**Interfaces:**
- Produces:
  - `class BundleError(ValueError)`
  - `CONTEXTS = ('temporal', 'random_ac')`, `MODELS = ('hybrid', 'als', 'bpr')`
  - `handle_key(handle: str) -> str`: `sha256(handle.strip().casefold().encode()).hexdigest()`
  - `@dataclass(frozen=True) Sample(sample_id: str, label: str, group: str, user_id: str)`
  - `@dataclass(frozen=True) ContextBundle(context_id, label, description, view_manifest: Path, factors: Mapping[str, Path], profiles_config: Path, content_config: Path, hybrid_config: Path, history: Path, users: tuple[str, ...], catalog_ids: tuple[str, ...] | None, samples: tuple[Sample, ...])`
  - `@dataclass(frozen=True) DemoBundle(bundle_id: str, directory: Path, manifest: Mapping, contexts: Mapping[str, ContextBundle], handle_index: Mapping[str, str])`
  - `package_demo(config_path: Path) -> Path` (trả đường dẫn manifest)
  - `load_bundle(directory: Path) -> DemoBundle` (raise `BundleError` khi sai)

**Config YAML** (đọc bằng `yaml.safe_load`, khóa chính xác, mọi tham chiếu là `{path, sha256}` và kiểm bằng `pers.core.provenance._reference`, đường dẫn tương đối gốc repo qua `config_root`):

```yaml
schema_version: '0.1'
bundle_id: <id>
output_root: artifacts/demo
handle_aliases: {path, sha256}        # parquet có cột user_id, handle
contexts:
  temporal:
    label: Temporal
    description: <câu tiếng Việt>
    scoring_view: {path, sha256}      # manifest as-of view (artifact_kind as_of_development_views)
    cohort: {path, sha256}            # JSON có khóa user_ids
    factors: {bpr: {path, sha256}, als: {path, sha256}}
    profiles_config: {path, sha256}
    content_config: {path, sha256}
    hybrid_config: {path, sha256}
  random_ac:
    label: Random AC
    description: <câu tiếng Việt>
    benchmark: {path, sha256}         # manifest random_ac_pair_benchmark; dùng stage 'test'
    full_history_view: {path, sha256} # manifest as-of view lịch sử chưa che
    factors / profiles_config / content_config / hybrid_config: như trên
```

**Bố cục bundle** (`<output_root>/<bundle_id>/`; thư mục đã tồn tại thì `BundleError`):

```
manifest.json            # ghi cuối cùng, chỉ khi mọi kiểm tra pass
handles.json             # {handle_key: user_id}, chỉ user thuộc ít nhất một cohort; key ứng với >1 user_id bị loại
<context>/view/          # chép byte-for-byte: manifest.json, events/problems/contests.parquet, file audit
<context>/history.parquet  # DISTINCT user_id, verdict, problem_id WHERE verdict IN ('OK','SKIPPED'), ORDER BY user_id
<context>/bpr-seed-0-factors.npz, als-seed-0-factors.npz
<context>/profiles.yaml, content.yaml, hybrid.yaml
<context>/users.json, samples.json
random_ac/catalog.json   # chép catalog.json của benchmark
```

- `temporal`: view = `scoring_view`; users = `cohort.user_ids`; history lấy từ events của chính view đó.
- `random_ac`: view = `<benchmark dir>/test/` (manifest được benchmark ghim trong `outputs`); users = `users.json`; catalog = `catalog.json`; history lấy từ events của `full_history_view`, chỉ user trong `users`. Đây là quy tắc ứng viên riêng của demo (spec §5.1).
- Handle: gom `(handle_key(handle), user_id)` từ aliases, chỉ user thuộc cohort. Key nào ứng với nhiều `user_id` khác nhau (đổi tên, handle tái sử dụng) thì **không** đưa vào `handles.json`; ghi số key bị loại vào manifest (`ambiguous_handle_keys`).
- Kiểm tra trước khi ghi manifest: `profiles_config`, `content_config` và `hybrid_config` cùng band (`pers.evaluation.metrics._load_band` cho hai file đầu, `load_hybrid_config` cho file sau), giống cách hai runner đang kiểm; `users` và `items` của mỗi npz không rỗng, mảng hữu hạn.
- Mẫu user (spec §5.2), mỗi context, trên profiles dựng bằng `build_profiles(view, users, profiles_config)` và index của factor BPR:
  - A `lịch sử nhiều`: có user factor, `global_proficiency` khác None, `evidence_counts['accepted_problems']` ≥ P75 (`numpy.quantile`, linear) của nhóm có factor + có năng lực.
  - B `lịch sử ít`: cùng nhóm đó, `accepted_problems` ≤ P25.
  - C `chưa có user factor`: user thuộc `users` nhưng không có trong index BPR.
  - Mỗi nhóm chọn user có `sha256(f'{bundle_id}|{context}|{group}|{user_id}')` nhỏ nhất. Nhóm rỗng thì bỏ, ghi số lượng 0 vào manifest.
  - `sample_id = f'{context}-{letter}'` (`temporal-a`); `label = f'User mẫu {LETTER}'`.
- Manifest: `schema_version '0.1'`, `artifact_kind 'prepared_demo_bundle'`, `status 'complete'`, `bundle_id`, `created_at` (UTC), `environment` (`pers.core.provenance._environment`), `sources` (mọi `{path, sha256}` của config, cộng sha256 file config demo), `contexts.<id>` gồm `label`, `description`, `data_as_of` (cutoff của view), `view_id`, `snapshot_id`, `band {low, high}`, `seed 0`, `candidate_rule` (chuỗi mô tả), `sample_rule`, `sample_counts`; `outputs` = `{đường dẫn tương đối posix: sha256}` cho mọi file trừ `manifest.json`.
- `load_bundle`: manifest phải `complete`; tập file thực tế khớp đúng `outputs`; mọi sha256 khớp; mọi `ContextBundle` đủ khóa. Sai bất kỳ thứ gì → `BundleError` có thông báo nêu file.

**Fixture `demo_sources(tmp_path, make_as_of)`** trong `tests/conftest.py`: trả `Path` tới một config demo tổng hợp. Dùng `make_as_of` cho một view (≥ 6 bài ở 2 contest, tags khác nhau, rating 800–2000; user `u_hist` nhiều AC, `u_few` vài AC, `u_cold` chỉ WRONG_ANSWER), `prepare_views(view, view, users, dest, 'fixture-random', 42)` cho benchmark, npz BPR/ALS tự sinh (`numpy` seed cố định; `users`/`items` là mảng ID, không có `u_cold`), parquet aliases với handle tổng hợp (`Hist_User`…), và trỏ ba config thật trong repo (`configs/experiments/cf1000/temporal/p08-baselines-v1/{profiles,content}.yaml`, `configs/experiments/cf5000/temporal/cf5000-historical-v2-six-methods-v1/hybrid.yaml` cho temporal; `configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/{profiles,content,hybrid}.yaml` cho random_ac). Đặt `min_evidence` đủ để `u_hist` có năng lực: nếu config thật đòi nhiều bằng chứng hơn fixture có, fixture ghi bản sao config với `min_evidence` nhỏ vào tmp và ghim sha của bản sao.

- [ ] **Step 1: Viết test thất bại** trong `tests/integration/test_demo_bundle.py`:
  - `test_package_writes_complete_manifest_and_loads`: `load_bundle(package_demo(cfg).parent)` có hai context, `data_as_of` bằng cutoff view, band temporal `(0, 200)`, random_ac `(0, 400)`.
  - `test_bundle_contains_no_label_files`: không file nào trong bundle có `label` hoặc `assignment` trong tên.
  - `test_tampered_bundle_is_rejected`: sửa một byte trong `temporal/history.parquet` → `BundleError`; xóa một file → `BundleError`; thêm file lạ → `BundleError`.
  - `test_existing_bundle_directory_is_not_overwritten`: chạy `package_demo` lần hai → `BundleError`, file cũ giữ nguyên.
  - `test_samples_follow_rule_and_hide_handles`: `u_cold` là mẫu C; `samples.json` và `handles.json` không chứa chuỗi handle tổng hợp nào; `handles.json[handle_key('hist_user')] == 'u_hist'`.
  - `test_ambiguous_handle_key_is_excluded`: fixture aliases có `Dup` → `u_hist` và `dup` → `u_few`; `handle_key('dup')` không có trong `handles.json`, manifest ghi `ambiguous_handle_keys == 1`.
  - `test_random_history_comes_from_unmasked_view`: mọi cặp OK của `u_hist` trong view chưa che đều có trong `random_ac/history.parquet`.
- [ ] **Step 2:** `.venv\Scripts\python.exe -m pytest tests/integration/test_demo_bundle.py -q` → FAIL vì `pers.demo.bundle` chưa có.
- [ ] **Step 3:** Hiện thực `src/pers/demo/bundle.py` theo Interfaces ở trên.
- [ ] **Step 4:** Chạy lại → PASS; rồi `.venv\Scripts\python.exe -m pytest -q` → không test cũ nào hỏng.
- [ ] **Step 5:** Commit `feat(demo): package and verify prepared demo bundle`.

### Task 2: Runtime chấm điểm cho demo

**Files:**
- Create: `src/pers/demo/runtime.py`
- Test: `tests/integration/test_demo_runtime.py`

**Interfaces:**
- Consumes: `DemoBundle`, `ContextBundle`, `Sample`, `handle_key`, `MODELS` (Task 1).
- Produces:
  - `@dataclass(frozen=True) DemoItem(problem_id: str, name: str, tags: tuple[str, ...], rating: int | None, url: str, score_source: str, reasons: tuple[str, ...], gap: float | None, band_position: str | None)`
  - `@dataclass(frozen=True) DemoResult(result_mode: str, context: str, model: str, data_as_of: datetime, fallback_flags: tuple[str, ...], candidates_after_filter: int, proficiency_estimate: int | None, challenge_band: tuple[float, float] | None, items: tuple[DemoItem, ...])`
  - `class DemoRuntime`: `from_bundle(bundle: DemoBundle) -> DemoRuntime`; `info() -> dict` (đúng `DemoInfo` trong `types.ts`, không có `user_id`); `resolve(context: str, *, handle: str | None, sample_id: str | None) -> str | None`; `recommend(context: str, model: str, user_id: str | None, k: int, filters: Mapping) -> DemoResult`
  - `class UnknownSample(ValueError)` khi `sample_id` không thuộc context.
  - `DemoRuntime.unavailable(context: str, model: str) -> DemoResult`: kết quả `unavailable_offline` rỗng, dùng khi handle không tra được.
  - `band_position(rating: int | None, proficiency: float | None, low: float, high: float) -> str | None` (hàm module, dùng trong `recommend` và test biên).

**Dựng mỗi context lúc khởi động** (không train):
- View: dựng `AsOfDataset` từ `<context>/view/manifest.json` (đọc manifest như `load_stage` làm, vì view Random có `artifact_kind` khác) rồi gọi `_read_view(view, include_events=False)`.
- `profiles = build_profiles(view, users, profiles_config)`; `content = train_content(view, profiles, content_config)`; `popularity = train_popularity(view)`.
- BPR thô: `ModelBundle('bpr', 'bpr', view.cutoff, view.snapshot_id, view.view_id, 'bpr', BprScorer(uf, itf, user_index, item_index, None), {...})`, với index `{id: i}` theo thứ tự mảng `users`/`items` trong npz, mảng đặt `setflags(write=False)`.
- Model demo: `bpr` = BPR thô với `fallback=content.scorer` (như runner Test); `hybrid` = `train_hybrid(view, profiles, bpr_raw, hybrid_config)`; `als` = `ModelBundle('als', 'als', ..., 'als', AlsScorer(..., fallback=content.scorer), {})`.
- Band: `_load_band(profiles_config)` (cùng band evaluator dùng cho Band Ratio).
- Catalog hiển thị: `{row['problem_id']: row for row in tables['problems']}` dựng một lần (chính là `catalog` mà `recommend_many` tự dựng).
- History: đọc `history.parquet` một lần thành `dict[user_id, list[tuple[verdict, problem_id]]]`.
- Partition ứng viên: temporal dùng `_candidate_catalog(view, tables)`; random_ac dùng `({pid: problem_row for pid in catalog_ids}, {}, counts)` với `counts` đủ khóa như `_candidate_catalog` trả.

**Mỗi request:**
- `user_id is None` → danh sách chung: `_build_candidates(view, 'generic', filters, {'events': []}, catalog=partition)`, chấm bằng `popularity` qua `recommend`; `result_mode='generic_fallback'`, không năng lực, mọi `band_position=None`, `reasons=()`.
- `user_id` không thuộc `users` → `result_mode='unavailable_offline'`, `items=()`, `candidates_after_filter=0`.
- Còn lại: events của user lấy từ dict history (`[dict(user_id=u, verdict=v, problem_id=p) ...]`), rồi `_build_candidates(view, user_id, filters, {'events': rows}, catalog=partition)`, rồi `pers.recommendation.service._rank(RecommendationRequest(user_id, k, filters, bundle.model_id), bundle, candidate_set, view, catalog)`. Không gọi `recommend()` mỗi request: `recommend_many` chạy `_read_view` (băm toàn bộ file view, quét events) mỗi lần gọi; `_rank` là đúng hàm nó kết thúc ở đó, runner Test cũng dùng nội bộ `service` theo cách này. Danh sách chung đi cùng đường `_rank`.
- `gap` và `band_position`: `proficiency, _ = effective_proficiency(profile, item.tags)`; `gap = rating - proficiency` (float, giữ nguyên dấu, None khi thiếu); `within` khi `low <= gap <= high`, `below` khi `gap < low`, `above` khi `gap > high`; rating hoặc proficiency None → None (giống `_user_evaluation`).
- `proficiency_estimate = round(profile.global_proficiency)` hoặc None; `challenge_band = (low, high)` chỉ khi năng lực khác None.
- Thành phần điểm từ `score_source`: `bpr`/`als` → `{cf}`; `cold_item` → `{}`; nguồn bắt đầu `user_fallback_` (BPR) hoặc `user_fallback:` (ALS) → bỏ tiền tố rồi theo phần Content (`content` → `{topics, difficulty}`, `content_topic_only` → `{topics}`, `content_difficulty_only` → `{difficulty}`); `hybrid` → `{cf, topics, difficulty}`; `hybrid_available_NN` → bit 1 cf, 2 topics, 4 difficulty của `NN`. Lý do giữ `topics` chỉ khi tag bài giao `profile.topic_preferences` khác rỗng; giữ `difficulty` chỉ khi `band_position == 'within'`; thứ tự `cf, topics, difficulty`.
- `fallback_flags` (sắp xếp, không trùng): `missing_user_factor` khi `user_id` không có trong user index CF của model đó (index BPR cho `bpr` và `hybrid`, index ALS cho `als`), xác định trực tiếp từ index chứ không suy từ nguồn điểm (Hybrid với user không có factor ra nguồn `hybrid_available_06`, không có bit 8); `cold_item` nếu có `cold_item` hoặc bit 16; `partial_components` nếu có `hybrid_available_`; `missing_score` nếu có điểm None; `no_proficiency` nếu `global_proficiency is None`. `result_mode = 'fallback'` khi có `missing_user_factor`, ngược lại `'personalized'`.
- `url`: `https://codeforces.com/problemset/problem/{contest_id}/{problem_index}` khi `contest_id < 100000`, ngược lại `https://codeforces.com/gym/{contest_id}/problem/{problem_index}`; `name` từ problems view.

- [ ] **Step 1: Viết test thất bại** (dùng `load_bundle(package_demo(demo_sources).parent)`):
  - `test_temporal_ranking_matches_shared_service`: với `u_hist`, mỗi model, có và không có filter: `[i.problem_id for i in result.items]` bằng danh sách từ hàm public `recommend(..., build_candidates(view, 'u_hist', filters))` với cùng ModelBundle (giữ so sánh với đường public để chứng minh `_rank` cho cùng kết quả).
  - `test_gap_matches_evaluator_definition`: với mỗi item có rating, `gap == rating - effective_proficiency(profile, tags)[0]`.
  - `test_random_never_returns_full_history_accepted`: với mọi user/model của random_ac, không item nào thuộc tập OK của user trong view chưa che, kể cả cặp bị giữ lại ở stage test.
  - `test_band_position_edges`: `band_position(1600, 1600.0, 0, 200) == 'within'`, `band_position(1800, 1600.0, 0, 200) == 'within'`, `band_position(1599, 1600.0, 0, 200) == 'below'`, `band_position(1801, 1600.0, 0, 200) == 'above'`, `band_position(None, 1600.0, 0, 200) is None`, `band_position(1600, None, 0, 200) is None`.
  - `test_proficiency_and_band_same_for_all_models`: `proficiency_estimate` và `challenge_band` giống nhau giữa `hybrid`, `als`, `bpr` cho cùng user/context.
  - `test_cold_user_gets_fallback_without_band`: `u_cold`, với **cả ba** model → `result_mode == 'fallback'`, `'missing_user_factor' in fallback_flags`, `proficiency_estimate is None`, `challenge_band is None`, mọi `band_position is None`.
  - `test_tag_filter_is_any_of`: lọc `['dp', 'greedy']` trả cả bài chỉ có `dp` lẫn bài chỉ có `greedy`.
  - `test_filters_can_empty_the_list`: `rating_min` cao hơn mọi rating → `items == ()`, `candidates_after_filter == 0`, `result_mode` vẫn là chế độ cá nhân hóa.
  - `test_unknown_user_is_unavailable_offline` và `test_generic_list_has_no_band_and_no_accepted_claim` (`result_mode == 'generic_fallback'`, `reasons == ()`).
  - `test_handle_lookup_ignores_case`: `resolve('temporal', handle='HIST_USER', sample_id=None) == 'u_hist'`; handle lạ → None; `sample_id` của tab kia → `UnknownSample`.
  - `test_info_exposes_no_user_ids`: chuỗi JSON của `info()` không chứa `u_hist`, `u_few`, `u_cold`.
- [ ] **Step 2:** `.venv\Scripts\python.exe -m pytest tests/integration/test_demo_runtime.py -q` → FAIL (module chưa có).
- [ ] **Step 3:** Hiện thực `src/pers/demo/runtime.py`.
- [ ] **Step 4:** Chạy lại → PASS; chạy cả bộ `pytest -q` → PASS.
- [ ] **Step 5:** Commit `feat(demo): runtime scoring over the shared recommendation service`.

### Task 3: FastAPI, CLI và dependency

**Files:**
- Create: `src/pers/demo/api.py`
- Modify: `src/pers/cli.py` (thêm `package-demo`, `serve-demo`)
- Modify: `pyproject.toml` (thêm `"uvicorn>=0.30,<1"` vào `dependencies`)
- Test: `tests/integration/test_demo_api.py`

**Interfaces:**
- Consumes: `load_bundle`, `package_demo`, `BundleError` (Task 1); `DemoRuntime`, `UnknownSample` (Task 2).
- Produces: `create_app(bundle_dir: Path | None, static_dir: Path | None = None) -> FastAPI`.

- Nạp bundle và `DemoRuntime` ngay trong `create_app`; lỗi (`BundleError`, `OSError`, `ValueError`) được giữ lại, khi đó mọi route `/api/*` trả 503 `{"error": {"code": "bundle_unavailable", "message": ...}}`.
- `GET /api/demo` → `runtime.info()`.
- `POST /api/recommendations`: `sample_id` → `runtime.resolve`; `handle` → `runtime.resolve`, không tra được thì trả `runtime.unavailable(context, model)`; không có cả hai → `runtime.recommend(..., user_id=None, ...)` (danh sách chung). Body Pydantic `extra='forbid'`: `context: Literal['temporal','random_ac']`, `model: Literal['hybrid','als','bpr']`, `handle: str | None` (pattern `^[A-Za-z0-9_.-]{3,24}$`), `sample_id: str | None` (≤ 64 ký tự), `k: int` (1–10), `tags: list[str]` (mặc định rỗng, ≤ 50), `rating_min`, `rating_max: int | None` (≥ 0). Có cả `handle` và `sample_id`, hoặc `rating_min > rating_max` → 422. `UnknownSample` → 422.
- 422 luôn có dạng `{"error": {"code": "invalid_request", "message": <câu tiếng Việt>}}` (handler cho `RequestValidationError`).
- Response JSON đúng tên trường `RecommendationResponse` trong `frontend/src/types.ts` (kể cả trường mới `gap` của mỗi item, Task 4); `challenge_band` là `{"low", "high"}` hoặc null; `data_as_of` ISO 8601 có `Z`.
- `static_dir` khác None: `app.mount('/', StaticFiles(directory=static_dir, html=True))` **sau** khi đăng ký route `/api`.
- CLI: `package-demo --config PATH` gọi `package_demo`, in đường dẫn manifest; `serve-demo --bundle DIR [--static DIR] [--port 8000]` chạy `uvicorn.run(create_app(...), host='127.0.0.1', port=port)`, import uvicorn trong nhánh lệnh. Mặc định `--static` là `frontend/dist` nếu thư mục tồn tại. Config trong `configs/archive/` bị từ chối như các lệnh khác.

- [ ] **Step 1: Viết test thất bại** (`TestClient(create_app(bundle_dir))`):
  - `test_demo_info_shape`: hai context, mỗi context có `default_model == 'hybrid'`, ba model, `samples` không có `user_id`.
  - `test_api_and_offline_ranking_match`: cùng input, `problem_id` trong response bằng `DemoRuntime.recommend` gọi trực tiếp.
  - `test_invalid_requests_are_422`: `k=0`, `k=11`, `model='itemknn'`, handle `'a b'`, có cả handle lẫn sample_id, `rating_min > rating_max`, trường lạ `cutoff`; body đều có `error.code == 'invalid_request'`.
  - `test_sample_from_other_context_is_422`.
  - `test_unknown_handle_returns_offline_domain_state`: 200, `result_mode == 'unavailable_offline'`, không phải 404.
  - `test_incompatible_bundle_is_503`: bundle bị sửa một byte → cả hai endpoint trả 503 `bundle_unavailable`.
  - `test_requests_never_call_network_or_train`: sau khi tạo app, monkeypatch `pers.models.bpr.train_bpr`, `pers.models.als.train_als`, `httpx.Client.send`, `socket.create_connection` thành hàm raise; gửi request cho cả ba model vẫn 200.
  - `test_static_mount_does_not_shadow_api`: `static_dir` có `index.html`; `GET /` trả HTML, `GET /api/demo` vẫn JSON.
  - `test_cli_parses_demo_commands`: `main(['package-demo', '--config', str(cfg)])` trả 0 và in đường manifest; `serve-demo` với `uvicorn.run` bị monkeypatch nhận `host == '127.0.0.1'`.
- [ ] **Step 2:** Chạy `pytest tests/integration/test_demo_api.py -q` → FAIL. Riêng test CLI `serve-demo` cần uvicorn: nếu môi trường chưa có, đánh `pytest.importorskip('uvicorn')` cho đúng test đó và báo người dùng chạy `uv lock` + `uv sync --locked --no-managed-python`.
- [ ] **Step 3:** Hiện thực `api.py`, sửa `cli.py`, thêm uvicorn vào `pyproject.toml` (không tự chạy `uv lock`/`uv sync`).
- [ ] **Step 4:** `pytest tests/integration/test_demo_api.py -q` → PASS (hoặc chỉ test uvicorn skip); `pytest -q` → PASS; `.venv\Scripts\python.exe -m pers.cli --help` liệt kê hai lệnh mới.
- [ ] **Step 5:** Commit `feat(demo): local FastAPI adapter and package/serve commands`.

### Task 4: Khớp giao diện với dữ liệu thật

**Files:**
- Modify: `frontend/src/types.ts`, `frontend/src/labels.ts`, `frontend/src/components/ControlPanel.tsx`, `frontend/src/components/ResultsPanel.tsx`, `frontend/src/components/ProblemItem.tsx`, `frontend/src/mock/mockApi.ts`, `docs/superpowers/specs/2026-12-03-demo-design.md`

- Help text của Tags: "Hiện bài có ít nhất một tag đã chọn." Mock lọc tag theo cùng quy tắc any-of.
- `FLAG_LABEL` có đúng các mã Task 2: `missing_user_factor`, `cold_item`, `partial_components`, `missing_score`, `no_proficiency`, mỗi mã một câu tiếng Việt; bỏ `content_fallback` và `few_history` (mock dùng `no_proficiency` cho User mẫu C thay cho mã cũ, B không gắn cờ).
- `sourceLabel`: `user_fallback…` → "Content (dự phòng)", `cold_item` → "Điểm sàn cho bài chưa có trong model", `hybrid_available_…` → "Hybrid (thiếu thành phần)", các giá trị cũ giữ nguyên.
- `types.ts`: thêm `gap: number | null` vào `RecommendedProblem`; mock trả `gap` khớp `band_position`.
- Badge rating của mỗi bài hiện cả chênh lệch: "Rating 1700 · trong vùng, +120" (dùng `formatSigned(Math.round(gap))`); `gap` null thì giữ như hiện tại.
- Dòng năng lực bỏ khoảng rating tuyệt đối. Hiện: "Năng lực ước lượng (proxy): **X** · Vùng thử thách: chênh rating **+low** đến **+high** so với kỹ năng ở các tag của từng bài." Lý do: vị trí từng bài tính theo kỹ năng theo tag (trung bình đã làm mượt), thường thấp hơn năng lực chung (phân vị P80/P90), nên khoảng tuyệt đối từ năng lực chung sẽ mâu thuẫn với nhãn từng bài.
- Cập nhật spec §5.6 (sketch và hai gạch đầu dòng về năng lực/vùng) cho khớp; người dùng đã được báo thay đổi này khi nhận plan.

- [ ] **Step 1:** Sửa các file theo các dòng trên.
- [ ] **Step 2:** `npm --prefix frontend run typecheck` → không lỗi.
- [ ] **Step 3:** Commit `fix(frontend): align labels and tag filter with the demo API`.

### Task 5: Config thật, tài liệu và bàn giao lệnh nặng

**Files:**
- Create: `configs/demo/cf5000-demo-v1.yaml` (CRLF)
- Modify: `docs/ARCHITECTURE.md` §4.1 và §13.1 (thêm `context`, `model`, `sample_id`, các trường năng lực/vùng; trỏ spec), `docs/superpowers/plans/phases/phase07-api-and-demo.md` (đường dẫn file thực tế `src/pers/demo/`, checklist P11 theo bằng chứng), `docs/PLAN.md` (P11 "Đang làm"), `configs/README.md` (một dòng cho `configs/demo/`)

Giá trị ghim (đã đo ngày 03/12/2026; kiểm lại trước khi ghi):

| Mục | Đường dẫn | sha256 |
| --- | --- | --- |
| temporal.scoring_view, random_ac.full_history_view | `data/splits/cf5000/temporal/as-of-2025-07-01/manifest.json` | `937681c2df8a63cd09a83607b3d2c097fed04f28b1f3135a0ab8ed990d5b0a65` |
| temporal.cohort | `data/frozen/cf5000-historical-v2/cohort.json` | `8ebbc5ffb008f049d9f58845953e4fa785ebebf343a9fef27e601281e1223e3b` |
| temporal.factors.bpr | `output/cf5000/temporal/test/cf5000-historical-v2-top50-v1/bpr-seed-0-factors.npz` | `9bf3436509c133790188b2d7885422a602d63d04b2ef70fd18d86b0e644dd552` |
| temporal.factors.als | `output/cf5000/temporal/test/cf5000-historical-v2-top50-v1/als-seed-0-factors.npz` | `27739b5846deed76e28ddedf12906dac25a13db5a0adac80b96cf397108d8729` |
| temporal.profiles_config | `configs/experiments/cf1000/temporal/p08-baselines-v1/profiles.yaml` | `8891f7b09042f4882eb51e0811af92250994d90d17277859cfa513058350c0ac` |
| temporal.content_config | `configs/experiments/cf1000/temporal/p08-baselines-v1/content.yaml` | `b6096965454e6853341a209b6652786561ed96fccb46977874c57920ec333162` |
| temporal.hybrid_config | `configs/experiments/cf5000/temporal/cf5000-historical-v2-six-methods-v1/hybrid.yaml` | `2a1e1e70782a603edf2c931b64c84b55cf41940c27d417292f2378d5cfa05b8f` |
| random_ac.benchmark | `data/benchmarks/random/cf5000-ac-pair-v1/manifest.json` | `c0d5fd80f5debbf4831cbb8e1918f71937942287f220e66a9b4f34a51850ed62` |
| random_ac.factors.bpr | `output/cf5000/random-ac/test/cf5000-random-ac-v1-test/test/seed-0-factors.npz` | `1096c3637e620a23e29f2158e620bc44adeb5d4c98c37642604dbb4ea09183b9` |
| random_ac.factors.als | `output/cf5000/random-ac/test/cf5000-itemknn-als-random-v1-test/test/als-seed-0-factors.npz` | `f54f92f7c1e19b718e10fd54b0a6df18530b4f1bf33b2c67ea080d1c03e96c72` |
| random_ac.profiles/content/hybrid_config | `configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/{profiles,content,hybrid}.yaml` | `3b980a6a519c8de3b15e54a962c3a5f098396dab974e72b0ad4a5aa39d93c7ce`, `abefc2b2205576d51eda91ae893155730867ffc3a53564d56c8392f7afd3f9f5`, `d8105dfdc5fc81a717cc658ce98ab5e9d09554b6563865eb384c152f5c1fb8d2` |
| handle_aliases | `data/processed/cf5000/normalized-v1/user_aliases.parquet` | `c153231be2a18320867080b7ee7087179d52d8aa7d6fa9774f4b476103356ac7` |

- Trước khi ghi config, đối chiếu sha256 của bốn file npz với digest mà manifest các run tương ứng đã ghi (`manifest.json` của run Test Temporal; `manifest.json` của hai run Random). Lệch thì dừng và báo người dùng.
- `bundle_id: cf5000-demo-v1`; description tiếng Việt lấy từ mock (`frontend/src/mock/mockApi.ts`).

- [ ] **Step 1:** Viết config (CRLF), chạy `.venv\Scripts\python.exe -c "import yaml; yaml.safe_load(open('configs/demo/cf5000-demo-v1.yaml', encoding='utf-8'))"` và kiểm CRLF bằng `file` hoặc đếm `\r\n`.
- [ ] **Step 2:** Cập nhật bốn tài liệu; `git diff --check`.
- [ ] **Step 3:** `pytest -q` → PASS. Commit `docs(demo): pin cf5000 demo config and record P11 contract`.
- [ ] **Step 4: Dừng và đưa người dùng các lệnh nặng** (PowerShell, từ gốc repo), kèm mục đích và dấu hiệu thành công:
  1. `uv lock` rồi `uv sync --locked --no-managed-python` (thêm uvicorn; thành công: không lỗi, `uv.lock` đổi).
  2. `Measure-Command { .\.venv\Scripts\python.exe -m pers.cli package-demo --config configs/demo/cf5000-demo-v1.yaml }` (thành công: in đường `artifacts/demo/cf5000-demo-v1/manifest.json`; báo thời gian và dung lượng thư mục).
  3. `npm --prefix frontend run build` (thành công: có `frontend/dist/index.html`).
  4. `.\.venv\Scripts\python.exe -m pers.cli serve-demo --bundle artifacts/demo/cf5000-demo-v1` rồi mở `http://127.0.0.1:8000`; báo thời gian khởi động, RAM (Task Manager) và thời gian phản hồi một request có/không bộ lọc (tab Network của trình duyệt).
- [ ] **Step 5:** Đọc kết quả người dùng báo, ghi bằng chứng vào `phase07-api-and-demo.md` (lệnh, bundle ID, số đo). Nếu phản hồi quá chậm để trình bày, đưa lại cho người dùng quyết định theo spec §7, không tự đổi sang tính sẵn.
