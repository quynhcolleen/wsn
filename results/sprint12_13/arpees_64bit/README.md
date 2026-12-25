# ARPEES với bản tin 64 bit

Bản tin hỏi và trả lời của ARPEES dài 200 bit trong phép so chính, còn HELLO của GEAR dài 64 bit. Phép thử này chạy lại ARPEES với cả hai bản tin dài 64 bit, để biết thứ tự FND giữa GEAR và ARPEES có phụ thuộc vào kích thước bản tin hay không.

Các lượt chạy dùng mạng mặc định, seed 100-129 và dừng ở FND. Cấu hình còn lại giữ như `configs/extended.yaml`. Số của GEAR và của ARPEES 200 bit lấy từ [kết quả năm giao thức](../extended/README.md), trên cùng seed và cùng mạng.

## Giá trị trung bình

Mọi cột đo trong lượt chạy riêng, tính tới FND của chính lượt đó. Vì vậy PDR và năng lượng ở đây khác với số đo trên cửa sổ chung trong kết quả năm giao thức.

| Giao thức | FND (s) | PDR (%) | Năng lượng điều khiển (J) | Năng lượng mỗi gói tin (mJ) |
| --- | ---: | ---: | ---: | ---: |
| GEAR | 1.127,3 | 99,81 | 0,235 | 1,320 |
| ARPEES, bản tin 200 bit | 1.083,9 | 96,69 | 7,752 | 1,190 |
| ARPEES, bản tin 64 bit | 1.196,9 | 94,98 | 2,743 | 0,966 |

## So sánh FND theo cặp

Giá trị p trong bảng là của từng phép so riêng, chưa tinh chỉnh cho nhiều phép so.

| Phép so | Chênh lệch (s) | CI 95% (s) | p | Số seed có chênh lệch dương |
| --- | ---: | ---: | ---: | ---: |
| GEAR trừ ARPEES 200 bit | +43,4 | 6,8 đến 80,0 | 0,022 | 20/30 |
| GEAR trừ ARPEES 64 bit | −69,6 | −113,4 đến −25,7 | 0,003 | 7/30 |
| ARPEES 64 bit trừ ARPEES 200 bit | +113,0 | 92,2 đến 133,8 | < 0,001 | 30/30 |

## Cách đọc kết quả

Thứ tự FND trung bình giữa GEAR và ARPEES đổi chiều khi bản tin ngắn lại từ 200 xuống 64 bit. Kế hoạch đặt phép thử này ngoài bộ 640 phép so của kết quả năm giao thức. Nếu thay nó vào chỗ của phép so GEAR với ARPEES trong bộ đó thì p sau Holm là 0,453, còn với bản tin 200 bit là 1,000.

FND của ARPEES cần đọc cùng PDR. ARPEES có thể chọn một node mà gói tin đã đi qua, khi đó gói tin bị bỏ để tránh lặp vòng. Gói tin bị bỏ không tốn năng lượng ở các hop sau.

## Giới hạn

- Bài báo ghi bản tin hỏi dài 200 bit và không ghi kích thước bản tin trả lời. Mức 64 bit là giả định của phép thử, không phải cấu hình của bài báo.
- Chu kỳ chọn lại node chuyển tiếp được tinh chỉnh với bản tin 200 bit và không tinh chỉnh lại ở đây.
- Phép thử chỉ có mạng mặc định và chỉ so FND. Các thiết lập và tiêu chí khác chưa được thử với bản tin này.

## Tái lập

```bash
.venv/bin/python -m src.arpees_message_size
```

Lệnh này đọc `runs.csv` và `pairwise.csv` trong `results/sprint12_13/extended/`, nên phải có kết quả năm giao thức trước.

- [Từng lượt chạy](runs.csv)
- [Cấu hình, nguồn dữ liệu và mã băm](manifest.json)
