# Định tuyến đa chặng trong mạng cảm biến không dây

**Đề tài 15 - Báo cáo thực nghiệm.** Khi mọi cảm biến cùng gửi dữ liệu về một trạm thu (sink), các node nằm trên nhiều tuyến phải chuyển tiếp gói tin của cả mạng. Chỉ một node như vậy hết pin cũng có thể làm mất một tuyến quan trọng, dù tổng năng lượng còn lại vẫn lớn. Báo cáo đánh giá liệu chọn hop kế tiếp theo cả khoảng cách và pin còn lại có kéo dài thời gian đến node chết đầu tiên (FND), và việc đó ảnh hưởng ra sao đến tỷ lệ phân phát gói tin (PDR), độ trễ và năng lượng mỗi gói tin.

**Kết quả chính.** Trên 30 mạng mặc định, GEAR trì hoãn lần chết đầu tiên trung bình 669,9 s so với MTE (CI 95% từ 579,6 đến 760,2 s). Hai giao thức phân phát lần lượt 99,13% và 99,29% số gói tin tạo trong cùng cửa sổ. Khi đưa sink ra ngoài vùng cảm biến, chênh lệch FND so với giao thức cơ sở (baseline) mạnh nhất trong bố trí đó còn 57,7 s. Các mục 6.1–6.4 trình bày tác động của tải, dung lượng pin và trọng số định tuyến.

## 1. Câu hỏi và phạm vi

Bốn giao thức chạy trên cùng các mạng ngẫu nhiên liên thông. Shortest-hop, MTE và AODV rút gọn đóng vai trò giao thức cơ sở. Phương án đề xuất, GEAR-based (viết tắt là GEAR trong các bảng), đưa gói tin về một sink cố định. Nó kế thừa ý tưởng kết hợp vị trí với năng lượng của GEAR. GEAR nguyên bản còn có cơ chế phát tán tới các node bên trong một vùng đích. Tài liệu dự án về ARPEES chưa cung cấp đủ đặc tả để cài đặt và đối chiếu độc lập, vì vậy nhóm chọn GEAR cho đề tài. [Bài báo GEAR](https://ics.uci.edu/~dsm/ics280sensor/readings/networks/Estrin_geo-routing01.pdf) - [Yêu cầu đề tài](plan.md#11-the-assignment-translated-from-vietnamese)

Ba câu hỏi dẫn dắt phép đo. Giao thức nào trì hoãn FND trên cùng một mạng? Khi buộc các giao thức phục vụ cùng một khoảng thời gian, chúng phân phát được bao nhiêu gói tin với độ trễ và chi phí bao nhiêu? Trong cấu hình mặc định, trọng số khoảng cách α nào kéo dài FND nhất trong giới hạn PDR đã đặt trước?

## 2. Mô hình vô tuyến và tuổi thọ

Mỗi cảm biến có pin ban đầu $E_0$. Khi phát $k$ bit trên quãng đường $d$, node phát trả chi phí điện tử và khuếch đại. Node thu trả chi phí điện tử. Với $d_0=\sqrt{\epsilon_{fs}/\epsilon_{mp}}$, mô hình dùng các biểu thức sau. [Mô hình vô tuyến trong nghiên cứu LEACH](https://users.eecs.northwestern.edu/~peters/references/LeachHeinzelman02.pdf) - [Cài đặt](src/radio.py)

$$
E_{TX}(k,d)=k E_{elec}+
\begin{cases}
k\epsilon_{fs}d^2 & d<d_0 \\
k\epsilon_{mp}d^4 & d\ge d_0
\end{cases}
\qquad E_{RX}(k)=k E_{elec}.
$$

Bộ tham số dùng $E_{elec}=50$ nJ/bit, $\epsilon_{fs}=10$ pJ/bit/m² và $\epsilon_{mp}=0{,}0013$ pJ/bit/m⁴, tương ứng $d_0\approx87{,}7$ m. Một gói tin 4.000 bit ở 30 m cần 236 µJ để phát và 200 µJ để nhận. Đây là phép tính tay để kiểm tra mô hình. Với $n$ hop đều trên quãng đường $D$, cảm biến tiêu hao tổng cộng $nE_{TX}(k,D/n)+(n-1)E_{RX}(k)$ khi sink có nguồn riêng. Ở bán kính 25 m, đường thẳng 100 m cần ít nhất bốn hop. Bộ đếm năng lượng ghi nhận 1,50 mJ cho bốn hop 25 m và 1,88 mJ cho năm hop 20 m. Chi phí thêm một lần phát và thu lớn hơn phần tiết kiệm ở mạch khuếch đại. [Cấu hình gốc](configs/base.yaml) - [Phép tính số hop tối ưu](plan.md#43-optimal-hop-count-analysis)

FND là thời gian mô phỏng khi cảm biến đầu tiên cạn pin, đo bằng giây và bằng số vòng $t/T$. HND là thời điểm ít nhất một nửa cảm biến đã chết. Phép truyền làm cạn pin vẫn hoàn tất. Node đã chết bị loại khỏi các lần chọn tuyến tiếp theo. Tổng năng lượng chi tính trên cảm biến, tách dữ liệu và điều khiển. Sink có nguồn không giới hạn.

## 3. Bốn giao thức định tuyến

| Giao thức | Cách chọn tuyến | Chi phí điều khiển được mô phỏng |
|---|---|---|
| Shortest-hop | Duyệt theo chiều rộng từ sink. Mỗi bước đi đến node có số hop còn lại giảm một. | Tính tuyến trên đồ thị, chi phí báo hiệu bằng 0. |
| MTE | Dijkstra với trọng số cạnh bằng năng lượng phát cộng năng lượng thu. Một đường dùng ít năng lượng tức thời vẫn có thể đi qua cùng một node yếu qua nhiều vòng. | Tính tuyến trên đồ thị, chi phí báo hiệu bằng 0. |
| AODV rút gọn | Khi nguồn thiếu tuyến còn hạn, phát yêu cầu RREQ. Sink trả RREP theo đường ngược của yêu cầu đến trước. Nguồn lưu đường đi trong 300 s. | RREQ broadcast 192 bit, RREP unicast 160 bit. Cả hai chiếm thời gian radio. |
| GEAR-based | Xếp hạng node kề bằng tiến độ về phía sink, pin ước lượng và chi phí đã học. Có thể đi vòng một vùng trống. | Mỗi cảm biến broadcast HELLO 64 bit sau mỗi 5 vòng. Ước lượng của node kề chỉ cập nhật khi nhận xong. |

Với node hiện tại $i$, node kề $j$ và sink $s$, điểm chọn của GEAR là $\alpha d(j,s)/d(i,s)+(1-\alpha)(1-\widehat E_j/E_0)+h_j$. Giá trị thấp hơn được ưu tiên. Tham số chính đã chốt từ đợt thử năm seed là $\alpha=0{,}25$, ngưỡng pin bằng 20% pin ban đầu, mức phạt đi vòng 0,2 và TTL bằng 20 hop. Khi hai ứng viên ngang hạng, chọn node gần hơn, sau đó chọn ID nhỏ hơn. [GEAR-based](src/protocols/gear_lite.py) - [MTE](src/protocols/mte.py) - [Shortest-hop](src/protocols/shortest_hop.py)

~~~text
usable  = live neighbors not yet visited by this packet
forward = usable neighbors closer to the sink with finite learned cost
pool    = forward neighbors whose advertised battery is at least 20%
if pool is empty, use forward
if still empty, add the detour penalty at this node and use usable
if still empty, mark this dead end and record a hole drop
otherwise choose the minimum (score, hop distance, node ID)
~~~

AODV giữ cơ chế khám phá theo yêu cầu (on-demand) và tính phí cho từng lần phát, nhận RREQ/RREP. Trong mô hình, số thứ tự đích chưa tham gia đầy đủ vào việc chọn tuyến. Tuyến có thời hạn cố định, bảng đệm lưu theo nguồn, và tuyến đi qua node chết được vô hiệu hóa trực tiếp. Mô hình bỏ qua sửa tuyến cục bộ, HELLO bảo trì liên kết và gói tin RERR trên kênh. Khi tuyến hết hạn trong lúc gói tin đang chờ tại node trung gian, gói tin có thể rơi với lý do `no_route`. Nếu tuyến thay thế không đi qua node đang giữ gói tin cũ, node đó bỏ gói tin và giữ nguyên tuyến mới. Những giản lược này ảnh hưởng đến cả thời gian tìm đường lẫn năng lượng điều khiển. [RFC 3561](https://datatracker.ietf.org/doc/html/rfc3561) - [Cài đặt AODV của dự án](src/protocols/aodv.py)

## 4. Bộ mô phỏng và thiết kế thí nghiệm

Mỗi vòng, mỗi cảm biến sống tạo một gói tin 4.000 bit. Tốc độ 250 kbit/s cho thời gian phát dữ liệu 16 ms mỗi hop. Dữ liệu và điều khiển dùng cùng hàng đợi phát FIFO ở mỗi node. Mô hình tính thời gian phát và chờ radio, giả sử kênh lý tưởng, không va chạm, không mất gói tin ngẫu nhiên. Khi truyền unicast, chỉ đích của hop trả phí nhận. Khi broadcast, mỗi cảm biến node kề đang sống trả phí nhận một lần. Sink nhận trực tiếp. [Vòng lặp sự kiện](src/run.py) - [Ghi nhận năng lượng](src/network.py)

| Yếu tố | Mặc định | Giá trị thay riêng |
|---|---|---|
| Cảm biến trên vùng 100 × 100 m | 100 node | 50 hoặc 200 node |
| Vị trí sink | (50, 50) m | (110, 50) m, ngoài cạnh đông |
| Chu kỳ tạo gói tin $T$ | 5 s | 1 hoặc 10 s |
| Pin ban đầu $E_0$ | 0,5 J | 2 J |

Bảy kịch bản gồm mặc định và sáu biến thể thay từng yếu tố. Bán kính kết nối giữ ở 25 m. Các node tĩnh có vị trí ngẫu nhiên phân bố đều. Đồ thị phải liên thông ngay từ đầu. Với mỗi seed từ 100 đến 129, bộ sinh tạo hai luồng ngẫu nhiên riêng cho vị trí và cho lưu lượng/quyết định giao thức. Cả bốn giao thức trong cùng kịch bản dùng cùng topology. Ở khảo sát α, 11 mức từ 0 đến 1, bước 0,1, dùng cùng các mạng mặc định. [Thiết kế chạy và cấu hình nền](src/sprint7_batch.py) - [Cấu hình thực tế](results/sprint7/manifest.json)

**Hai cửa sổ phục vụ hai câu hỏi khác nhau.** Lượt tuổi thọ theo dõi mỗi giao thức đến FND riêng. Để so sánh chất lượng phục vụ, hệ thống dựng lại cùng mạng rồi chạy các giao thức đến FND sớm nhất trong nhóm cùng seed. Khảo sát α có cutoff riêng lấy trên 11 mức GEAR và ba giao thức cơ sở. Phép truyền hoàn tất đúng cutoff được ghi nhận. Thời điểm lưu dưới dạng phân số để hai sự kiện gần nhau vẫn được sắp đúng thứ tự.

| Phép đo | So sánh chính | Khảo sát α | Tổng |
|---|---:|---:|---:|
| Tuổi thọ đến FND riêng | 840 | 330 | 1.170 |
| Chất lượng trên cửa sổ chung | 840 | 420 | 1.260 |
| Tổng số dòng kết quả | 1.680 | 750 | 2.430 |

Ba giao thức cơ sở trong khảo sát α dùng lại lượt tuổi thọ mặc định. Ở cuối cửa sổ chung mặc định, mô phỏng ghi tọa độ và pin của từng cảm biến cho từng giao thức, tổng cộng 12.000 quan sát. Số đơn vị lặp độc lập để tính khoảng tin cậy (CI) là 30 seed. Các gói tin, cảm biến và lượt đo trên cùng một seed có liên hệ với nhau.

## 5. Chỉ số và suy luận thống kê

- **PDR và độ trễ.** PDR lấy số gói tin tới sink chia cho toàn bộ gói tin đã tạo, kể cả gói tin đang chờ hoặc đang phát lúc dừng. Độ trễ và số hop trung bình tính trên gói tin đã được phân phát. Gói tin chờ và gói tin rơi được ghi riêng.
- **Năng lượng và phân bố tải.** Năng lượng mỗi gói tin được phân phát bằng tổng chi dữ liệu lẫn điều khiển trên cửa sổ chung chia cho số gói tin được phân phát trong chính cửa sổ đó. Tỷ số bit điều khiển/dữ liệu đếm một lần cho mỗi lượt phát trên kênh. Chỉ số công bằng Jain được tính trên năng lượng đã tiêu của từng cảm biến. Giá trị gần 1 biểu thị tải năng lượng phân bố đều hơn.
- **So sánh theo cặp.** Mỗi seed đóng góp cùng trọng số. Bảng thống kê ghi trung bình và CI t hai phía 95%. Với FND, lấy chênh lệch GEAR trừ giao thức cơ sở trong từng seed, trước khi tính trung bình, CI và kiểm định t. Tinh chỉnh Holm cho 21 đối chiếu, gồm ba giao thức cơ sở ở bảy kịch bản. CI trong các bảng là CI riêng từng đối chiếu. Khi độ lệch mẫu tuyệt đối vượt 1, bảng ghi thêm kết quả Wilcoxon để kiểm tra độ nhạy. Chênh lệch hằng và toàn bộ cặp hòa có quy tắc xử lý riêng. [Kết quả từng đối chiếu](results/sprint7/paired_fnd.csv)
- **Chọn α.** Mức đủ điều kiện phải có PDR trung bình cách PDR trung bình cao nhất của ba giao thức cơ sở nhiều nhất một điểm phần trăm theo phía thấp hơn. Trong các mức đủ điều kiện, ưu tiên FND trung bình cao nhất, sau đó PDR cao hơn và α nhỏ hơn nếu vẫn hòa. Mức được chọn mô tả 30 seed ở cấu hình mặc định. [Toàn bộ đường cong](results/sprint7/alpha_selection.csv)
- **Bản đồ pin.** Chia vùng thành 5 × 5 ô. Tính trung bình pin trong mỗi ô của từng seed trước, rồi tính trung bình và CI giữa các seed có node trong ô. Nhờ đó một mạng tình cờ có nhiều cảm biến trong cùng ô vẫn chỉ đóng góp một lần. [Số seed và CI từng ô](results/sprint7/spatial.csv)

## 6. Kết quả và thảo luận

### 6.1. Mạng mặc định

Với 100 node, sink ở tâm, chu kỳ 5 s và pin 0,5 J, FND trung bình của GEAR là **1127,3 s**. Giao thức cơ sở có FND trung bình cao nhất là MTE với **457,4 s**. Hiệu số theo cặp là **669,9 s** (CI 95% 579,6 đến 760,2 s). GEAR có FND cao hơn trên 30/30 seed. Các khoảng trong ngoặc vuông dưới đây là CI 95% giữa các seed.

| Giao thức | FND riêng (s) | FND riêng (vòng) | PDR chung (%) | Trễ chung (ms) | Năng lượng/gói tin được phân phát (mJ) |
|---|---:|---:|---:|---:|---:|
| Shortest-hop | 351,9 [323,7 – 380,1] | 70,4 | 99,21 [99,00 – 99,43] | 98,3 [91,7 – 104,9] | 0,720 [0,705 – 0,735] |
| MTE | 457,4 [421,0 – 493,8] | 91,5 | 99,29 [99,07 – 99,51] | 73,3 [68,6 – 78,0] | 0,717 [0,702 – 0,732] |
| AODV | 399,3 [362,3 – 436,2] | 79,9 | 99,08 [98,85 – 99,31] | 77,2 [71,9 – 82,4] | 1,119 [1,092 – 1,145] |
| GEAR-based | 1127,3 [1022,3 – 1232,4] | 225,5 | 99,13 [98,94 – 99,31] | 96,8 [87,6 – 106,0] | 0,846 [0,806 – 0,886] |

Trên cửa sổ so sánh chung, chênh lệch GEAR trừ MTE là -0,165 điểm phần trăm PDR, 23,5 ms độ trễ và 0,129 mJ mỗi gói tin được phân phát. Số hop trung bình là 2,49 với GEAR và 2,21 với MTE. Như vậy, kéo dài thời gian sống của node yếu nhất đi kèm một chi phí đo được ở mỗi gói tin. [Thống kê theo seed](results/sprint7/summary.csv)

### 6.2. Bảy kịch bản và độ chắc chắn của chênh lệch

Mỗi dòng chọn giao thức cơ sở có FND trung bình cao nhất trong kịch bản đó. Δ FND và Δ PDR lấy GEAR trừ giao thức cơ sở. Thắng/hòa/thua đếm theo FND trên cùng seed. Giá trị p đã tinh chỉnh cho toàn bộ 21 đối chiếu.

| Kịch bản | Giao thức cơ sở | GEAR / giao thức cơ sở (s) | Δ FND (s), CI 95% | Thắng/hòa/thua | p Holm | Δ PDR (điểm %) |
|---|---|---:|---:|---:|---:|---:|
| Mặc định | MTE | 1127,3 / 457,4 | 669,9 [579,6 – 760,2] | 30/0/0 | 1,99e-14 | -0,165 |
| 50 node | AODV | 881,1 / 560,1 | 321,0 [229,4 – 412,6] | 28/0/2 | 1,38e-07 | 0,224 |
| 200 node | MTE | 971,4 / 344,1 | 627,3 [558,5 – 696,1] | 30/0/0 | 1,84e-16 | -0,214 |
| Sink ngoài | AODV | 235,1 / 177,4 | 57,7 [39,3 – 76,0] | 30/0/0 | 4,86e-07 | -1,122 |
| Chu kỳ 1 s | MTE | 226,8 / 91,5 | 135,2 [117,5 – 152,9] | 30/0/0 | 1,07e-14 | -0,168 |
| Chu kỳ 10 s | MTE | 2254,3 / 914,7 | 1339,6 [1159,0 – 1520,1] | 30/0/0 | 1,99e-14 | -0,153 |
| Pin 2 J | MTE | 4671,1 / 1821,9 | 2849,2 [2514,7 – 3183,8] | 30/0/0 | 1,01e-15 | -0,052 |

Trong cả bảy kịch bản, chênh lệch FND trung bình với giao thức cơ sở mạnh nhất đều dương và đạt ngưỡng p Holm < 0,05. Ở mạng 50 node, AODV vẫn sống lâu hơn GEAR trên 2 trong 30 seed. Kịch bản sink ngoài cho thấy sự đánh đổi rõ nhất về phân phát gói tin. GEAR kéo dài FND thêm 57,7 s so với AODV, đồng thời PDR thấp hơn 1,122 điểm phần trăm. Bảng chi tiết có ba kiểm tra Wilcoxon bổ sung theo tiêu chí độ lệch. [Trung vị, kiểm định và hiệu số của cả 21 cặp giao thức–kịch bản](results/sprint7/paired_fnd.csv)

![Chênh lệch FND giữa GEAR và từng giao thức cơ sở trên bảy kịch bản](figures/sprint7/paired_fnd.png)

**Mật độ và vị trí.** Ở 50 và 200 node, GEAR đạt lần lượt 881,1 và 971,4 s. Đưa sink từ tâm ra (110, 50) m làm FND của GEAR chuyển từ 1127,3 xuống 235,1 s, đồng thời đổi số hop mỗi gói tin được phân phát từ 2,49 lên 4,38. Trong bố trí này, gói tin từ nhiều nguồn đều phải dồn về mép đông. [So sánh mật độ](figures/sprint7/nodes.png) - [So sánh vị trí sink](figures/sprint7/sink.png)

**Tốc độ phát và dung lượng pin.** Với T bằng 1, 5 và 10 s, FND của GEAR tính theo vòng lần lượt là 226,8, 225,5, 225,4. Quy đổi vòng giúp tách số đợt dữ liệu mà mạng phục vụ được khỏi thời gian giữa các đợt. Với pin 2 J, FND tính bằng giây gấp 4,14 lần trường hợp 0,5 J. [So sánh chu kỳ](figures/sprint7/interval.png) - [So sánh pin](figures/sprint7/battery.png)

### 6.3. Năng lượng, tải chuyển tiếp và vùng gần sink

| Giao thức, kịch bản mặc định | Dữ liệu (J) | Điều khiển (J) | Bit điều khiển/bit dữ liệu | Jain | Độ lệch chuẩn pin (J) | Gói tin chờ (%) | Gói tin rơi (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shortest-hop | 4,695 | 0,000 | 0,000 | 0,236 | 0,084 | 0,742 | 0,046 |
| MTE | 4,681 | 0,000 | 0,000 | 0,333 | 0,066 | 0,705 | 0,005 |
| AODV | 4,710 | 2,626 | 0,055 | 0,528 | 0,069 | 0,712 | 0,206 |
| GEAR-based | 5,435 | 0,068 | 0,001 | 0,600 | 0,045 | 0,874 | 0,000 |

Ở ô 20 × 20 m chứa sink, pin trung bình còn 0,350 J với GEAR và 0,448 J với MTE, trên 29 seed có cảm biến trong ô. Dù nhóm node này chi nhiều pin hơn với GEAR, mức tiêu hao trên toàn mạng lại phân bố đều hơn, với chỉ số Jain 0,600 so với 0,333. Đối với AODV, RREQ/RREP tiêu tốn trung bình 2,626 J trong cửa sổ chung, tương đương khoảng 36% tổng năng lượng trung bình của giao thức này. [Năng lượng và cân bằng tải](figures/sprint7/energy.png) - [Số hop, gói tin chờ và từng nguyên nhân rơi](figures/sprint7/routing.png)

![Pin còn lại và nửa độ rộng CI theo vị trí cho bốn giao thức](figures/sprint7/residual_energy.png)

Hàng trên dùng chung thang màu năng lượng. Hàng dưới cho biết nửa độ rộng CI 95%. Số trong mỗi ô là số seed đóng góp. Phép đo dừng khi node đầu tiên của một giao thức chết, do đó chỉ tiêu HND cần được đọc dưới dạng có hoặc chưa quan sát.

### 6.4. Độ nhạy của GEAR theo α

Ngưỡng PDR là 98,29%. Có 11/11 mức đủ điều kiện. Trong lưới khảo sát, **α = 0,1** có FND trung bình cao nhất trong các mức đủ điều kiện. Mức 0,25 của so sánh chính đã được chốt trước đợt chạy. Bảng sau dùng cửa sổ riêng của khảo sát α.

| α | FND riêng (s), CI 95% | PDR (%) | Độ trễ (ms) | Đạt ngưỡng PDR |
|---:|---:|---:|---:|:---:|
| 0,0 | 1116,7 [1013,6 – 1219,8] | 99,03 | 207,6 | Có |
| 0,1 | 1159,0 [1047,7 – 1270,3] | 99,04 | 143,1 | Có |
| 0,2 | 1148,0 [1045,0 – 1251,0] | 99,09 | 109,3 | Có |
| 0,3 | 1126,5 [1030,6 – 1222,4] | 99,17 | 87,9 | Có |
| 0,4 | 1099,5 [1001,6 – 1197,4] | 99,25 | 79,4 | Có |
| 0,5 | 1075,3 [978,4 – 1172,1] | 99,27 | 75,4 | Có |
| 0,6 | 1034,4 [934,3 – 1134,5] | 99,28 | 73,1 | Có |
| 0,7 | 993,4 [891,5 – 1095,3] | 99,28 | 71,9 | Có |
| 0,8 | 949,7 [846,8 – 1052,6] | 99,29 | 72,6 | Có |
| 0,9 | 932,5 [821,0 – 1044,1] | 99,28 | 73,6 | Có |
| 1,0 | 915,5 [799,2 – 1031,8] | 99,27 | 77,5 | Có |

![FND, tỷ lệ phân phát gói tin và độ trễ theo trọng số khoảng cách](figures/sprint7/alpha.png)

Dấu sao đánh dấu mức được chọn. Vùng tô là CI 95% riêng của từng mức. So với α = 0,2, mức α = 0,1 kéo dài FND trung bình thêm khoảng 11 s, đồng thời tăng độ trễ từ 109,3 lên 143,1 ms. Quy tắc lựa chọn ưu tiên tuổi thọ khi PDR đạt ngưỡng và không đặt trần độ trễ. Việc xếp hạng theo trung bình chưa xác lập rằng hai mức α liền kề khác nhau có ý nghĩa thống kê. [Bảng số liệu, CI và quyết định cho từng mức](results/sprint7/alpha_selection.csv)

### 6.5. Đối chiếu các giả thuyết

- **H1 - Tuổi thọ.** Ở α = 0,25, FND trung bình của GEAR cao hơn cả ba giao thức cơ sở trong bảy kịch bản. Cả 21 đối chiếu đều có p sau tinh chỉnh Holm nhỏ hơn 0,05. Hai lần thua AODV ở mạng 50 node cho thấy từng mạng vẫn có thể đi ngược xu hướng chung.
- **H2 - Phân phát gói tin.** Trong mạng mặc định, PDR của bốn phương án nằm trong khoảng 99,08–99,29%. Khi sink ở ngoài, GEAR đạt 96,44% và AODV đạt 97,56%. Kênh lý tưởng vẫn có thể có gói tin dở dang hoặc bị loại theo quy tắc định tuyến.
- **H3 - Độ trễ.** Ở mạng mặc định, GEAR chậm hơn MTE 23,5 ms mỗi gói tin được phân phát, nhưng nhanh hơn Shortest-hop khoảng 1,5 ms. Kết luận về độ trễ phụ thuộc giao thức cơ sở được chọn.
- **H4 - Chi phí AODV.** Giả thuyết bộ nhớ đệm giữ chi phí điều khiển ở mức nhỏ chưa được dữ liệu mặc định ủng hộ. Trước khi kết thúc cửa sổ chung, mỗi nguồn đã tìm tuyến hai lần trên 21 mạng và một lần trên 9 mạng còn lại. Tổng chi điều khiển chiếm 35,8% tổng năng lượng AODV đã dùng trên 30 mạng. Mẫu số ở đây là năng lượng tiêu hao, khác với dung lượng pin ban đầu trong phép ước lượng của kế hoạch. [Số lần tìm tuyến theo nguồn và năng lượng](results/sprint7/measurements.csv)

## 7. Giới hạn và hướng tiếp theo

Các con số áp dụng cho mạng tĩnh, định vị đã biết, sink có nguồn riêng và phân bố vị trí ban đầu liên thông. Chúng không ước lượng xác suất mất liên thông khi rải cảm biến ngoài thực địa. Trường hợp các luồng cùng gửi theo vòng cũng có thể tạo hàng đợi khác với lưu lượng bất đồng bộ.

Mô hình bỏ qua nhiễu, tranh chấp kênh giữa các node, overhearing, truyền lại và năng lượng khi radio rỗi. Phần cứng khác có thể thay đổi tỷ lệ giữa chi phí điện tử và khuếch đại, từ đó đổi đường đi ưu tiên của MTE. Việc tính tuyến toàn cục miễn phí của hai giao thức cơ sở tĩnh và cơ chế báo hiệu rút gọn của AODV cần được tính đến khi áp dụng kết quả.

**Một gói tin gặp đường cụt vẫn có thể nằm trong mạng liên thông.** Ở kịch bản sink ngoài, seed 108, gói tin từ nguồn 22 đến node 30 lúc 75,272256 s sau khi đã đi qua cả 11 node kề của node này. Quy tắc chống lặp buộc gói tin dừng với lý do `hole`. GEAR còn gán chi phí học vô hạn cho node 30, ảnh hưởng đến lựa chọn của các gói tin sau dù vẫn có đường 30 → 14 → 43 → 87 → 12 → 100 đến sink. Vì vậy, số gói tin rơi do `hole` phụ thuộc cả vào lịch sử đường đi. Kết quả giữ nguyên quy tắc đã chốt trước đợt đo. [Quy tắc chọn hop kế tiếp](src/protocols/gear_lite.py) - [Đối chiếu seed 108](SPRINT_REVIEW.md#gear-model-limitation-observed-in-a-published-run)

FND phản ánh cảm biến yếu nhất. Dừng tại FND giới hạn kết luận về thời điểm mạng phân mảnh, số gói tin được phân phát sau sự cố hoặc thời gian tới HND. Khi thay một yếu tố mỗi lần, tương tác giữa mật độ, vị trí sink và tải vẫn chưa được ước lượng. Chọn α trên cùng bộ seed dùng để vẽ đường cong cũng tạo lợi thế chọn mẫu cho giá trị đứng đầu. Một bước xác nhận hợp lý là giữ α đã chọn rồi chạy trên các seed mới. Thí nghiệm tiếp theo có thể so sánh thêm với GPSR và LEACH multi-hop, bổ sung MAC có va chạm, đo sau FND và tinh chỉnh mô hình vô tuyến bằng số đo phần cứng.

## 8. Kiểm chứng và tái lập

Bộ kiểm thử kiểm tra năng lượng phát/thu bằng phép tính tay, đường đi trên chuỗi node, thời điểm hoàn tất đúng cutoff, broadcast tới nhiều node nhận, pin cạn, gói tin còn chờ, bảo toàn gói tin và khả năng khôi phục từ checkpoint hỏng. Giới hạn sai số tuyệt đối khi so tổng chi năng lượng với mức giảm pin toàn mạng là $10^{-9}$ J. Bộ đếm năng lượng cộng bù sai số riêng cho dữ liệu và điều khiển để tránh tích lũy sai số sau hàng trăm nghìn lần phát/thu. [Kiểm thử mô phỏng](tests/test_simulation.py) - [Kiểm thử theo lô](tests/test_sprint7.py) - [Kiểm thử thống kê](tests/test_sprint7_analysis.py)

Trong môi trường Linux mới với Python 3.13.7, cả 170 kiểm thử đều đạt. Đối chiếu 320 lượt tinh chỉnh và 2.430 lượt đo Sprint 7 cho sai số năng lượng tuyệt đối lớn nhất $8{,}72\times10^{-11}$ J. Sau khi trừ thời điểm chính xác rồi mới đổi sang số thực, độ trễ trung bình thay đổi dưới $5\times10^{-14}$ s mỗi lượt. Cả 21 đối chiếu FND và chín hình khớp bản công bố. Chạy lại từ checkpoint tái tạo cả 18 tệp Sprint 7 giống từng byte. [Biên bản kiểm chứng](SPRINT_REVIEW.md#verification-after-corrections)

Từ thư mục gốc, dùng Python 3.11 trở lên, Bash và GNU Make. Lệnh sau chuẩn bị môi trường, chạy kiểm thử, tái lập bốn giai đoạn tinh chỉnh Sprint 6 cùng toàn bộ thí nghiệm và hình Sprint 7 trong `reproduced/`.

~~~sh
make -j2 reproduce
~~~

Để chỉ dựng lại phần phân tích từ CSV vừa xuất, chạy `.venv/bin/python -m src.sprint7 analyze --output-dir reproduced/sprint7`. Lệnh kiểm tra checksum trước khi đọc dữ liệu. Khi chạy lại thí nghiệm, mỗi phép đo Sprint 7 hoàn tất có checkpoint gắn với seed, cấu hình, mã nguồn và thời điểm dừng. Thay mã mô phỏng sẽ tạo một bộ checkpoint mới. [Hướng dẫn tái lập](README.md#tái-lập-toàn-bộ-thực-nghiệm-bằng-một-lệnh) - [Phép đo đã công bố](results/sprint7/measurements.csv) - [Bảng thống kê](results/sprint7/summary.csv) - [Phiên bản phân tích và checksum hình](results/sprint7/analysis_manifest.json)

## 9. Kết luận

Trong mạng mặc định, GEAR với α = 0,25 kéo dài FND trung bình gấp 2,46 lần MTE. GEAR phân phát được 99,13% gói tin ở cửa sổ chung, với độ trễ 96,8 ms và 0,846 mJ mỗi gói tin được phân phát. Quy tắc đồng thời xét FND và PDR chọn α = 0,1 trong khảo sát mặc định. Trong 840 lượt tuổi thọ của so sánh chính, HND được quan sát 0 lần. Kết luận về tuổi thọ vì vậy gắn với node chết đầu tiên và điều kiện tải, mật độ, vị trí sink đã khảo sát.

## Tài liệu tham khảo

1. W. B. Heinzelman, A. P. Chandrakasan và H. Balakrishnan (2002). *An Application-Specific Protocol Architecture for Wireless Microsensor Networks*. IEEE Transactions on Wireless Communications, 1(4). Mô hình vô tuyến ở trang 665, hình 5. [Bài báo](https://users.eecs.northwestern.edu/~peters/references/LeachHeinzelman02.pdf)
2. Y. Yu, R. Govindan và D. Estrin (2001). *Geographical and Energy Aware Routing: A Recursive Data Dissemination Protocol for Wireless Sensor Networks*. Mục 3.1 và 3.2 mô tả cách chọn hop kế tiếp và phát tán trong vùng đích. [Bài báo](https://ics.uci.edu/~dsm/ics280sensor/readings/networks/Estrin_geo-routing01.pdf)
3. C. Perkins, E. Belding-Royer và S. Das (2003). *Ad hoc On-Demand Distance Vector (AODV) Routing*, RFC 3561. Xem mục 6.2 về gia hạn tuyến, 6.9 về HELLO, 6.11 về RERR và 6.12 về sửa tuyến cục bộ. [RFC 3561](https://datatracker.ietf.org/doc/html/rfc3561)
