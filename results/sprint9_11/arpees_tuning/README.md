# Tinh chỉnh ARPEES

Năm mức chu kỳ chọn lại node chuyển tiếp chạy ở mạng mặc định trên seed 0-4. Mức gốc trong các bài báo là 30 khung dữ liệu mỗi vòng, ứng với 30 chu kỳ gửi ở đây. FND đo trong lượt chạy riêng của từng mức. Các cột còn lại đo trên cửa sổ chung, kết thúc tại FND sớm nhất của năm mức trên cùng seed.

| Chu kỳ chọn lại | FND (s) | PDR (%) | Độ trễ (ms) | Số hop | Năng lượng điều khiển (J) | Năng lượng mỗi gói tin (mJ) | Số lần hỏi | Đạt ngưỡng PDR |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **1** | **924,0** | 99,33 | 88,9 | 2,29 | 3,369 | 1,148 | 7133,4 | có |
| 5 | 900,1 | 99,43 | 78,0 | 2,29 | 0,695 | 0,837 | 1470,2 | có |
| 10 | 752,1 | 99,49 | 78,3 | 2,29 | 0,352 | 0,797 | 743,8 | có |
| 30 (mức gốc) | 670,1 | 99,50 | 85,7 | 2,29 | 0,133 | 0,770 | 281,2 | có |
| 60 | 432,1 | 99,45 | 91,3 | 2,29 | 0,070 | 0,762 | 148,4 | có |

## FND của từng seed

| Seed | 1 | 5 | 10 | 30 | 60 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 885,1 | 935,1 | 760,0 | 560,0 | 480,1 |
| 1 | 1160,0 | 1050,0 | 1130,0 | 1010,1 | 450,1 |
| 2 | 1050,0 | 1015,1 | 700,0 | 730,0 | 480,0 |
| 3 | 850,0 | 925,1 | 630,2 | 530,1 | 245,1 |
| 4 | 675,0 | 575,0 | 540,1 | 520,2 | 505,1 |

## Mức được chọn

Luật chọn giống luật của AODV: trong các mức có PDR không thấp hơn mức tốt nhất quá 1 điểm phần trăm, lấy mức có FND trung bình cao nhất. Nếu hòa thì lấy PDR cao hơn, rồi chu kỳ dài hơn.

Luật này chọn 1 chu kỳ. Mức này đã ghi vào `configs/extended.yaml` và không đổi nữa.

## Giới hạn

- Một bản thử tạm đã chạy trên cùng bộ seed này trước khi luật chọn được ghi ra. Luật được giữ nguyên như của AODV, nhưng không thể coi là chốt trước khi thấy số.
- Phép tinh chỉnh chỉ có 5 seed, nên chênh lệch nhỏ giữa hai mức gần nhau chưa đủ để kết luận mức nào tốt hơn.
- Đây chỉ là phần chọn node chuyển tiếp của ARPEES. Phần lập cụm theo sự kiện không áp dụng cho mạng gửi định kỳ.
- Bản tin hỏi dài 200 bit theo bài báo. Các bài không ghi kích thước bản tin trả lời, nên dự án cũng lấy 200 bit.

## Tái lập

```bash
.venv/bin/python -m src.arpees_tuning
```

- [Từng lượt chạy](runs.csv)
- [Bảng năm mức](settings.csv)
- [Nguồn dữ liệu và mã băm](manifest.json)
