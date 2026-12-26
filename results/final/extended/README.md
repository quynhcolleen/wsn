# Phép thử độ nhạy của mô hình

Năm giao thức chạy trên 16 thiết lập, seed 100-129. Mỗi thiết lập chỉ đổi một yếu tố so với mạng mặc định, trừ hai tổ hợp khó đổi cả số node và vị trí sink. AODV dùng cấu hình đã tinh chỉnh trong `configs/extended.yaml`, GEAR dùng α = 0,25.

FND đo trong lượt chạy riêng của từng giao thức. PDR, độ trễ và năng lượng mỗi gói tin đo trên cửa sổ chung, kết thúc tại FND sớm nhất của năm giao thức trên cùng seed. Các so sánh đều theo cặp trên cùng seed, tinh chỉnh Holm trên cả 640 phép so.

ARPEES ở đây chỉ gồm phần chọn node chuyển tiếp. Phần lập cụm theo sự kiện không áp dụng cho mạng gửi định kỳ. ARPEES dùng chu kỳ chọn lại đã tinh chỉnh trong `configs/extended.yaml`.

## GEAR so với giao thức cơ sở tốt nhất về FND

Giao thức cơ sở được chọn là giao thức có FND trung bình cao nhất trong các giao thức còn lại.

| Thiết lập | GEAR (s) | Giao thức cơ sở (s) | Chênh lệch (s) | CI 95% (s) | p sau Holm |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mạng mặc định | 1.127,3 | 1.083,9 (ARPEES) | +43,4 | 6,8 đến 80,0 | 1,000 |
| 50 node, sink ở (110, 50) | 254,5 | 329,1 (ARPEES) | −74,6 | −110,0 đến −39,1 | 0,038 |
| 200 node, sink ở (110, 50) | 178,4 | 282,5 (ARPEES) | −104,2 | −117,9 đến −90,4 | < 0,001 |
| Tầm phát 20 m | 570,4 | 583,9 (ARPEES) | −13,5 | −63,2 đến 36,2 | 1,000 |
| Tầm phát 35 m | 2.301,4 | 1.725,5 (ARPEES) | +575,9 | 497,5 đến 654,3 | < 0,001 |
| Tầm phát 50 m | 5.178,0 | 2.578,0 (ARPEES) | +2.600,0 | 2.484,7 đến 2.715,3 | < 0,001 |
| `e_elec` giảm 10 lần | 8.948,3 | 8.389,4 (ARPEES) | +559,0 | 281,6 đến 836,3 | 0,058 |
| Gửi lệch nhau | 1.145,2 | 1.090,2 (ARPEES) | +55,0 | 11,0 đến 99,1 | 1,000 |
| Mất gói tin 5% | 1.045,9 | 975,9 (ARPEES) | +70,0 | 40,4 đến 99,7 | 0,010 |
| Mất gói tin 10% | 983,7 | 926,9 (ARPEES) | +56,8 | 26,1 đến 87,5 | 0,131 |
| Mất gói tin 20% | 854,7 | 819,1 (ARPEES) | +35,6 | 5,4 đến 65,9 | 1,000 |
| Overhearing | 127,8 | 149,1 (Shortest-hop) | −21,3 | −26,6 đến −15,9 | < 0,001 |
| Radio rỗi 10 µW | 1.109,6 | 1.053,2 (ARPEES) | +56,4 | 17,6 đến 95,2 | 0,829 |
| Radio rỗi 50 µW | 1.009,6 | 928,7 (ARPEES) | +80,9 | 46,2 đến 115,7 | 0,012 |
| Radio rỗi 100 µW | 891,1 | 813,7 (ARPEES) | +77,4 | 43,8 đến 111,0 | 0,013 |
| Phí thu thập thông tin | 1.127,3 | 1.083,9 (ARPEES) | +43,4 | 6,8 đến 80,0 | 1,000 |

GEAR có FND cao hơn giao thức cơ sở tốt nhất, có ý nghĩa thống kê, ở 5/16 thiết lập.
GEAR có FND thấp hơn, có ý nghĩa thống kê, ở: 50 node, sink ở (110, 50), 200 node, sink ở (110, 50) và Overhearing.
Chênh lệch chưa có ý nghĩa thống kê ở: Mạng mặc định, Tầm phát 20 m, `e_elec` giảm 10 lần, Gửi lệch nhau, Mất gói tin 10%, Mất gói tin 20%, Radio rỗi 10 µW và Phí thu thập thông tin.

CI 95% trong bảng tính riêng cho từng cặp, chưa tinh chỉnh cho nhiều phép so. Kết luận dựa vào cột p sau Holm.

## Giá trị và thứ hạng

Số trong ngoặc là thứ hạng theo trung bình, hạng 1 là tốt nhất. Cột cuối so với mạng mặc định. Một cặp giao thức chỉ được coi là đảo hạng rõ khi chênh lệch có ý nghĩa thống kê ở cả hai thiết lập. Các trường hợp còn lại được ghi là đảo chưa rõ, kể cả khi chênh lệch có ý nghĩa thống kê ở một trong hai thiết lập.

### FND (s)

| Thiết lập | Shortest-hop | MTE | AODV | GEAR | ARPEES | Đổi thứ hạng so với mặc định |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Mạng mặc định | 351,9 (5) | 457,4 (3) | 411,3 (4) | 1.127,3 (1) | 1.083,9 (2) | mốc so sánh |
| 50 node, sink ở (110, 50) | 158,9 (5) | 179,1 (4) | 220,7 (3) | 254,5 (2) | 329,1 (1) | đảo chưa rõ: AODV hơn MTE, ARPEES hơn GEAR |
| 200 node, sink ở (110, 50) | 70,6 (5) | 117,9 (4) | 133,3 (3) | 178,4 (2) | 282,5 (1) | đảo chưa rõ: AODV hơn MTE, ARPEES hơn GEAR |
| Tầm phát 20 m | 253,6 (5) | 283,8 (4) | 300,0 (3) | 570,4 (2) | 583,9 (1) | đảo chưa rõ: AODV hơn MTE, ARPEES hơn GEAR |
| Tầm phát 35 m | 490,2 (5) | 720,9 (3) | 497,2 (4) | 2.301,4 (1) | 1.725,5 (2) | không |
| Tầm phát 50 m | 873,9 (4) | 1.102,5 (3) | 822,2 (5) | 5.178,0 (1) | 2.578,0 (2) | đảo chưa rõ: Shortest-hop hơn AODV |
| `e_elec` giảm 10 lần | 2.427,4 (5) | 3.386,7 (3) | 2.924,9 (4) | 8.948,3 (1) | 8.389,4 (2) | không |
| Gửi lệch nhau | 354,6 (5) | 459,9 (3) | 425,1 (4) | 1.145,2 (1) | 1.090,2 (2) | không |
| Mất gói tin 5% | 327,4 (5) | 425,7 (3) | 395,4 (4) | 1.045,9 (1) | 975,9 (2) | không |
| Mất gói tin 10% | 311,0 (5) | 403,4 (3) | 387,3 (4) | 983,7 (1) | 926,9 (2) | không |
| Mất gói tin 20% | 279,1 (5) | 361,8 (4) | 382,8 (3) | 854,7 (1) | 819,1 (2) | đảo chưa rõ: AODV hơn MTE |
| Overhearing | 149,1 (1) | 135,4 (3) | 140,9 (2) | 127,8 (4) | 117,4 (5) | **đảo rõ:** Shortest-hop hơn MTE, Shortest-hop hơn GEAR, Shortest-hop hơn ARPEES, MTE hơn ARPEES, AODV hơn GEAR, AODV hơn ARPEES; đảo chưa rõ: Shortest-hop hơn AODV, AODV hơn MTE, MTE hơn GEAR |
| Radio rỗi 10 µW | 349,6 (5) | 453,4 (3) | 408,1 (4) | 1.109,6 (1) | 1.053,2 (2) | không |
| Radio rỗi 50 µW | 339,8 (5) | 437,4 (3) | 394,2 (4) | 1.009,6 (1) | 928,7 (2) | không |
| Radio rỗi 100 µW | 328,4 (5) | 417,9 (3) | 377,9 (4) | 891,1 (1) | 813,7 (2) | không |
| Phí thu thập thông tin | 351,9 (5) | 457,2 (3) | 411,3 (4) | 1.127,3 (1) | 1.083,9 (2) | không |

### PDR (%)

| Thiết lập | Shortest-hop | MTE | AODV | GEAR | ARPEES | Đổi thứ hạng so với mặc định |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Mạng mặc định | 99,25 (4) | 99,32 (1) | 99,32 (2) | 99,16 (5) | 99,26 (3) | mốc so sánh |
| 50 node, sink ở (110, 50) | 98,04 (3) | 98,19 (2) | 98,26 (1) | 96,24 (4) | 84,96 (5) | đảo chưa rõ: Shortest-hop hơn ARPEES, AODV hơn MTE, GEAR hơn ARPEES |
| 200 node, sink ở (110, 50) | 95,56 (4) | 96,68 (2) | 96,97 (1) | 94,98 (5) | 96,50 (3) | đảo chưa rõ: AODV hơn MTE |
| Tầm phát 20 m | 98,63 (3) | 98,73 (2) | 98,77 (1) | 98,45 (4) | 97,29 (5) | đảo chưa rõ: Shortest-hop hơn ARPEES, AODV hơn MTE, GEAR hơn ARPEES |
| Tầm phát 35 m | 99,58 (4) | 99,65 (1) | 99,62 (2) | 99,57 (5) | 99,61 (3) | không |
| Tầm phát 50 m | 99,92 (3) | 99,92 (1) | 99,92 (2) | 99,92 (4) | 99,91 (5) | đảo chưa rõ: Shortest-hop hơn ARPEES, GEAR hơn ARPEES |
| `e_elec` giảm 10 lần | 99,91 (4) | 99,93 (1) | 99,92 (2) | 99,91 (3) | 99,91 (5) | đảo chưa rõ: GEAR hơn Shortest-hop, Shortest-hop hơn ARPEES, GEAR hơn ARPEES |
| Gửi lệch nhau | 99,98 (1) | 99,98 (1) | 99,98 (1) | 99,98 (5) | 99,98 (4) | đảo chưa rõ: Shortest-hop bằng MTE, Shortest-hop bằng AODV, Shortest-hop hơn ARPEES, MTE bằng AODV |
| Mất gói tin 5% | 99,15 (3) | 99,27 (1) | 99,26 (2) | 99,10 (5) | 99,13 (4) | đảo chưa rõ: Shortest-hop hơn ARPEES |
| Mất gói tin 10% | 99,27 (3) | 99,38 (2) | 99,39 (1) | 99,19 (5) | 99,25 (4) | đảo chưa rõ: Shortest-hop hơn ARPEES, AODV hơn MTE |
| Mất gói tin 20% | 98,70 (3) | 98,81 (1) | 98,78 (2) | 98,65 (4) | 98,59 (5) | đảo chưa rõ: Shortest-hop hơn ARPEES, GEAR hơn ARPEES |
| Overhearing | 97,65 (3) | 97,96 (1) | 97,95 (2) | 97,34 (5) | 97,59 (4) | đảo chưa rõ: Shortest-hop hơn ARPEES |
| Radio rỗi 10 µW | 99,33 (4) | 99,42 (2) | 99,42 (1) | 99,22 (5) | 99,33 (3) | đảo chưa rõ: AODV hơn MTE |
| Radio rỗi 50 µW | 99,23 (3) | 99,32 (1) | 99,32 (2) | 99,15 (5) | 99,18 (4) | đảo chưa rõ: Shortest-hop hơn ARPEES |
| Radio rỗi 100 µW | 99,24 (4) | 99,36 (1) | 99,35 (2) | 99,17 (5) | 99,27 (3) | không |
| Phí thu thập thông tin | 99,23 (4) | 99,31 (1) | 99,30 (2) | 99,14 (5) | 99,25 (3) | không |

### Độ trễ (ms)

| Thiết lập | Shortest-hop | MTE | AODV | GEAR | ARPEES | Đổi thứ hạng so với mặc định |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Mạng mặc định | 98,3 (5) | 73,3 (1) | 76,7 (2) | 96,9 (4) | 82,0 (3) | mốc so sánh |
| 50 node, sink ở (110, 50) | 305,4 (4) | 278,8 (3) | 252,5 (2) | 306,0 (5) | 251,3 (1) | đảo chưa rõ: Shortest-hop hơn GEAR, AODV hơn MTE, ARPEES hơn MTE, ARPEES hơn AODV |
| 200 node, sink ở (110, 50) | 531,5 (4) | 293,8 (2) | 262,2 (1) | 615,6 (5) | 365,6 (3) | đảo chưa rõ: Shortest-hop hơn GEAR, AODV hơn MTE |
| Tầm phát 20 m | 146,2 (4) | 128,7 (2) | 118,5 (1) | 170,1 (5) | 129,7 (3) | đảo chưa rõ: Shortest-hop hơn GEAR, AODV hơn MTE |
| Tầm phát 35 m | 55,7 (5) | 43,2 (1) | 50,7 (3) | 49,0 (2) | 52,6 (4) | đảo chưa rõ: GEAR hơn AODV, GEAR hơn ARPEES |
| Tầm phát 50 m | 24,2 (2) | 23,4 (1) | 24,7 (4) | 24,3 (3) | 27,7 (5) | **đảo rõ:** Shortest-hop hơn ARPEES, GEAR hơn ARPEES; đảo chưa rõ: Shortest-hop hơn AODV, Shortest-hop hơn GEAR, GEAR hơn AODV |
| `e_elec` giảm 10 lần | 98,5 (5) | 73,4 (1) | 75,8 (2) | 80,8 (3) | 83,1 (4) | đảo chưa rõ: GEAR hơn ARPEES |
| Gửi lệch nhau | 35,7 (3) | 35,6 (1) | 35,6 (2) | 40,1 (5) | 37,6 (4) | **đảo rõ:** Shortest-hop hơn ARPEES; đảo chưa rõ: Shortest-hop hơn GEAR |
| Mất gói tin 5% | 105,9 (5) | 79,0 (1) | 81,3 (2) | 100,6 (4) | 91,0 (3) | không |
| Mất gói tin 10% | 111,8 (5) | 83,7 (1) | 85,8 (2) | 102,2 (4) | 97,2 (3) | không |
| Mất gói tin 20% | 125,4 (5) | 94,2 (1) | 95,5 (2) | 108,2 (3) | 110,4 (4) | đảo chưa rõ: GEAR hơn ARPEES |
| Overhearing | 97,6 (4) | 72,8 (1) | 78,3 (2) | 107,6 (5) | 89,3 (3) | đảo chưa rõ: Shortest-hop hơn GEAR |
| Radio rỗi 10 µW | 98,3 (5) | 73,3 (1) | 76,7 (2) | 96,6 (4) | 82,0 (3) | không |
| Radio rỗi 50 µW | 98,3 (5) | 73,2 (1) | 76,7 (2) | 95,9 (4) | 82,1 (3) | không |
| Radio rỗi 100 µW | 98,2 (5) | 73,2 (1) | 76,7 (2) | 94,8 (4) | 82,1 (3) | không |
| Phí thu thập thông tin | 98,3 (5) | 73,3 (1) | 76,7 (2) | 96,9 (4) | 82,0 (3) | không |

### Năng lượng mỗi gói tin (mJ)

| Thiết lập | Shortest-hop | MTE | AODV | GEAR | ARPEES | Đổi thứ hạng so với mặc định |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Mạng mặc định | 0,720 (2) | 0,717 (1) | 0,971 (4) | 0,847 (3) | 1,092 (5) | mốc so sánh |
| 50 node, sink ở (110, 50) | 1,546 (2) | 1,542 (1) | 1,779 (3) | 2,327 (5) | 2,302 (4) | **đảo rõ:** AODV hơn GEAR; đảo chưa rõ: ARPEES hơn GEAR |
| 200 node, sink ở (110, 50) | 1,281 (2) | 1,271 (1) | 6,103 (5) | 1,391 (3) | 2,239 (4) | **đảo rõ:** ARPEES hơn AODV |
| Tầm phát 20 m | 0,985 (2) | 0,983 (1) | 1,226 (3) | 1,297 (4) | 1,308 (5) | đảo chưa rõ: AODV hơn GEAR |
| Tầm phát 35 m | 0,504 (2) | 0,500 (1) | 0,839 (4) | 0,546 (3) | 0,951 (5) | không |
| Tầm phát 50 m | 0,353 (2) | 0,347 (1) | 0,682 (5) | 0,383 (3) | 0,585 (4) | **đảo rõ:** ARPEES hơn AODV |
| `e_elec` giảm 10 lần | 0,102 (2) | 0,099 (1) | 0,108 (3) | 0,119 (4) | 0,147 (5) | **đảo rõ:** AODV hơn GEAR |
| Gửi lệch nhau | 0,717 (2) | 0,715 (1) | 0,967 (4) | 0,841 (3) | 1,089 (5) | không |
| Mất gói tin 5% | 0,774 (2) | 0,771 (1) | 1,056 (4) | 0,908 (3) | 1,250 (5) | không |
| Mất gói tin 10% | 0,815 (2) | 0,812 (1) | 1,121 (4) | 0,959 (3) | 1,291 (5) | không |
| Mất gói tin 20% | 0,917 (2) | 0,913 (1) | 1,292 (4) | 1,078 (3) | 1,399 (5) | không |
| Overhearing | 7,892 (1) | 8,006 (2) | 8,393 (3) | 9,412 (4) | 10,201 (5) | **đảo rõ:** Shortest-hop hơn MTE, AODV hơn GEAR |
| Radio rỗi 10 µW | 0,770 (2) | 0,767 (1) | 1,022 (4) | 0,896 (3) | 1,142 (5) | không |
| Radio rỗi 50 µW | 0,972 (2) | 0,969 (1) | 1,231 (4) | 1,092 (3) | 1,345 (5) | không |
| Radio rỗi 100 µW | 1,224 (2) | 1,220 (1) | 1,490 (4) | 1,339 (3) | 1,596 (5) | không |
| Phí thu thập thông tin | 0,722 (2) | 0,719 (1) | 0,971 (4) | 0,847 (3) | 1,091 (5) | không |

## Quy ước của các tùy chọn

- **Gửi lệch nhau:** mỗi node có một độ lệch cố định trong một chu kỳ, năm giao thức trên cùng seed dùng chung. HELLO của GEAR vẫn gửi ở đầu vòng.
- **Mất gói tin:** gói tin dữ liệu và RREP được gửi tối đa 4 lần. Lần nào cũng trừ pin ở cả hai đầu và chờ ACK. ACK dài 88 bit, tính vào năng lượng điều khiển và được giả định là không bao giờ mất. Bản tin broadcast (HELLO, RREQ) mất riêng ở từng node nhận và không được gửi lại, nên AODV có thể không tìm thấy tuyến dù mạng vẫn liên thông. Khi đó gói tin bị bỏ ngay, trong khi RFC 3561 cho phép phát lại RREQ. Nếu RREP mất cả 4 lần thì node nguồn tìm tuyến lại. Với ARPEES, bản tin hỏi có thể mất ở từng node kề, còn bản tin trả lời được gửi tối đa 4 lần. Node hỏi chỉ chọn trong các node trả lời được.
- **Overhearing:** mọi node kề còn sống của node gửi đều trả năng lượng thu cho mỗi lần unicast.
- **Radio rỗi:** đây là công suất trung bình khi radio có lịch ngủ. Mức rỗi thật của radio luôn bật cao hơn nhiều. Năng lượng được trừ vào cuối mỗi vòng trọn vẹn, vòng bị cắt ngang không bị trừ.
- **Phí thu thập thông tin:** Shortest-hop và MTE trả một lượt broadcast 192 bit qua mọi node, lúc đầu và sau mỗi node chết. Các lượt chạy ở đây dừng tại FND nên chỉ có lượt lúc đầu, vì vậy tác động rất nhỏ.
- **Tuyến AODV:** code lưu cả tuyến theo node nguồn, nên mỗi lần dùng sẽ gia hạn cho cả tuyến.
- Lần truyền đang diễn ra vẫn hoàn tất dù node gửi chết giữa chừng.

## Giới hạn

- Các tùy chọn của mô hình được bật riêng lẻ, nên chưa biết chúng kết hợp với nhau ra sao.
- Ở tầm phát khác 25 m, seed nào phải tạo lại mạng để liên thông thì có thể có vị trí node khác với mạng mặc định. Năm giao thức trong cùng thiết lập vẫn dùng chung một mạng.
- α của GEAR, cấu hình AODV và chu kỳ chọn lại của ARPEES được chọn ở mạng mặc định, không tinh chỉnh lại cho từng thiết lập.
- Bản tin hỏi và trả lời của ARPEES dài 200 bit, còn HELLO của GEAR dài 64 bit. Phép thử ARPEES với bản tin 64 bit ở mạng mặc định nằm trong [thư mục riêng](../arpees_64bit/README.md).
- FND của ARPEES cần đọc cùng PDR trong lượt chạy riêng, tính tới FND của chính nó. Ở các thiết lập mà ARPEES có FND trung bình cao hơn GEAR, PDR này là 74,65% so với 96,80% của GEAR (50 node, sink ở (110, 50)), 88,90% so với 98,41% của GEAR (200 node, sink ở (110, 50)) và 92,85% so với 99,42% của GEAR (Tầm phát 20 m). ARPEES có thể chọn một node mà gói tin đã đi qua, khi đó gói tin bị bỏ để tránh lặp vòng và được ghi là `no_route`. Gói tin bị bỏ không tốn năng lượng ở các hop sau, nên FND cao hơn chưa có nghĩa là mạng phân phát được nhiều gói tin hơn. PDR trên cửa sổ chung ở bảng trên không cho thấy hết phần này, vì cửa sổ đó kết thúc sớm hơn.
- Mọi seed đều tạo được mạng liên thông, kể cả ở tầm phát 20 m.

## Tái lập

```bash
.venv/bin/python -m src.extended
```

- [Từng lượt chạy](runs.csv)
- [Trung bình, CI 95% và thứ hạng](criteria.csv)
- [So sánh từng cặp](pairwise.csv)
- [Thay đổi thứ hạng](rank_changes.csv)
- [Cấu hình, nguồn dữ liệu và mã băm](manifest.json)
