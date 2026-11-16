# References — Programming Exercise Recommendation System

- **Phiên bản:** 0.14 — bổ sung R10, cơ sở đánh giá Attempted/Solved do người dùng duyệt.
- **Cập nhật:** 14/11/2026. Thêm Zhao et al. (TOIS 2018), giữ mã R1–R9 và các nguồn trước đây.
- **Phạm vi:** [PRD v0.5](PRD.md), [Architecture v0.7](ARCHITECTURE.md), [PLAN v0.12](PLAN.md) và các file Phase được liên kết trong PLAN. Danh mục được đánh mã có **29 nguồn**: 10 Related Work, 3 nền tảng phương pháp, 6 nguồn đánh giá, 3 nguồn dữ liệu, 7 tài liệu kỹ thuật. R10 phục vụ đánh giá bổ sung trên rankings train AC, không thêm mô hình vào MVP.

**Tra cứu:** [Related Work](#related-work) · [Xếp hạng venue](#venue-ranking) · [Phương pháp](#methods) · [Đánh giá](#evaluation) · [Codeforces API](#data) · [Công nghệ](#technical) · [Lưu ý khi viết paper](#writing-notes).

**Mức đọc:** “Metadata/abstract” và “qua chỉ mục” chưa phải đọc toàn văn; “đọc từng phần” ghi rõ mục đã đối chiếu. “Chưa xác minh” không có nghĩa paper không thực hiện nội dung đó. Kết quả kiểm chứng giữ từ **22/10/2026**, riêng R1–R4, R9, M01/E03 và ghi chú P01 cập nhật **24/10/2026**. Trạng thái được ghi ngay tại mỗi nguồn để tránh lặp bảng audit.

<a id="related-work"></a>

## 1. Related Work

Đánh số theo thứ tự xuất hiện: **R1–R4 là nhóm chính**, **R5–R10 là nhóm bổ trợ**. Mã D/M/E/T giữ nguyên.

### 1.1. Nhóm chính — ưu tiên đọc sâu

#### R1 — Deep Knowledge Tracing trên Codeforces

**Zhao, J.; Sun, F.; Sun, Y. (2025).** *Deep Knowledge Tracing for Explainable Problem Recommendations on Codeforces*. IJCAI 2025 Workshop **Causal Learning for Recommendation Systems**, không phải main-track IJCAI. [Chương trình workshop](https://ijcai2025-workshop.github.io/causal-learning-recsys/); [bản tác giả trên OpenReview](https://openreview.net/pdf?id=0zWlHUh6m4).

- **Mức đọc:** chương trình workshop và abstract/giới thiệu qua chỉ mục PDF; OpenReview chặn PDF/forum bằng bước xác minh trình duyệt. **Cần toàn văn:** nhãn, split/candidates, nguồn/thời điểm học graph và đánh giá ranking/calibration. Không suy bằng chứng causal hoặc learning improvement từ tên workshop.

#### R2 — CF và tiền xử lý dữ liệu online judge

**Yera, R.; Martínez, L. (2017).** *A recommendation approach for programming online judges supported by data preprocessing techniques*. Applied Intelligence, 47, pp. 277–290. DOI: 10.1007/s10489-016-0892-x. [Trang nhà xuất bản](https://link.springer.com/article/10.1007/s10489-016-0892-x).

- **Mức đọc:** metadata/abstract Springer và [record nhóm tác giả](https://sinbad2.ujaen.es/?publicacion=a-recommendation-approach-for-programming-online-judges-supported-by-data-preprocessing-techniques); toàn văn thuộc subscription. **Cần toàn văn:** công thức matrix, quy tắc preprocessing, dataset, metrics và split; không suy chi tiết từ bài khác cùng tác giả.

#### R3 — Context-aware recommendation theo skill-level navigation

**Ramesh, P. N.; Kannimuthu, S. (2023).** *Context-Aware Practice Problem Recommendation Using Learners’ Skill Level Navigation Patterns*. Intelligent Automation & Soft Computing, 35(3), pp. 3845–3860. DOI: 10.32604/iasc.2023.031329. [Metadata/citation nhà xuất bản](https://www.techscience.com/iasc/v35n3/49419); [toàn văn HTML](https://www.techscience.com/iasc/v35n3/49419/html).

- **Đã đọc:** HTML §§3–4. **Cần làm rõ:** trình tự fit patterns/ratings so với split, global timeline và availability as-of; không mặc định dataset là Codeforces. Citation dùng **2023**; trang ghi issue published 17/08/2022.

#### R4 — From Code to Ratings: implicit ratings cho CF

**Muepu, D. M.; Watanobe, Y. (2024).** *From Code to Ratings: Converting Programming Data to Enhance Collaborative Filtering in Educational Online Judge Systems*. IEEE Access, 12, pp. 196670–196687. DOI: 10.1109/ACCESS.2024.3522118. [DOI](https://doi.org/10.1109/ACCESS.2024.3522118); [bản tác giả trên ResearchGate](https://www.researchgate.net/publication/387397595_From_Code_to_Ratings_Converting_Programming_Data_to_Enhance_Collaborative_Filtering_in_Educational_Online_Judge_Systems).

- **Đã đọc:** các phần liên quan §III, §IV.B, §V.C bản tác giả; chưa đối chiếu bản IEEE cuối. Năm 2024 theo bản paper; [trang tác giả](https://web-ext.u-aizu.ac.jp/~yutaka/) ghi 2025, cần chốt metadata trước nộp bibliography.
- **Cần kiểm chứng:** chronological split, thống kê fit theo cutoff, relevance/HR. Satisfaction là proxy; khoảng submission đầu–cuối không tự là thời gian làm bài thực. Không tự thêm attempts/NCF vào MVP.

### 1.2. Nhóm bổ trợ — chỉ tóm tắt điểm liên quan

#### R5 — WOJR: tìm bài tương tự

**Yoshimura, R.; Sakamoto, K.; Washizaki, H.; Fukazawa, Y. (2022).** *WOJR: A Recommendation System for Providing Similar Problems to Programming Assignments*. Applied System Innovation, 5(3), Article 53. DOI: 10.3390/asi5030053. [Hồ sơ Waseda University](https://waseda.elsevierpure.com/en/publications/wojr-a-recommendation-system-for-providing-similar-problems-to-pr/); [DOI](https://doi.org/10.3390/asi5030053).

Tương đồng nội dung/source code lời giải; abstract có can thiệp lớp học, khác ranking cá nhân hóa từ lịch sử. **Mức đọc:** metadata/abstract Waseda; MDPI trả 429 ở lượt kiểm tra, chưa đọc toàn văn.

#### R6 — Effort trong CS1

**Pereira, F. D., et al. (2021).** *A Recommender System Based on Effort: Towards Minimising Negative Affects and Maximising Achievement in CS1 Learning*. Intelligent Tutoring Systems (ITS 2021), LNCS 12677, pp. 466–480. DOI: 10.1007/978-3-030-80421-3_51. [Metadata nhà xuất bản](https://link.springer.com/chapter/10.1007/978-3-030-80421-3_51); [bản tác giả](https://rodriguesluiz.github.io/publications/arsbasedoneffort.pdf).

Effort từ attempts, IDE logs và code; thí nghiệm người học so với random. Achievement theo submissions, khác tỷ lệ bài AC/bài đã thử. **Mức đọc:** metadata và §§3–4 bản tác giả; chưa audit toàn bộ thống kê.

#### R7 — User/item similarity trên online judge

**Caro-Martinez, M.; Jimenez-Diaz, G. (2017).** *Similar Users or Similar Items? Comparing Similarity-Based Approaches for Recommender Systems in Online Judges*. Case-Based Reasoning Research and Development (ICCBR 2017), LNCS 10339, pp. 92–107. DOI: 10.1007/978-3-319-61030-6_7. [Trang chương sách](https://link.springer.com/chapter/10.1007/978-3-319-61030-6_7); [poster hội nghị](https://iccbr.org/iccbr17/posters/MartinezEtAl.pdf).

User/problem similarity + voting trên Acepta el Reto; poster nêu Precision/Recall/F1, 1-hit, MRR. **Mức đọc:** metadata/abstract và poster, chưa đủ chương sách; global temporal split chưa xác minh.

#### R8 — Autoencoder tĩnh/động

**Fantozzi, P.; Laura, L. (2020).** *Recommending Tasks in Online Judges using Autoencoder Neural Networks*. Olympiads in Informatics, **14**, pp. 61–76. DOI: 10.15388/ioi.2020.05. [Mục lục chính thức](https://ioi.te.lv/oi_content_v14.shtml); [PDF tạp chí](https://ioi.te.lv/oi/pdf/v14_2020_61_76.pdf).

Điểm user–task trên Italian National Online Judge; đánh giá accuracy/SSE, khác Accepted nhị phân và ranking top-10. **Mức đọc:** mục lục/PDF, §§3–4; input động không tự bảo đảm chống leakage.

#### R9 — Learning style và Deep Reinforcement Learning

**Xu, Y.; Ni, Q.; Liu, S.; Mi, Y.; Yu, Y.; Hao, Y. (2022).** *Learning Style Integrated Deep Reinforcement Learning Framework for Programming Problem Recommendation in Online Judge System*. International Journal of Computational Intelligence Systems, 15, Article 114. DOI: 10.1007/s44196-022-00176-4. [Toàn văn nhà xuất bản](https://link.springer.com/article/10.1007/s44196-022-00176-4).

DRLP kết hợp learning style, biểu diễn bài đa chiều, reward khám phá/ôn tập và smoothness kiến thức/độ khó; mô phỏng trên LUOGU, đánh giá HR/MRR/Novelty. **Mức đọc:** metadata/abstract và phần liên quan §§5.4–5.5, §6.1/§6.5; chưa audit toàn bộ protocol. Difficulty smoothness khác challenge band theo Proficiency.

<a id="r10-attempted-solved"></a>

#### R10 — Topics/difficulty và hai ground truth Attempted/Solved

**Zhao, W. X.; Zhang, W.; He, Y.; Xie, X.; Wen, J.-R. (2018).** *Automatically Learning Topics and Difficulty Levels of Problems in Online Judge Systems*. ACM Transactions on Information Systems, 36(3), Article 27, 34 pages. DOI: [10.1145/3158670](https://doi.org/10.1145/3158670). [Metadata WRAP](https://wrap.warwick.ac.uk/id/eprint/108978/); [bản tác giả](https://wrap.warwick.ac.uk/id/eprint/108978/7/WRAP-automatically-learning-topics-difficulty-levels-problems-online-judge-systems-He-2018.pdf).

- **Mức đọc:** §§2 và 5.3 bản tác giả; metadata WRAP đối chiếu 14/11/2026. Chưa audit toàn bộ paper hoặc bản ACM cuối.
- **Liên quan:** đánh giá cả Attempted và Solved; overall recommendation chia ngẫu nhiên bài mỗi user 4:1, Precision/Recall@10; next-basket giữ 10 bài cuối, hit@10.
- **Áp dụng:** nguồn tham khảo cho nhãn Attempted bổ sung; đồ án giữ global temporal cutoffs, Practice/candidates và mô hình train AC. Đây là adaptation, không tái lập nguyên protocol hoặc so trực tiếp điểm với paper.

### 1.3. Related Work Comparison — nhóm chính

Đối chiếu theo phần nguồn đã đọc tại §1.1; “chưa xác minh” không có nghĩa paper không thực hiện. Các metric/split khác nhau nên không so trực tiếp số liệu như cùng benchmark.

| Nguồn | Phương pháp khuyến nghị | Dataset và cách đánh giá | Mô hình hóa năng lực, chủ đề, độ khó | Giống và khác với đồ án |
| --- | --- | --- | --- | --- |
| **R1 — Zhao et al.** | Transformer DKT + prerequisite graph TransE | Codeforces; ROC AUC cho knowledge tracing; split/candidates chưa xác minh | Knowledge vector động để dự đoán khả năng giải; prerequisite graph; cách dùng tags/rating cụ thể chưa xác minh | **Giống:** cá nhân hóa theo lịch sử/năng lực. **Khác:** đồ án dùng proxy Quantile và phân tích ranking–challenge; ROC AUC không tương đương ranking top-10 hoặc calibration |
| **R2 — Yera & Martínez** | CF với enriched user–problem matrix và preprocessing | POJ thực; tên dataset, split và metric cụ thể chưa xác minh | Biểu diễn hồ sơ qua ma trận tương tác; estimator năng lực, tags và độ khó cụ thể cần toàn văn | **Giống:** khai thác hành vi qua CF. **Khác:** đồ án BPR nhị phân, tách Topics/Difficulty để ablation; chưa đủ bằng chứng so chi tiết protocol |
| **R3 — Ramesh & Kannimuthu** | Navigation patterns + láng giềng theo chuỗi + CF/content | POJ; split 80/20; relevance = đã giải và implicit rating ≥ 6; Precision/Recall/F1, new-item | Skill level kết hợp topic × difficulty; implicit ratings từ attempts; chọn bài ở mức hiện tại/kế tiếp | **Giống:** kết hợp chủ đề/độ khó và cá nhân hóa. **Khác:** đồ án không sequence mining/attempt-based scoring; dùng Quantile và challenge band; global timeline/as-of của R3 chưa xác minh |
| **R4 — Muepu & Watanobe** | Ba cách tạo ratings 1–5, dùng Neural CF | AOJ; 80/20, tách 20% Train làm Validation; RMSE, Precision/Recall, HR, MRR, Coverage | Skill = trung bình độ khó 10% bài khó nhất đã giải; difficulty/performance từ attempts và thời gian; tags chưa xác minh | **Giống:** CF xét năng lực/độ khó. **Khác:** đồ án BPR nhị phân, Quantile và challenge band; temporal/first-AC Practice của R4 chưa xác minh |
| **Đồ án — thiết kế** | Popularity, Content, BPR; Difficulty-aware Hybrid và ablation | Contest + Practice; Historical Temporal Split theo mốc chung; nhãn first-AC Practice sau kiểm tra mọi loại; NDCG@10, Recall@10 và metrics challenge | Quantile rating các bài AC; preferences theo tương tác, skill theo tag có làm trơn; Gap và challenge band chọn bằng Train/Validation | Cần kiểm chứng ranking–challenge trade-off, độ ổn định Proficiency và tác động warm/fallback; Gate/Practice Availability/as-of bắt buộc; **chưa có kết quả** |

### 1.4. Research Gap và đóng góp có thể kiểm chứng

- **Nghiên cứu trước đã làm:** hồ sơ năng lực/chủ đề, kiểm soát độ khó, CF/content và khai thác lịch sử đã xuất hiện trong R1–R4; R4 còn chuyển hành vi thành ratings cho CF có xét skill/difficulty. Vì vậy, kết hợp CF, năng lực và độ khó chưa đủ để khẳng định tính mới.
- **Đồ án có thể đóng góp:** bằng chứng thực nghiệm về ranking–challenge trade-off trên Codeforces với nhãn first-AC Practice, global temporal protocol có audit availability/metadata, và ablation dùng chung evaluator. Phân tích Validation về độ ổn định Proficiency/band cùng warm-user/warm-item/fallback giúp diễn giải nguồn chênh lệch (Architecture 11.4–11.5).
- **Giới hạn kết luận:** đây là hướng khác biệt dự kiến, chưa phải novelty đã xác lập. Cần đọc tiếp protocol còn mở của R1–R4 và thực nghiệm trước khi so sánh; không coi ô chưa xác minh là research gap. Difficulty Suitability vẫn là proxy, không chứng minh xác suất giải đúng hoặc Actual Learning Improvement.

<a id="venue-ranking"></a>

### 1.5. Xếp hạng nơi công bố (Venue Ranking)

**Q1–Q4 là quartile của tạp chí trong một hệ/năm/ngành; A*/A/B/C là hạng hội nghị theo CORE.** Đây là thông tin về venue, không phải điểm chất lượng của từng paper. Q1 là nhóm 25% đầu trong phạm vi xếp hạng; không quy đổi Q1 thành CORE A/A*.

Ưu tiên năm công bố và ghi rõ hệ **JCR**, **SJR** hoặc **CiteScore**; các hệ có thể cho quartile khác nhau. Năm trong bảng là năm dữ liệu/edition, không phải ngày truy cập hay năm phát hành báo cáo. Tra cứu ngày **24/10/2026**; “chưa xác minh” khác với “không được xếp hạng”.

| Nguồn | Venue / loại công bố | Hạng — hệ, năm | Ngành / phạm vi | Nguồn và mức kiểm chứng |
| --- | --- | --- | --- | --- |
| R1 | IJCAI 2025 Workshop Causal Learning for Recommendation Systems | **Chưa xác minh hạng riêng** | Workshop; không kế thừa hạng IJCAI main track | [Chương trình workshop](https://ijcai2025-workshop.github.io/causal-learning-recsys/) |
| R2 | Applied Intelligence — journal | **Q2 — JCR 2017** | Computer Science, Artificial Intelligence | [Bản trích JCR tại thư viện Universidad de Sevilla](https://bib.us.es/sites/bib3.us.es/files/jcr_2017_science.pdf), đối chiếu qua chỉ mục; PDF mở trực tiếp bị chặn |
| R3 | Intelligent Automation and Soft Computing — journal | **Chưa xác minh cho 2023** | Chưa chốt hệ/ngành | [SCImago journal search](https://www.scimagojr.com/journalsearch.php?q=Intelligent+Automation+and+Soft+Computing) chưa truy cập được record lịch sử; không dùng nhãn năm khác gán ngược |
| R4 | IEEE Access — journal | **Q1 — SJR 2024** | Best Quartile trên danh sách không lọc ngành; không khẳng định mọi category | [SCImago 2024](https://www.scimagojr.com/journalrank.php?country=&min=3&min_type=cd&ord=desc&order=titem&year=2024), qua chỉ mục nguồn gốc; mở trực tiếp trả 403 |
| R5 | Applied System Innovation — journal | **Q1 — CiteScore 2022** | Applied Mathematics, 86/609 | [MDPI công bố CiteScore 2022](https://mdpi.cn/announcements/936), bảng đọc trực tiếp; đây không phải JCR/SJR Q1 |
| R6 | ITS — conference | **B — CORE2021** | International Conference on Intelligent Tutoring Systems | [CORE/ICORE — ITS](https://portal.core.edu.au/conf-ranks/1100/), record lịch sử đọc trực tiếp; không dùng hạng A của edition cũ |
| R7 | ICCBR — conference | **B — CORE2017** | International Conference on Case-Based Reasoning | [CORE/ICORE — ICCBR](https://portal.core.edu.au/conf-ranks/928/), record lịch sử đọc trực tiếp; không gán hạng hiện tại cho bài 2017 |
| R8 | Olympiads in Informatics — journal gắn với IOI conference | **Chưa xác minh cho 2020** | Không suy quartile chỉ từ việc được index | [IOI Journal](https://ioinformatics.org/page/ioi-journal/1) xác nhận loại công bố; chưa có bằng chứng quartile đúng năm |
| R9 | International Journal of Computational Intelligence Systems — journal | **Q3 — JCR/JIF 2022** | Computer Science, Interdisciplinary Applications | [Bản trích JCR 2022](https://www.chospab.es/biblioteca/DOCUMENTOS/factor_impacto/2022.pdf) qua chỉ mục; [EUSFLAT 2023, §8](https://eusflat.org/wp-content/uploads/2025/10/2023-assembly-minutes.pdf) xác nhận IF 2022 và Q3, không tách category |

Các liên kết xếp hạng là bằng chứng tra cứu cho venue, không thêm mã paper vào danh mục 28 nguồn. Chưa có đủ bằng chứng cho R1/R3/R8 thì giữ trạng thái mở; không lấy hạng của series LNCS thay hạng ITS/ICCBR. Mức ưu tiên đọc vẫn dựa vào mức liên quan, phương pháp và protocol, không chỉ dựa vào Q hoặc CORE.

<a id="methods"></a>

## 2. Nền tảng phương pháp

### M01 — BPR-MF

**Rendle, S.; Freudenthaler, C.; Gantner, Z.; Schmidt-Thieme, L. (2009).** *BPR: Bayesian Personalized Ranking from Implicit Feedback*. Proceedings of the 25th Conference on Uncertainty in Artificial Intelligence (UAI 2009). [Bản paper tại UAI](https://auai.org/uai2009/papers/UAI2009_0139_48141db02b9f0b02bc7158819ebfa2c7.pdf); [bản lưu arXiv](https://arxiv.org/abs/1205.2618).

Nền tảng personalized ranking từ implicit feedback. **Mức đọc P01:** §§3, 4.1–4.2 bản UAI về observed/unobserved pairs, pairwise objective có regularization và bootstrap sampling triples; chưa audit toàn bộ thực nghiệm, cần đọc tiếp §4.3. Trích **UAI 2009**, không nhầm năm arXiv 2012. Accepted nhị phân là ánh xạ của đồ án; xác suất ưu tiên một item hơn item khác không tự là xác suất giải đúng bài.

### M02 — Content-based Recommendation

**Pazzani, M. J.; Billsus, D. (2007).** *Content-Based Recommendation Systems*. In *The Adaptive Web*, Lecture Notes in Computer Science 4321, pp. 325–341. Springer. DOI: 10.1007/978-3-540-72079-9_10. [Trang chương sách](https://link.springer.com/chapter/10.1007/978-3-540-72079-9_10).

Nền tảng biểu diễn item/profile và so khớp sở thích. **Mức đọc:** metadata/abstract; cần đọc sâu profile/feedback. Công thức tags/cosine và Difficulty của đồ án là lựa chọn riêng, chưa được nguồn này xác thực.

### M03 — Hybrid Recommendation

**Burke, R. (2002).** *Hybrid Recommender Systems: Survey and Experiments*. User Modeling and User-Adapted Interaction, 12, pp. 331–370. DOI: 10.1023/A:1021240730564. [Trang bài báo](https://link.springer.com/article/10.1023/A:1021240730564).

Nền tảng phối hợp phương pháp khuyến nghị. **Mức đọc:** metadata/abstract, toàn văn có giới hạn truy cập. Hiệu quả Difficulty-aware Hybrid phải được kiểm chứng bằng Baseline/ablation; không mặc định Hybrid thắng.

<a id="evaluation"></a>

## 3. Metrics và protocol đánh giá

### E06 — Nguồn nền tảng DCG/NDCG

**Järvelin, K.; Kekäläinen, J. (2002).** *Cumulated Gain-based Evaluation of IR Techniques*. ACM Transactions on Information Systems, 20(4), pp. 422–446. DOI: 10.1145/582415.582418. [Metadata tại Tampere University](https://researchportal.tuni.fi/en/publications/cumulated-gain-based-evaluation-of-ir-techniques/); [DOI](https://doi.org/10.1145/582415.582418).

Nguồn nền tảng cumulated/discounted gain; công thức gain, discount và IDCG triển khai theo Architecture 12. **Mức đọc:** metadata; PDF Tampere bị chặn, chưa đọc toàn văn.

### E01 — Phân tích lý thuyết NDCG

**Wang, Y.; Wang, L.; Li, Y.; He, D.; Liu, T.-Y. (2013).** *A Theoretical Analysis of NDCG Type Ranking Measures*. Proceedings of the 26th Annual Conference on Learning Theory, PMLR 30, pp. 25–54. [Bản công bố tại PMLR](https://proceedings.mlr.press/v30/Wang13.html).

Bổ sung lý thuyết NDCG/NDCG@k, không thay E06 về nguồn gốc. **Mức đọc:** metadata/abstract; citation theo bản PMLR.

### E02 — Recall

**Manning, C. D.; Raghavan, P.; Schütze, H. (2008).** *Introduction to Information Retrieval*. Cambridge University Press. Chapter 8, phần *Evaluation of unranked retrieval sets*. [Bản trực tuyến do nhóm tác giả cung cấp](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-of-unranked-retrieval-sets-1.html).

Recall = số item liên quan tìm được / tổng item liên quan; Recall@10 áp dụng trên ground truth hợp lệ của đồ án. **Mức đọc:** định nghĩa §8.3 qua chỉ mục [PDF Stanford](https://nlp.stanford.edu/IR-book/pdf/irbookonlinereading.pdf); HTML/PDF timeout khi mở trực tiếp.

### E03 — Global timeline và Data Leakage

**Ji, Y.; Sun, A.; Zhang, J.; Li, C. (2023).** *A Critical Study on Data Leakage in Recommender System Offline Evaluation*. ACM Transactions on Information Systems, 41(3), Article 75, pp. 75:1–75:27. DOI: 10.1145/3569930. [Bản tác giả trên arXiv](https://arxiv.org/abs/2010.11060); [DOI bản tạp chí](https://doi.org/10.1145/3569930).

Cơ sở đối chiếu leakage và item availability. **Mức đọc P01:** metadata/journal reference và §§2.1–2.2 [bản tác giả v3, 06/01/2022](https://arxiv.org/html/2010.11060v3) về local/global timeline; chưa đối chiếu toàn văn bản TOIS cuối. Citation giữ **TOIS 2023**, không dùng năm preprint 2020. Temporal split vẫn cần audit metadata/verdict và Feasibility Gate riêng.

### E04 — Full-candidate evaluation

**Krichene, W.; Rendle, S. (2020).** *On Sampled Metrics for Item Recommendation*. Proceedings of the 26th ACM SIGKDD International Conference on Knowledge Discovery & Data Mining (KDD 2020). [Trang paper của nhóm tác giả tại Google Research](https://research.google/pubs/on-sampled-metrics-for-item-recommendation/).

Đối chiếu sampled metrics với đánh giá toàn bộ ứng viên; khác negative sampling khi train BPR. **Mức đọc:** KDD metadata và abstract/giới thiệu [extended abstract IJCAI 2021](https://www.ijcai.org/proceedings/2021/0651.pdf); giữ citation KDD **2020**. “Toàn bộ” là ứng viên hợp lệ tại cutoff theo policy.

### E05 — Selection Bias

**Schnabel, T.; Swaminathan, A.; Singh, A.; Chandak, N.; Joachims, T. (2016).** *Recommendations as Treatments: Debiasing Learning and Evaluation*. Proceedings of the 33rd International Conference on Machine Learning, PMLR 48, pp. 1670–1679. [Bản công bố tại PMLR](https://proceedings.mlr.press/v48/schnabel16.html).

Cơ sở giải thích self-selection/exposure bias trong lịch sử tương tác. **Mức đọc:** metadata, abstract/giới thiệu; chưa đọc sâu giả định hiệu chỉnh. Đồ án không mặc định triển khai propensity estimation/IPS hoặc đã loại bỏ bias.

<a id="data"></a>

## 4. Dữ liệu Codeforces

### D01 — API Introduction

**Codeforces.** *Codeforces API — Introduction*. Tài liệu trực tuyến, đối chiếu 22/10/2026. [Trang chính thức](https://codeforces.com/apiHelp?locale=en&mobile=false).

Request/response, `OK`/`FAILED`, rate limit; lượt đối chiếu ghi một request mỗi hai giây, cần kiểm tra lại trước triển khai.

### D02 — API Methods

**Codeforces.** *Codeforces API — Methods*. Tài liệu trực tuyến, đối chiếu 22/10/2026. [Trang chính thức](https://codeforces.com/apiHelp/methods?locale=en).

Endpoints dùng cho collector: `problemset.problems`, `user.status`, `user.rating`, `user.ratedList`, `contest.ratingChanges`, `contest.list`, `contest.status`, `user.info`; phân trang theo từng endpoint.

### D03 — API Return Objects

**Codeforces.** *Codeforces API — Return Objects*. Tài liệu trực tuyến, đối chiếu 22/10/2026. [Trang chính thức](https://codeforces.com/apiHelp/objects?locale=en).

Schema Problem/Submission/Party/Contest/RatingChange; giữ `participantType`, timestamp, verdict và metadata gốc.

**Trạng thái chung:** đối chiếu lại D01–D03 trên tài liệu chính thức ngày 24/10/2026 khi thực hiện P02: giới hạn một request mỗi hai giây; `user.status` trả ID giảm dần với `from`/`count`; giữ toàn bộ submission/Party. Trong phần schema đã đọc chưa có lịch sử phiên bản rating/tags hoặc thời điểm verdict/rejudge đủ xác minh cutoff quá khứ. Đây là giới hạn bằng chứng của nguồn đã khảo sát, không kết luận mọi nguồn lịch sử đều bất khả thi. Smoke Test/kiểm tra temporal và trở ngại trước mở rộng theo PLAN v0.9; API công khai không chứng minh lịch sử đầy đủ hoặc quyền tái phân phối. Event/observed/available time, Candidate Coverage và Gate theo Architecture 5–8.

**Audit bổ sung P02 — 25/10/2026:** đọc phần liên quan của D02/D03, [bài quản trị viên về tính lại ratings](https://codeforces.com/blog/entry/76635?locale=en) và [phản hồi quản trị viên về rejudge](https://codeforces.com/blog/entry/88000). Hai nguồn xác nhận rủi ro có thật, không cung cấp lịch sử đầy đủ cho mẫu hoặc tần suất thay đổi. [Bài người dùng trực tiếp thử sửa tags](https://codeforces.com/blog/entry/105523) là báo cáo cộng đồng, không phải policy quản trị viên hay bằng chứng các tags của mẫu đã đổi.

Đã kiểm tra metadata/revisions, không tải toàn bộ dữ liệu của [Denk](https://huggingface.co/datasets/denkCF/UsersCodeforcesSubmissionsEnd2024) và [Open R1](https://huggingface.co/datasets/open-r1/codeforces) trên nguồn của người công bố; đây không phải dump chính thức Codeforces. Denk có ZIP upload 03/12/2024 với cùng LFS checksum ở revision cũ/main, nhưng schema thiếu tags, participantType và submission ID gốc; tra thử hàng dữ liệu trả lỗi dịch vụ nên chưa biết độ phủ trên mẫu. Open R1 có rating/tags nhưng repo tạo sau cutoff minh họa 01/01/2025; chưa đủ làm evidence trước mốc đó. Timestamp công bố artifact không tự chứng minh thời điểm crawl hoặc trạng thái từng field. Evidence và giới hạn lưu cục bộ tại `artifacts/runs/p02-temporal-evidence-01/report.md` (không nằm trong Git); tiến độ theo PLAN v0.9; chưa mở rộng pilot hoặc đổi protocol.

**Audit A1/A3 — 25/10/2026:** [Internet Archive Wayback Machine](https://web.archive.org/) có 7 bản lưu HTTP 200 của `https://codeforces.com/api/problemset.problems` trong 2024–2025 (tra qua CDX API). Bản 2024-11-16 13:32:54 UTC đã được tải nguyên bản và trở thành nguồn metadata tại cutoff theo [Architecture §7.5](ARCHITECTURE.md#evidence-policy-v1). Đây là bản lưu của bên thứ ba đối với response API chính thức, không phải dump lịch sử do Codeforces công bố. ZIP Denk tại revision `a0f63ccd…` (giấy phép CC BY 4.0) đã được tải và kiểm tra SHA-256; chỉ dùng cột rating để đối chiếu, không dùng làm nguồn chính và không đọc cột handle ẩn danh. Nếu báo cáo hoặc paper sử dụng dữ liệu Denk thì phải ghi công theo giấy phép. Bằng chứng lưu cục bộ tại `artifacts/runs/p02-temporal-evidence-02/report.md` (không nằm trong Git).

<a id="technical"></a>

## 5. Tài liệu kỹ thuật chính thức

Đã đối chiếu phần liên quan ngày 22/10/2026; riêng API BPR được đối chiếu lại khi thực hiện P01 ngày 24/10. Đây là tài liệu triển khai, không phải bằng chứng khoa học. Môi trường Python đã có kiểm chứng tổng hợp/lockfile theo [README](../README.md); khả năng tái dựng dữ liệu và frontend vẫn cần kiểm chứng tại các Pxx tương ứng.

| Mã | Tài liệu | Phần sử dụng / lưu ý |
| --- | --- | --- |
| T01 | [Implicit — CPU BayesianPersonalizedRanking](https://benfred.github.io/implicit/api/models/cpu/bpr.html) | Backend BPR: nonzero là tương tác nhị phân, không dùng độ lớn làm trọng số; kiểm chứng Windows/negative sampling |
| T02 | [DuckDB — Concurrency](https://duckdb.org/docs/lts/connect/concurrency); [1.5 OOM](https://duckdb.org/docs/1.5/guides/troubleshooting/oom_errors); [1.5 Partitioned Writes](https://duckdb.org/docs/1.5/data/partitioning/partitioned_writes) | MVP chọn một writer batch; in-process có thể có nhiều writer threads. Đọc hai trang 1.5 ngày 15/11/2026 cho runtime 1.5.6: spill không bảo đảm mọi query vừa RAM; partitioned writes dùng làm I/O staging, không đổi full-row equality hoặc thuật toán mô hình |
| T03 | [React — Build a React app from Scratch](https://react.dev/learn/build-a-react-app-from-scratch) | React UI gọi API Python cục bộ; browser không nhận model factors hoặc chứa bản sao scoring |
| T04 | [NumPy — numpy.quantile](https://numpy.org/doc/stable/reference/generated/numpy.quantile.html) | Phép tính quantile, method/version; không xác thực Accepted-rating quantile là năng lực |
| T05 | [HTTPX — Clients](https://www.python-httpx.org/advanced/clients/) | HTTP client; limiter, retry, checkpoint và phân trang do pipeline quản lý |
| T06 | [Vite — Guide](https://vite.dev/guide/); [server.proxy](https://vite.dev/config/server-options#server-proxy) | Build frontend, dev proxy; kiểm tra yêu cầu Node theo version, demo dùng assets đã build |
| T07 | [FastAPI — First Steps](https://fastapi.tiangolo.com/tutorial/first-steps/); [Static Files](https://fastapi.tiangolo.com/tutorial/static-files/) | JSON API/static assets cùng backend; kiểm tra route order, contract và bundle; không là live sync |

URL `stable`/`lts` có thể thay đổi; lượt 22/10 ghi DuckDB `lts` chuyển tới tài liệu 2.0, không phải quyết định chọn runtime version. Runtime Python thực tế theo `uv.lock` và environment manifest P01, không lấy version trong URL tài liệu thay cho môi trường đã kiểm chứng.

<a id="writing-notes"></a>

## 6. Lưu ý khi dùng nguồn và viết paper

- **Giữ phạm vi:** danh mục hỗ trợ thiết kế hiện có, không thêm mô hình/feature vì xuất hiện trong Related Work. Baselines, Hybrid, Quantile-based Proficiency, Temporal Split, metrics và MVP theo PRD/Architecture.
- **Phân biệt proxy:** Quantile-based Proficiency chưa được xác thực là năng lực thực; challenge band/Gap/Challenge-Band Ratio là lựa chọn operational, chọn và kiểm chứng bằng Train/Validation. Ranking hoặc proxy cao không chứng minh xác suất giải đúng/calibration hay Actual Learning Improvement.
- **Không suy novelty từ thiếu thông tin:** đây là related work có chọn lọc, không phải systematic review. Ô “chưa xác minh”, tên venue hoặc việc ghép CF/tags/difficulty không đủ chứng minh tính mới. Hướng ranking–challenge, temporal audit và ablation vẫn cần thực nghiệm.
- **Chuẩn hóa citation:** giữ mã nguồn khi ghi chú; khi nộp paper chuyển sang định dạng venue, kiểm tra đúng phiên bản/BibTeX và chỉ trích nguồn thực sự sử dụng. Kết quả của paper khác không phải kết quả đồ án; Candidate Coverage/Gate là định nghĩa audit nội bộ.

### Ghi chú đọc khởi đầu P01 — 24/10/2026

- **M01–M03:** bắt đầu từ implicit pairwise ranking (M01); mô tả item/profile (M02) và phối hợp phương pháp (M03) theo abstract nhà xuất bản. Chưa suy công thức Hybrid hoặc protocol từ abstract; M02/M03 cần toàn văn.
- **E03–E05:** đối chiếu global timeline (E03), cảnh báo sampled metrics không bảo toàn so sánh mô hình theo abstract Google Research (E04), và selection/exposure bias theo abstract PMLR (E05). Đây là cơ sở chọn protocol, không chứng minh đồ án đã hết leakage/bias; chưa triển khai IPS.
- **R1–R4:** nhiệm vụ/dữ liệu/protocol và khác biệt với đồ án ở bảng §1.3; P01 đối chiếu lại R2 abstract, R3 §§3–4 và các đoạn skill/dataset/split của R4. R1 vẫn bị chặn toàn văn, R2 thuộc subscription; global temporal/as-of và first-AC Practice của các paper còn cần đọc/kiểm chứng, chưa coi là research gap đã xác lập.

**Lịch sử ngắn:** v0.2 cập nhật demo React/Vite/FastAPI; v0.3 rà soát nguồn; v0.4–v0.7 mở rộng, chọn lọc và rút gọn Related Work/Comparison/Research Gap; v0.8 thêm Venue Ranking; v0.9 loại khóa luận và đánh số lại R1–R9; v0.10 đồng bộ tham chiếu; v0.11 ghi nhận đọc/kiểm chứng khởi đầu P01; v0.12 ghi nhận audit nguồn lịch sử P02 và mức bằng chứng.
