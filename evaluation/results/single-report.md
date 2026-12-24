# Gợi ý một người cho một task: AI so với công thức

24 task giả lập, AI chạy 3 lần mỗi task. Mô hình: gemini-3.1-flash-lite.

## 12 task thông thường

| Cách chọn | Độ khớp kỹ năng | Giờ quá tải của người được chọn | Chọn người thua kém rõ ràng |
|---|---|---|---|
| Công thức | 82.3% | 4.4 | 0.0% |
| AI | 82.3% | 5.1 | 2.8% |

"Thua kém rõ ràng": có người khác không kém ở cả kỹ năng, quá tải, task quá hạn, và hơn ở ít nhất một mục.

AI chọn giống công thức: 83% số lượt.

## 12 ca khó có đáp án định trước

| Nhóm | Số ca | Công thức chọn đúng | AI chọn đúng |
|---|---|---|---|
| Kỹ năng và tải như nhau, một người từng làm việc tương tự | 4 | 33% | 100% (12/12 lượt) |
| Mô tả task cần thêm một kỹ năng không nằm trong danh sách yêu cầu | 4 | 33% | 100% (12/12 lượt) |
| Chỉ cần số liệu là chọn được, công thức vốn đã làm đúng | 4 | 100% | 100% (12/12 lượt) |

Khi nhiều người bằng điểm công thức, tỉ lệ đúng là xác suất chọn trúng ngẫu nhiên.

## Độ ổn định và tốc độ của AI

- Cùng một người đứng đầu ở cả 3 lần: 23/24 task
- Cùng thứ tự cả danh sách ở cả 3 lần: 19/24 task
- Số lần gọi: 74, trong đó 2 lần lỗi (được chạy lại)
- Thời gian: trung vị 1.2s, lâu nhất 7.0s

## Từng task

| Task | Nhóm | Đáp án | Công thức | AI (3 lần) |
|---|---|---|---|---|
| G01 Model reporting tables | chung | - | M1 | M2 ×2, M3 ×1 |
| G02 Build daily import job | chung | - | M1 | M1 ×3 |
| G03 Restyle dashboard | chung | - | M1 / M2 | M1 ×3 |
| G04 Build customer lookup service | chung | - | M1 / M2 / M3 | M2 ×3 |
| G05 Model reporting tables | chung | - | M1 / M2 | M1 ×3 |
| G06 Write regression tests | chung | - | M1 / M2 | M1 ×3 |
| G07 Model reporting tables | chung | - | M1 | M1 ×3 |
| G08 Build customer lookup service | chung | - | M1 | M1 ×3 |
| G09 Implement sign-in | chung | - | M1 | M1 ×3 |
| G10 Optimize slow queries | chung | - | M1 | M2 ×3 |
| G11 Build daily import job | chung | - | M1 | M1 ×3 |
| G12 Build daily import job | chung | - | M1 | M1 ×3 |
| E1 Fix failed checkout payments | kinh nghiệm | M3 | M1 / M2 / M3 | M3 ×3 |
| E2 Speed up the monthly revenue report | kinh nghiệm | M3 | M1 / M2 / M3 | M3 ×3 |
| E3 Add drag and drop to the schedule page | kinh nghiệm | M3 | M1 / M2 / M3 | M3 ×3 |
| E4 Automate regression tests for sign-in | kinh nghiệm | M3 | M1 / M2 / M3 | M3 ×3 |
| D1 Improve the registration page | mô tả | M3 | M1 / M2 / M3 | M3 ×3 |
| D2 Build the nightly export job | mô tả | M3 | M1 / M2 / M3 | M3 ×3 |
| D3 Show new messages instantly | mô tả | M3 | M1 / M2 / M3 | M3 ×3 |
| D4 Customer list page is slow | mô tả | M3 | M1 / M2 / M3 | M3 ×3 |
| C1 Create the coupon endpoint | kiểm soát | M1 | M1 | M1 ×3 |
| C2 Build the product filter | kiểm soát | M1 | M1 | M1 ×3 |
| C3 Fix failed bank transfers | kiểm soát | M1 | M1 | M1 ×3 |
| C4 Write order export queries | kiểm soát | M1 | M1 | M1 ×3 |
