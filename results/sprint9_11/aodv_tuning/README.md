# Tinh chỉnh AODV

8 cấu hình AODV chạy ở mạng mặc định trên seed 0-4. FND đo trong lượt chạy riêng của từng cấu hình. Các cột còn lại đo trên cửa sổ chung, kết thúc tại FND sớm nhất của 8 cấu hình trên cùng seed.

| Thời hạn tuyến (s) | Gia hạn khi dùng | FND (s) | PDR (%) | Độ trễ (ms) | Năng lượng điều khiển (J) | Số lần tìm tuyến | Đạt ngưỡng PDR |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 150 | không | 412,1 | 98,73 | 77,7 | 5,465 | 340,0 | có |
| 300 | không | 428,0 | 99,17 | 76,8 | 3,205 | 200,0 | có |
| 600 | không | 439,1 | 99,44 | 76,1 | 1,603 | 100,0 | có |
| 1200 | không | 439,1 | 99,44 | 76,1 | 1,603 | 100,0 | có |
| **150** | có | **439,1** | 99,44 | 76,1 | 1,603 | 100,0 | có |
| 300 | có | 439,1 | 99,44 | 76,1 | 1,603 | 100,0 | có |
| 600 | có | 439,1 | 99,44 | 76,1 | 1,603 | 100,0 | có |
| 1200 | có | 439,1 | 99,44 | 76,1 | 1,603 | 100,0 | có |

## Cấu hình được chọn

Luật chọn được chốt trước khi chạy: trong các cấu hình có PDR không thấp hơn cấu hình tốt nhất quá 1 điểm phần trăm, lấy cấu hình có FND trung bình cao nhất. Nếu hòa thì lấy PDR cao hơn, rồi thời hạn ngắn hơn.

Luật này chọn thời hạn 150 s, có gia hạn. Cấu hình đã ghi vào `configs/extended.yaml` và không đổi nữa.

Khi bật gia hạn, bốn mức thời hạn cho kết quả giống nhau. Mỗi node gửi gói tin 5 s một lần, nên tuyến đang dùng luôn được gia hạn trước khi hết hạn.

Không gia hạn nhưng đặt thời hạn 600 hoặc 1200 s cũng cho đúng kết quả đó, vì ở mạng mặc định các lượt chạy kết thúc trước khi tuyến kịp hết hạn. Luật hòa chọn thời hạn ngắn nhất, nên kết quả này không chứng minh việc gia hạn tốt hơn thời hạn dài.

Code lưu cả tuyến theo node nguồn, nên mỗi lần dùng sẽ gia hạn cho cả tuyến. RFC 3561 gia hạn riêng ở từng node trên đường đi. ACTIVE_ROUTE_TIMEOUT mặc định của RFC là 3 s, ngắn hơn chu kỳ gửi 5 s ở đây, nên nhận xét về gia hạn chỉ đúng với các mức thời hạn đã thử.

## Chạy tiếp sau FND ở seed 100

Lượt chạy dừng khi không còn node sống nào có đường tới sink. AODV dùng cấu hình vừa chọn. Đây là một seed, chỉ để biết thời gian chạy và kiểm tra bộ mô phỏng, chưa đủ để so sánh các giao thức.

| Giao thức | FND (s) | Chia cắt (s) | HND (s) | Lúc dừng (s) | Node chết | Gói tin tạo ra | Gói tin tới sink | Thời gian chạy (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Shortest-hop | 385,0 | 1195,1 | không có | 7965,0 | 30 | 119370 | 24347 | 11,3 |
| MTE | 420,1 | 1145,6 | không có | 9520,0 | 29 | 144193 | 25052 | 13,9 |
| AODV rút gọn | 465,1 | 1130,1 | 1330,0 | 3900,0 | 82 | 38235 | 22291 | 35,1 |
| GEAR | 1035,1 | 1255,3 | 1255,4 | 2405,0 | 89 | 28954 | 23855 | 12,5 |

HND ghi "không có" khi mạng dừng trước lúc một nửa số node chết.

Node bị tách khỏi sink vẫn tạo gói tin. Các gói này được tính là rơi, nên PDR sau FND không so được với PDR trên cửa sổ chung. Các giao thức cũng dừng ở những thời điểm khác nhau, nên số gói tin tạo ra và PDR tính tới lúc dừng không so được giữa các giao thức.

## Tái lập

```bash
.venv/bin/python -m src.aodv_tuning
```

Cấu hình 300 s không gia hạn cho đúng FND, số gói tin và số lần tìm tuyến của AODV trong `results/sprint6_trial.csv`.

- [Từng lượt chạy](runs.csv)
- [Bảng 8 cấu hình](settings.csv)
- [Lượt chạy sau FND](after_fnd.csv)
- [Nguồn dữ liệu và mã băm](manifest.json)
