# Audit nguồn missing identity và bài ngoài catalog

## Bàn giao audit định danh và catalog

Audit đã chạy trên Temporal Validation bộ 1.000 ở cửa sổ ban đầu. Báo cáo phân loại hai nguyên nhân khác nhau: observation thiếu problem ID và cặp first-AC Practice có bài ngoài catalog tại cutoff.

- **Thiếu định danh.** 434 observations thuộc nhóm bài từ problemset có tên nhưng thiếu contest ID. Báo cáo truy được chúng về 193 submission IDs của 35 user. [Kết quả audit](../../../output/cf1000/temporal/validation/analyses/p09-temporal-label-evidence-v1/report.md)
- **Bài ngoài catalog.** Audit đối chiếu bằng chứng trước và sau cutoff. Contest xuất hiện trước cutoff chưa đủ để suy bài đã mở Practice tại cutoff. Xem bảng phân loại trong cùng báo cáo.
- **Nếu cần truy tiếp**, dùng [recipe audit](../../../configs/experiments/cf1000/temporal/cf1000-label-evidence-v1/README.md) và [label_evidence_audit.py](../../../src/pers/experiments/analysis/label_evidence_audit.py). Replay định danh `acmsguru` ở các lượt sau có hồ sơ riêng trong [Phase 5](phases/phase05-hybrid-and-ablation.md) và [Phase 6](phases/phase06-test-and-analysis.md).

<details>
<summary>Kế hoạch và checklist lúc triển khai</summary>

Người dùng đồng ý kiểm tra tiếp hai nguồn hao hụt sau audit phễu cf1000. Chỉ audit, giữ frozen labels/candidates/policy và Test temporal đóng.

**Thiết kế:** module `pers.experiments.analysis.label_evidence_audit`, config `cf1000-label-evidence-v1`. Ghép guarded Validation run/label policy với manifest phễu đã công bố; kiểm checksum outputs, context và replay frozen labels/sensitivity/candidate IDs. Đối chiếu counts first-AC/outside catalog/missing rows với per-user phễu để không đổi tập phân tích.

Missing identity: query observation→version provenance theo boundary của label reader, chỉ target rows thiếu problem ID của cohort trước Validation end. Mở raw response đã pin theo source_reference, đối chiếu submission ID + payload SHA256; chiếu các trường problem identity và top-level contest ID, không xuất handles/full payload. Phân loại raw thiếu trường, named problemset không contestId, top-level contest ID gợi ý cần review, hoặc raw có key hợp lệ nhưng normalized mất. Không sửa normalizer hoặc đo nhãn counterfactual.

Outside catalog: tập first-AC Practice trước candidate filter đúng audit phễu. Tách bằng chứng submission/archive trước cutoff, contest calendar phù hợp sau cutoff, contest kết thúc trước cutoff nhưng thiếu membership, contest bắc qua cutoff, xung đột hoặc chưa đủ bằng chứng. Calendar/metadata lúc crawl là hồi cứu; contest end không tự chứng minh membership/Practice Availability. Báo distinct problems và user–problem pairs riêng, gồm overlap với history ambiguity.

- [x] Fixture raw matching/classification, boundary/tamper; classifier ngoài catalog pre/post/conflict/unknown; RED→GREEN.
- [x] Orchestrator, parity/window/source pins/immutable outputs; nonempty raw SQL và full outside-pair/calendar integration. Regression91pass/151,59giây; reviewer file mới22pass/38,36giây.
- [x] Recipe3metadata refs/CRLF, README, Phase evidence, review không còn blocker,181link paths và diff check đạt. Tuple calendar bug đã tái hiện RED rồi sửa GREEN.
- [x] Lệnh thật ghi trong recipe để bàn giao theo `.claude/rules/heavy-commands.md`; agent không đọc/quét raw/Parquet thật hoặc suy số liệu chưa có. Audit thật đang chờ người dùng chạy.

</details>
