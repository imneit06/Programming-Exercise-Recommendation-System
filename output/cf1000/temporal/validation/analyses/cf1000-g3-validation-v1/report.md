# Phân tích Validation cho G3

Đã tái dùng BPR factors và đối chiếu ID ứng viên, thứ tự và nguồn điểm của top 10 với run gốc.

| Nhãn | Mô hình | Nhóm | User có nhãn | Cặp dương | NDCG@10 | Recall@10 | Band Ratio |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| solved | bpr | all | 419.00000 | 13449.00000 | 0.07907 | 0.03748 | 0.29082 |
| solved | bpr | warm_user | 418.00000 | 13447.00000 | 0.07926 | 0.03757 | 0.29082 |
| solved | bpr | no_user_factor | 1.00000 | 2.00000 | 0.00000 | 0.00000 | N/A |
| solved | bpr | warm_user_warm_item | 416.00000 | 13096.00000 | 0.07964 | 0.03786 | 0.29082 |
| solved | hybrid | all | 419.00000 | 13449.00000 | 0.07773 | 0.03716 | 0.50099 |
| solved | hybrid | warm_user | 418.00000 | 13447.00000 | 0.07791 | 0.03725 | 0.50099 |
| solved | hybrid | no_user_factor | 1.00000 | 2.00000 | 0.00000 | 0.00000 | N/A |
| solved | hybrid | warm_user_warm_item | 416.00000 | 13096.00000 | 0.07829 | 0.03755 | 0.50099 |
| attempted | bpr | all | 439.00000 | 14458.00000 | 0.07659 | 0.03461 | 0.29082 |
| attempted | bpr | warm_user | 438.00000 | 14456.00000 | 0.07677 | 0.03469 | 0.29082 |
| attempted | bpr | no_user_factor | 1.00000 | 2.00000 | 0.00000 | 0.00000 | N/A |
| attempted | bpr | warm_user_warm_item | 436.00000 | 14040.00000 | 0.07712 | 0.03498 | 0.29082 |
| attempted | hybrid | all | 439.00000 | 14458.00000 | 0.07542 | 0.03439 | 0.50099 |
| attempted | hybrid | warm_user | 438.00000 | 14456.00000 | 0.07559 | 0.03447 | 0.50099 |
| attempted | hybrid | no_user_factor | 1.00000 | 2.00000 | 0.00000 | 0.00000 | N/A |
| attempted | hybrid | warm_user_warm_item | 436.00000 | 14040.00000 | 0.07594 | 0.03477 | 0.50099 |

## Độ phủ Proficiency và challenge band

| Estimator | Band | User có Proficiency | User có Gap | User không có bài trong band | User có dưới 10 bài trong band |
| --- | --- | ---: | ---: | ---: | ---: |
| reference | (-100, 300) | 944 | 944 | 56 | 56 |
| reference | (0, 400) | 944 | 944 | 56 | 56 |
| reference | (100, 500) | 944 | 944 | 56 | 56 |
| q08 | (0, 400) | 944 | 944 | 56 | 56 |
| last_12m | (0, 400) | 934 | 934 | 66 | 66 |
| min10 | (0, 400) | 889 | 889 | 111 | 111 |

## Nguồn điểm theo seed

| Run | User có điểm thiếu hoặc ngoài nguồn chính trong top 10 | Cặp ứng viên theo nguồn | Vị trí top 10 theo nguồn |
| --- | ---: | --- | --- |
| bpr/seed-0 | 10 | {'bpr': 5916490, 'cold_item': 3495666, 'user_fallback_content_topic_only': 87237, 'user_fallback_content_no_evidence': 9693} | {'bpr': 9900, 'user_fallback_content_topic_only': 90, 'user_fallback_content_no_evidence': 10} |
| hybrid/seed-0 | 56 | {'hybrid': 5633149, 'hybrid_available_23': 3333240, 'hybrid_available_03': 283341, 'hybrid_available_19': 162426, 'hybrid_available_02': 87237, 'hybrid_available_00': 9693} | {'hybrid': 9440, 'hybrid_available_03': 460, 'hybrid_available_02': 90, 'hybrid_available_00': 10} |
| bpr/seed-1 | 10 | {'bpr': 5916490, 'cold_item': 3495666, 'user_fallback_content_topic_only': 87237, 'user_fallback_content_no_evidence': 9693} | {'bpr': 9900, 'user_fallback_content_topic_only': 90, 'user_fallback_content_no_evidence': 10} |
| hybrid/seed-1 | 56 | {'hybrid': 5633149, 'hybrid_available_23': 3333240, 'hybrid_available_03': 283341, 'hybrid_available_19': 162426, 'hybrid_available_02': 87237, 'hybrid_available_00': 9693} | {'hybrid': 9440, 'hybrid_available_03': 460, 'hybrid_available_02': 90, 'hybrid_available_00': 10} |
| bpr/seed-2 | 10 | {'bpr': 5916490, 'cold_item': 3495666, 'user_fallback_content_topic_only': 87237, 'user_fallback_content_no_evidence': 9693} | {'bpr': 9900, 'user_fallback_content_topic_only': 90, 'user_fallback_content_no_evidence': 10} |
| hybrid/seed-2 | 56 | {'hybrid': 5633149, 'hybrid_available_23': 3333240, 'hybrid_available_03': 283341, 'hybrid_available_19': 162426, 'hybrid_available_02': 87237, 'hybrid_available_00': 9693} | {'hybrid': 9440, 'hybrid_available_03': 460, 'hybrid_available_02': 90, 'hybrid_available_00': 10} |

Nhóm warm-user × warm-item dùng điểm từ tập ứng viên đầy đủ rồi lọc item trước khi lấy top 10.
Kết quả tập con có mẫu số riêng. Giá trị N/A biểu thị nhóm thiếu nhãn hoặc bằng chứng tương ứng.
Chi tiết theo seed, trọng số thực dùng, Gap và độ nhạy hồ sơ nằm trong summary.json.
