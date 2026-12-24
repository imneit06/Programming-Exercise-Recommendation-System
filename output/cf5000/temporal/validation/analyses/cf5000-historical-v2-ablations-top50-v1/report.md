# Phân tích Validation cho G3

Đã tái dùng BPR factors và đối chiếu ID ứng viên, thứ tự và nguồn điểm của top 10 BPR/Hybrid với run gốc.

Bỏ một thành phần rồi chuẩn hóa trọng số còn lại theo thứ tự CF, Topics, Difficulty.
- cf_topics: 0.888889, 0.111111, 0.000000
- cf_difficulty: 0.888889, 0.000000, 0.111111

| Nhãn | Mô hình | Nhóm | User có nhãn | Cặp dương | NDCG@10 | Recall@10 | Band Ratio |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| solved | bpr | all | 2405.00000 | 106743.00000 | 0.08610 | 0.03042 | 0.27268 |
| solved | bpr | warm_user | 2396.00000 | 106712.00000 | 0.08642 | 0.03054 | 0.27268 |
| solved | bpr | no_user_factor | 9.00000 | 31.00000 | 0.00000 | 0.00000 | N/A |
| solved | bpr | warm_user_warm_item | 2392.00000 | 106128.00000 | 0.08657 | 0.03062 | 0.27268 |
| solved | cf_topics | all | 2405.00000 | 106743.00000 | 0.08368 | 0.02975 | 0.26216 |
| solved | cf_topics | warm_user | 2396.00000 | 106712.00000 | 0.08399 | 0.02986 | 0.26216 |
| solved | cf_topics | no_user_factor | 9.00000 | 31.00000 | 0.00000 | 0.00000 | N/A |
| solved | cf_topics | warm_user_warm_item | 2392.00000 | 106128.00000 | 0.08413 | 0.02994 | 0.26216 |
| solved | cf_difficulty | all | 2405.00000 | 106743.00000 | 0.08974 | 0.03114 | 0.46246 |
| solved | cf_difficulty | warm_user | 2396.00000 | 106712.00000 | 0.09008 | 0.03126 | 0.46246 |
| solved | cf_difficulty | no_user_factor | 9.00000 | 31.00000 | 0.00000 | 0.00000 | N/A |
| solved | cf_difficulty | warm_user_warm_item | 2392.00000 | 106128.00000 | 0.09023 | 0.03134 | 0.46246 |
| solved | hybrid | all | 2405.00000 | 106743.00000 | 0.08659 | 0.03014 | 0.44154 |
| solved | hybrid | warm_user | 2396.00000 | 106712.00000 | 0.08692 | 0.03025 | 0.44154 |
| solved | hybrid | no_user_factor | 9.00000 | 31.00000 | 0.00000 | 0.00000 | N/A |
| solved | hybrid | warm_user_warm_item | 2392.00000 | 106128.00000 | 0.08706 | 0.03033 | 0.44154 |
| attempted | bpr | all | 2505.00000 | 114074.00000 | 0.08580 | 0.02990 | 0.27268 |
| attempted | bpr | warm_user | 2495.00000 | 114036.00000 | 0.08615 | 0.03002 | 0.27268 |
| attempted | bpr | no_user_factor | 10.00000 | 38.00000 | 0.00000 | 0.00000 | N/A |
| attempted | bpr | warm_user_warm_item | 2491.00000 | 113229.00000 | 0.08629 | 0.03012 | 0.27268 |
| attempted | cf_topics | all | 2505.00000 | 114074.00000 | 0.08363 | 0.02940 | 0.26216 |
| attempted | cf_topics | warm_user | 2495.00000 | 114036.00000 | 0.08397 | 0.02952 | 0.26216 |
| attempted | cf_topics | no_user_factor | 10.00000 | 38.00000 | 0.00000 | 0.00000 | N/A |
| attempted | cf_topics | warm_user_warm_item | 2491.00000 | 113229.00000 | 0.08410 | 0.02961 | 0.26216 |
| attempted | cf_difficulty | all | 2505.00000 | 114074.00000 | 0.08965 | 0.03059 | 0.46246 |
| attempted | cf_difficulty | warm_user | 2495.00000 | 114036.00000 | 0.09001 | 0.03071 | 0.46246 |
| attempted | cf_difficulty | no_user_factor | 10.00000 | 38.00000 | 0.00000 | 0.00000 | N/A |
| attempted | cf_difficulty | warm_user_warm_item | 2491.00000 | 113229.00000 | 0.09015 | 0.03082 | 0.46246 |
| attempted | hybrid | all | 2505.00000 | 114074.00000 | 0.08684 | 0.02982 | 0.44154 |
| attempted | hybrid | warm_user | 2495.00000 | 114036.00000 | 0.08718 | 0.02994 | 0.44154 |
| attempted | hybrid | no_user_factor | 10.00000 | 38.00000 | 0.00000 | 0.00000 | N/A |
| attempted | hybrid | warm_user_warm_item | 2491.00000 | 113229.00000 | 0.08733 | 0.03004 | 0.44154 |

## Độ phủ Proficiency và challenge band

| Estimator | Band | User có Proficiency | User có Gap | User không có bài trong band | User có dưới 10 bài trong band |
| --- | --- | ---: | ---: | ---: | ---: |
| reference | (-100, 100) | 4700 | 4700 | 300 | 300 |
| reference | (0, 200) | 4700 | 4700 | 300 | 300 |
| reference | (100, 300) | 4700 | 4700 | 300 | 300 |
| q08 | (0, 200) | 4700 | 4700 | 300 | 300 |
| last_12m | (0, 200) | 4668 | 4668 | 332 | 332 |
| min10 | (0, 200) | 4417 | 4417 | 583 | 583 |

## Nguồn điểm theo seed

| Run | User có điểm thiếu hoặc ngoài nguồn chính trong top 10 | Cặp ứng viên theo nguồn | Vị trí top 10 theo nguồn |
| --- | ---: | --- | --- |
| bpr/seed-0 | 64 | {'bpr': 35952028, 'cold_item': 11027012, 'user_fallback_content_topic_only': 610652, 'user_fallback_content_no_evidence': 9693} | {'bpr': 49360, 'user_fallback_content_topic_only': 630, 'user_fallback_content_no_evidence': 10} |
| hybrid/seed-0 | 300 | {'hybrid': 34192334, 'hybrid_available_23': 10499788, 'hybrid_available_02': 610652, 'hybrid_available_03': 1759694, 'hybrid_available_19': 527224, 'hybrid_available_00': 9693} | {'hybrid': 47000, 'hybrid_available_02': 630, 'hybrid_available_03': 2360, 'hybrid_available_00': 10} |
| cf_topics/seed-0 | 64 | {'cf_topics': 35952028, 'cf_topics_available_19': 11027012, 'cf_topics_available_02': 610652, 'cf_topics_available_00': 9693} | {'cf_topics': 49360, 'cf_topics_available_02': 630, 'cf_topics_available_00': 10} |
| cf_difficulty/seed-0 | 300 | {'cf_difficulty': 34192334, 'cf_difficulty_available_21': 10499788, 'cf_difficulty_available_00': 620345, 'cf_difficulty_available_01': 1759694, 'cf_difficulty_available_17': 527224} | {'cf_difficulty': 47000, 'cf_difficulty_available_00': 640, 'cf_difficulty_available_01': 2360} |
| bpr/seed-1 | 64 | {'bpr': 35952028, 'cold_item': 11027012, 'user_fallback_content_topic_only': 610652, 'user_fallback_content_no_evidence': 9693} | {'bpr': 49360, 'user_fallback_content_topic_only': 630, 'user_fallback_content_no_evidence': 10} |
| hybrid/seed-1 | 300 | {'hybrid': 34192334, 'hybrid_available_23': 10499788, 'hybrid_available_02': 610652, 'hybrid_available_03': 1759694, 'hybrid_available_19': 527224, 'hybrid_available_00': 9693} | {'hybrid': 47000, 'hybrid_available_02': 630, 'hybrid_available_03': 2360, 'hybrid_available_00': 10} |
| cf_topics/seed-1 | 64 | {'cf_topics': 35952028, 'cf_topics_available_19': 11027012, 'cf_topics_available_02': 610652, 'cf_topics_available_00': 9693} | {'cf_topics': 49360, 'cf_topics_available_02': 630, 'cf_topics_available_00': 10} |
| cf_difficulty/seed-1 | 300 | {'cf_difficulty': 34192334, 'cf_difficulty_available_21': 10499788, 'cf_difficulty_available_00': 620345, 'cf_difficulty_available_01': 1759694, 'cf_difficulty_available_17': 527224} | {'cf_difficulty': 47000, 'cf_difficulty_available_00': 640, 'cf_difficulty_available_01': 2360} |
| bpr/seed-2 | 64 | {'bpr': 35952028, 'cold_item': 11027012, 'user_fallback_content_topic_only': 610652, 'user_fallback_content_no_evidence': 9693} | {'bpr': 49360, 'user_fallback_content_topic_only': 630, 'user_fallback_content_no_evidence': 10} |
| hybrid/seed-2 | 300 | {'hybrid': 34192334, 'hybrid_available_23': 10499788, 'hybrid_available_02': 610652, 'hybrid_available_03': 1759694, 'hybrid_available_19': 527224, 'hybrid_available_00': 9693} | {'hybrid': 47000, 'hybrid_available_02': 630, 'hybrid_available_03': 2360, 'hybrid_available_00': 10} |
| cf_topics/seed-2 | 64 | {'cf_topics': 35952028, 'cf_topics_available_19': 11027012, 'cf_topics_available_02': 610652, 'cf_topics_available_00': 9693} | {'cf_topics': 49360, 'cf_topics_available_02': 630, 'cf_topics_available_00': 10} |
| cf_difficulty/seed-2 | 300 | {'cf_difficulty': 34192334, 'cf_difficulty_available_21': 10499788, 'cf_difficulty_available_00': 620345, 'cf_difficulty_available_01': 1759694, 'cf_difficulty_available_17': 527224} | {'cf_difficulty': 47000, 'cf_difficulty_available_00': 640, 'cf_difficulty_available_01': 2360} |

Nhóm warm-user × warm-item dùng điểm từ tập ứng viên đầy đủ rồi lọc item trước khi lấy top 10.
Kết quả tập con có mẫu số riêng. Giá trị N/A biểu thị nhóm thiếu nhãn hoặc bằng chứng tương ứng.
Chi tiết theo seed, trọng số thực dùng, Gap và độ nhạy hồ sơ nằm trong summary.json.
