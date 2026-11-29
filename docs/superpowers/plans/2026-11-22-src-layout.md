# Kế hoạch tổ chức lại src

## Bàn giao cấu trúc mã nguồn

Các runner được gom theo Temporal, Random AC, selection và analysis dưới `pers.experiments`. Mã kiểm chứng checksum và nguồn gốc nằm ở `pers.core.provenance`, còn chuẩn bị nhãn Validation nằm ở `pers.evaluation.validation_preparation`.

- **Dùng tên module mới** trong [chỉ mục package](../../../src/pers/README.md). Các wrapper tương thích có trong thiết kế ban đầu đã được bỏ ở bước sau. Phần lịch sử bên dưới ghi cả hai giai đoạn.
- **Khi sửa runner hoặc import**, kiểm tra các test về bố cục module và ranh giới feature/label. Các lệnh và kết quả fixture đã chạy được giữ trong phần lịch sử.
- **Khi truy lại lượt cũ**, đọc source checksum trong manifest tại thời điểm chạy. Module đã đổi vị trí vẫn có thể khiến phép đối chiếu source pin báo khác. [Provenance helper](../../../src/pers/core/provenance.py)

<details>
<summary>Kế hoạch và checklist lúc triển khai</summary>

**Phạm vi:** phương án gom file và tách helper đã được người dùng duyệt trong hội thoại ngày 22/11/2026. Thực hiện trong workspace đang có thay đổi; giữ nguyên công việc trước đó, config/data/manifest đã công bố và trạng thái G3/Test. Không commit/push hoặc chạy pipeline thật.

**Thiết kế:** `experiments/{temporal,random_ac,selection,analysis}` chứa điều phối; `experiments/common.py` chứa report helpers; `experiments/execution.py` chứa guarded dispatch. `core/provenance.py` chứa checksum, môi trường, reference và xác định source root. Chuyển Validation preparation sang evaluation. Model Hybrid dùng hằng số top-k từ contracts. Giữ module cũ bằng wrapper, riêng `pers.experiments` trở thành package có lazy compatibility exports để không tự load nhánh nhãn khi import package.

- [x] Fixture RED: 16 ca fail trước khi có package/helpers mới, gồm import boundaries, wrapper identity và provenance.
- [x] Chuyển 12 module theo thiết kế, sửa internal imports, tách helper dùng chung; giữ thuật toán/chữ ký/hành vi.
- [x] Cập nhật source pinning và kiểm tra reuse fail-closed khi source cũ khác source mới; cập nhật imports fixture và tài liệu/lệnh hiện hành.
- [x] Chạy tests fixture cho imports, data/freeze, runners/selection/analysis, compatibility CLI help; kiểm tra diff, liên kết và config checksums.

**Review:** wrapper không tạo bản sao implementation; trainer/profile/scorer không import nhãn; không giảm phạm vi source checksums khi runner xuống thư mục sâu; không tự coi source khác là được phép reuse; không sửa checksum hoặc nội dung artifact cũ. Package `__init__.py` không eager import module con. Không tạo module demo chưa được triển khai.

## Bằng chứng kiểm chứng 22/11/2026

Các lệnh chạy từ gốc repository với `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider` và `-q`:

| Nhóm file test | Kết quả thực chạy |
| --- | --- |
| `tests/integration/test_src_layout.py`, `test_package_imports.py` (ban đầu) | 21 pass, 13,00 giây |
| Nhóm layout/import/CLI, experiment-config, BPR selection/diagnostics, cohort analysis | 78 pass; 1 fail do fixture CLI dùng đường dẫn template trước layout config, đã sửa và chạy lại đạt |
| `tests/core`, data freeze/multi-source/merge/random, integration relative-paths/validation-boundary | **191 pass**, 351,10 giây |
| Evaluation Hybrid/profiles/Proficiency/relevance/catalog/pilot và environment CLI | 143 pass; 2 fail do fixture profile dùng đường dẫn template cũ, đã sửa và chạy lại đạt |
| Integration models/Hybrid/Proficiency/dual/random/additional-CF/BPR audit | 221 pass; 1 fail do đường dẫn template cũ và 1 setup error do sửa test trong khi freeze ghim cả tests; các ca này đã chạy lại đạt với code/tests ổn định |

Lệnh cuối chạy đúng các ca liên quan đến bản sửa lazy exports và mọi ca lỗi ở trên:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/integration/test_src_layout.py tests/integration/test_package_imports.py tests/integration/test_environment_cli.py tests/evaluation/test_profiles_evaluation.py::test_checked_in_config_declares_grid_and_is_not_runnable tests/evaluation/test_profiles_evaluation.py::test_checked_in_config_has_no_resolved_band tests/integration/test_models_experiments.py::test_committed_pending_template_is_refused_before_any_run tests/integration/test_models_experiments.py::test_save_factors_requires_boolean -q --junitxml=artifacts/maintenance/src-layout-v1/final-checks.xml
```

**43 pass, 65,52 giây**. Không còn ca lỗi chưa xử lý trong các nhóm đã chạy; không tuyên bố đã chạy toàn bộ suite.

Review độc lập phát hiện `__getattr__` rộng có thể nạp runner khi `from pers.experiments import temporal`; fixture mới xác nhận RED, sau đó giới hạn export theo allowlist. Reviewer kiểm tra lại bằng process mới: đạt, không còn Important/Critical trong phạm vi reorganization.

Compile toàn bộ 68 module, kiểm tra source links và `git diff --check`: đạt. Đối chiếu **77 YAML/JSON config** trước/sau: nguyên bytes. Bằng chứng nhỏ cục bộ tại `artifacts/maintenance/src-layout-v1/` gồm mapping module, baseline config hashes, source inventory, verification và JUnit XML. Không chạy dữ liệu thật, không thay manifests/G3/Test hoặc commit/push.

## Cập nhật phạm vi: bỏ lớp tương thích

Theo yêu cầu tiếp theo của người dùng, xóa 11 wrapper cũ và legacy exports trong `experiments/__init__.py`; chỉ giữ module mới. Cập nhật hai dynamic import trong fixture path tests, kiểm tra CLI theo entry point mới và tài liệu hiện hành. Các bằng chứng wrapper ở trên ghi lại giai đoạn trước khi yêu cầu thay đổi; không mô tả trạng thái source hiện tại. Config, dữ liệu và manifest cũ giữ nguyên.

Kiểm chứng sau khi bỏ wrapper: nhóm layout/package-imports/core-paths/environment-CLI có 62 pass và 1 fixture còn import từ `pers.data`; chuyển sang `pers.evaluation`, chạy lại ca đó đạt (1 pass). Rà AST phát hiện thêm các import dạng `from pers import dual_evaluation` và một import Validation preparation trong fixture merge; đã chuyển sang package mới. Chạy `tests/integration/test_dual_evaluation.py` và `tests/data/test_merge.py::test_preparation_rejects_config_mutation_during_initial_load`: **19 pass, 59,45 giây**. Tổng cộng 82 ca liên quan đã đạt sau khi xử lý các import cũ. Rà import cũ toàn bộ source/tests và tham chiếu hiện hành ngoài tài liệu kế hoạch lịch sử: không còn; `git diff --check` đạt. Gốc `src/pers/` chỉ còn bốn file Python: `__init__.py`, `cli.py`, `environment.py`, `profiles.py`.

</details>
