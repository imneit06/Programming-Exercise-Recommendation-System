# Chuẩn bị dữ liệu Validation

Users: 5000. Gate: PENDING. Không train hoặc mở Test.

| Ground truth | User có nhãn | User không có nhãn | Positive pairs | Sensitivity pairs |
| --- | ---: | ---: | ---: | ---: |
| Solved | 2405 | 2595 | 106743 | 106666 |
| Attempted | 2505 | 2495 | 114074 | 113994 |

Candidate pairs: 47599385. Catalog: 9939.
Solved: first AC trên mọi hoạt động phải là Practice trong cửa sổ và bài thuộc candidates tại cutoff.
Attempted: submission Practice cá nhân hợp lệ trong cửa sổ; giữ retry và SKIPPED theo policy đã duyệt.
Sensitivity loại cặp liên quan SKIPPED và dùng sensitivity candidates; không đổi candidates bằng Accepted tương lai.
Đây là audit dữ liệu để review G2, không phải kết quả mô hình.
