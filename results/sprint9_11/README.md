# So sánh từng cặp giao thức trên bốn tiêu chí

Bảng này tính lại từ số đo của Sprint 7 trên 30 seed (100-129), không chạy thêm mô phỏng. FND là lúc node đầu tiên hết pin, đo trong lượt chạy riêng của từng giao thức. PDR, độ trễ và năng lượng mỗi gói tin đo trên cửa sổ chung. Với mỗi seed, cửa sổ này bắt đầu từ lúc mạng chạy và kết thúc tại FND sớm nhất của bốn giao thức.

## Kết quả theo tiêu chí

Số trong bảng là trung bình, số trong ngoặc là CI 95%. Giá trị trung bình tốt nhất ở mỗi dòng được in đậm, dù chênh lệch có thể chưa có ý nghĩa thống kê.

### FND (s)

| Kịch bản | Shortest-hop | MTE | AODV | GEAR |
| --- | ---: | ---: | ---: | ---: |
| Mặc định | 351,9 (323,7 đến 380,1) | 457,4 (421,0 đến 493,8) | 399,3 (362,3 đến 436,2) | **1.127,3** (1.022,3 đến 1.232,4) |
| 50 node | 455,7 (406,2 đến 505,2) | 543,7 (481,7 đến 605,7) | 560,1 (514,4 đến 605,7) | **881,1** (766,0 đến 996,2) |
| 200 node | 229,1 (214,6 đến 243,6) | 344,1 (319,1 đến 369,1) | 241,4 (225,3 đến 257,5) | **971,4** (898,7 đến 1.044,1) |
| Sink ngoài | 110,3 (98,8 đến 121,8) | 139,3 (120,3 đến 158,4) | 177,4 (157,7 đến 197,2) | **235,1** (202,9 đến 267,3) |
| T = 1 s | 70,5 (64,8 đến 76,1) | 91,5 (84,3 đến 98,8) | 82,3 (74,4 đến 90,3) | **226,8** (206,1 đến 247,4) |
| T = 10 s | 703,8 (647,4 đến 760,2) | 914,7 (842,0 đến 987,5) | 768,8 (702,8 đến 834,7) | **2.254,3** (2.044,2 đến 2.464,4) |
| Pin 2 J | 1.400,1 (1.287,1 đến 1.513,1) | 1.821,9 (1.676,9 đến 1.966,9) | 1.614,4 (1.467,5 đến 1.761,3) | **4.671,1** (4.276,3 đến 5.066,0) |

### PDR (%)

PDR tính cả gói tin chưa tới sink khi cửa sổ đo kết thúc. Mục về gói tin dở dang và gói tin rơi tách riêng hai loại này.

| Kịch bản | Shortest-hop | MTE | AODV | GEAR |
| --- | ---: | ---: | ---: | ---: |
| Mặc định | 99,21 (99,00 đến 99,43) | **99,29** (99,07 đến 99,51) | 99,08 (98,85 đến 99,31) | 99,13 (98,94 đến 99,31) |
| 50 node | 99,34 (99,20 đến 99,49) | **99,40** (99,25 đến 99,55) | 99,10 (98,95 đến 99,25) | 99,32 (99,18 đến 99,46) |
| 200 node | 98,80 (98,55 đến 99,05) | **99,06** (98,77 đến 99,34) | 99,00 (98,73 đến 99,27) | 98,84 (98,58 đến 99,10) |
| Sink ngoài | 97,05 (96,35 đến 97,75) | 97,35 (96,59 đến 98,10) | **97,56** (96,77 đến 98,36) | 96,44 (95,83 đến 97,05) |
| T = 1 s | 99,25 (99,03 đến 99,46) | **99,32** (99,10 đến 99,55) | 99,32 (99,09 đến 99,55) | 99,16 (98,97 đến 99,34) |
| T = 10 s | 99,15 (98,94 đến 99,36) | **99,22** (99,00 đến 99,44) | 98,67 (98,43 đến 98,92) | 99,07 (98,88 đến 99,25) |
| Pin 2 J | 99,86 (99,82 đến 99,91) | **99,89** (99,85 đến 99,94) | 99,56 (99,49 đến 99,62) | 99,84 (99,80 đến 99,88) |

### Độ trễ (ms)

| Kịch bản | Shortest-hop | MTE | AODV | GEAR |
| --- | ---: | ---: | ---: | ---: |
| Mặc định | 98,3 (91,7 đến 104,9) | **73,3** (68,6 đến 78,0) | 77,2 (71,9 đến 82,4) | 96,8 (87,6 đến 106,0) |
| 50 node | 84,6 (77,2 đến 92,1) | 73,8 (66,5 đến 81,1) | **70,6** (65,0 đến 76,1) | 84,9 (76,7 đến 93,0) |
| 200 node | 131,1 (124,2 đến 138,0) | **79,1** (74,9 đến 83,2) | 93,2 (89,2 đến 97,3) | 100,3 (94,4 đến 106,2) |
| Sink ngoài | 402,1 (347,9 đến 456,2) | 313,9 (263,3 đến 364,5) | **257,7** (208,6 đến 306,7) | 478,7 (429,0 đến 528,3) |
| T = 1 s | 98,3 (91,7 đến 104,9) | **73,3** (68,6 đến 78,0) | 76,7 (71,4 đến 82,0) | 96,9 (87,7 đến 106,0) |
| T = 10 s | 98,3 (91,7 đến 104,9) | **73,3** (68,6 đến 78,0) | 78,0 (72,8 đến 83,2) | 96,5 (87,3 đến 105,7) |
| Pin 2 J | 98,5 (91,9 đến 105,1) | **73,4** (68,7 đến 78,1) | 76,7 (71,5 đến 81,9) | 88,2 (78,7 đến 97,6) |

### Năng lượng mỗi gói tin (mJ)

| Kịch bản | Shortest-hop | MTE | AODV | GEAR |
| --- | ---: | ---: | ---: | ---: |
| Mặc định | 0,720 (0,705 đến 0,735) | **0,717** (0,702 đến 0,732) | 1,119 (1,092 đến 1,145) | 0,846 (0,806 đến 0,886) |
| 50 node | 0,783 (0,758 đến 0,808) | **0,781** (0,756 đến 0,806) | 0,887 (0,860 đến 0,915) | 1,043 (0,982 đến 1,104) |
| 200 node | 0,691 (0,682 đến 0,700) | **0,687** (0,678 đến 0,695) | 2,213 (2,127 đến 2,298) | 0,739 (0,728 đến 0,751) |
| Sink ngoài | 1,345 (1,312 đến 1,378) | **1,340** (1,307 đến 1,373) | 2,263 (2,154 đến 2,372) | 1,673 (1,591 đến 1,754) |
| T = 1 s | 0,720 (0,705 đến 0,735) | **0,717** (0,702 đến 0,732) | 0,971 (0,940 đến 1,001) | 0,847 (0,807 đến 0,887) |
| T = 10 s | 0,720 (0,705 đến 0,735) | **0,717** (0,702 đến 0,732) | 1,377 (1,345 đến 1,409) | 0,845 (0,805 đến 0,885) |
| Pin 2 J | 0,718 (0,703 đến 0,733) | **0,715** (0,700 đến 0,730) | 1,015 (0,999 đến 1,031) | 0,875 (0,824 đến 0,926) |

## Kiểm định từng cặp

Có 168 phép so: 6 cặp × 4 tiêu chí × 7 kịch bản. Mỗi phép so dùng kiểm định t theo cặp trên cùng seed. Giá trị p được tinh chỉnh Holm trên cả 168 phép so, và 134 phép so có p dưới 0,05. Bảng dưới ghi giao thức tốt hơn ở những phép so đó. Dấu = nghĩa là chưa đủ bằng chứng để nói hai giao thức khác nhau.

Bảng không cho biết chênh lệch lớn hay nhỏ. Độ lớn nằm ở cột `mean_diff` của [pairwise.csv](pairwise.csv). CI trong file đó chưa tinh chỉnh cho nhiều phép so, nên có dòng CI không chứa 0 nhưng vẫn mang dấu =.

Có 43 phép so có chênh lệch phân bố lệch nhiều (hệ số lệch có trị tuyệt đối trên 1). Khi thay bằng kiểm định Wilcoxon cho các phép so này, 4 kết luận thay đổi: PDR ở kịch bản Mặc định giữa Shortest-hop và AODV; PDR ở kịch bản Sink ngoài giữa Shortest-hop và MTE; PDR ở kịch bản Sink ngoài giữa MTE và AODV; Độ trễ ở kịch bản Pin 2 J giữa AODV và GEAR.

### Kiểm định FND

| Kịch bản | Shortest-hop và MTE | Shortest-hop và AODV | Shortest-hop và GEAR | MTE và AODV | MTE và GEAR | AODV và GEAR |
| --- | --- | --- | --- | --- | --- | --- |
| Mặc định | MTE | = | GEAR | = | GEAR | GEAR |
| 50 node | MTE | AODV | GEAR | = | GEAR | GEAR |
| 200 node | MTE | = | GEAR | MTE | GEAR | GEAR |
| Sink ngoài | MTE | AODV | GEAR | AODV | GEAR | GEAR |
| T = 1 s | MTE | = | GEAR | = | GEAR | GEAR |
| T = 10 s | MTE | = | GEAR | MTE | GEAR | GEAR |
| Pin 2 J | MTE | = | GEAR | = | GEAR | GEAR |

### Kiểm định PDR

| Kịch bản | Shortest-hop và MTE | Shortest-hop và AODV | Shortest-hop và GEAR | MTE và AODV | MTE và GEAR | AODV và GEAR |
| --- | --- | --- | --- | --- | --- | --- |
| Mặc định | MTE | = | = | MTE | MTE | = |
| 50 node | MTE | Shortest-hop | = | MTE | MTE | GEAR |
| 200 node | MTE | AODV | = | = | MTE | AODV |
| Sink ngoài | = | AODV | Shortest-hop | = | MTE | AODV |
| T = 1 s | MTE | AODV | = | = | MTE | AODV |
| T = 10 s | MTE | Shortest-hop | = | MTE | MTE | GEAR |
| Pin 2 J | MTE | Shortest-hop | = | MTE | MTE | GEAR |

### Kiểm định độ trễ

| Kịch bản | Shortest-hop và MTE | Shortest-hop và AODV | Shortest-hop và GEAR | MTE và AODV | MTE và GEAR | AODV và GEAR |
| --- | --- | --- | --- | --- | --- | --- |
| Mặc định | MTE | AODV | = | = | MTE | AODV |
| 50 node | MTE | AODV | = | = | MTE | AODV |
| 200 node | MTE | AODV | GEAR | MTE | MTE | = |
| Sink ngoài | MTE | AODV | = | AODV | MTE | AODV |
| T = 1 s | MTE | AODV | = | = | MTE | AODV |
| T = 10 s | MTE | AODV | = | = | MTE | AODV |
| Pin 2 J | MTE | AODV | = | = | MTE | = |

### Kiểm định năng lượng mỗi gói tin

| Kịch bản | Shortest-hop và MTE | Shortest-hop và AODV | Shortest-hop và GEAR | MTE và AODV | MTE và GEAR | AODV và GEAR |
| --- | --- | --- | --- | --- | --- | --- |
| Mặc định | MTE | Shortest-hop | Shortest-hop | MTE | MTE | GEAR |
| 50 node | MTE | Shortest-hop | Shortest-hop | MTE | MTE | AODV |
| 200 node | MTE | Shortest-hop | Shortest-hop | MTE | MTE | GEAR |
| Sink ngoài | MTE | Shortest-hop | Shortest-hop | MTE | MTE | GEAR |
| T = 1 s | MTE | Shortest-hop | Shortest-hop | MTE | MTE | GEAR |
| T = 10 s | MTE | Shortest-hop | Shortest-hop | MTE | MTE | GEAR |
| Pin 2 J | MTE | Shortest-hop | Shortest-hop | MTE | MTE | GEAR |

## Gói tin dở dang và gói tin rơi

Gói tin dở dang là gói tin đã được tạo nhưng chưa tới sink khi cửa sổ đo kết thúc, vì đang được truyền hoặc còn chờ ở một node. Gói tin rơi là gói tin bị mất hẳn. Các cột tính theo phần trăm số gói tin tạo ra.

| Kịch bản | Giao thức | Dở dang | Rơi | Không có tuyến | Node chết | Đường cụt | Hết TTL |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mặc định | Shortest-hop | 0,742 | 0,046 | 0,000 | 0,046 | 0,000 | 0,000 |
| Mặc định | MTE | 0,705 | 0,005 | 0,000 | 0,005 | 0,000 | 0,000 |
| Mặc định | AODV | 0,712 | 0,206 | 0,199 | 0,006 | 0,000 | 0,000 |
| Mặc định | GEAR | 0,874 | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 |
| 50 node | Shortest-hop | 0,623 | 0,032 | 0,000 | 0,032 | 0,000 | 0,000 |
| 50 node | MTE | 0,568 | 0,028 | 0,000 | 0,028 | 0,000 | 0,000 |
| 50 node | AODV | 0,562 | 0,342 | 0,336 | 0,005 | 0,000 | 0,000 |
| 50 node | GEAR | 0,679 | 0,001 | 0,000 | 0,001 | 0,000 | 0,000 |
| 200 node | Shortest-hop | 1,155 | 0,044 | 0,000 | 0,044 | 0,000 | 0,000 |
| 200 node | MTE | 0,942 | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 |
| 200 node | AODV | 0,975 | 0,021 | 0,000 | 0,021 | 0,000 | 0,000 |
| 200 node | GEAR | 1,156 | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 |
| Sink ngoài | Shortest-hop | 2,831 | 0,121 | 0,000 | 0,121 | 0,000 | 0,000 |
| Sink ngoài | MTE | 2,608 | 0,046 | 0,000 | 0,046 | 0,000 | 0,000 |
| Sink ngoài | AODV | 2,437 | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 |
| Sink ngoài | GEAR | 3,541 | 0,018 | 0,000 | 0,000 | 0,014 | 0,004 |
| T = 1 s | Shortest-hop | 0,707 | 0,046 | 0,000 | 0,046 | 0,000 | 0,000 |
| T = 1 s | MTE | 0,670 | 0,005 | 0,000 | 0,005 | 0,000 | 0,000 |
| T = 1 s | AODV | 0,674 | 0,006 | 0,000 | 0,006 | 0,000 | 0,000 |
| T = 1 s | GEAR | 0,843 | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 |
| T = 10 s | Shortest-hop | 0,802 | 0,046 | 0,000 | 0,046 | 0,000 | 0,000 |
| T = 10 s | MTE | 0,777 | 0,005 | 0,000 | 0,005 | 0,000 | 0,000 |
| T = 10 s | AODV | 0,780 | 0,547 | 0,532 | 0,015 | 0,000 | 0,000 |
| T = 10 s | GEAR | 0,935 | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 |
| Pin 2 J | Shortest-hop | 0,133 | 0,004 | 0,000 | 0,004 | 0,000 | 0,000 |
| Pin 2 J | MTE | 0,104 | 0,001 | 0,000 | 0,001 | 0,000 | 0,000 |
| Pin 2 J | AODV | 0,122 | 0,321 | 0,319 | 0,002 | 0,000 | 0,000 |
| Pin 2 J | GEAR | 0,157 | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 |

## Kết luận cho giả thuyết H2

H2 cho rằng PDR của các giao thức gần nhau khi kênh truyền lý tưởng, và khác biệt chủ yếu xuất hiện khi node bắt đầu chết hoặc khi gặp đường cụt.

### Độ lớn của chênh lệch PDR

Khoảng cách giữa PDR cao nhất và thấp nhất lớn nhất ở kịch bản Sink ngoài, là 1,12 điểm phần trăm. Ở các kịch bản còn lại, khoảng cách từ 0,17 đến 0,55 điểm. Các khoảng cách này nhỏ, nhưng 30 trên 42 phép so PDR vẫn có ý nghĩa thống kê. Vì vậy chỉ nên nói PDR gần nhau về độ lớn, không nên nói các giao thức như nhau.

### Nguồn gốc của chênh lệch PDR

Bảng dưới tách khoảng cách giữa giao thức có PDR cao nhất và thấp nhất thành phần do gói tin dở dang và phần do gói tin rơi. Các số tính theo điểm phần trăm.

| Kịch bản | Cao nhất | Thấp nhất | Khoảng cách | Do dở dang | Do rơi |
| --- | --- | --- | ---: | ---: | ---: |
| Mặc định | MTE | AODV | 0,21 | 0,01 | 0,20 |
| 50 node | MTE | AODV | 0,31 | −0,01 | 0,31 |
| 200 node | MTE | Shortest-hop | 0,26 | 0,21 | 0,04 |
| Sink ngoài | AODV | GEAR | 1,12 | 1,10 | 0,02 |
| T = 1 s | MTE | GEAR | 0,17 | 0,17 | 0,00 |
| T = 10 s | MTE | AODV | 0,55 | 0,00 | 0,54 |
| Pin 2 J | MTE | AODV | 0,34 | 0,02 | 0,32 |

Ở 3 kịch bản (200 node, Sink ngoài, T = 1 s), khoảng cách chủ yếu do gói tin dở dang. Những gói tin này chưa bị ghi là rơi, chỉ là chưa tới sink khi cửa sổ đo kết thúc. Nếu bỏ gói tin dở dang ra khỏi phép tính, số phép so PDR có ý nghĩa thống kê giảm từ 30 xuống 12. Cách tính này được thêm sau khi đã xem số liệu nên chỉ dùng để kiểm tra độ nhạy, không thay cho PDR trong so sánh chính.
Khi đó, MTE không còn hơn GEAR một cách có ý nghĩa ở cả 7 kịch bản.
Riêng ở kịch bản Sink ngoài, GEAR có PDR thấp nhất và kém AODV 1,12 điểm phần trăm, trong đó 1,10 điểm là do gói tin dở dang.

### Gói tin rơi của AODV

Khi T = 10 s, chênh lệch PDR giữa AODV và MTE là −0,55 điểm phần trăm (CI 95% từ −0,63 đến −0,46, p sau tinh chỉnh Holm dưới 0,001). Gần như toàn bộ chênh lệch này là gói tin rơi vì không có tuyến.

AODV có kiểu rơi này ở 4 kịch bản (Mặc định, 50 node, T = 10 s, Pin 2 J). Trong 210 lượt chạy AODV, có 108 lượt gặp và tất cả đều dài hơn 300 s. Cả 100 lượt không dài quá 300 s đều không gặp. Còn 2 lượt dài hơn 300 s nhưng không gặp. Điều này phù hợp với việc tuyến AODV hết hạn sau 300 s dù đang được dùng. Bước tinh chỉnh AODV sau này sẽ kiểm tra bằng cách bật gia hạn tuyến.

### Kết luận

H2 chỉ được ủng hộ một phần. PDR của các giao thức gần nhau về độ lớn. Tuy nhiên, khác biệt đã có trước khi node đầu tiên chết. Nó đến từ gói tin dở dang hoặc từ gói tin AODV rơi vì không có tuyến, còn đường cụt hầu như không góp phần. Mọi cửa sổ chung đều kết thúc đúng lúc node đầu tiên chết, nên dữ liệu này chưa cho biết PDR thay đổi thế nào sau đó.

## Tệp dữ liệu

- [Kiểm định từng cặp](pairwise.csv). Cột `mean_diff` là giá trị của `second` trừ giá trị của `first`.
- [Kiểm định PDR khi bỏ gói tin dở dang](pdr_settled.csv)
- [Bốn tiêu chí theo kịch bản](criteria.csv)
- [Gói tin dở dang và rơi](losses.csv). CI dùng phân phối t nên cận dưới có thể nhỏ hơn 0.
- [Nguồn dữ liệu và mã băm](manifest.json)

Chạy lại bằng lệnh `.venv/bin/python -m src.extended_analysis`.
