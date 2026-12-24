# Kết quả so sánh các cách phân công

12/12 kịch bản giả lập (seed 2026), 120 task. Mỗi số là trung bình trên một kịch bản. "Giờ quá tải thêm" chỉ tính phần do kế hoạch gây ra.

## Tất cả kịch bản

| Cách phân công | Độ khớp kỹ năng | Giờ quá tải thêm | Ngày quá tải thêm | Task có người làm | Task khớp dưới 50% |
|---|---|---|---|---|---|
| Chỉ xét kỹ năng | 89.8% | 44.3 | 10.9 | 91.7% | 0.0 |
| Thuật toán | 85.7% | 38.5 | 8.8 | 91.7% | 0.1 |
| Agent | 85.4% | 33.1 | 9.1 | 86.9% | 0.1 |

## Tải công việc nhẹ

| Cách phân công | Độ khớp kỹ năng | Giờ quá tải thêm | Ngày quá tải thêm | Task có người làm | Task khớp dưới 50% |
|---|---|---|---|---|---|
| Chỉ xét kỹ năng | 90.6% | 20.6 | 5.8 | 93.8% | 0.0 |
| Thuật toán | 85.4% | 13.9 | 3.5 | 93.8% | 0.2 |
| Agent | 84.0% | 12.2 | 4.4 | 91.7% | 0.2 |

## Tải công việc vừa

| Cách phân công | Độ khớp kỹ năng | Giờ quá tải thêm | Ngày quá tải thêm | Task có người làm | Task khớp dưới 50% |
|---|---|---|---|---|---|
| Chỉ xét kỹ năng | 90.5% | 30.2 | 8.8 | 85.0% | 0.0 |
| Thuật toán | 85.7% | 25.6 | 6.0 | 85.0% | 0.0 |
| Agent | 86.7% | 25.6 | 6.5 | 84.2% | 0.0 |

## Tải công việc căng

| Cách phân công | Độ khớp kỹ năng | Giờ quá tải thêm | Ngày quá tải thêm | Task có người làm | Task khớp dưới 50% |
|---|---|---|---|---|---|
| Chỉ xét kỹ năng | 88.4% | 82.2 | 18.2 | 95.8% | 0.0 |
| Thuật toán | 86.1% | 76.0 | 16.8 | 95.8% | 0.0 |
| Agent | 85.5% | 61.6 | 16.5 | 86.1% | 0.0 |

## Agent so với thuật toán, theo từng kịch bản

| Kịch bản | Tải | Khớp kỹ năng: thuật toán → agent | Giờ quá tải thêm: thuật toán → agent |
|---|---|---|---|
| S01 | nhẹ | 79% → 79% | 0.0 → 3.3 |
| S02 | nhẹ | 89% → 86% | 42.1 → 36.7 |
| S03 | nhẹ | 93% → 92% | 13.4 → 8.9 |
| S04 | nhẹ | 81% → 80% | 0.0 → 0.0 |
| S05 | vừa | 86% → 86% | 4.4 → 4.4 |
| S06 | vừa | 88% → 84% | 0.9 → 1.5 |
| S07 | vừa | 82% → 85% | 80.7 → 76.9 |
| S08 | vừa | 88% → 92% | 16.3 → 19.5 |
| S09 | căng | 77% → 74% | 86.4 → 77.8 |
| S10 | căng | 92% → 92% | 55.9 → 54.2 |
| S11 | căng | 83% → 79% | 71.4 → 62.6 |
| S12 | căng | 92% → 97% | 90.2 → 51.5 |

## Độ ổn định của agent

- Số lần chạy: 40, trong đó 4 lần lỗi khi gọi mô hình (được chạy lại)
- Tự hoàn thành, không cần thuật toán dự phòng: 36/36
- Số bước trung bình: 7.2
- Thời gian mô hình xử lý (không tính thời gian chờ do giới hạn số lần gọi): trung vị 13.4s, lâu nhất 24.7s
- Kịch bản cho cùng một kế hoạch ở cả 3 lần chạy: 1/12
- Mô hình: gemini-3.1-flash-lite

## Phân công thủ công

Chỉ so trên các kịch bản đã làm thủ công: S01, S05, S09.

| Cách phân công | Độ khớp kỹ năng | Giờ quá tải thêm | Ngày quá tải thêm | Task có người làm | Task khớp dưới 50% |
|---|---|---|---|---|---|
| Thủ công | 86.5% | 35.3 | 11.0 | 76.7% | 0.3 |
| Chỉ xét kỹ năng | 86.6% | 36.8 | 11.0 | 86.7% | 0.0 |
| Thuật toán | 80.5% | 30.3 | 8.7 | 86.7% | 0.0 |
| Agent | 79.6% | 28.5 | 10.6 | 84.4% | 0.0 |
