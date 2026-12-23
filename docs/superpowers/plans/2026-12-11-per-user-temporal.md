# Kế hoạch Per-User Temporal Split 70/15/15

**Trạng thái.** Benchmark bổ trợ `cf1000` đã hoàn tất cả Validation và Test với năm baseline và model seed `0`. Audit, manifest và báo cáo đã được đối chiếu với Random AC. Phân tích dưới đây là mô tả kết quả của lượt chạy này.

## Câu hỏi và protocol

Đo thứ hạng mô hình và đánh đổi ranking–challenge khi chia AC-pair theo thứ tự thời gian của từng user. Dùng cùng nguồn đã freeze `cf1000-historical-v1`, cohort, lịch sử trước `2025-07-01T00:00:00Z` và catalog cố định tại `2025-05-01T00:00:00Z` như Random AC. Đơn vị chia và nhãn là cặp user–problem có Accepted cá nhân Contest hoặc Practice đủ điều kiện trong catalog. Historical Temporal v2 theo mốc chung là thực nghiệm chính. [Recipe Random AC](../../../configs/experiments/cf1000/random-ac/cf1000-random-ac-v1/README.md) · [Kết quả P10](phases/phase06-test-and-analysis.md)

1. Lấy timestamp Accepted **đủ điều kiện train** đầu tiên của từng cặp trong tập Random AC. Xếp tăng dần theo timestamp và dùng `problem_id` làm tie-break. Giữ số cặp Train, Validation và Test của từng user theo quy tắc làm tròn và nhóm ít cặp của Random AC. Split xác định hoàn toàn từ dữ liệu và tie-break.
2. Fit một mô hình chung cho mỗi baseline trên các cặp Train của toàn cohort. Validation dùng phần Train. Test refit trên Train + Validation rồi chấm phần Test. Mỗi stage giữ lại đầy đủ nhãn holdout của chính nó để evaluator đọc sau khi ghi ranking.
3. Lịch sử quan sát của user bắt đầu từ phần đã giữ ở mỗi stage. Loại mọi submission thuộc cặp holdout. Giới hạn sự kiện của user trước timestamp first AC sớm nhất còn giữ lại để đánh giá, kể cả sự kiện phụ trợ. Khi first AC trùng timestamp ở biên, chỉ cho phép sự kiện tại biên thuộc cặp đã xếp vào phần quan sát theo tie-break. User thiếu holdout của stage dùng biên đầu tiên còn lại, hoặc mốc kết thúc nguồn nếu đã giữ mọi cặp. Feature view dùng các sự kiện trong catalog để fit đúng tập cặp đã chia. Các lần thử hợp lệ trong catalog vẫn cung cấp ngữ cảnh profile. Full candidates dùng quy tắc Random AC: catalog trừ các bài đã Accepted theo mọi loại hoạt động quan sát được. Random AC có thể giữ các tương tác ngoài catalog trong dữ liệu fit, nên đây cũng là khác biệt cần ghi khi so sánh kết quả.
4. Fit dùng dữ liệu gộp theo stage. Mỗi user có biên sự kiện riêng, nên model chung có thể học từ AC của user khác xảy ra sau biên đó. Static catalog có thể chứa bài, rating hoặc tags từ sau biên của user. Báo rõ cross-user temporal leakage, future-item leakage và future-metadata leakage. So sánh với Random AC trên cùng catalog, nhãn và cohort. Ghi nhận khác biệt về lượng lịch sử quan sát, gồm phần sự kiện phụ trợ, khi diễn giải chênh lệch. [Architecture §11 và §16](../../ARCHITECTURE.md) · [Ji và cộng sự, §2](https://arxiv.org/html/2010.11060v3#S2)

## 1. Audit độ phủ `cf1000`

- [x] Ghim manifest của benchmark Random AC đã xuất bản và manifest lịch sử frozen. Audit xác nhận tập cặp đủ điều kiện trùng từng cặp trong `assignments.json`, rồi dùng số cặp mỗi split của user để chia theo thời gian. Đầu ra chỉ chứa số đếm và provenance.
- [x] Có fixture cho lần AC lặp, AC không đủ điều kiện xuất hiện sớm hơn, trùng timestamp, nhóm không có nhãn, bài ngoài catalog, lịch sử quan sát theo stage và nhãn holdout nằm trong candidates. `python -m pytest tests/evaluation/test_per_user_ac_audit.py tests/evaluation/test_per_user_temporal_probe.py tests/data/test_random_benchmark.py -q` đạt 19 test trên fixture, gồm các kiểm thử Random AC hiện có.
- [x] Người dùng chạy audit trên dữ liệu thật từ PowerShell tại gốc repo. Artifact `output/cf1000/per-user-temporal/audit/cf1000-per-user-ac-audit-v1/summary.json`, SHA-256 `8598a8901670ce73557c0196d5eeb1eac8538c185f607f5a6c5c659607f2e175`. Manifest ghi Python 3.10.11 trên Windows và working tree có thay đổi tại `cc58c62`.

```powershell
.\.venv\Scripts\python.exe -m pers.experiments.analysis.per_user_ac_audit --config configs/experiments/cf1000/per-user-temporal/cf1000-per-user-ac-audit-v1/audit.yaml
```

- [x] Xác nhận tập cặp và số lượng Train/Validation/Test lần lượt là 146.547/31.569/31.244, khớp Random AC. Catalog có 10.105 bài trên cohort 1.000 user. 967 user có nhãn cả hai stage, 991 user có ít nhất một cặp AC catalog trong phần đã giữ. Audit bắt được 4.739 và 2.633 cặp AC phụ trợ ngoài biên thời gian ở Validation và Test. Tất cả nhãn holdout có mặt trong full candidates.

| Stage | User có nhãn | Nhãn trong candidates | Nhãn có item warm | Candidates tối thiểu / trung vị mỗi user |
| --- | ---: | ---: | ---: | ---: |
| Validation | 967 | 31.569/31.569 | 31.053/31.569 | 8.188 / 10.024,5 |
| Test | 982 | 31.244/31.244 | 30.750/31.244 | 7.743 / 10.008 |

[Recipe audit](../../../configs/experiments/cf1000/per-user-temporal/cf1000-per-user-ac-audit-v1/audit.yaml) · [Quy định chạy dữ liệu thật](../../../.claude/rules/heavy-commands.md)

## 2. Chuẩn bị lượt 5 baseline sau audit

- [x] Runner và recipe ràng buộc audit bằng checksum. Fixture xác nhận feature views thỏa giới hạn lịch sử, nhãn chỉ mở sau scoring và cả hai stage fit/chấm đủ **Popularity, Content-based, BPR-MF, ItemKNN và ALS**. BPR-MF và ALS dùng đúng một model seed `0`. CF + Topics, CF + Difficulty và Hybrid dành cho lượt riêng. Lệnh `python -m pytest tests/integration/test_per_user_temporal_benchmark.py tests/evaluation/test_per_user_ac_audit.py tests/data/test_random_benchmark.py tests/integration/test_random_runner.py tests/integration/test_additional_cf_runners.py -q` đạt 30 test trên fixture.
- [x] Người dùng chạy `prepare` và `run` với recipe đã khóa. Prepared dataset `cf1000-per-user-ac-baselines-v1`, manifest SHA-256 `8174c61c5ca8c7918fc76d286ac104deda48acc93e37a93b0ba42fee06de1c7a`. Run cùng ID hoàn tất ngày 11/12/2026 trong 20 phút 44,63 giây cho cả hai stage, tính từ mốc trong manifest run. SHA-256 của manifest run là `f5218ef87f2e127144f5f471873b871a1c6f9acf1a622be7578d97a85ca4d79a`. Đã đối chiếu checksum manifest dataset và các báo cáo tổng hợp với manifest run.

```powershell
$recipe = 'configs/experiments/cf1000/per-user-temporal/cf1000-per-user-ac-audit-v1/baselines.yaml'
.\.venv\Scripts\python.exe -m pers.experiments.per_user_temporal.runner prepare --config $recipe
if ($LASTEXITCODE -eq 0) { .\.venv\Scripts\python.exe -m pers.experiments.per_user_temporal.runner run --config $recipe }
```

- [x] Báo metrics ranking, Difficulty Gap, Challenge-Band Ratio, số user/nhãn và fallback. Validation fit 146.547 cặp. Test refit 178.116 cặp Train + Validation. Band Ratio có giá trị cho 941 user Validation và 949 user Test. BPR-MF, ItemKNN và ALS sử dụng fallback ở 9 user mỗi stage. [Validation Top 10/20/50](../../../output/cf1000/per-user-temporal/baselines/cf1000-per-user-ac-baselines-v1/validation/top-k-report.md) · [Test Top 10/20/50](../../../output/cf1000/per-user-temporal/baselines/cf1000-per-user-ac-baselines-v1/test/top-k-report.md)
- [ ] Phân tích độ bất định theo user cho các so sánh mô hình trong cùng stage nếu cần kết luận thống kê. Kết quả hiện tại mô tả một model seed. Các giới hạn về cross-user, item và metadata áp dụng cho lượt Per-User Temporal.

### Đối chiếu mô tả với Random AC

Các lượt đối chiếu ghim cùng bốn config model/profile và cùng catalog. BPR-MF và ALS được ghép theo `seed=0`. Số user có nhãn, tổng nhãn và trần macro Recall theo stage đều khớp. [Manifest Random AC Validation](../../../output/cf1000/random-ac/validation/cf1000-random-top50-v1-validation/manifest.json) · [Manifest Random AC Test](../../../output/cf1000/random-ac/test/cf1000-random-top50-test-v1-test/manifest.json)

| Mô hình | NDCG@10 Validation Per-User / Random AC | NDCG@10 Test Per-User / Random AC | Recall@10 Test Per-User | Band Ratio@10 Test Per-User |
| --- | ---: | ---: | ---: | ---: |
| Popularity | 0,1352 / 0,2039 | 0,1489 / 0,2490 | 8,93% | 12,99% |
| Content-based | 0,0074 / 0,0070 | 0,0054 / 0,0077 | 0,19% | 99,29% |
| BPR-MF | 0,0926 / 0,2279 | 0,0709 / 0,3296 | 6,14% | 28,21% |
| ItemKNN | 0,0871 / 0,2491 | 0,0703 / 0,3609 | 5,94% | 22,92% |
| ALS | 0,1038 / 0,2987 | 0,0752 / 0,4362 | 6,83% | 27,38% |

Popularity đứng đầu NDCG@10 ở cả hai stage Per-User Temporal. ALS đứng đầu NDCG@10 của Random AC. Trên Test Per-User Temporal, ALS có Recall@50 18,66% và Hit Rate@50 69,14%, so với 18,55% và 51,93% của Popularity. Content-based đạt Band Ratio@10 99,29% với Recall@10 0,19%, thể hiện đánh đổi giữa số nhãn AC được tìm lại và tỷ lệ nằm trong vùng thử thách.

Chênh lệch phản ánh cả thứ tự giữ cặp lẫn lượng lịch sử quan sát. Ví dụ, BPR-MF và ALS có 178.116 cặp fit Test trong Per-User Temporal so với 190.914 trong Random AC. Tổng candidates Test lần lượt là 9.917.450 và 9.914.817 cặp user–problem. Vì dữ liệu fit và candidates thực tế khác nhau, mức chênh lệch chỉ mô tả các protocol đã chạy. Benchmark dùng để đối chiếu thứ hạng và đánh đổi với cấu hình cố định, dưới các giới hạn đã ghi trong manifest.

## Bằng chứng của audit lịch sử trước đó

Audit `cf1000-per-user-temporal-probe-v1` từng kiểm tra catalog lịch sử theo cutoff của từng user. Có 925/1.000 user chia đủ ba tập, với 1.875/18.999 cặp first-AC Practice ở Validation và 4.846/18.400 cặp ở `test_proxy` khớp catalog đã dựng. Kết quả đo độ phủ của protocol thăm dò đó. Manifest audit lịch sử có SHA-256 `8641c486c9d1933f13636075f554c2356afdd0a8923f8c13e6b3eb978ea0c989`. [Recipe thăm dò trước đó](../../../configs/experiments/cf1000/temporal/cf1000-per-user-temporal-probe-v1/README.md)
