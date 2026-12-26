# Kết quả chốt

Năm giao thức chạy trên 7 kịch bản, seed 100-129. AODV và ARPEES dùng cấu hình đã tinh chỉnh trong `configs/extended.yaml`, GEAR dùng α = 0,25. ARPEES ở đây chỉ gồm phần chọn node chuyển tiếp.

FND đo trong lượt chạy riêng của từng giao thức. PDR, độ trễ và năng lượng mỗi gói tin đo trên cửa sổ chung, kết thúc tại FND sớm nhất của năm giao thức trên cùng seed. Số trong ngoặc là CI 95%, chưa tinh chỉnh cho nhiều phép so. Giá trị trung bình tốt nhất ở mỗi dòng được in đậm, dù chênh lệch có thể chưa có ý nghĩa thống kê.

## FND và PDR đi kèm

Mỗi ô ghi FND trung bình, rồi tới PDR trong lượt chạy riêng, tính tới FND của chính giao thức đó. ARPEES có thể chọn một node mà gói tin đã đi qua. Khi đó gói tin bị bỏ và không tốn năng lượng ở các hop sau, nên FND cao hơn chưa có nghĩa là mạng phân phát được nhiều gói tin hơn.

| Kịch bản | Shortest-hop | MTE | AODV | GEAR | ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mặc định | 351,9 s, 99,34% | 457,4 s, 99,50% | 411,3 s, 99,55% | 1.127,3 s, 99,81% | 1.083,9 s, 96,69% |
| 50 node | 455,7 s, 99,45% | 543,7 s, 99,54% | 565,2 s, 99,57% | 881,1 s, 99,73% | 924,9 s, 95,02% |
| 200 node | 229,1 s, 98,86% | 344,1 s, 99,24% | 241,8 s, 99,07% | 971,4 s, 99,79% | 1.010,7 s, 98,75% |
| Sink ngoài | 110,3 s, 97,10% | 139,3 s, 97,29% | 177,4 s, 98,59% | 235,1 s, 98,54% | 302,4 s, 81,58% |
| T = 1 s | 70,5 s, 99,34% | 91,5 s, 99,50% | 82,3 s, 99,55% | 226,8 s, 99,81% | 216,8 s, 96,69% |
| T = 10 s | 703,8 s, 99,34% | 914,7 s, 99,50% | 822,4 s, 99,55% | 2.254,3 s, 99,81% | 2.167,7 s, 96,69% |
| Pin 2 J | 1.400,1 s, 99,86% | 1.821,9 s, 99,86% | 1.681,2 s, 99,85% | 4.671,1 s, 99,95% | 4.429,9 s, 96,18% |

## Bốn tiêu chí

### FND (s)

| Kịch bản | Shortest-hop | MTE | AODV | GEAR | ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mặc định | 351,9 (323,7 đến 380,1) | 457,4 (421,0 đến 493,8) | 411,3 (371,4 đến 451,2) | **1.127,3** (1.022,3 đến 1.232,4) | 1.083,9 (998,4 đến 1.169,3) |
| 50 node | 455,7 (406,2 đến 505,2) | 543,7 (481,7 đến 605,7) | 565,2 (518,5 đến 612,0) | 881,1 (766,0 đến 996,2) | **924,9** (812,9 đến 1.036,9) |
| 200 node | 229,1 (214,6 đến 243,6) | 344,1 (319,1 đến 369,1) | 241,8 (225,5 đến 258,1) | 971,4 (898,7 đến 1.044,1) | **1.010,7** (960,6 đến 1.060,8) |
| Sink ngoài | 110,3 (98,8 đến 121,8) | 139,3 (120,3 đến 158,4) | 177,4 (157,7 đến 197,2) | 235,1 (202,9 đến 267,3) | **302,4** (270,0 đến 334,8) |
| T = 1 s | 70,5 (64,8 đến 76,1) | 91,5 (84,3 đến 98,8) | 82,3 (74,4 đến 90,3) | **226,8** (206,1 đến 247,4) | 216,8 (199,7 đến 233,9) |
| T = 10 s | 703,8 (647,4 đến 760,2) | 914,7 (842,0 đến 987,5) | 822,4 (742,6 đến 902,2) | **2.254,3** (2.044,2 đến 2.464,4) | 2.167,7 (1.996,8 đến 2.338,6) |
| Pin 2 J | 1.400,1 (1.287,1 đến 1.513,1) | 1.821,9 (1.676,9 đến 1.966,9) | 1.681,2 (1.516,8 đến 1.845,7) | **4.671,1** (4.276,3 đến 5.066,0) | 4.429,9 (4.088,3 đến 4.771,5) |

PDR trong lượt chạy riêng, tính tới FND của chính giao thức đó (%):

| Kịch bản | Shortest-hop | MTE | AODV | GEAR | ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mặc định | 99,34 (99,13 đến 99,54) | 99,50 (99,35 đến 99,65) | 99,55 (99,39 đến 99,71) | 99,81 (99,77 đến 99,86) | 96,69 (95,58 đến 97,80) |
| 50 node | 99,45 (99,31 đến 99,59) | 99,54 (99,40 đến 99,68) | 99,57 (99,46 đến 99,69) | 99,73 (99,66 đến 99,80) | 95,02 (92,82 đến 97,21) |
| 200 node | 98,86 (98,63 đến 99,08) | 99,24 (99,05 đến 99,42) | 99,07 (98,81 đến 99,32) | 99,79 (99,73 đến 99,84) | 98,75 (98,34 đến 99,16) |
| Sink ngoài | 97,10 (96,34 đến 97,86) | 97,29 (96,66 đến 97,92) | 98,59 (98,23 đến 98,95) | 98,54 (98,04 đến 99,03) | 81,58 (75,25 đến 87,90) |
| T = 1 s | 99,34 (99,13 đến 99,54) | 99,50 (99,35 đến 99,65) | 99,55 (99,39 đến 99,71) | 99,81 (99,76 đến 99,85) | 96,69 (95,58 đến 97,80) |
| T = 10 s | 99,34 (99,13 đến 99,54) | 99,50 (99,35 đến 99,65) | 99,55 (99,39 đến 99,71) | 99,81 (99,77 đến 99,86) | 96,69 (95,58 đến 97,80) |
| Pin 2 J | 99,86 (99,81 đến 99,90) | 99,86 (99,83 đến 99,90) | 99,85 (99,81 đến 99,89) | 99,95 (99,93 đến 99,96) | 96,18 (94,98 đến 97,37) |

### PDR (%)

| Kịch bản | Shortest-hop | MTE | AODV | GEAR | ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mặc định | 99,25 (99,03 đến 99,46) | **99,32** (99,10 đến 99,55) | 99,32 (99,09 đến 99,55) | 99,16 (98,97 đến 99,34) | 99,26 (99,02 đến 99,50) |
| 50 node | 99,38 (99,24 đến 99,52) | 99,44 (99,29 đến 99,59) | **99,46** (99,31 đến 99,60) | 99,36 (99,21 đến 99,50) | 98,51 (97,59 đến 99,44) |
| 200 node | 98,80 (98,55 đến 99,05) | **99,06** (98,77 đến 99,34) | 99,00 (98,73 đến 99,27) | 98,84 (98,58 đến 99,10) | 98,93 (98,61 đến 99,26) |
| Sink ngoài | 97,05 (96,35 đến 97,75) | 97,35 (96,59 đến 98,10) | **97,56** (96,77 đến 98,36) | 96,44 (95,83 đến 97,05) | 94,55 (91,73 đến 97,37) |
| T = 1 s | 99,25 (99,03 đến 99,46) | **99,32** (99,10 đến 99,55) | 99,32 (99,09 đến 99,55) | 99,16 (98,97 đến 99,34) | 99,26 (99,02 đến 99,50) |
| T = 10 s | 99,25 (99,03 đến 99,46) | **99,32** (99,10 đến 99,55) | 99,32 (99,09 đến 99,55) | 99,16 (98,97 đến 99,34) | 99,26 (99,02 đến 99,50) |
| Pin 2 J | 99,85 (99,81 đến 99,90) | **99,89** (99,84 đến 99,93) | 99,88 (99,84 đến 99,92) | 99,83 (99,79 đến 99,87) | 99,85 (99,80 đến 99,91) |

### Độ trễ (ms)

| Kịch bản | Shortest-hop | MTE | AODV | GEAR | ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mặc định | 98,3 (91,7 đến 104,9) | **73,3** (68,6 đến 78,0) | 76,7 (71,4 đến 82,0) | 96,9 (87,7 đến 106,0) | 82,0 (77,3 đến 86,7) |
| 50 node | 84,6 (77,2 đến 92,1) | 73,8 (66,5 đến 81,1) | **70,3** (64,8 đến 75,9) | 84,9 (76,7 đến 93,0) | 82,5 (77,2 đến 87,8) |
| 200 node | 131,1 (124,2 đến 138,0) | **79,1** (74,9 đến 83,2) | 93,2 (89,2 đến 97,3) | 100,3 (94,4 đến 106,2) | 88,9 (85,7 đến 92,0) |
| Sink ngoài | 402,1 (347,9 đến 456,2) | 313,9 (263,3 đến 364,5) | **257,7** (208,6 đến 306,7) | 478,7 (429,0 đến 528,3) | 296,4 (252,9 đến 339,9) |
| T = 1 s | 98,3 (91,7 đến 104,9) | **73,3** (68,6 đến 78,0) | 76,7 (71,4 đến 82,0) | 96,9 (87,7 đến 106,0) | 82,0 (77,3 đến 86,7) |
| T = 10 s | 98,3 (91,7 đến 104,9) | **73,3** (68,6 đến 78,0) | 76,7 (71,4 đến 82,0) | 96,9 (87,7 đến 106,0) | 82,0 (77,3 đến 86,7) |
| Pin 2 J | 98,5 (91,9 đến 105,1) | **73,4** (68,7 đến 78,1) | 75,9 (70,7 đến 81,2) | 88,3 (78,9 đến 97,7) | 81,8 (77,1 đến 86,5) |

### Năng lượng mỗi gói tin (mJ)

| Kịch bản | Shortest-hop | MTE | AODV | GEAR | ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mặc định | 0,720 (0,705 đến 0,735) | **0,717** (0,702 đến 0,732) | 0,971 (0,940 đến 1,001) | 0,847 (0,807 đến 0,887) | 1,092 (1,067 đến 1,116) |
| 50 node | 0,783 (0,758 đến 0,808) | **0,781** (0,756 đến 0,806) | 0,845 (0,814 đến 0,877) | 1,042 (0,982 đến 1,102) | 0,994 (0,960 đến 1,028) |
| 200 node | 0,691 (0,682 đến 0,700) | **0,687** (0,678 đến 0,695) | 2,213 (2,127 đến 2,298) | 0,739 (0,728 đến 0,751) | 1,419 (1,396 đến 1,442) |
| Sink ngoài | 1,345 (1,312 đến 1,378) | **1,340** (1,307 đến 1,373) | 2,263 (2,154 đến 2,372) | 1,673 (1,591 đến 1,754) | 1,916 (1,822 đến 2,011) |
| T = 1 s | 0,720 (0,705 đến 0,735) | **0,717** (0,702 đến 0,732) | 0,971 (0,940 đến 1,001) | 0,847 (0,807 đến 0,887) | 1,092 (1,067 đến 1,116) |
| T = 10 s | 0,720 (0,705 đến 0,735) | **0,717** (0,702 đến 0,732) | 0,971 (0,940 đến 1,001) | 0,847 (0,807 đến 0,887) | 1,092 (1,067 đến 1,116) |
| Pin 2 J | 0,718 (0,703 đến 0,733) | **0,715** (0,700 đến 0,730) | 0,783 (0,764 đến 0,801) | 0,876 (0,825 đến 0,927) | 1,090 (1,065 đến 1,114) |

## Kiểm định từng cặp

Có 280 phép so: 10 cặp × 4 tiêu chí × 7 kịch bản, tinh chỉnh Holm trên cả 280 phép so. Có 202 phép so có p sau Holm dưới 0,05. Bảng ghi giao thức tốt hơn ở các phép so đó. Dấu = nghĩa là chưa đủ bằng chứng để nói hai giao thức khác nhau.

### Kiểm định FND

Kết quả về FND của ARPEES cần đọc cùng PDR trong lượt chạy riêng ở bảng trên.

|  | Shortest-hop và MTE | Shortest-hop và AODV | Shortest-hop và GEAR | Shortest-hop và ARPEES | MTE và AODV | MTE và GEAR | MTE và ARPEES | AODV và GEAR | AODV và ARPEES | GEAR và ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mặc định | MTE | = | GEAR | ARPEES | = | GEAR | ARPEES | GEAR | ARPEES | = |
| 50 node | MTE | AODV | GEAR | ARPEES | = | GEAR | ARPEES | GEAR | ARPEES | = |
| 200 node | MTE | = | GEAR | ARPEES | MTE | GEAR | ARPEES | GEAR | ARPEES | = |
| Sink ngoài | = | AODV | GEAR | ARPEES | AODV | GEAR | ARPEES | GEAR | ARPEES | ARPEES |
| T = 1 s | MTE | = | GEAR | ARPEES | = | GEAR | ARPEES | GEAR | ARPEES | = |
| T = 10 s | MTE | = | GEAR | ARPEES | = | GEAR | ARPEES | GEAR | ARPEES | = |
| Pin 2 J | MTE | = | GEAR | ARPEES | = | GEAR | ARPEES | GEAR | ARPEES | = |

### Kiểm định PDR

|  | Shortest-hop và MTE | Shortest-hop và AODV | Shortest-hop và GEAR | Shortest-hop và ARPEES | MTE và AODV | MTE và GEAR | MTE và ARPEES | AODV và GEAR | AODV và ARPEES | GEAR và ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mặc định | MTE | AODV | = | = | = | MTE | = | AODV | = | = |
| 50 node | MTE | AODV | = | = | = | MTE | = | AODV | = | = |
| 200 node | MTE | AODV | = | = | = | MTE | = | AODV | = | = |
| Sink ngoài | = | AODV | Shortest-hop | = | = | MTE | = | AODV | = | = |
| T = 1 s | MTE | AODV | = | = | = | MTE | = | AODV | = | = |
| T = 10 s | MTE | AODV | = | = | = | MTE | = | AODV | = | = |
| Pin 2 J | MTE | AODV | = | = | = | MTE | MTE | AODV | = | = |

### Kiểm định độ trễ

|  | Shortest-hop và MTE | Shortest-hop và AODV | Shortest-hop và GEAR | Shortest-hop và ARPEES | MTE và AODV | MTE và GEAR | MTE và ARPEES | AODV và GEAR | AODV và ARPEES | GEAR và ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mặc định | MTE | AODV | = | ARPEES | = | MTE | MTE | AODV | AODV | ARPEES |
| 50 node | MTE | AODV | = | = | = | = | MTE | AODV | AODV | = |
| 200 node | MTE | AODV | GEAR | ARPEES | MTE | MTE | MTE | = | = | ARPEES |
| Sink ngoài | MTE | AODV | = | ARPEES | AODV | MTE | = | AODV | AODV | ARPEES |
| T = 1 s | MTE | AODV | = | ARPEES | = | MTE | MTE | AODV | AODV | ARPEES |
| T = 10 s | MTE | AODV | = | ARPEES | = | MTE | MTE | AODV | AODV | ARPEES |
| Pin 2 J | MTE | AODV | = | ARPEES | = | MTE | MTE | = | AODV | = |

### Kiểm định năng lượng mỗi gói tin

|  | Shortest-hop và MTE | Shortest-hop và AODV | Shortest-hop và GEAR | Shortest-hop và ARPEES | MTE và AODV | MTE và GEAR | MTE và ARPEES | AODV và GEAR | AODV và ARPEES | GEAR và ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mặc định | MTE | Shortest-hop | Shortest-hop | Shortest-hop | MTE | MTE | MTE | GEAR | AODV | GEAR |
| 50 node | MTE | Shortest-hop | Shortest-hop | Shortest-hop | MTE | MTE | MTE | AODV | AODV | = |
| 200 node | MTE | Shortest-hop | Shortest-hop | Shortest-hop | MTE | MTE | MTE | GEAR | ARPEES | GEAR |
| Sink ngoài | MTE | Shortest-hop | Shortest-hop | Shortest-hop | MTE | MTE | MTE | GEAR | ARPEES | GEAR |
| T = 1 s | MTE | Shortest-hop | Shortest-hop | Shortest-hop | MTE | MTE | MTE | GEAR | AODV | GEAR |
| T = 10 s | MTE | Shortest-hop | Shortest-hop | Shortest-hop | MTE | MTE | MTE | GEAR | AODV | GEAR |
| Pin 2 J | MTE | Shortest-hop | Shortest-hop | Shortest-hop | MTE | MTE | MTE | AODV | AODV | GEAR |

## Sau FND

Mạng mặc định chạy tiếp trên 30 seed tới khi không còn node sống nào có đường tới sink. Mạng bị chia cắt ở lần đầu có node sống không còn đường tới sink. Các giao thức dừng ở những thời điểm khác nhau, nên PDR sau FND không so được giữa các giao thức.

| Đại lượng | Shortest-hop | MTE | AODV | GEAR | ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: |
| FND (s) | 351,9 (323,7 đến 380,1) | 457,4 (421,0 đến 493,8) | 411,3 (371,4 đến 451,2) | 1.127,3 (1.022,3 đến 1.232,4) | 1.083,9 (998,4 đến 1.169,3) |
| PDR tới FND riêng (%) | 99,34 (99,13 đến 99,54) | 99,50 (99,35 đến 99,65) | 99,55 (99,39 đến 99,71) | 99,81 (99,77 đến 99,86) | 96,69 (95,58 đến 97,80) |
| Lúc mạng bị chia cắt (s) | 1.362,0 (1.243,3 đến 1.480,6) | 1.340,9 (1.225,7 đến 1.456,1) | 1.250,6 (1.146,9 đến 1.354,3) | 1.329,3 (1.219,8 đến 1.438,8) | 1.462,2 (1.378,2 đến 1.546,3) |
| Lúc dừng (s) | 6.374,4 (4.586,7 đến 8.162,1) | 6.124,6 (4.310,9 đến 7.938,4) | 4.250,9 (2.799,4 đến 5.702,3) | 3.247,7 (1.710,1 đến 4.785,4) | 3.981,0 (2.449,7 đến 5.512,4) |
| Số node chết lúc dừng | 25,8 (23,4 đến 28,2) | 26,5 (24,2 đến 28,9) | 55,8 (44,3 đến 67,2) | 45,4 (34,4 đến 56,5) | 56,3 (45,5 đến 67,2) |
| Gói tin tạo ra | 98.193 (72.304 đến 124.082) | 93.760 (67.897 đến 119.623) | 36.996 (30.519 đến 43.473) | 31.011 (26.409 đến 35.613) | 36.996 (32.298 đến 41.693) |
| Gói tin tới sink | 26.627 (24.247 đến 29.007) | 26.844 (24.395 đến 29.293) | 24.485 (22.380 đến 26.591) | 26.662 (24.309 đến 29.015) | 24.966 (22.851 đến 27.082) |
| Số seed đạt HND | 0/30 | 0/30 | 16/30 | 9/30 | 15/30 |

HND là lúc một nửa số node chết. HND không được kiểm định, vì có lượt dừng trước khi tới mốc này. Bảng sau ghi giao thức có giá trị cao hơn, với p sau Holm trên 30 phép so dưới 0,05.

|  | Shortest-hop và MTE | Shortest-hop và AODV | Shortest-hop và GEAR | Shortest-hop và ARPEES | MTE và AODV | MTE và GEAR | MTE và ARPEES | AODV và GEAR | AODV và ARPEES | GEAR và ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Lúc mạng bị chia cắt | Shortest-hop | Shortest-hop | Shortest-hop | ARPEES | MTE | = | ARPEES | GEAR | ARPEES | ARPEES |
| Lúc dừng | = | Shortest-hop | Shortest-hop | Shortest-hop | MTE | MTE | MTE | = | = | ARPEES |
| Gói tin tới sink | MTE | Shortest-hop | = | Shortest-hop | MTE | = | MTE | GEAR | ARPEES | GEAR |

## Khảo sát α của GEAR

FND đo trong lượt chạy riêng. PDR và độ trễ đo trên cửa sổ chung của 11 mức α và bốn giao thức còn lại. Một mức đạt ngưỡng nếu PDR trung bình không kém giao thức tốt nhất trong bốn giao thức còn lại quá 1 điểm phần trăm, tức từ 98,32% trở lên.

| α | FND (s) | PDR (%) | Độ trễ (ms) | Đạt ngưỡng |
| --- | ---: | ---: | ---: | ---: |
| 0,0 | 1.116,7 | 99,05 | 207,5 | có |
| **0,1** | 1.159,0 | 99,07 | 143,2 | có |
| 0,2 | 1.148,0 | 99,12 | 109,5 | có |
| 0,3 | 1.126,5 | 99,21 | 88,0 | có |
| 0,4 | 1.099,5 | 99,30 | 79,4 | có |
| 0,5 | 1.075,3 | 99,31 | 75,4 | có |
| 0,6 | 1.034,4 | 99,32 | 73,2 | có |
| 0,7 | 993,4 | 99,34 | 71,9 | có |
| 0,8 | 949,7 | 99,33 | 72,6 | có |
| 0,9 | 932,5 | 99,33 | 73,6 | có |
| 1,0 | 915,5 | 99,31 | 77,5 | có |

Mức α = 0,1 có FND trung bình cao nhất trong các mức đạt ngưỡng. So sánh chính vẫn dùng α = 0,25, vì mức này được chọn trên bộ seed tinh chỉnh.

## Các kết quả khác trong bộ này

- [Phép thử độ nhạy trên 16 thiết lập](extended/README.md)
- [ARPEES với bản tin 64 bit](arpees_64bit/README.md)
- [Tắt phần xét pin của GEAR và so lại α](gear_checks/README.md)

## Tái lập

```bash
.venv/bin/python -m src.final
```

- [Từng lượt chạy](measurements.csv)
- [Bốn tiêu chí](criteria.csv)
- [So sánh từng cặp](pairwise.csv)
- [PDR trong lượt chạy riêng](own_pdr.csv)
- [Từng lượt chạy sau FND](after_fnd.csv)
- [Tổng hợp sau FND](after_summary.csv)
- [So sánh từng cặp sau FND](after_pairwise.csv)
- [Khảo sát α](alpha.csv)
- [Từng lượt chạy khảo sát α](alpha_runs.csv)
- [Pin còn lại của từng node](residual_energy.csv)
- [Pin còn lại theo vị trí](spatial.csv)
- [Cấu hình, nguồn dữ liệu và mã băm](manifest.json)
