# Phase 8 — Tái lập, báo cáo, paper và bàn giao

[← PLAN tổng](../../../PLAN.md) · [Phase 7](phase07-api-and-demo.md)

- Phiên bản bộ kế hoạch: **0.12**; cập nhật 26/10/2026.
- **Trạng thái:** P13 đang làm. Đã có EDA cho hai bộ dữ liệu, tài liệu Related Work và hồ sơ tái lập Temporal Test từ P10. Chưa nghiệm thu báo cáo, slide, hướng dẫn bàn giao hoặc G4. [EDA](#eda-handoff) · [Related Work](../../../REFERENCES.md) · [Hồ sơ P10](phase06-test-and-analysis.md#p10)
- **Cơ sở:** [PRD](../../../PRD.md), [Architecture](../../../ARCHITECTURE.md), [References](../../../REFERENCES.md). Đọc cùng [AGENTS.md](../../../../AGENTS.md).
- **Quy ước:** đường dẫn code/config/artifact tính từ gốc repository; lệnh chưa hiện thực là mục tiêu triển khai, không phải bằng chứng đã chạy. Checkbox chỉ đổi khi có kiểm chứng.

## Thứ tự thực hiện

| Bước | Việc thực hiện | Bằng chứng cần bàn giao |
| --- | --- | --- |
| 1. Báo cáo và slides | Hoàn thiện phần dữ liệu từ EDA, phần phương pháp từ thiết kế đã duyệt và phần kết quả, giới hạn từ P10. Có thể làm song song với Phase 7. | Mỗi bảng và biểu đồ kết quả truy được về run hoặc manifest nguồn. [Project Summary](../../../project_summary.md) · [Manifest EDA](../../../../output/eda-v2/manifest.json) |
| 2. Hướng dẫn tái lập | Viết cách cài môi trường, nhận đầu vào theo quyền chia sẻ và chạy pipeline/demo theo từng cấu hình đã chốt. | Hướng dẫn đã được kiểm tra cùng lockfiles, manifest và checksum cần thiết. [Checklist P13](#p13) |
| 3. Diễn tập và review G4 | Dùng kết quả nghiệm thu P11/P12 để diễn tập và tổng hợp hồ sơ. Ghi trạng thái paper theo yêu cầu giảng viên và bằng chứng thực tế. | Báo cáo, slides, hướng dẫn tái lập, hồ sơ demo và quyết định G4. [Phase 7](phase07-api-and-demo.md) · [Checklist G4](#acceptance) |

## 1. Mục tiêu và điều kiện bắt đầu

**Mục tiêu:** Hoàn thiện đầu ra môn học và hồ sơ tái lập; xử lý mục tiêu paper theo điều kiện đã xác nhận.

**Điều kiện bắt đầu:** Viết bản thảo từ Phase 1; phần kết quả lấy từ Phase 6, phần demo/nghiệm thu từ Phase 7. G4 chỉ hoàn tất khi các đầu ra bắt buộc đã có.

**Công việc:** P13. Chi tiết và đầu ra từng gói ở dưới.

## 2. Các gói việc

<a id="p13"></a>

### P13 — Tái lập, báo cáo môn học, paper và bàn giao

**Thời điểm/phụ thuộc:** Phase 8 hoàn tất tuần 6 sau P10–P12; related work, ghi chú phương pháp và bản thảo được làm xuyên suốt từ tuần 1.

**Files:** cập nhật `README.md`; bổ sung `REFERENCES.md` chỉ khi có nguồn đã xác minh. Báo cáo/slide/paper theo định dạng và vị trí được thống nhất khi chốt yêu cầu môn học; PLAN không tự tạo thêm các tài liệu này ở bước hiện tại.

**Giao diện đầu ra:** chỉ đọc các run đã hoàn tất và manifest được khóa; bảng/figure truy vết tới run/config, không chép số liệu thủ công không có nguồn.

- [ ] Hoàn thiện mô tả dữ liệu, sampling, temporal protocol, Candidate Coverage/gate, Quantile-based Proficiency, baselines/fusion/ablation, metric definitions và nguồn tham khảo. Xác minh metadata/toàn văn nguồn trích dẫn trước khi hoàn thiện bibliography.
- [ ] Viết kết quả và giới hạn từ P10: selection bias, lịch sử/verdict/metadata chưa xác minh, mất mẫu, proxy difficulty và tính phụ thuộc giữa Difficulty scorer/Challenge-Band Ratio. Phân biệt đủ bốn khái niệm nghiên cứu; không tuyên bố learning improvement hoặc tính mới chưa được kiểm chứng.
- [ ] Ghi hướng dẫn cài từ lockfiles, khôi phục snapshot/manifests theo quyền chia sẻ, chạy pipeline/Validation/Test, đóng gói và mở demo. Tái lập trên môi trường sạch phù hợp hoặc theo kịch bản kiểm tra độc lập với artifacts không được ghi đè.
- [ ] Diễn tập demo FR/NFR, kiểm tra không đưa raw data/handle mapping/artifacts lớn vào Git mặc định; ghi chính sách chia sẻ/lưu giữ đã xác nhận, checksum và giới hạn tái lập nếu dữ liệu không thể tái phân phối.
- [ ] Hoàn thiện báo cáo/slide và review G4. Với paper, chốt venue/loại submission/hạn/chi phí/tác giả theo quy định giảng viên từ sớm; chỉ submit khi các điều kiện đã được xác nhận và có chỉ dẫn cho thao tác nộp, lưu bằng chứng thực tế. Không đánh dấu đã submit khi mới có PDF/bản thảo.

**Đầu ra/G4:** repo và demo đã nghiệm thu, báo cáo/slides, hồ sơ tái lập; paper và bằng chứng nộp nếu mục tiêu điểm cộng được thực hiện. Không yêu cầu accept hoặc metric tăng để kết luận hoàn thành đồ án theo phạm vi đã duyệt.

## 3. Điều kiện hoàn thành và xử lý khi chưa đạt

**Điều kiện hoàn thành Phase 8:** G4 review báo cáo/slides, repo/hướng dẫn tái lập và demo đã nghiệm thu. Paper ghi riêng đúng trạng thái và bằng chứng submission; chưa chốt venue không được gọi là đã đạt mục tiêu điểm cộng.

**Nếu chưa đạt:** Giữ nguyên kết quả thật/giới hạn và bổ sung bằng chứng còn thiếu. Nếu đầu ra môn học hoặc điều kiện paper chưa rõ, xác nhận đúng phần đó; không thêm mô hình/tính năng để bù việc chưa hoàn tất.

## 4. File và hợp đồng cần tra cứu

| Đường dẫn dự kiến | Trách nhiệm | Gói sở hữu |
| --- | --- | --- |
| `README.md` | Hướng dẫn môi trường, pipeline, tái lập và chạy demo | Cập nhật dần; nghiệm thu P13 |

Các file ở bảng là bản đồ trách nhiệm; chỉ tạo hoặc sửa trong gói đã được giao. Hợp đồng chung theo [Architecture §4](../../../ARCHITECTURE.md), lưu trữ/provenance theo [§5](../../../ARCHITECTURE.md). Không chép lại định nghĩa domain hoặc thiết kế nghiên cứu ở đây.

## 5. Trạng thái bàn giao và bước tiếp theo

Đã có đầu vào để viết báo cáo, slides và chuẩn bị hướng dẫn tái lập. Hoàn tất hồ sơ G4 sau khi P11/P12 bàn giao bằng chứng chạy demo offline.

<a id="eda-handoff"></a>

### EDA mô tả hai bộ dữ liệu — 02/12/2026

Theo yêu cầu người dùng và tài liệu `EDA.pdf`, đã viết [notebook EDA](../../../../notebook/eda/eda.ipynb) bằng các bước SQL/Python đơn giản, có Markdown tiếng Việt ngắn gọn.

- Phạm vi: toàn bộ lịch sử quan sát của cf1000/cf5000; đọc trực tiếp ba bảng Parquet bằng DuckDB, dùng cohort đủ 1.000/5.000 user và catalog `current_api` chung mới nhất của bộ 5.000. Metadata hiện tại chỉ phục vụ EDA, không thay dữ liệu as-of, protocol hoặc cấu hình mô hình.
- Đã chạy đủ **23 ô code**, không có ô lỗi. Tổng submission duy nhất **685.948 / 3.368.187** khớp hồ sơ nguồn; giữ riêng submission duy nhất và cặp user–submission đã xác minh, user 0 tương tác, team, dữ liệu thiếu và xung đột verdict.
- Đầu ra bản đầu: `output/eda/summary.csv`, `audit.csv`, `source-check.csv`, `comments.md`, `manifest.json` và **20 PNG 300 DPI** trong `figures/cf1000/`, `figures/cf5000/`. Đã xem cả 20 hình. Manifest ghi checksum đầu vào, nguồn/thời điểm catalog UTC, revision, checksum source notebook và phiên bản thư viện. [Manifest bản đầu](../../../../output/eda/manifest.json)
- Kiểm chứng: `C:/Users/edric/AppData/Local/Temp/pers-eda-env/Scripts/python.exe -X utf8 output/eda/verification/fixture_check.py` — **18 assertions trên fixture tổng hợp PASS**, kiểm tra khử trùng, tie-break, timestamp, attribution/team, user 0 tương tác, catalog mới nhất và tag phân biệt; tất cả ô code compile được. `nbformat.validate` PASS. Notebook đã thực thi bằng `nbclient` qua script tạm `C:/Users/edric/AppData/Local/Temp/run_pers_eda.py`; dependencies/cách Run All được ghi ngay đầu notebook.
- Giới hạn tài nguyên: hai lượt đầu vượt mức 512 MB/1 GB tại bước window khử trùng. Bản hoàn tất dùng DuckDB một luồng, giới hạn 1 GB, database trên đĩa tạm và 16 nhóm submission ID; không lấy mẫu hoặc bỏ submission để chạy được. Không chạy lại thí nghiệm, tuning Test hay đánh dấu hoàn tất P13/G4 từ đầu ra EDA này.

**Bổ sung môi trường notebook — 02/12/2026:** sau báo lỗi `numpy.dtype size changed`, kiểm tra Python mới trong `.venv` thấy NumPy 1.26.4/pandas 2.3.3 đã import được; kernel đang mở cần restart sau khi đổi thư viện. Đã cài Matplotlib 3.10.9 còn thiếu, cập nhật ô hướng dẫn cài đặt theo môi trường `.venv` (DuckDB 1.5.6) và ghi rõ Restart Kernel → Run All. Kiểm tra trực tiếp bằng `.venv/Scripts/python.exe` gồm imports, `numpy.random`, DuckDB → pandas, sparse matrix và render Matplotlib; không chạy lại toàn bộ EDA hoặc ghi đè manifest/kết quả của lượt chạy trước. Checksum source trong manifest cũ thuộc notebook trước lần sửa hướng dẫn này.

**Chỉnh cách vẽ:** Hình 01 và 02 chia khoảng 100 submission và 50 bài AC, có cột riêng cho nhóm từ 1.000 submission hoặc 500 bài AC trở lên. Hình 06 tách từng lần nộp từ 1 đến 5 và nhóm 6+. Hình 10 thêm trung vị theo rating. Kiểm tra cú pháp 23 ô code, tìm đường dẫn từ hai thư mục chạy và kiểm tra dữ liệu truyền vào tám lượt vẽ bằng fixture tổng hợp. Lượt chạy trên dữ liệu thật đã có [manifest](../../../../output/eda-v2/manifest.json) với checksum khớp source notebook, đủ 20 PNG 300 DPI và các bảng `summary.csv`, `audit.csv`, `source-check.csv` khớp số liệu của bản trước.

Bằng chứng chi tiết lưu trong run manifest/artifacts bất biến; chỉ cập nhật kết luận và đường dẫn tại Phase này. Khi thay đổi trạng thái tổng thể hoặc phát sinh blocker, đồng bộ hàng tương ứng ở [PLAN](../../../PLAN.md); quyết định còn mở và G1–G4 theo PLAN §4.

<a id="acceptance"></a>

## 6. Công việc xuyên suốt và nghiệm thu cuối

<a id="crosscutting"></a>

### 6.1. Công việc làm dần

Các việc này thuộc P01/P13 và các gói sở hữu artifact, không tạo thêm nhánh tính năng hoặc yêu cầu phải thực hiện đồng thời bằng nhiều người.

| Nhóm việc | Thực hiện ở đâu | Bằng chứng cần giữ |
| --- | --- | --- |
| Related work và tính mới | Bắt đầu Phase 1; cập nhật khi thiết kế/kết quả thay đổi | Nguồn đã đọc, metadata/toàn văn xác minh, khác biệt nhiệm vụ/dữ liệu/protocol; chưa giả định có đóng góp mới |
| Viết báo cáo/paper | Phase 2–3 viết dữ liệu/protocol, Phase 4–5 viết phương pháp, Phase 6 thêm kết quả/giới hạn, Phase 8 hoàn thiện | Bản thảo dựa trên phiên bản thiết kế và run ID, không tự điền số liệu |
| Reproducibility và Data Governance | Mỗi gói thu/xử lý/train/evaluate/package | Manifest, checksum, config/seed/environment/code revision, exclusion counts và policy lưu/chia sẻ |
| Kiểm tra nguồn lực | Sau pilot và các lần train/score/build quan trọng | Request/time/RAM/dung lượng thực đo; điều chỉnh kế hoạch có review khi ảnh hưởng phạm vi/protocol |
| Venue và quy định điểm cộng | Từ tuần 1, ưu tiên chốt tuần 2; theo dõi tới Phase 8 | Xác nhận giảng viên, điều kiện venue/tác giả/chi phí và bằng chứng nộp thực tế nếu có |

### 6.2. Truy vết và checklist nghiệm thu G4

| Yêu cầu | Phase | Gói/đầu ra chứng minh |
| --- | --- | --- |
| FR-01 | Phase 7 | P11/P12: handle có dữ liệu, ít dữ liệu, sai định dạng, ngoài dataset được phân biệt |
| FR-02 | Phase 2, 4, 7 | P04/P08/P11/P12: candidates đã mở Practice/chưa AC tại cutoff, tối đa 10 bài không trùng; generic fallback tách riêng |
| FR-03 | Phase 2, 7 | P03/P11/P12: metadata/link và trạng thái thiếu rating |
| FR-04 | Phase 4, 5, 6, 7 | P07–P12: giải thích từ component score/evidence, không tạo nhận định năng lực hoặc xác suất giả |
| FR-05 | Phase 2, 4, 7 | P04/P08/P12: lọc tags/rating đúng, thiếu ứng viên trả số thực có |
| FR-06 | Phase 4, 7 | P07/P08/P11/P12: unknown proficiency, cold-start, offline unavailable/generic fallback |
| FR-07 | Phase 7 | P11/P12: bundle tương thích, React build + API localhost không cần Internet |
| NFR-01 | Phase 1, 3, 5, 6, 7, 8 | P01/P06/P09/P10/P11/P13: lockfiles, snapshot/run manifests, mappings, seeds, checksums và hướng dẫn tái lập |
| NFR-02 | Phase 2, 3, 8 | P02/P03/P06/P13: raw giữ participantType/provenance, internal IDs và chính sách dữ liệu |
| NFR-03 | Phase 2, 7 | P02/P11/P12: checkpoint/retry, API/UI loading/error và fallback |
| NFR-04 | Phase 2, 3, 5, 6 | P03–P06/P09/P10: temporal audit, Candidate Coverage/gate, labels tách biệt và khóa trước Test |
| NFR-05 | Phase 1, 3, 4, 7 | P01/P06/P08/P11/P12: stack CPU cục bộ, đo tài nguyên, một backend và frontend cùng repository |

- [ ] G1 có Pilot Review và quyết định về kế hoạch thu thập tiếp; G2 có Main Dataset/Protocol Review với evidence, ngưỡng/phạm vi và Feasibility Gate PASS còn hiệu lực trước thực nghiệm chính. Không coi quyết định thu thêm ở G1 là Gate PASS.
- [ ] G3 có báo cáo Validation về Proficiency/band và warm/fallback theo Architecture §11.4–11.5; khóa policy/config/reference estimator/band/nhóm/analysis plan trước Test. P10 thực hiện báo cáo warm/fallback đã khóa, không lựa chọn lại bằng Test.
- [ ] Có kết quả thật của ba Baseline, Hybrid và bốn nhánh ablation, tương đương sáu cấu hình scoring; mọi cấu hình dùng cùng điều kiện đánh giá đã chốt.
- [ ] Có đủ năm metrics/phân tích, counts/mẫu số/missing/fallback và bootstrap/seed reporting; kết luận không vượt bằng chứng offline.
- [ ] Demo nghiệm thu đủ FR/NFR, gồm ngắt Internet, handle ngoài dataset, thiếu embedding/năng lực, hết ứng viên và response cũ.
- [ ] Có manifests, môi trường, hướng dẫn chạy và kiểm chứng tái lập; báo cáo/slides truy vết được kết quả.
- [ ] Trạng thái paper được ghi đúng: đang xác nhận venue, bản thảo, hoặc đã submit có bằng chứng; không tự đánh dấu hoàn thành điểm cộng.

### 6.3. Tình huống kiểm chứng xuyên suốt

| Tình huống dễ sai | Kỳ vọng | Gói kiểm chứng |
| --- | --- | --- |
| Retry/trang chồng lặp hoặc offset dịch trong khi crawl | Không nhân đôi sự kiện, không báo đủ lịch sử khi chưa đối chiếu; raw versions vẫn giữ | P02/P03 |
| Contest AC xảy ra trong tương lai trước Practice AC | Không là nhãn Practice; vẫn có thể là candidate tại cutoff nếu chưa AC và đủ điều kiện khác | P04 |
| Chỉ có rating/tags/verdict hiện tại hoặc thiếu bằng chứng Practice quá khứ | Không backdate; coverage phản ánh mất mẫu và gate không tự PASS | P03/P05/P06 |
| Cold-start, không đủ ứng viên, không có mẫu tính độ khó | Không tạo factor/năng lực giả; tối đa k bài duy nhất, N/A có mẫu số rõ | P07–P11 |
| Response cũ về sau response mới hoặc API/bundle lỗi | React chỉ hiện kết quả cho request hiện tại, thông báo lỗi; không gọi Codeforces hoặc nhận fallback chung là cá nhân hóa | P11/P12 |
