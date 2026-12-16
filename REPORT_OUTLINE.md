# Tổng quan dự án và dàn ý báo cáo chi tiết

Tài liệu gồm hai phần. **Phần A** là bản tổng quan một trang để nắm toàn cảnh dự án. **Phần B** là dàn ý báo cáo, đi từ bức tranh chung xuống chi tiết cài đặt. Với mỗi mục, dàn ý ghi rõ cần viết gì, cần giải thích bản chất ở đâu và nên dùng sơ đồ nào. Các sơ đồ Mermaid trong tài liệu là bản nháp, có thể vẽ lại bằng draw.io hoặc dùng trực tiếp.

**Về tài liệu sẵn có.** [REPORT.md](REPORT.md), slide và [DEFENSE.md](DEFENSE.md) là bản nháp do Codex sinh ra. Chỉ dùng chúng để tham khảo: lấy ý, kiểm tra xem có sót mục nào không. Không chép lại câu chữ hay bố cục. Văn phong của bản cũ rất dày, mỗi câu nhồi nhiều số liệu và ít giải thích, tức là ngược với mục tiêu của dàn ý này. Số liệu phải lấy từ nguồn gốc: [results/sprint7/summary.csv](results/sprint7/summary.csv), [paired_fnd.csv](results/sprint7/paired_fnd.csv), [alpha_selection.csv](results/sprint7/alpha_selection.csv) và các bảng Sprint 6 trong [plan.md](plan.md). Các số chính trong tài liệu này (FND, PDR, số hop, chỉ số công bằng Jain, năng lượng điều khiển ở kịch bản mặc định, Δ FND, thắng/thua) đã được đối chiếu với CSV.

**Nguồn của từng loại số liệu.** Lần rà soát ngày 16/12/2026 đã tính lại các số ở chương 6 từ CSV và bổ sung một số phân tích mới. Trong tài liệu này:
- Kết quả chính lấy hoặc tính từ [results/sprint7/](results/sprint7/).
- Số đo phụ (tắt/bật α và θ, nút thắt ở các mạng 50, 100, 200 node, tải chuyển tiếp ở seed 7) nằm trong [results/report/](results/report/). Chạy lại dữ liệu và hình bằng `make report-figures`.

**Nguyên tắc chọn hình.** Mỗi hình trong báo cáo nói một ý. Chỉ đặt nhiều ô cạnh nhau khi người đọc cần so sánh trực tiếp. Hình dùng trong báo cáo nằm ở [figures/report/](figures/report/), vẽ đúng bề ngang trang A4 nên chèn 100%, không cần thu nhỏ.

---

# PHẦN A. TỔNG QUAN DỰ ÁN

## A.1. Bài toán trong một đoạn

Mạng cảm biến không dây (WSN) gồm nhiều node nhỏ chạy pin. Các node định kỳ gửi số đo về một trạm thu (sink). Sóng radio của mỗi node chỉ đi được khoảng 25 m, vì vậy gói tin ở xa phải được **chuyển tiếp qua nhiều hop** (multi-hop). Các node gần sink phải chuyển tiếp gói tin của cả mạng nên hết pin trước. Khi vòng node này chết, sink bị cô lập dù các node ở xa vẫn còn nhiều pin. Hiện tượng này gọi là **hố năng lượng** (energy hole). Đề tài 15 yêu cầu cài đặt một giao thức định tuyến, mô hình hóa năng lượng phát/thu và việc mất kết nối khi node cạn pin, rồi so sánh với các giao thức cơ sở (baseline).

## A.2. Câu hỏi nghiên cứu

> Nếu mỗi node chọn hop kế tiếp dựa trên **cả khoảng cách tới sink lẫn pin còn lại của node kề**, mạng có sống lâu hơn (tính đến khi node đầu tiên chết, FND) không? Cái giá phải trả về tỷ lệ phân phát gói tin (PDR), độ trễ và năng lượng mỗi gói tin là bao nhiêu?

## A.3. Bốn giao thức được so sánh

| Giao thức | Vai trò | Ý tưởng một câu | Tương tự trong mạng máy tính |
|---|---|---|---|
| Shortest-hop | Cơ sở (baseline) | Đi theo đường có ít hop nhất, tính bằng BFS từ sink | RIP (chi phí = số hop) |
| MTE | Cơ sở, có xét năng lượng | Đi theo đường tốn ít năng lượng phát + thu nhất, tính bằng Dijkstra | OSPF với trọng số cạnh = năng lượng |
| AODV rút gọn | Cơ sở, định tuyến theo yêu cầu (on-demand) | Khi chưa có tuyến thì flood RREQ, sink trả RREP | AODV (RFC 3561), bản lược bớt |
| GEAR-based | **Đề xuất** | Chọn node kề gần sink hơn và còn nhiều pin, có học để tránh đường cụt | Định tuyến địa lý (GPSR/GEAR) |

## A.4. Cách làm

Nhóm tự viết **bộ mô phỏng sự kiện rời rạc** bằng Python (SimPy, NetworkX, NumPy). Cả bốn giao thức chạy trên **cùng topology, cùng seed và cùng mô hình năng lượng**.

```mermaid
flowchart LR
    CFG["Cấu hình YAML<br/>(N, sink, T, E0, R...)"] --> TOPO["Sinh topology<br/>liên thông theo seed"]
    TOPO --> SIM["Bộ mô phỏng sự kiện<br/>(SimPy)"]
    PROTO["Giao thức định tuyến<br/>SH / MTE / AODV / GEAR"] --> SIM
    RADIO["Mô hình năng lượng<br/>vô tuyến (LEACH)"] --> SIM
    SIM --> MET["Chỉ số:<br/>PDR, trễ, năng lượng, FND"]
    MET --> CSV["CSV mỗi lượt chạy"]
    CSV --> STAT["Thống kê theo cặp<br/>30 seed, CI 95%, Holm"]
    STAT --> FIG["Bảng và hình<br/>trong báo cáo"]
```

**Quy mô thí nghiệm.** Có 7 kịch bản (mặc định và 6 biến thể đổi từng yếu tố: số node, vị trí sink, chu kỳ gửi, pin ban đầu), 4 giao thức và 30 seed. Khảo sát thêm 11 mức trọng số α của GEAR. Tổng cộng có 2.430 phép đo.

## A.5. Kết quả chính

- Ở mạng mặc định (100 node, sink ở tâm, T = 5 s, E0 = 0,5 J), GEAR có FND trung bình **1127,3 s**. Giao thức cơ sở tốt nhất là MTE với **457,4 s**, tức GEAR sống lâu hơn **2,46 lần**. GEAR thắng trên 30/30 seed.
- GEAR có FND cao hơn giao thức cơ sở mạnh nhất trong **cả 7 kịch bản**, p sau tinh chỉnh Holm < 0,05.
- Cái giá **trong cửa sổ chung** (khoảng 331 s đầu): mỗi gói tin đi thêm khoảng 0,3 hop, tốn thêm khoảng 0,13 mJ và chậm hơn MTE khoảng 23,5 ms. PDR thấp hơn MTE khoảng 0,17 điểm phần trăm.
- Cái giá **tính đến FND riêng** cao hơn nhiều: GEAR đi 3,65 hop, tốn 1,32 mJ và mất 147 ms mỗi gói tin, so với 2,21 hop, 0,72 mJ và 73 ms của MTE. Đổi lại, GEAR phân phát được khoảng 22.500 gói tin trước khi có node chết, MTE khoảng 9.100. Báo cáo phải nêu cả hai con số (xem 6.1).
- Lý do GEAR sống lâu hơn: vòng node quanh sink tiêu năng lượng trung bình gần như nhau với Shortest-hop, MTE và GEAR (0,126–0,128 J mỗi node). GEAR **chia lại tải bên trong vòng**, nên node bận nhất chỉ tiêu 0,196 J thay vì 0,371 J như với MTE.
- AODV tốn khoảng 36% năng lượng cho bản tin điều khiển. Riêng đợt flood đầu tiên đã chiếm khoảng 29%, đợt flood lại sau 300 s làm tỷ lệ này tăng thêm. Ở mạng 200 node, tỷ lệ lên tới 68%.
- Khi đưa sink ra ngoài vùng, lợi thế của GEAR giảm mạnh, còn 57,7 s so với AODV (1,33 lần). PDR thấp hơn 1,1 điểm phần trăm và mỗi gói tin chậm hơn 221 ms.

## A.6. Sản phẩm trong repo

| Thành phần | Vị trí |
|---|---|
| Kế hoạch và đặc tả kỹ thuật | [plan.md](plan.md) |
| Mã nguồn bộ mô phỏng | [src/](src/) (giao thức trong [src/protocols/](src/protocols/)) |
| Kiểm thử (181 test) | [tests/](tests/) |
| Dữ liệu và thống kê | [results/sprint7/](results/sprint7/) |
| Hình | [figures/sprint7/](figures/sprint7/) |
| Bản nháp báo cáo, slide, kịch bản bảo vệ (Codex sinh, chỉ để tham khảo) | [REPORT.md](REPORT.md), [slides.pptx](slides.pptx), [DEFENSE.md](DEFENSE.md) |
| Tái lập toàn bộ | `make -j2 reproduce` |

## A.7. Đối chiếu yêu cầu đề bài

Dùng bảng này để tự kiểm tra trước khi nộp. Có thể đưa một bản rút gọn vào mục 1.3.

| Yêu cầu của đề tài 15 | Đáp ứng ở đâu | Tình trạng |
|---|---|---|
| Cài đặt giao thức cho trước hoặc tự đề xuất | 3.5 (GEAR-based) | Đủ |
| Mô hình năng lượng phát/thu | 2.2, 4.6 | Đủ |
| Mất kết nối do cạn pin | 2.4, 4.6, 6.3 | **Cần viết rõ.** Cơ chế đã cài đặt (node chết bị loại, tuyến được tính lại), nhưng thí nghiệm dừng ở FND nên chưa đo được lúc mạng phân mảnh |
| Khảo sát số node, vị trí sink, tốc độ dữ liệu, pin ban đầu | 5.1, 6.3 | Đủ |
| Đo PDR, trễ, năng lượng, thời gian đến FND | 2.5, 6.1–6.4 | Đủ |
| So sánh với giao thức cơ sở (shortest-hop, có xét năng lượng) | 3.2–3.4, 6.2 | Đủ |
| ARPEES chỉ dùng khi có tài liệu kiểm chứng được | 1.5 | Đủ (nêu lý do không dùng) |

---

# PHẦN B. DÀN Ý BÁO CÁO CHI TIẾT

## Mục lục dự kiến của báo cáo

Đây là tên mục dùng trong báo cáo chính thức. Tiêu đề trong dàn ý bên dưới có thể dài hơn và kèm ký hiệu 🔍 ✂️ để chỉ dẫn cách viết, nhưng số mục giữ nguyên.

**Phần mở đầu**
- Trang bìa (tên đề tài chính thức, lớp, nhóm, giảng viên) và bảng phân công công việc, nếu môn học yêu cầu
- Tóm tắt
- Mục lục
- Danh mục hình
- Danh mục bảng
- Danh mục từ viết tắt

**Chương 1. Giới thiệu**
- 1.1. Mạng cảm biến không dây
- 1.2. Vấn đề hố năng lượng
- 1.3. Mục tiêu và câu hỏi nghiên cứu
- 1.4. Đóng góp của đề tài
- 1.5. Lý do không sử dụng ARPEES
- 1.6. Bố cục báo cáo

**Chương 2. Cơ sở lý thuyết**
- 2.1. Định tuyến multi-hop
- 2.2. Mô hình năng lượng vô tuyến bậc nhất
- 2.3. Số hop tối ưu
- 2.4. Tuổi thọ mạng
- 2.5. Các chỉ số đánh giá

**Chương 3. Bốn giao thức định tuyến**
- 3.1. Khung chung và quy tắc tie-break
- 3.2. Shortest-hop
- 3.3. Năng lượng truyền tối thiểu (MTE)
- 3.4. AODV rút gọn
- 3.5. GEAR-based – giao thức đề xuất
  - 3.5.1. Từ GEAR gốc đến phiên bản của dự án
  - 3.5.2. Hàm chi phí
  - 3.5.3. Thuật toán chọn hop kế tiếp
  - 3.5.4. Cơ chế HELLO và ước lượng pin
  - 3.5.5. Chi phí học và xử lý đường cụt
- 3.6. So sánh tổng hợp

**Chương 4. Bộ mô phỏng**
- 4.1. Lý do tự xây dựng bộ mô phỏng
- 4.2. Các giả định mô hình
- 4.3. Kiến trúc phần mềm
- 4.4. Mô phỏng sự kiện rời rạc
- 4.5. Vòng đời một gói tin
- 4.6. Ghi nhận năng lượng
- 4.7. Thứ tự xử lý sự kiện cùng thời điểm
- 4.8. Sinh topology và tính tái lập
- 4.9. Kiểm chứng bộ mô phỏng

**Chương 5. Thiết kế thí nghiệm**
- 5.1. Các kịch bản
- 5.2. Tinh chỉnh tham số
- 5.3. Hai cửa sổ đo
- 5.4. Phương pháp thống kê theo cặp
- 5.5. Khảo sát trọng số α
- 5.6. Quy mô thí nghiệm

**Chương 6. Kết quả và thảo luận**
- 6.1. Kết quả trên mạng mặc định
- 6.2. So sánh trên bảy kịch bản
- 6.3. Ảnh hưởng của từng yếu tố
- 6.4. Năng lượng, cân bằng tải và bản đồ pin
- 6.5. Chi phí điều khiển của AODV
- 6.6. Độ nhạy theo α và vai trò của ngưỡng pin θ
- 6.7. Đối chiếu các giả thuyết

**Chương 7. Hạn chế và hướng phát triển**

**Chương 8. Kết luận**

**Tài liệu tham khảo**

**Phụ lục**
- A. Bảng tham số
- B. Các phép tính tay
- C. Mã giả bốn giao thức
- D. Chi tiết thứ tự sự kiện
- E. Kết quả tinh chỉnh tham số (Sprint 6)
- F. Hướng dẫn tái lập thí nghiệm
- G. Bảng thuật ngữ Việt–Anh

## B.0. Nguyên tắc viết

**Báo cáo phải tự đứng được.** Không giả định người đọc đã biết trước khái niệm nào. Mỗi thuật ngữ được định nghĩa ngắn ở lần đầu xuất hiện, kể cả những từ có vẻ cơ bản như hop kế tiếp, flooding hay AODV. Vì vậy:

1. **Định nghĩa trước khi dùng.** Khi một ý tưởng có điểm tương đồng với giao thức khác (ví dụ shortest-hop và RIP cùng tính chi phí theo số hop), có thể nêu điểm tương đồng đó để dễ hình dung. Tuy nhiên, phép so sánh chỉ bổ trợ, không thay cho phần giải thích.
2. **Giải thích bản chất trước công thức.** Mỗi công thức cần một câu trực giác ("nó đo cái gì, tại sao lại có dạng này") và một ví dụ số tính tay.
3. **Chỉ đào sâu ở chỗ quyết định kết quả.** Có ba chỗ cần đào sâu: (a) mô hình năng lượng và lý do định tuyến nhiều hop, (b) hàm chi phí và thuật toán chọn hop kế tiếp của GEAR, (c) cách đo công bằng (hai cửa sổ đo, so sánh theo cặp). Những chỗ còn lại nên viết gọn.
4. **Mỗi chương mở bằng câu hỏi mà chương đó trả lời và kết bằng 2–3 ý cần nhớ.**
5. **Mỗi kết quả được viết theo ba bước:** Quan sát → Cơ chế giải thích → Hệ quả.

Ký hiệu trong dàn ý:
- 🔍 **Đào sâu**: cần giải thích kỹ, có ví dụ số hoặc sơ đồ.
- ✂️ **Đơn giản hóa**: nêu ý chính, chi tiết đưa vào phụ lục hoặc dẫn link.
- 📊 Sơ đồ hoặc hình nên có.
- 💡 Bản chất hoặc trực giác cần truyền đạt.

**Độ dài gợi ý:** 25–35 trang, chưa kể phụ lục.

### Quy ước thuật ngữ

Áp dụng cho mọi văn bản tiếng Việt của dự án (báo cáo, README, nhãn hình). Nguyên tắc chung: những thuật ngữ mà dân kỹ thuật vẫn dùng bằng tiếng Anh thì giữ tiếng Anh, chỉ dịch phần diễn đạt.

| Không dùng | Dùng | Ghi chú |
|---|---|---|
| nút, nút cảm biến | node, node cảm biến | |
| láng giềng | node kề | |
| gói | gói tin | Luôn viết đủ. "Gói" theo nghĩa phần mềm thì dùng package |
| giao gói, gói giao, tỷ lệ giao gói | phân phát gói tin, gói tin được phân phát, tỷ lệ phân phát gói tin | |
| chặng, đa chặng | hop, multi-hop | Riêng tên đề tài chính thức vẫn là "Định tuyến đa chặng trong mạng cảm biến không dây" |
| chặng kế tiếp | hop kế tiếp (next hop) | |
| Ít chặng nhất (tên giao thức) | Shortest-hop | |
| quảng bá, đơn hướng, phát tràn | broadcast, unicast, flooding | Động từ: flood (ví dụ "flood RREQ") |
| đối chứng | giao thức cơ sở (baseline) | Ghi "baseline" ở lần đầu |
| KTC | CI | |
| hiệu chỉnh | tinh chỉnh | Kể cả "tinh chỉnh Holm" |
| chia tải | cân bằng tải | |
| hạch toán năng lượng, sổ năng lượng | ghi nhận năng lượng, bộ đếm năng lượng | |
| nghe lỏm, phá hòa, đóng băng mã | overhearing, tie-break, chốt code (code freeze) | |
| độ tươi, nhả radio, móc, điểm ngọt | độ mới của thông tin, giải phóng radio, điểm gọi (hook), vùng tối ưu | |
| định tuyến theo nhu cầu, phản ứng | định tuyến theo yêu cầu (on-demand) | |
| Jain | chỉ số công bằng Jain | Viết đủ ở lần đầu |
| dấu chấm giữa dòng (interpunct, U+00B7) | " - " khi phân cách, "×" khi là phép nhân | Áp dụng cho cả văn bản lẫn nhãn hình |

---

## Tóm tắt (½ trang)

- Một câu nêu bối cảnh: WSN chạy pin, gửi dữ liệu về sink qua nhiều hop.
- Một câu nêu vấn đề: node gần sink chết trước, gọi là hố năng lượng.
- Một câu nêu cách làm: tự xây dựng bộ mô phỏng, so sánh 4 giao thức trên 7 kịch bản và 30 seed.
- Hai câu nêu kết quả: GEAR sống lâu gấp 2,46 lần MTE ở mạng mặc định, đổi lại tốn thêm khoảng 0,13 mJ và 23,5 ms mỗi gói tin trong cửa sổ so sánh chung (khoảng cách này rộng dần khi pin cạn, xem 6.1). Cả 7 kịch bản đều có ý nghĩa thống kê.
- Một câu nêu giới hạn: kênh lý tưởng, mạng tĩnh, đo đến FND.

---

## Danh mục từ viết tắt (1 trang)

Đặt ngay sau phần tóm tắt, trước chương 1, xếp theo thứ tự chữ cái. Trong thân bài, mỗi từ viết tắt vẫn phải được viết đầy đủ ở lần đầu xuất hiện, ví dụ "tỷ lệ phân phát gói tin (PDR)". Bảng này chỉ để tra cứu lại, không thay cho định nghĩa trong bài. Trước khi nộp, cần rà lại bảng: thêm từ mới phát sinh khi viết và xóa từ không còn dùng.

| Viết tắt | Tiếng Anh đầy đủ | Nghĩa tiếng Việt |
|---|---|---|
| AODV | Ad hoc On-Demand Distance Vector | Định tuyến vectơ khoảng cách theo yêu cầu cho mạng không hạ tầng |
| ARPEES | *(tra nguyên văn trong tài liệu đề bài)* | Giao thức được đề bài gợi ý, không dùng trong dự án (xem 1.5) |
| BFS | Breadth-First Search | Duyệt đồ thị theo chiều rộng |
| CI | Confidence Interval | Khoảng tin cậy (ví dụ CI 95%) |
| CSV | Comma-Separated Values | Tệp dữ liệu dạng bảng, phân tách bằng dấu phẩy |
| FIFO | First In, First Out | Hàng đợi vào trước ra trước |
| FND | First Node Dies | Thời điểm node cảm biến đầu tiên cạn pin |
| GEAR | Geographical and Energy Aware Routing | Định tuyến dựa trên vị trí địa lý và năng lượng |
| GPSR | Greedy Perimeter Stateless Routing | Định tuyến địa lý tham lam, đi vòng theo chu vi khi gặp vùng trống |
| HND | Half of the Nodes Dead | Thời điểm một nửa số node cảm biến đã cạn pin |
| LEACH | Low-Energy Adaptive Clustering Hierarchy | Giao thức phân cụm thích nghi năng lượng thấp, nguồn của mô hình năng lượng vô tuyến |
| MAC | Medium Access Control | Điều khiển truy nhập môi trường truyền |
| MTE | Minimum Transmission Energy | Định tuyến theo năng lượng truyền tối thiểu |
| OSPF | Open Shortest Path First | Giao thức định tuyến trạng thái liên kết (chỉ dùng khi so sánh) |
| PDR | Packet Delivery Ratio | Tỷ lệ phân phát gói tin thành công |
| PHY | Physical layer | Tầng vật lý |
| RERR | Route Error | Bản tin báo lỗi tuyến của AODV |
| RFC | Request for Comments | Tài liệu đặc tả chuẩn của IETF |
| RIP | Routing Information Protocol | Giao thức định tuyến vectơ khoảng cách (chỉ dùng khi so sánh) |
| RREP | Route Reply | Bản tin trả lời tuyến của AODV |
| RREQ | Route Request | Bản tin yêu cầu tuyến của AODV |
| RX | Receive | Thu (ví dụ $E_{RX}$: năng lượng thu) |
| SH | Shortest-hop | Giao thức Shortest-hop (ký hiệu trong bảng và hình) |
| SI | Système International d'unités | Hệ đơn vị đo quốc tế (J, m, s) |
| TTL | Time To Live | Số hop tối đa một gói tin được đi trước khi bị hủy |
| TX | Transmit | Phát (ví dụ $E_{TX}$: năng lượng phát) |
| WSN | Wireless Sensor Network | Mạng cảm biến không dây |

Ký hiệu toán học như $E_{elec}$, $\epsilon_{fs}$, $d_0$, $\alpha$, $\theta$, $E_0$, $R$, $T$ không đưa vào bảng này. Nếu cần, có thể làm thêm một **bảng ký hiệu** riêng, đặt ngay sau bảng viết tắt hoặc ở đầu chương 2.

---

## Chương 1. Giới thiệu (2–3 trang)

> **Chương này trả lời:** vấn đề là gì, vì sao quan trọng và báo cáo làm gì?

### 1.1. Mạng cảm biến không dây là gì
- Định nghĩa ngắn kèm ví dụ ứng dụng: giám sát môi trường, nông nghiệp, cháy rừng.
- 💡 **WSN khác mạng có dây hoặc Wi-Fi thông thường ở ba điểm.** Nên trình bày bằng bảng so sánh:

  | | Mạng LAN/Internet | WSN |
  |---|---|---|
  | Nguồn điện | Điện lưới | Pin, không thay được |
  | Mục tiêu tối ưu | Thông lượng, trễ | **Tuổi thọ**, năng lượng |
  | Mẫu lưu lượng | Bất kỳ ↔ bất kỳ | Mọi node → một sink (convergecast) |
  | Phạm vi liên kết | Dài (cáp, Wi-Fi) | Ngắn (vài chục mét) → phải đi nhiều hop |

### 1.2. Vấn đề hố năng lượng 🔍
- 📊 **Hình minh họa**: sink ở tâm, các vòng đồng tâm. Mũi tên từ vòng ngoài dồn vào vòng trong. Vòng trong tô đỏ để chỉ node "kiệt sức". Đã vẽ: [energy_hole.png](figures/report/energy_hole.png). Bản đồ tải thật: [relay_load_seed7.png](figures/report/relay_load_seed7.png).
- 💡 Bản chất: mọi gói tin đều phải đi qua vòng node sát sink. Node ở vòng 1 vừa gửi gói tin của mình vừa chuyển tiếp gói tin của mọi node phía sau. Ví dụ từ mô phỏng (seed 7, Shortest-hop): 81 node ở ngoài vòng phải gửi qua 19 node nằm trong bán kính 25 m quanh sink. Nếu chia đều, mỗi node trong vòng chỉ chuyển tiếp khoảng 4,3 gói tin mỗi vòng gửi. Thực tế node 21 gánh **26 gói tin**, còn node ở ngoài trung bình chỉ khoảng 0,5 gói tin. Không dùng các số 27 và 0,64 trong [plan.md §4.7](plan.md#47-illustrative-numbers-not-results), vì đó là số minh họa của một topology khác.
- Phân biệt **hai nguồn mất cân bằng** ([plan.md §3](plan.md#3-background-in-brief)):
  - Do cấu trúc: node gần sink chắc chắn phải gánh nhiều hơn. Không tránh được.
  - Do cách chọn đường: nhiều node cùng chọn một "cha". Giao thức có thể khắc phục điểm này, và đây là chỗ GEAR can thiệp. Mục 6.1 có số liệu chứng minh trực tiếp sự phân biệt này, nên hãy nhắc lại ở đó.

### 1.3. Mục tiêu và câu hỏi nghiên cứu
- Nêu đề bài 15 (tham số khảo sát, tiêu chí đánh giá).
- Câu hỏi nghiên cứu (như A.2).
- Bốn giả thuyết H1–H4 ([plan.md §1.3](plan.md#13-research-question-and-hypotheses)). Nhấn mạnh rằng đây là **giả thuyết để kiểm tra**, không phải kết luận.

### 1.4. Đóng góp
- Một bộ mô phỏng có kiểm chứng (bảo toàn năng lượng, tái lập từng byte).
- Một biến thể GEAR cho convergecast về sink cố định.
- Một so sánh theo cặp trên 30 seed và 7 kịch bản.

### 1.5. Lý do không dùng ARPEES (✂️ ba câu)
Đề bài chỉ cho phép dùng ARPEES khi có tài liệu rõ ràng và kiểm chứng được. Nhóm không tìm thấy đặc tả đủ để cài đặt và đối chiếu độc lập, vì vậy chọn GEAR.

### 1.6. Bố cục báo cáo
Một đoạn ngắn hoặc sơ đồ dòng chảy các chương.

---

## Chương 2. Cơ sở lý thuyết (5–6 trang)

> **Chương này trả lời:** năng lượng tiêu hao ra sao khi truyền một gói tin, vì sao phải đi nhiều hop, và đo "tuổi thọ" và "chất lượng" bằng cách nào?

### 2.1. Định tuyến multi-hop (✂️ ngắn nhưng đủ định nghĩa)
- Định nghĩa ngắn các khái niệm sẽ dùng trong báo cáo: hop (một lần truyền giữa hai node kề), hop kế tiếp (next hop), bảng định tuyến, flooding (gửi bản tin tới cả mạng bằng cách mỗi node phát lại đúng một lần), định tuyến chủ động (proactive, tính tuyến trước) và định tuyến theo yêu cầu (on-demand, chỉ tìm tuyến khi cần). Mỗi khái niệm một hai câu, có thể kèm một hình nhỏ.
- 💡 Trong WSN, mỗi node chỉ cần trả lời một câu hỏi: **"gửi gói tin này cho node kề nào?"** Cả bốn giao thức khác nhau ở cách trả lời câu hỏi đó.

### 2.2. Mô hình năng lượng vô tuyến bậc nhất 🔍
Đây là nền tảng của toàn bộ báo cáo, cần giải thích kỹ.

- 📊 **Sơ đồ khối** (dựa theo hình 5 bài LEACH). Đã vẽ: [radio_model.png](figures/report/radio_model.png).

  ```mermaid
  flowchart LR
      subgraph TX["Node phát"]
        A["k bit"] --> B["Mạch điện tử phát<br/>k×E_elec"]
        B --> C["Bộ khuếch đại<br/>k×ε×d^n"]
      end
      C -- "khoảng cách d" --> D
      subgraph RX["Node thu"]
        D["Mạch điện tử thu<br/>k×E_elec"] --> E["k bit"]
      end
  ```

- Công thức $E_{TX}(k,d)$, $E_{RX}(k)$ và ngưỡng $d_0$.
- 💡 **Giải thích từng hạng tử:**
  - $kE_{elec}$: chi phí "bật máy" để xử lý mỗi bit (điều chế, lọc). Chi phí này không phụ thuộc khoảng cách và **cả bên phát lẫn bên thu đều phải trả**.
  - $k\epsilon d^2$ hoặc $k\epsilon d^4$: năng lượng khuếch đại để tín hiệu đi xa. Tín hiệu suy hao theo bình phương khoảng cách khi đi trong không gian tự do, và suy hao nhanh hơn (mũ 4) khi đi xa và có phản xạ mặt đất.
  - $d_0 \approx 87{,}7$ m là điểm chuyển giữa hai chế độ. Với R = 25 m, mạng luôn ở chế độ $d^2$, nên chỉ cần nói ngắn gọn về $d^4$.
- **Ví dụ tính tay**: k = 4000 bit, d = 30 m → điện tử 200 µJ, khuếch đại 36 µJ, tổng $E_{TX}$ = 236 µJ, $E_{RX}$ = 200 µJ. Một node chuyển tiếp tốn **436 µJ cho mỗi gói tin**.
- 💡 **Điều cần nhớ:** ở cự ly ngắn, phần điện tử chiếm khoảng 85% chi phí. Điều này giải thích vì sao MTE và shortest-hop gần giống nhau (xem 2.3).
- Bảng tham số: $E_{elec}$, $\epsilon_{fs}$, $\epsilon_{mp}$, k và nguồn trích dẫn.

### 2.3. Đi bao nhiêu hop là tối ưu? 🔍 (vừa phải)
- Đặt câu hỏi: gửi thẳng 100 m hay chia thành nhiều hop ngắn?
- Biểu thức năng lượng cho n hop đều: $nE_{TX}(k,D/n)+(n-1)E_{RX}(k)$ (sink không tốn pin).
- **Ví dụ**: với 100 m và R = 25 m, 4 hop × 25 m tốn 1,50 mJ, còn 5 hop × 20 m tốn 1,88 mJ.
- 💡 Bản chất: thêm một hop thì phải trả thêm một lần $E_{elec}$ phát và một lần $E_{elec}$ thu (400 µJ). Phần khuếch đại tiết kiệm được nhỏ hơn nhiều. **Ở cự ly ngắn, ít hop thường đồng nghĩa với ít năng lượng.**
- ✂️ Phần chứng minh khoảng cách hop tối ưu liên tục bằng $d_0$ nên đưa vào phụ lục.
- 📊 Năng lượng theo số hop n với D = 100 m: [hop_energy.png](figures/report/hop_energy.png).

### 2.4. Tuổi thọ mạng
- Định nghĩa **FND** (node đầu tiên chết), **HND** (một nửa số node chết), và **vòng** = t / T.
- 💡 Vì sao chọn FND làm chỉ số chính: đề bài yêu cầu, và FND nhạy với node yếu nhất nên phơi bày đúng hố năng lượng. Ở mạng mặc định, xét giao thức có FND sớm nhất trên từng seed, node chết đầu tiên nằm trong bán kính 25 m quanh sink ở cả 30/30 seed.
- ⚠️ **FND chưa phải lúc mạng mất kết nối.** Cũng ở 30 mạng đó, bỏ node chết đầu tiên đi thì đồ thị còn lại vẫn liên thông ở cả 30/30 mạng (tính từ tọa độ trong `residual_energy.csv`). FND là dấu hiệu sớm của hố năng lượng, còn phân mảnh đến sau và chưa được đo.
- Quy ước: phép truyền làm cạn pin vẫn hoàn tất, sau đó node bị loại khỏi định tuyến.

### 2.5. Các chỉ số đánh giá
Trình bày dạng bảng gồm định nghĩa, ý nghĩa trực giác và cách đọc:

| Chỉ số | Định nghĩa | Trực giác |
|---|---|---|
| PDR | gói tin tới sink / gói tin đã tạo (kể cả gói tin đang chờ) | Mạng có phân phát được gói tin không? |
| Độ trễ đầu-cuối | trung bình (t nhận − t tạo) của gói tin được phân phát | Gồm thời gian phát và **xếp hàng** ở từng hop |
| Năng lượng / gói tin được phân phát | tổng năng lượng / số gói tin được phân phát | Công bằng khi PDR các giao thức khác nhau |
| Năng lượng của node bận nhất | $\max x$ tại cửa sổ chung | Gắn trực tiếp với FND: node này chết đầu tiên |
| Chỉ số công bằng Jain | $(\sum x)^2 / (N\sum x^2)$ với x là năng lượng đã tiêu của mỗi node | Bằng 1 nếu mọi node tiêu như nhau, càng nhỏ càng lệch |
| Tỷ lệ bit điều khiển / dữ liệu | | Chi phí "quản lý" của giao thức |

- 💡 Với chỉ số Jain, nên kèm ví dụ nhỏ: 4 node tiêu (1, 1, 1, 1) cho J = 1; 4 node tiêu (4, 0, 0, 0) cho J = 0,25.
- ⚠️ Jain chỉ đo độ đều, không đo mức tiêu. Nếu mọi node cùng lãng phí như nhau thì Jain vẫn cao. AODV ở 200 node là ví dụ: Jain 0,735, cao nhất trong bốn giao thức, nhưng FND chỉ 241 s. Vì vậy luôn đọc Jain cùng với năng lượng của node bận nhất.

> **Điều cần nhớ chương 2:** (1) Ở cự ly ngắn, mỗi hop tốn chủ yếu chi phí điện tử, cả bên phát lẫn bên thu. (2) Tuổi thọ được quyết định bởi node **bị dùng nhiều nhất**, không phải năng lượng trung bình.

---

## Chương 3. Bốn giao thức định tuyến (7–9 trang, trọng tâm)

> **Chương này trả lời:** mỗi giao thức chọn hop kế tiếp như thế nào, và vì sao cách chọn đó ảnh hưởng đến tuổi thọ?

### 3.1. Khung chung và quy tắc tie-break (✂️)
- Mọi giao thức cài cùng một giao diện: `setup`, `next_hop`, `prepare_route`, `on_node_death`, `on_round` ([src/protocols/base.py](src/protocols/base.py)).
- 📊 Sơ đồ các điểm gọi (hook) mà bộ mô phỏng kích hoạt trong giao thức: khi bắt đầu, mỗi vòng, mỗi lần gửi gói tin, khi có node chết.
- **Quy tắc tie-break chung** (xử lý khi hai ứng viên ngang nhau): chọn node gần hơn, rồi đến ID nhỏ hơn. Mục đích là để khác biệt giữa các giao thức đến từ ý tưởng định tuyến, không phải từ cách tie-break.

### 3.2. Shortest-hop
- Ý tưởng: BFS từ sink gán cho mỗi node "số hop tới sink". Hop kế tiếp là node kề có số hop nhỏ hơn 1.
- 📊 Hình minh họa các lớp BFS: sink ở lớp 0, node kề ở lớp 1, ... Mũi tên đi từ lớp k xuống lớp k−1.
- Mã giả ngắn (đã có trong [plan.md §5.1](plan.md#51-shortest-hop)).
- 💡 Bản chất: giống RIP. Vì node nào cũng chọn node kề gần nhất trong lớp dưới, **một vài node ở lớp 1 bị rất nhiều node chọn**, tạo điểm nóng.
- Giả định: tính toàn cục và **miễn phí** (không có bản tin điều khiển), tính lại khi có node chết. Cần nêu rõ đây là lợi thế không thực tế dành cho giao thức cơ sở.

### 3.3. MTE (Minimum Transmission Energy)
- Ý tưởng: Dijkstra từ sink với trọng số cạnh $w(i,j) = E_{TX}(k,d_{ij}) + E_{RX}(k)$.
- 💡 Vì sao trọng số phải có $E_{RX}$: nếu chỉ dùng $d^2$, chia nhỏ hop luôn làm tổng $d^2$ giảm, khiến MTE chọn rất nhiều hop ngắn, trái với thực tế. Đây là lỗi kinh điển cần nêu ([plan.md §5.2](plan.md#52-mte)).
- 💡 **Vì sao MTE gần giống shortest-hop?** Do 2.3: ở R = 25 m, ít hop đã gần như rẻ nhất. Dù vậy, với cùng số hop, MTE vẫn chọn đường khác nhau. Ví dụ seed 7: MTE giữ nguyên số hop cho cả 100 nguồn nhưng đổi đường cho 40 nguồn. Node 21 chết đầu tiên trong cả hai trường hợp, nhưng nó chuyển tiếp cho 26 nguồn với shortest-hop và chỉ 14 nguồn với MTE ([plan.md §S4](plan.md#s4-d7-8-mte-and-aodv)).
- Điểm yếu: **tĩnh**. MTE không nhìn pin còn lại, nên vẫn dồn tải lên cùng một node qua nhiều vòng.

### 3.4. AODV rút gọn 🔍 (vừa phải)
Cách viết đề xuất: **trình bày AODV chuẩn trước**, sau đó dùng bảng để nêu những gì đã được lược bớt. Như vậy người đọc biết bản rút gọn được so với cái gì.

- **AODV chuẩn theo RFC 3561, tóm tắt:** RREQ flooding, RREP trả theo đường ngược, số thứ tự đích, RERR, HELLO, sửa tuyến cục bộ.
- 📊 **Sơ đồ tuần tự (sequence diagram)** một lần tìm tuyến:

  ```mermaid
  sequenceDiagram
      participant S as Nguồn S
      participant A as Node A
      participant B as Node B
      participant K as Sink
      Note over S: Chưa có tuyến còn hạn
      S->>A: RREQ (broadcast, 192 bit)
      S->>B: RREQ (broadcast)
      A->>K: RREQ (phát lại, mỗi node phát 1 lần)
      B-->>K: RREQ (đến sau, bị bỏ qua)
      Note over K: Chọn đường của RREQ đến trước
      K->>A: RREP (unicast, 160 bit)
      A->>S: RREP
      Note over S: Lưu tuyến S→A→K, hết hạn sau 300 s
      S->>A: DATA
      A->>K: DATA
  ```

- 📊 **Lưu đồ xử lý tại nguồn**: có tuyến còn hạn? Có → gửi theo hop kế tiếp. Không → giải phóng radio, tìm tuyến, rồi xếp hàng lại.
- **Bảng "chuẩn và rút gọn"**:

  | Cơ chế | RFC 3561 | Dự án |
  |---|---|---|
  | Số thứ tự đích | Đầy đủ | Không tham gia chọn tuyến |
  | Thời hạn tuyến | Gia hạn khi đang dùng | Cố định 300 s |
  | RERR | Gói tin trên kênh | Xóa trực tiếp tuyến qua node chết, không tốn năng lượng |
  | HELLO duy trì liên kết | Có | Không |
  | Sửa tuyến cục bộ | Có | Không |

- Chi phí: một lần broadcast RREQ ở R = 25 m tốn khoảng 10,8 µJ phát và 9,6 µJ thu cho **mỗi node kề**. Một lần flooding toàn mạng 100 node tốn trung bình 15,8 mJ (13,7–17,3 mJ trên 30 seed).
- 💡 Bản chất của định tuyến theo yêu cầu: chỉ tốn chi phí khi cần, nhưng **mỗi lần cần thì tốn rất nhiều** vì cả mạng phải nghe. Chi phí gồm hai phần: đợt tìm tuyến đầu tiên của mọi nguồn, rồi các đợt lặp lại do tuyến cố định 300 s hết hạn (lần đầu khoảng t ≈ 305 s). Số liệu tách riêng hai phần nằm ở 6.5.
- 💡 **Chi phí tăng rất nhanh theo mật độ.** Mỗi lần flood có N lượt phát, mỗi lượt có số node kề tỷ lệ với N cùng nghe, nên tốn khoảng N². N nguồn cùng tìm tuyến thì thành khoảng N³. Số đo cho một lần flood: 4,2 / 15,8 / 61,6 mJ với N = 50 / 100 / 200, tức tăng gần 4 lần mỗi khi N gấp đôi.
- Hiện tượng `no_route`: tuyến hết hạn khi gói tin đang nằm ở node trung gian. Nên ghi nhận đây là hạn chế đã quan sát được của bản rút gọn.

### 3.5. GEAR-based, giao thức đề xuất 🔍🔍 (trọng tâm nhất)
Cách viết: **trực giác → hàm chi phí → ví dụ số → thuật toán đầy đủ → cơ chế HELLO → xử lý đường cụt.**

#### 3.5.1. Từ GEAR gốc đến phiên bản của dự án
- GEAR gốc (Yu, Govindan, Estrin 2001) kết hợp khoảng cách và năng lượng, có "chi phí học" (learned cost) để đi vòng vùng trống, và phát tán tới một **vùng** đích.
- Dự án giữ phần chọn hop kế tiếp, bỏ phần phát tán trong vùng vì đích ở đây là **một sink cố định**.
- 💡 Trực giác: node i chỉ nhìn node kề, ưu tiên node **gần sink hơn** (để gói tin tiến về đích) nhưng **tránh node sắp hết pin** (để cân bằng tải).

#### 3.5.2. Hàm chi phí
$$c_i(j)=\underbrace{\alpha\frac{d(j,s)}{d(i,s)}}_{\text{tiến độ}}+\underbrace{(1-\alpha)\Big(1-\frac{\hat E_j}{E_0}\Big)}_{\text{mức kiệt pin}}+\underbrace{h_j}_{\text{chi phí học}}$$

- Giải thích từng hạng tử và **vì sao chuẩn hóa**: cả hai hạng tử đều nằm trong [0, 1] nên có thể cộng với nhau, và α trở thành "núm vặn" cân bằng giữa hai mục tiêu.
- Hai trường hợp biên: **α = 1** bỏ pin khỏi hàm chi phí, chỉ còn tham lam theo khoảng cách; **α = 0** chỉ chọn node nhiều pin nhất trong các node gần sink hơn.
- ⚠️ **α = 1 chưa phải định tuyến địa lý thuần.** Ngưỡng θ = 0,2 vẫn loại node kề yếu pin, nên GEAR còn một cơ chế xét pin thứ hai nằm ngoài hàm chi phí. Chỉ khi đặt cả α = 1 và θ = 0 thì mới thành tham lam thuần. Mục 6.6 cho thấy sự khác biệt này rất lớn.
- 📊 **Ví dụ số** (nên đưa vào báo cáo). Node i cách sink 40 m, α = 0,25, E0 = 0,5 J:

  | Node kề | d(j, s) | Pin ước lượng | Tiến độ | Kiệt pin | c (α = 0,25) | c (α = 1) |
  |---|---|---|---|---|---|---|
  | A | 20 m | 0,50 J | 0,25×0,50 = 0,125 | 0,75×0 = 0 | **0,125** | 0,50 |
  | B | 30 m | 0,50 J | 0,1875 | 0 | 0,1875 | 0,75 |
  | C | 15 m | 0,15 J | 0,094 | 0,75×0,7 = 0,525 | 0,619 | **0,375** |

  → Với α = 0,25, GEAR chọn **A** và tránh C dù C gần sink nhất, vì C sắp cạn pin. Với α = 1, thuật toán chọn C, vì pin của C (30%) vẫn trên ngưỡng θ = 20%. Nếu pin của C xuống dưới 0,10 J, ngưỡng θ sẽ loại C ngay cả khi α = 1. Ví dụ này cho thấy rõ "cân bằng tải" diễn ra thế nào.

#### 3.5.3. Thuật toán chọn hop kế tiếp
- 📊 **Lưu đồ** (theo đúng [src/protocols/gear_lite.py](src/protocols/gear_lite.py)):

  ```mermaid
  flowchart TD
      S([Gói tin tại node i]) --> U["usable = node kề còn sống,<br/>gói tin chưa đi qua"]
      U --> C["closer = usable gần sink hơn i<br/>và chi phí học h hữu hạn"]
      C --> ST["strong = closer có pin ước lượng ≥ θ×E0"]
      ST --> Q1{strong rỗng?}
      Q1 -- Không --> PICK
      Q1 -- Có --> Q2{closer rỗng?}
      Q2 -- Không --> PICK2["Dùng closer<br/>(chấp nhận node yếu)"] --> PICK
      Q2 -- Có --> DET["Đi vòng: dùng usable<br/>h[i] += PENALTY"]
      DET --> Q3{usable rỗng?}
      Q3 -- Không --> PICK
      Q3 -- Có --> HOLE["h[i] = ∞<br/>Bỏ gói tin, lý do 'hole'"]
      PICK["Chọn min theo<br/>(chi phí c, khoảng cách, ID)"] --> E([Gửi cho j])
  ```

- 💡 Giải thích **thứ tự ưu tiên ba tầng**: ưu tiên node khỏe và gần sink hơn; nếu không có thì chấp nhận node yếu nhưng vẫn tiến về đích; chỉ khi bế tắc mới đi lùi. Ghi chú quyết định thiết kế từ Sprint 5: nếu đi vòng ngay khi thiếu node khỏe thì có nhiều gói tin rơi do TTL và hole ở α thấp, nên phải thêm tầng giữa.
- 💡 Hệ quả cần nêu trước: chừng nào còn một node kề gần sink hơn, GEAR không bao giờ đi vòng, kể cả khi node đó sắp cạn. Nếu nhiều nguồn chỉ có một lối tiến về sink, node ở lối đó vẫn bị vắt kiệt. Đây là lý do GEAR thua ở vài mạng 50 node (6.2).
- **Chống lặp**: tập `visited` trong gói tin cùng TTL = 20.

#### 3.5.4. Cơ chế HELLO, nguồn của ước lượng pin
- Vấn đề: node i **không thể biết** pin thật của node kề j, nó chỉ biết con số j broadcast lần gần nhất.
- Cơ chế: cứ mỗi H = 5 vòng, mọi cảm biến broadcast HELLO 64 bit chứa pin hiện tại. Node kề chỉ cập nhật $\hat E_j$ **khi đã nhận xong** gói tin.
- 📊 **Dòng thời gian (timeline)**: vòng 5 j chụp pin 0,40 J → HELLO chờ trong hàng đợi → phát 0,256 ms → i cập nhật $\hat E_j$ = 0,40. Đến vòng 9, pin thật của j là 0,31 J nhưng i vẫn dùng 0,40.
- 💡 Bản chất là **đánh đổi độ mới của thông tin và chi phí**. H nhỏ cho thông tin mới hơn nhưng tốn năng lượng điều khiển; H lớn thì ngược lại. Dẫn số liệu Sprint 6: H = 5/10/20 cho FND lần lượt 1000/885/660 s, với chi phí điều khiển (control overhead) chỉ 0,07/0,03/0,016 J.
- Chi phí một HELLO: 3,6 µJ phát và 3,2 µJ cho mỗi node kề thu. **Rẻ hơn RREQ khoảng 3 lần** và chỉ phát định kỳ.

#### 3.5.5. Chi phí học và đường cụt (✂️ vừa phải)
- `h[i]` tăng thêm PENALTY khi i phải đi vòng, và đặt bằng ∞ khi i là ngõ cụt hoàn toàn.
- 📊 Hình nhỏ minh họa "túi cụt": một node không có node kề nào gần sink hơn.
- Nêu trước hạn chế sẽ bàn ở chương 7: h = ∞ là vĩnh viễn, nên có thể chặn một node mà thực ra vẫn còn đường tới sink (seed 108).

### 3.6. So sánh tổng hợp
Bảng [plan.md §5.5](plan.md#55-comparison), mở rộng thêm cột "thông tin cần có" và "điểm yếu chính":

| | Shortest-hop | MTE | AODV | GEAR |
|---|---|---|---|---|
| Thông tin cần | Đồ thị | Đồ thị + khoảng cách | Không | Vị trí + pin node kề |
| Bản tin điều khiển | Không (giả định) | Không (giả định) | RREQ/RREP | HELLO |
| Dùng pin còn lại | Không | Không | Không | **Có** |
| Điểm yếu | Điểm nóng | Tĩnh, vẫn điểm nóng | Tốn chi phí flooding | Đường dài hơn, ước lượng cũ |

> **Điều cần nhớ chương 3:** ba giao thức cơ sở chọn đường theo **cấu trúc** (số hop hoặc năng lượng một gói tin), còn GEAR chọn theo cả cấu trúc lẫn **trạng thái** (pin còn lại). GEAR xét pin ở hai chỗ: hạng tử pin trong hàm chi phí và ngưỡng θ. Đây là cơ sở để kỳ vọng GEAR cân bằng tải tốt hơn, và 6.6 kiểm tra kỳ vọng đó bằng cách tắt từng cơ chế.

---

## Chương 4. Bộ mô phỏng (5–6 trang)

> **Chương này trả lời:** kết quả được tạo ra bằng công cụ gì, công cụ đó mô hình hóa những gì và bỏ qua những gì, và vì sao có thể tin nó?

### 4.1. Vì sao tự viết bộ mô phỏng (✂️ một đoạn)
NS-3 và OMNeT++ có MAC/PHY chi tiết nhưng nặng và khó kiểm soát việc ghi nhận năng lượng. Bộ mô phỏng tự viết nhỏ, mọi phép trừ năng lượng đi qua một chỗ duy nhất, và có thể tạo đủ 2.430 phép đo trong khoảng 28 phút với 10 tiến trình song song.

### 4.2. Giả định mô hình
Bảng gồm giả định, ý nghĩa và hệ quả đối với kết quả:
- MAC lý tưởng: không va chạm, không mất gói tin ngẫu nhiên.
- Node và sink tĩnh. Sink có năng lượng vô hạn.
- Unicast: chỉ node nhận trả $E_{RX}$, không có overhearing (node khác không thu gói tin không gửi cho mình). Broadcast: mọi node kề còn sống trả $E_{RX}$ một lần.
- Vị trí đã biết.
- Không tính năng lượng khi radio rỗi.

### 4.3. Kiến trúc phần mềm
- 📊 **Sơ đồ khối module**. Đã vẽ: [architecture.png](figures/report/architecture.png).

  ```mermaid
  flowchart TB
      subgraph Core["Lõi mô phỏng"]
        R["radio.py<br/>E_TX, E_RX"] --> N["network.py<br/>Node, Packet, topology,<br/>bộ đếm năng lượng"]
        N --> RUN["run.py<br/>vòng lặp sự kiện SimPy"]
        T["timing.py<br/>thứ tự sự kiện"] --> RUN
        P["protocols/<br/>base, shortest_hop, mte,<br/>aodv, gear_lite"] --> RUN
        RUN --> M["metrics.py<br/>PDR, trễ, năng lượng, FND"]
      end
      CFG["config.py + base.yaml"] --> N
      subgraph Exp["Thí nghiệm"]
        S6["sprint6.py<br/>tinh chỉnh 5 seed"]
        B7["sprint7_batch.py<br/>chạy song song, checkpoint"]
        A7["sprint7_analysis.py<br/>thống kê, manifest"]
        PL["plots.py<br/>hình với CI 95%"]
      end
      M --> S6
      M --> B7 --> A7 --> PL
  ```

- Mô tả mỗi module bằng một dòng.

### 4.4. Mô phỏng sự kiện rời rạc là gì 🔍
- 💡 Bản chất: thời gian không chạy đều theo từng tích tắc mà **nhảy thẳng tới sự kiện kế tiếp** trong một hàng đợi ưu tiên theo thời gian. Ví dụ: "lúc 5,000 s node 3 bắt đầu phát; lúc 5,016 s gói tin tới node 7".
- SimPy cung cấp ba khái niệm: **process** (một gói tin đang di chuyển), **timeout** (chờ 16 ms phát xong), **Resource** (radio của mỗi node, dung lượng 1, hàng đợi FIFO).
- 💡 Vì sao radio là `Resource(capacity=1)`: một node chỉ phát được một gói tin tại một thời điểm. Khi nhiều gói tin dồn về node gần sink, chúng phải **xếp hàng**. Đây chính là nguồn gốc của độ trễ tăng ở điểm nóng.
- **Ví dụ thời gian**: gói tin 4000 bit ở 250 kbit/s cần 16 ms mỗi hop. Đi 4 hop khi radio rảnh mất 64 ms (đây cũng là một kiểm thử).

### 4.5. Vòng đời một gói tin 🔍
- 📊 **Lưu đồ** (theo hàm `forward` trong [src/run.py](src/run.py)):

  ```mermaid
  flowchart TD
      G(["Đầu vòng: mỗi cảm biến còn sống<br/>tạo 1 gói tin 4000 bit"]) --> Q["Xin radio của node hiện tại<br/>(xếp hàng FIFO)"]
      Q --> CUT{Đã tới cutoff<br/>hoặc FND?}
      CUT -- Có --> PEND([Gói tin tính là 'đang chờ'])
      CUT -- Không --> AL{Node còn sống?}
      AL -- Không --> DD([Rơi: dead])
      AL -- Có --> DIS{Giao thức cần<br/>tìm tuyến? AODV}
      DIS -- Có --> WAIT["Giải phóng radio, chờ RREQ/RREP"] --> Q
      DIS -- Không --> NH["Chọn hop kế tiếp<br/>(ngay lúc sẵn sàng phát)"]
      NH --> NONE{Có hop kế tiếp?}
      NONE -- Không --> DR(["Rơi: hole / no_route"])
      NONE -- Có --> AIR["Phát trong k/bitrate = 16 ms"]
      AIR --> EN["Trừ E_TX bên phát, E_RX bên thu<br/>(bộ đếm 'data')"]
      EN --> TTL["TTL−1, ghi vào path và visited"]
      TTL --> OUT{Node nhận là?}
      OUT -- Sink --> OK([Phân phát thành công, ghi độ trễ])
      OUT -- Đã chết --> DD
      OUT -- TTL = 0 --> TT([Rơi: ttl])
      OUT -- Cảm biến sống --> Q
  ```

- 💡 Điểm tinh tế: hop kế tiếp được chọn **lúc node sẵn sàng phát**, không phải lúc gói tin vào hàng. Như vậy giao thức luôn dùng trạng thái mới nhất, chẳng hạn khi có node vừa chết trong lúc gói tin đang chờ.

### 4.6. Ghi nhận năng lượng 🔍
- 📊 **Lưu đồ hàm trừ năng lượng chung** `_spend` ([src/network.py](src/network.py)): Có phải sink hoặc node đã chết? → bỏ qua. Ngược lại trừ `min(pin, chi phí)`, ghi vào bộ đếm `data` hoặc `ctrl`. Nếu pin ≤ 0 → đánh dấu chết, ghi thời điểm, báo cho giao thức.
- 💡 **Vì sao tập trung một chỗ**: mọi phép phát, thu, broadcast của cả dữ liệu lẫn điều khiển đều đi qua một hàm. Nhờ đó có thể kiểm tra **định luật bảo toàn**: $\sum (E_0 - E_{res}) = \text{bộ đếm data} + \text{bộ đếm ctrl}$, sai số < $10^{-9}$ J. Thực đo sai số lớn nhất là $8{,}72\times10^{-11}$ J.
- Bảng quy tắc tính phí: unicast dữ liệu, unicast RREP, broadcast RREQ/HELLO, gói tin tới sink.

### 4.7. Thứ tự sự kiện cùng thời điểm (✂️ ý chính trong bài, chi tiết đưa vào phụ lục)
- Vấn đề: lúc t = 230,064 s có thể vừa có gói tin phát xong, vừa có node chết, vừa bắt đầu vòng mới. Thứ tự xử lý ảnh hưởng tới kết quả.
- Quy tắc (theo [src/timing.py](src/timing.py)): **(1)** hoàn tất các phép phát, **(2)** ghi nhận kết quả gói tin (phân phát, rơi), **(3)** bắt đầu công việc mới.
- Thời gian lưu bằng phân số (`Fraction`) để tránh sai số dấu phẩy động làm đảo thứ tự hai sự kiện gần nhau.

### 4.8. Sinh topology và tính tái lập
- Rải N node đều trên 100 × 100 m, nối cạnh nếu d ≤ R. Kiểm tra liên thông; nếu không liên thông thì sinh lại, tối đa 100 lần.
- 📊 Sơ đồ tách seed. Đã vẽ: [seed_streams.png](figures/report/seed_streams.png).

  ```mermaid
  flowchart LR
      SEED["seed (vd: 100)"] --> SS["SeedSequence(seed).spawn(2)"]
      SS --> T1["Luồng 0: vị trí node<br/>(topology)"]
      SS --> T2["Luồng 1: để dành cho lưu lượng<br/>và giao thức (chưa dùng)"]
      T1 --> SAME["Cùng seed ⇒ cùng topology<br/>cho cả 4 giao thức"]
  ```

- 💡 Vì sao phải tách luồng: nếu dùng chung, một giao thức tiêu thụ thêm số ngẫu nhiên sẽ làm topology của các giao thức khác đi, và phép so sánh mất công bằng.
- ⚠️ Nói đúng hiện trạng: luồng 1 mới chỉ được tạo sẵn, chưa có chỗ nào trong code dùng tới, vì lưu lượng và cả bốn giao thức đều tất định. Đừng viết rằng lưu lượng trong thí nghiệm là ngẫu nhiên.
- 📊 Hình topology mẫu: [topology_seed7.png](figures/report/topology_seed7.png).
- Số node kề kỳ vọng xấp xỉ $\pi R^2 N / A^2$: khoảng 9,8 / 19,6 / 39,3 với N = 50 / 100 / 200. Số đo thực tế trên 100 topology thấp hơn, khoảng 7,6 / 15,5 / 31,1, vì node ở rìa mất một phần vùng phủ ([SPRINT_REVIEW.md](SPRINT_REVIEW.md#sprint-verdicts)).

### 4.9. Kiểm chứng bộ mô phỏng 🔍 (trả lời câu hỏi "có tin được không?")
Bảng kiểm thử: tên test, kỳ vọng tính tay, kết quả.
- Radio: 236 µJ ở 30 m; hai nhánh công thức bằng nhau tại $d_0$; $E_{TX}$ tăng đơn điệu.
- Hai node, một gói tin: năng lượng = $E_{TX}+E_{RX}$; gửi tới sink chỉ tốn $E_{TX}$.
- Chuỗi thẳng: đi đúng thứ tự, trễ 64 ms cho 4 hop.
- Bảo toàn năng lượng; không có vòng lặp; PDR = 1 khi pin vô hạn.
- Tái lập: cùng seed cho CSV giống từng byte.
- Tổng cộng **181 test đạt**. Chạy lại toàn bộ cho 2.430 dòng khớp bản công bố.

> **Điều cần nhớ chương 4:** bộ mô phỏng mô hình hóa đúng những gì đề bài yêu cầu (năng lượng phát/thu, chết do cạn pin, xếp hàng) và bỏ qua MAC thực. Độ tin cậy đến từ phép tính tay, định luật bảo toàn và tính tái lập.

---

## Chương 5. Thiết kế thí nghiệm (3–4 trang)

> **Chương này trả lời:** đo những gì, bao nhiêu lần, và làm sao để phép so sánh công bằng?

### 5.1. Kịch bản
- Bảng 7 kịch bản: mặc định cùng 6 biến thể đổi một yếu tố (N = 50/200, sink ngoài (110, 50), T = 1/10 s, E0 = 2 J).
- 💡 Vì sao **đổi từng yếu tố** thay vì tổ hợp đầy đủ: tổ hợp đầy đủ cần 4.320 lượt, còn thiết kế này cần 840. Cái giá là không đo được tương tác giữa các yếu tố (nêu ở chương 7).

### 5.2. Tinh chỉnh tham số trước khi đo (✂️)
- Sprint 6 dùng 5 seed (0–4) để chọn α = 0,25, θ = 0,2, PENALTY = 0,2, H = 5, TTL = 20. Sau đó **chốt code (code freeze)**.
- 💡 Vì sao dùng seed khác (100–129) cho đợt đo chính: tránh "học thuộc" bộ seed dùng để chỉnh tham số.

### 5.3. Hai cửa sổ đo 🔍 (chỗ dễ gây thắc mắc nhất)
- Vấn đề: giao thức A chết ở 400 s, giao thức B chết ở 1100 s. So sánh PDR thế nào cho công bằng?
- 📊 **Hình dòng thời gian**. Đã vẽ với số thật của seed 100: [windows.png](figures/report/windows.png). Nháp dưới đây dùng số trung bình, chỉ để hiểu ý:

  ```text
  Lượt 1 – tuổi thọ (mỗi giao thức chạy tới FND riêng)
    SH    |=========|                          FND = 352 s
    MTE   |============|                       FND = 457 s
    AODV  |==========|                         FND = 399 s
    GEAR  |==============================|     FND = 1127 s

  Lượt 2 – cửa sổ chung (dựng lại cùng mạng, dừng ở FND sớm nhất)
    cả 4  |=========|  ← cutoff = min(FND)  → đo PDR, trễ, năng lượng/gói tin
  ```

- 💡 Bản chất: **FND** lấy từ lượt 1 vì đo "sống được bao lâu". **PDR, trễ, năng lượng** lấy từ lượt 2 vì đo "phục vụ tốt thế nào trong cùng một khoảng thời gian". Nếu đo mỗi giao thức tới FND riêng thì khoảng thời gian khác nhau, và PDR bị méo: lượt càng dài, số gói tin dở dang ở cuối càng nhỏ so với tổng. Vì thế PDR tính đến FND riêng của GEAR là 99,81%, cao hơn cả MTE (99,50%), dù ở cửa sổ chung GEAR thấp hơn.
- ⚠️ **Cửa sổ chung cũng có điểm mù.** Nó dừng ở FND sớm nhất (trung bình 331 s), khi GEAR mới đi được khoảng 30% tuổi thọ và pin còn đầy. Chi phí mỗi gói tin của GEAR tăng dần sau đó. Vì vậy chương 6 cần thêm bảng thứ ba đo đến FND riêng.
- Gói tin đang chờ lúc dừng vẫn tính vào mẫu số PDR. Vì vậy, dù kênh lý tưởng, PDR vẫn nhỏ hơn 1.

### 5.4. Thống kê theo cặp 🔍 (trực giác, không cần công thức nặng)
- 💡 **Vì sao so sánh theo cặp**: có topology "dễ" (FND của mọi giao thức đều cao) và topology "khó". Lấy hiệu GEAR − giao thức cơ sở **trên cùng seed** sẽ triệt tiêu độ khó của topology, chỉ giữ lại tác động của giao thức. Có thể so sánh với việc đo cân nặng trước/sau ăn kiêng trên cùng một người.
- 30 seed là 30 đơn vị độc lập. CI 95% tính bằng t với 29 bậc tự do.
- **Tinh chỉnh Holm** cho 21 phép so sánh (3 giao thức cơ sở × 7 kịch bản). 💡 Làm càng nhiều phép thử thì càng dễ gặp kết quả "có ý nghĩa" do ngẫu nhiên, Holm siết ngưỡng để bù lại.
- Wilcoxon là kiểm tra phụ khi phân phối hiệu lệch mạnh (|độ lệch| > 1).
- 📊 [statistics.png](figures/report/statistics.png): CSV đo → ghép cặp theo seed → hiệu số → t-test, CI → Holm → bảng.

### 5.5. Khảo sát α
- 11 mức từ 0 đến 1, bước 0,1, trên mạng mặc định.
- Quy tắc chọn **đặt trước**: PDR ≥ PDR của giao thức cơ sở tốt nhất − 1 điểm %; trong các mức đạt, chọn FND cao nhất; nếu hòa thì chọn PDR cao hơn, rồi α nhỏ hơn.

### 5.6. Quy mô và tài nguyên (✂️)
Bảng số lượt chạy: 1.170 lượt tuổi thọ và 1.260 lượt cửa sổ chung, tổng 2.430 phép đo từ 2.340 lượt mô phỏng riêng biệt (90 cửa sổ của giao thức cơ sở được dùng lại). Chạy song song 10 tiến trình, có checkpoint để chạy tiếp khi bị ngắt, mất khoảng 28 phút.

---

## Chương 6. Kết quả và thảo luận (7–9 trang)

> **Chương này trả lời:** câu hỏi nghiên cứu ở chương 1, kèm giải thích cơ chế cho mỗi quan sát.

Mỗi mục trình bày theo khuôn: **Bảng hoặc hình → Quan sát → Cơ chế → Hệ quả.**

### 6.1. Mạng mặc định
- Bảng 4 giao thức: FND riêng (s và vòng), PDR, độ trễ, số hop, năng lượng mỗi gói tin, kèm CI 95%. Dựng từ `summary.csv` (lọc `family=main`, `scenario=default`; FND lấy `run_kind=lifetime`, các chỉ số khác lấy `common_window`). Nên tách thành hai bảng nhỏ ("sống bao lâu" và "phục vụ thế nào") để khớp với hai cửa sổ đo ở 5.3.
- Quan sát: GEAR 1127 s so với MTE 457 s; 30/30 seed thắng; PDR chênh −0,165 điểm %.
- 💡 **Cơ chế** (quan trọng nhất của báo cáo). Nên trình bày bằng bảng dưới, dựng từ `residual_energy.csv` (cửa sổ chung, trung bình 30 seed). "Vòng sink" là các node trong bán kính 25 m quanh sink, khoảng 20 node:

  | | Shortest-hop | MTE | AODV | GEAR |
  |---|---:|---:|---:|---:|
  | Năng lượng trung bình mỗi node trong vòng sink (J) | 0,128 | 0,127 | 0,159 | 0,126 |
  | Năng lượng của node bận nhất (J) | 0,475 | 0,371 | 0,425 | **0,196** |
  | Node bận nhất / trung bình trong vòng sink | 3,9 | 3,0 | 2,7 | **1,6** |
  | Chỉ số công bằng Jain toàn mạng | 0,236 | 0,333 | 0,528 | 0,600 |

  📊 [sink_ring.png](figures/report/sink_ring.png)

  - Dòng đầu gần như bằng nhau giữa Shortest-hop, MTE và GEAR: **tải của vòng sink do cấu trúc quyết định, giao thức không giảm được**. Dòng hai khác hẳn: GEAR chia lại phần tải đó. Đây là bằng chứng trực tiếp cho hai nguồn mất cân bằng ở 1.2.
  - GEAR đi 2,49 hop so với 2,21 của MTE nên tổng năng lượng cao hơn (5,50 so với 4,68 J), nhưng node bận nhất lại nhẹ tải hơn. Tuổi thọ do node yếu nhất quyết định, đúng như 2.4.
  - Ý mở rộng (tùy chọn): nếu vòng sink được chia đều tuyệt đối và giữ nguyên tốc độ tiêu năng lượng, FND chỉ lên tới khoảng 1.340 s. GEAR đạt khoảng 84% mức này, MTE 35%, Shortest-hop 27%. Đây là ước lượng ngoại suy, cần ghi rõ giả định.
- 💡 **Vì sao chậm hơn?** Mỗi hop mất đúng 16 ms, nên tách được độ trễ thành thời gian phát và thời gian chờ:

  | | Shortest-hop | MTE | AODV | GEAR |
  |---|---:|---:|---:|---:|
  | Độ trễ (ms) | 98,3 | 73,3 | 77,2 | 96,8 |
  | Thời gian phát = số hop × 16 ms | 35,3 | 35,3 | 35,3 | 39,8 |
  | Còn lại: xếp hàng (với AODV gồm cả tìm tuyến) | 63,0 | 38,0 | 41,8 | 57,0 |

  Trong 23,5 ms GEAR chậm hơn MTE, chỉ 4,5 ms do đi thêm hop, còn 19 ms do xếp hàng.
- 💡 **Vì sao PDR dưới 100% trên kênh lý tưởng?** Ở kịch bản mặc định, GEAR **không rơi gói tin nào**. Toàn bộ 0,87% thiếu hụt là gói tin còn dở dang lúc dừng. Chênh lệch 0,165 điểm % so với MTE vì vậy phản ánh độ trễ, không phải mất gói tin. Khi cửa sổ dài hơn (pin 2 J), chênh lệch co lại còn 0,052 điểm %.
- ⚠️ **Bảng thứ ba: chi phí tính đến FND riêng** (`run_kind=lifetime`). Đây là phần dễ bị hỏi nhất khi bảo vệ:

  | Đến FND riêng | Shortest-hop | MTE | AODV | GEAR |
  |---|---:|---:|---:|---:|
  | Số gói tin được phân phát | 6.993 | 9.103 | 7.926 | **22.501** |
  | Phần pin toàn mạng đã dùng (%) | 10,0 | 13,0 | 17,3 | **57,6** |
  | Số hop trung bình | 2,21 | 2,21 | 2,21 | 3,65 |
  | Năng lượng/gói tin được phân phát (mJ) | 0,720 | 0,717 | 1,108 | 1,320 |
  | Độ trễ (ms) | 98,3 | 73,3 | 77,1 | 147,3 |

  📊 Ba hình riêng: [life_hops.png](figures/report/life_hops.png) - [life_energy.png](figures/report/life_energy.png) - [life_delay.png](figures/report/life_delay.png)

  - Quan sát: ba giao thức cơ sở gần như không đổi so với cửa sổ chung, còn GEAR từ 2,49 lên 3,65 hop.
  - Cơ chế (giải thích hợp lý, chưa kiểm chứng riêng): khi pin giữa các node chênh nhau nhiều hơn, hạng tử pin lấn át hạng tử khoảng cách, nên GEAR chấp nhận đường dài hơn.
  - Hệ quả: GEAR dùng được phần pin mà các giao thức khác bỏ phí, nhưng trả giá gần gấp đôi cho mỗi gói tin so với MTE khi tính trên cả đời mạng. Không được chỉ nêu mức +0,13 mJ và +23,5 ms mà không nói đó là giai đoạn đầu.

### 6.2. Bảy kịch bản và mức độ chắc chắn
- Bảng 7 dòng với Δ FND, CI, thắng/hòa/thua, p Holm.
- 📊 [paired_fnd.png](figures/report/paired_fnd.png).
- Nên thêm cột **tỷ lệ FND** so với giao thức cơ sở mạnh nhất, dễ so sánh giữa các kịch bản hơn hiệu số tính bằng giây:

  | Mặc định | 50 node | 200 node | Sink ngoài | T = 1 s | T = 10 s | Pin 2 J |
  |---:|---:|---:|---:|---:|---:|---:|
  | 2,46 | 1,57 | 2,82 | 1,33 | 2,48 | 2,46 | 2,56 |

- **Những lần GEAR thua** (trên tổng số 630 cặp so sánh):

  | Kịch bản | Seed | FND của GEAR (s) | Thua giao thức nào |
  |---|---:|---:|---|
  | 50 node | 100 | 440,2 | Shortest-hop (515,0) |
  | 50 node | 101 | 415,2 | Cả ba (425,1 / 425,1 / 575,1) |
  | 50 node | 122 | 420,1 | MTE (500,1), AODV (510,0) |
  | Sink ngoài | 118 | 116,0 | Shortest-hop (120,5) |

- 💡 **Nguyên nhân ở mạng 50 node: nút thắt bắt buộc**. Với mỗi mạng, đếm số nguồn mà mọi đường "luôn tiến gần sink hơn" đều phải qua cùng một node.
  - Seed 101: 14 nguồn bị buộc qua node 26, và node 26 chết đầu tiên ở cả bốn giao thức. Seed 100: 11 nguồn qua node 30. Seed 122: 8 nguồn qua node 16. Ở cả ba seed, node đó chính là node chết đầu tiên với GEAR.
  - Trên 30 mạng 50 node, số nguồn bị buộc càng lớn thì FND của GEAR càng ngắn (tương quan hạng Spearman −0,67). Trung bình con số này là 4,1 ở mạng 50 node, 0,27 ở 100 node và 0 ở 200 node.
  - Bỏ các node này đi thì mạng vẫn liên thông. Nút thắt đến từ quy tắc chỉ tiến gần sink hơn của GEAR (3.5.3), không phải do mạng bị đứt. Tương quan không chứng minh nhân quả, nên viết ở mức "phù hợp với cách giải thích này".
  - 📊 [bottleneck_seed101.png](figures/report/bottleneck_seed101.png) - [bottleneck_trend.png](figures/report/bottleneck_trend.png)

### 6.3. Ảnh hưởng của từng yếu tố
FND trung bình (s), dùng làm bảng tổng cho cả mục:

| Kịch bản | Shortest-hop | MTE | AODV | GEAR |
|---|---:|---:|---:|---:|
| Mặc định | 351,9 | 457,4 | 399,3 | 1127,3 |
| 50 node | 455,7 | 543,7 | 560,1 | 881,1 |
| 200 node | 229,1 | 344,1 | 241,4 | 971,4 |
| Sink ngoài | 110,3 | 139,3 | 177,4 | 235,1 |
| T = 1 s | 70,5 | 91,5 | 82,3 | 226,8 |
| T = 10 s | 703,8 | 914,7 | 768,8 | 2254,3 |
| Pin 2 J | 1400,1 | 1821,9 | 1614,4 | 4671,1 |

Mỗi yếu tố viết một tiểu mục ngắn, kèm một hình và một câu giải thích cơ chế:
- **Mật độ N** ([fnd_nodes.png](figures/report/fnd_nodes.png) - [energy_nodes.png](figures/report/energy_nodes.png)): khi N tăng, FND của cả ba giao thức cơ sở giảm đều vì nhiều gói tin hơn dồn về sink. Riêng GEAR cao nhất ở 100 node (881 / 1127 / 971 s). Cách giải thích: mạng thưa có nút thắt bắt buộc (6.2), mạng dày có đủ đường thay thế nhưng tổng tải lớn hơn. Ở 50 node, GEAR còn tốn năng lượng mỗi gói tin nhiều nhất trong bốn giao thức (1,043 mJ, AODV 0,887 mJ).
- **Vị trí sink** ([fnd_sink.png](figures/report/fnd_sink.png) - [delay_sink.png](figures/report/delay_sink.png) - [pdr_sink.png](figures/report/pdr_sink.png)) 🔍: số hop tăng từ 2,49 lên 4,38. Sink nằm ở mép nên chỉ có "nửa vòng" node sát sink, ít đường vào hơn và GEAR khó cân bằng tải. Đây là kịch bản đánh đổi rõ nhất. So với AODV, PDR thấp hơn 1,12 điểm % và độ trễ cao hơn 221 ms (478,7 so với 257,7 ms, CI 95% 187,9–254,1), bù lại tốn ít năng lượng hơn 0,59 mJ mỗi gói tin. Phần lớn chênh lệch PDR (khoảng 1,10 điểm %) là gói tin dở dang: cửa sổ chung chỉ dài khoảng 21 vòng nên vòng cuối chiếm tỷ trọng lớn. Cả 30 lượt GEAR chỉ rơi 10 gói tin, đều ở seed 108.
- **Chu kỳ T** ([fnd_interval.png](figures/report/fnd_interval.png)): tính theo **vòng**, FND gần như không đổi (226,8 / 225,5 / 225,4). 💡 Năng lượng mỗi vòng không phụ thuộc T vì không tính năng lượng rỗi. Đổi T chỉ kéo giãn thời gian thực, đúng như mô hình dự đoán. Độ trễ của Shortest-hop, MTE và GEAR cũng gần như không đổi, vì mọi node gửi cùng lúc ở đầu vòng và độ trễ trung bình (dưới 0,1 s) rất nhỏ so với T = 1 s. AODV là ngoại lệ: thời hạn tuyến tính bằng **giây**, nên T lớn thì phải tìm tuyến lại nhiều hơn tính trên mỗi gói tin (0,971 / 1,119 / 1,377 mJ với T = 1 / 5 / 10 s). Nên nói thẳng rằng dải T này chưa tạo ra nghẽn kéo dài.
- **Pin E0** ([fnd_battery.png](figures/report/fnd_battery.png)): pin gấp 4 lần cho FND gấp 4,14 lần với GEAR, so với 3,98 (Shortest-hop), 3,98 (MTE) và 4,04 (AODV). Gần tuyến tính như kỳ vọng.
- **Mất kết nối do cạn pin** (trả lời trực tiếp yêu cầu đề bài): mô tả cơ chế đã cài đặt, nêu kết quả 30/30 mạng vẫn liên thông sau khi node đầu tiên chết (2.4), rồi nói rõ diễn biến sau FND nằm ngoài phạm vi đo.

### 6.4. Năng lượng, cân bằng tải và bản đồ pin
- Bảng năng lượng dữ liệu/điều khiển, Jain, độ lệch chuẩn pin, dựng từ `summary.csv` (cửa sổ chung, kịch bản mặc định).
- ⚠️ Không viết "Jain cao hơn nên sống lâu hơn" như một quy luật. AODV có Jain cao hơn GEAR ở ba kịch bản: 200 node (0,735 so với 0,515), sink ngoài (0,473 so với 0,339) và T = 10 s (0,616 so với 0,599), nhưng FND đều ngắn hơn. Flooding bắt mọi node cùng tốn năng lượng nên tải trông đều hơn. Năng lượng của node bận nhất (6.1) giải thích tốt hơn.
- 📊 [residual_map.png](figures/report/residual_map.png): bốn giao thức đặt cạnh nhau để so sánh, mỗi ô ghi sẵn giá trị. Chỉ cho người đọc hai chỗ: ô chứa sink (GEAR 0,35 J, Shortest-hop 0,49 J) và bốn ô quanh nó. GEAR dùng cả node sát sink, còn Shortest-hop gần như bỏ không các node này. Thang màu bắt đầu từ 0,3 J.
- 📊 [jain.png](figures/report/jain.png).

### 6.5. Chi phí điều khiển của AODV
- AODV dùng 2,626 J cho điều khiển, khoảng 36% tổng năng lượng.
- 💡 Cơ chế: mỗi đợt tìm tuyến của 100 nguồn tốn 100 × khoảng 16 mJ ≈ 1,6 J. Trên 9 seed dừng trước khi tuyến hết hạn, riêng đợt đầu đã chiếm trung bình 29% năng lượng. Trên 21 seed có đợt thứ hai, tỷ lệ là 38%. Vậy tuyến hết hạn chỉ làm chi phí **nặng thêm**, không phải nguyên nhân duy nhất. Nối lại với 3.4.
- Bảng chi phí điều khiển theo kịch bản (tổng điều khiển / tổng năng lượng, gộp 30 seed):

  | | Mặc định | 50 node | 200 node | Sink ngoài | T = 1 s | T = 10 s | Pin 2 J |
  |---|---:|---:|---:|---:|---:|---:|---:|
  | Tỷ lệ điều khiển (%) | 35,8 | 10,6 | **68,3** | 35,5 | 25,0 | 47,4 | 29,0 |
  | Số lần tìm tuyến mỗi nguồn | 1,7 | 1,9 | 1,0 | 1,0 | 1,0 | 2,7 | 4,9 |

  Điểm đáng thảo luận nhất: ở 200 node, mỗi nguồn chỉ tìm tuyến **một lần** mà điều khiển vẫn chiếm 68%. Nguyên nhân là mật độ (khoảng N³, xem 3.4), không phải thời hạn tuyến.
- 📊 [control_share.png](figures/report/control_share.png)
- HELLO của GEAR chỉ tốn 0,068 J (1,2% năng lượng của GEAR ở kịch bản mặc định), vì mỗi HELLO chỉ phát một hop, không được chuyển tiếp.
- Phân biệt hai mẫu số: 6–7% **pin ban đầu** (ước lượng trong plan) và 36% **năng lượng đã tiêu**.

### 6.6. Độ nhạy theo α và vai trò của ngưỡng pin θ 🔍
- Bảng 11 mức (nên đưa vào phụ lục) và 📊 [alpha_fnd.png](figures/report/alpha_fnd.png) - [alpha_delay.png](figures/report/alpha_delay.png).
- 💡 Đọc đường cong: α nhỏ thì ưu tiên pin nên đi vòng nhiều, FND cao, trễ cao (207,6 ms ở α = 0). α lớn thì gần tham lam theo khoảng cách nên trễ thấp, FND thấp. Khu vực α ≈ 0,1–0,3 là vùng tối ưu cho FND, nhưng α từ 0,3 đến 0,5 có độ trễ thấp hơn rõ rệt (88–75 ms so với 143 ms ở α = 0,1).
- Quy tắc chọn ra α = 0,1. Mức 0,25 của so sánh chính đã được chốt **trước** đợt đo. Viết chính xác về độ chắc chắn: α = 0,1 và 0,2 chưa phân biệt được (hiệu theo cặp 11,0 s, CI 95% −6,6 đến 28,6), nhưng α = 0,1 hơn 0,3 (32,5 s, CI 10,3 đến 54,6). Các CI này tính theo cặp từ `measurements.csv`, chưa tinh chỉnh cho đa kiểm định. Không suy ra từ việc các dải CI trong `alpha_fnd.png` chồng lên nhau, vì các dải đó không tính theo cặp.
- ⚠️ **Điều đường cong α không tự nói ra:** ở α = 1, hàm chi phí không xét pin, vậy mà FND vẫn là 915,5 s, gấp đôi MTE. Phép đo tắt từng cơ chế (ablation) trên cùng 30 seed trả lời vì sao:

  | FND trung bình (s) | θ = 0 (tắt ngưỡng) | θ = 0,2 (bật ngưỡng) |
  |---|---:|---:|
  | α = 1 (chi phí không xét pin) | **421,3** | 915,5 |
  | α = 0,25 (chi phí có xét pin) | 1091,1 | 1127,3 |

  📊 [ablation.png](figures/report/ablation.png)

  - Tắt cả hai cơ chế, GEAR chỉ còn 421 s, không khác MTE rõ rệt (−36,1 s, CI 95% −84,9 đến 12,7). **Chỉ dùng vị trí thì không kéo dài tuổi thọ hơn MTE.**
  - Bật một trong hai là đủ để FND tăng hơn gấp đôi. Khi đã có hạng tử pin (α = 0,25), ngưỡng θ chỉ thêm 36,3 s (CI 11,6 đến 60,9).
  - Đây là bằng chứng mạnh nhất cho luận điểm của báo cáo, vì nó cô lập được tác động của việc xét pin khỏi tác động của định tuyến địa lý.
  - Dữ liệu: [ablation.csv](results/report/ablation.csv), seed 100–129, chạy đến FND riêng.

### 6.7. Đối chiếu giả thuyết
Bảng H1–H4 với các cột: giả thuyết, kết quả, **ủng hộ / bác bỏ / ủng hộ một phần**, bằng chứng.
- H1 ủng hộ, kèm một lưu ý: mức tốt nhất nằm ở α thấp (0,1), không phải ở giữa dải.
- H2 ủng hộ ở mạng mặc định, ngoại lệ là sink ngoài. Chênh lệch chủ yếu đến từ gói tin dở dang, không phải gói tin rơi.
- H3 ủng hộ một phần. Trong cửa sổ chung, GEAR chậm hơn MTE 23,5 ms và chưa khác Shortest-hop rõ rệt (−1,5 ms, CI 95% −9,4 đến 6,4). Tính đến FND riêng thì độ trễ gấp đôi MTE, nên không còn là "một chút" như giả thuyết.
- H4 **bị bác bỏ**: 10,6–68,3% tùy kịch bản, và đã lớn ngay từ trước khi có node chết.
- Nên nhấn mạnh rằng bác bỏ giả thuyết cũng là một kết quả có giá trị.

> **Điều cần nhớ chương 6:** (1) GEAR không giảm tải của vòng sink mà chia lại tải đó, nên FND dài gấp 1,33–2,82 lần giao thức cơ sở mạnh nhất. (2) Ở mạng mặc định, lợi ích đến từ việc xét pin, không đến từ việc biết vị trí. (3) Cái giá trên mỗi gói tin nhỏ lúc đầu nhưng tăng dần theo thời gian. (4) Lợi thế nhỏ nhất khi sink ở mép hoặc mạng thưa có nút thắt bắt buộc.

---

## Chương 7. Hạn chế và hướng phát triển (1,5–2 trang)

Nhóm theo ba loại:
1. **Mô hình**: kênh lý tưởng (không va chạm, không overhearing, không truyền lại, không năng lượng rỗi); mạng tĩnh; sink vô hạn; tham số LEACH có thể khác phần cứng thật; hai giao thức cơ sở tĩnh được tính tuyến miễn phí; AODV rút gọn; mọi node gửi cùng lúc ở đầu vòng, nên độ trễ phản ánh hàng đợi của một đợt gửi dồn, có thể khác khi các node gửi lệch pha.
2. **Giao thức GEAR**: chi phí học h = ∞ là vĩnh viễn. 📊 Ví dụ seed 108 ([dead_end_seed108.png](figures/report/dead_end_seed108.png)): node 30 bị đánh dấu ngõ cụt dù vẫn còn đường 30 → 14 → 43 → 87 → 12 → sink. Hạn chế thứ hai: GEAR không đi vòng khi còn node kề gần sink hơn, nên vẫn vắt kiệt node ở nút thắt bắt buộc (6.2).
3. **Thí nghiệm**: dừng ở FND nên không biết diễn biến sau đó (HND không quan sát được lần nào, chưa đo thời điểm mạng phân mảnh dù đề bài có nhắc tới mất kết nối); cửa sổ chung chỉ phản ánh giai đoạn đầu nên đánh giá thấp chi phí của GEAR; thiết kế đổi từng yếu tố bỏ qua tương tác; chọn α trên cùng seed vẽ đường cong gây thiên lệch chọn mẫu, nên cần xác nhận lại trên seed mới.

**Hướng phát triển:** so sánh với GPSR và LEACH multi-hop, thêm MAC có va chạm, đo sau FND, cho chi phí học suy giảm theo thời gian, cho phép đi vòng sớm khi mọi node kề gần sink hơn đều yếu pin (có chặn số hop để tránh rơi do TTL), khởi tạo tuyến AODV bằng một lần flood từ sink, tinh chỉnh tham số bằng số đo phần cứng.

---

## Chương 8. Kết luận (½ trang)
- Trả lời trực tiếp câu hỏi nghiên cứu bằng 3–4 câu và các con số chính.
- Nêu rõ nguồn gốc lợi ích (xét pin, không phải vị trí) và cái giá theo hai mốc: cửa sổ chung và FND riêng.
- Khuyến nghị sử dụng một câu: chọn GEAR khi cần mọi node cùng sống lâu, chọn MTE khi ưu tiên độ trễ hoặc năng lượng mỗi gói tin.
- Một câu về giới hạn phạm vi kết luận.

---

## Tài liệu tham khảo
Ba nguồn đã kiểm chứng ([plan.md §14](plan.md#14-references)): Heinzelman và cộng sự 2002 (LEACH), Yu–Govindan–Estrin 2001 (GEAR), RFC 3561 (AODV). Chỉ thêm nguồn khác sau khi đã tự kiểm tra.

---

## Phụ lục
- **A. Bảng tham số đầy đủ** từ [configs/base.yaml](configs/base.yaml).
- **B. Các phép tính tay**: $E_{TX}$ ở 30 m, chi phí RREQ/HELLO, khoảng cách hop tối ưu $d_0$, số node kề kỳ vọng.
- **C. Mã giả đầy đủ** của bốn giao thức.
- **D. Chi tiết thứ tự sự kiện** và lý do dùng `Fraction`.
- **E. Kết quả tinh chỉnh Sprint 6** (các bảng trong [plan.md §S6](plan.md#s6-d11-12-hello-trial-runs-tune-and-freeze)).
- **F. Hướng dẫn tái lập**: `make -j2 reproduce`, cấu trúc thư mục kết quả.
- **G. Bảng thuật ngữ Việt–Anh** cho các thuật ngữ không viết tắt (các từ viết tắt đã có trong danh mục ở đầu báo cáo): sink, hop, next hop, convergecast, energy hole, learned cost, control overhead, seed.

---

## B.1. Danh sách hình và sơ đồ cần chuẩn bị

| # | Hình / sơ đồ | Chương | Trạng thái |
|---|---|---|---|
| 1 | Minh họa hố năng lượng (vòng đồng tâm) | 1.2 | Có: [energy_hole.png](figures/report/energy_hole.png) - [relay_load_seed7.png](figures/report/relay_load_seed7.png) |
| 2 | Sơ đồ khối mô hình radio | 2.2 | Có: [radio_model.png](figures/report/radio_model.png) |
| 3 | Năng lượng theo số hop (D = 100 m) | 2.3 | Có: [hop_energy.png](figures/report/hop_energy.png) |
| 4 | Lớp BFS của shortest-hop | 3.2 | Cần vẽ |
| 5 | Sơ đồ tuần tự RREQ/RREP | 3.4 | Nháp Mermaid ở trên |
| 6 | Lưu đồ chọn hop kế tiếp của GEAR | 3.5.3 | Nháp Mermaid ở trên |
| 7 | Ví dụ số 3 node kề (hình kèm bảng) | 3.5.2 | Cần vẽ |
| 8 | Dòng thời gian HELLO (ước lượng cũ) | 3.5.4 | Cần vẽ |
| 9 | Sơ đồ khối kiến trúc phần mềm | 4.3 | Có: [architecture.png](figures/report/architecture.png) |
| 10 | Lưu đồ vòng đời gói tin | 4.5 | Nháp Mermaid ở trên |
| 11 | Lưu đồ trừ năng lượng `_spend` | 4.6 | Cần vẽ |
| 12 | Sơ đồ tách seed | 4.8 | Có: [seed_streams.png](figures/report/seed_streams.png) |
| 13 | Topology mẫu | 4.8 | Có: [topology_seed7.png](figures/report/topology_seed7.png) |
| 14 | Hai cửa sổ đo | 5.3 | Có: [windows.png](figures/report/windows.png) |
| 15 | Quy trình thống kê | 5.4 | Có: [statistics.png](figures/report/statistics.png) |
| 16–24 | 9 hình kết quả Sprint 7 | 6 | Có: [figures/sprint7/](figures/sprint7/), chỉ để tra cứu. Thân bài dùng các hình đơn, gồm [paired_fnd.png](figures/report/paired_fnd.png) |
| 25 | Sơ đồ các điểm gọi (hook) giữa bộ mô phỏng và giao thức | 3.1 | Cần vẽ |
| 26 | Lưu đồ xử lý tại nguồn của AODV | 3.4 | Cần vẽ |
| 27 | Minh họa "túi cụt" | 3.5.5 | Cần vẽ |
| 28 | Ví dụ seed 108: node 30 bị đánh dấu ngõ cụt | 7 | Có: [dead_end_seed108.png](figures/report/dead_end_seed108.png) |
| 29 | Năng lượng vòng sink: trung bình và node bận nhất, 4 giao thức | 6.1 | Có: [sink_ring.png](figures/report/sink_ring.png) |
| 30 | Cửa sổ chung so với FND riêng: số hop, mJ, ms mỗi gói tin | 6.1 | Có: [life_hops.png](figures/report/life_hops.png) - [life_energy.png](figures/report/life_energy.png) - [life_delay.png](figures/report/life_delay.png) |
| 31 | Ablation α và θ (bảng 2 × 2 hoặc biểu đồ cột) | 6.6 | Có: [ablation.png](figures/report/ablation.png) |
| 32 | Nút thắt bắt buộc ở seed 101, 50 node (tô node 26 và 14 nguồn) | 6.2 | Có: [bottleneck_seed101.png](figures/report/bottleneck_seed101.png) - [bottleneck_trend.png](figures/report/bottleneck_trend.png) |
| 33 | FND theo từng yếu tố, mỗi yếu tố một hình | 6.3 | Có: [fnd_nodes.png](figures/report/fnd_nodes.png) - [fnd_sink.png](figures/report/fnd_sink.png) - [fnd_interval.png](figures/report/fnd_interval.png) - [fnd_battery.png](figures/report/fnd_battery.png) |
| 34 | Năng lượng theo số node, độ trễ và PDR theo vị trí sink | 6.3 | Có: [energy_nodes.png](figures/report/energy_nodes.png) - [delay_sink.png](figures/report/delay_sink.png) - [pdr_sink.png](figures/report/pdr_sink.png) |
| 35 | Bản đồ pin và chỉ số Jain | 6.4 | Có: [residual_map.png](figures/report/residual_map.png) - [jain.png](figures/report/jain.png) |
| 36 | Tỷ lệ năng lượng điều khiển của AODV | 6.5 | Có: [control_share.png](figures/report/control_share.png) |
| 37 | FND và độ trễ theo α | 6.6 | Có: [alpha_fnd.png](figures/report/alpha_fnd.png) - [alpha_delay.png](figures/report/alpha_delay.png) |

Các hình thuộc phần của Colleen đã đủ. Còn 10 hình chưa vẽ: 4, 25, 10, 11 (VU DINH LUC), 5, 26 (VuTheDuy), 6, 7, 27 (dhdh05), 8 (Duc-HUST-ET1). Các mục "Nháp Mermaid" phải xuất ra ảnh trước khi đưa vào Word/PDF.

### Chú thích dùng dưới hình

Ảnh chỉ có tên đồ thị, trục, chú giải và số liệu. Số seed, CI và điều kiện đo phải ghi ở câu chú thích dưới hình trong báo cáo.

| Mục | Hình | Chú thích |
|---|---|---|
| 1.2 | [energy_hole.png](figures/report/energy_hole.png) | Sơ đồ dồn tải về các node sát sink. |
| 1.2 | [relay_load_seed7.png](figures/report/relay_load_seed7.png) | Số gói tin mỗi node chuyển tiếp hộ node khác trong một vòng. Shortest-hop, mạng 100 node, seed 7. Vòng nét đứt: bán kính 25 m quanh sink. |
| 2.2 | [radio_model.png](figures/report/radio_model.png) | Mô hình năng lượng vô tuyến bậc nhất. n = 2 khi d < 87,7 m, n = 4 khi d lớn hơn. |
| 2.3 | [hop_energy.png](figures/report/hop_energy.png) | Năng lượng cảm biến tiêu để đưa một gói tin 4.000 bit đi 100 m bằng các hop dài bằng nhau, tính theo mô hình. Với R = 25 m, chỉ dùng được từ 4 hop trở lên. |
| 4.3 | [architecture.png](figures/report/architecture.png) | Các module của bộ mô phỏng và phần thí nghiệm. |
| 4.8 | [seed_streams.png](figures/report/seed_streams.png) | Cách tách seed thành hai luồng ngẫu nhiên. Luồng 1 chưa được dùng trong các thí nghiệm này. |
| 4.8 | [topology_seed7.png](figures/report/topology_seed7.png) | Topology mẫu: 100 node cảm biến, sink ở tâm, bán kính phát 25 m. |
| 5.3 | [windows.png](figures/report/windows.png) | Hai cửa sổ đo của seed 100, kịch bản mặc định. Cutoff chung là FND sớm nhất trong bốn giao thức. |
| 5.4 | [statistics.png](figures/report/statistics.png) | Quy trình so sánh FND theo cặp. Khi độ lệch tuyệt đối > 1, chạy thêm kiểm định Wilcoxon. |
| 6.1 | [sink_ring.png](figures/report/sink_ring.png) | Năng lượng đã tiêu tại cửa sổ chung, kịch bản mặc định. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.1 | [life_hops.png](figures/report/life_hops.png) | Số hop trung bình, kịch bản mặc định. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.1 | [life_energy.png](figures/report/life_energy.png) | Năng lượng trên mỗi gói tin được phân phát, kịch bản mặc định. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.1 | [life_delay.png](figures/report/life_delay.png) | Độ trễ đầu-cuối trung bình, kịch bản mặc định. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.2 | [paired_fnd.png](figures/report/paired_fnd.png) | FND của GEAR trừ FND của giao thức cơ sở trên cùng seed, 30 cặp mỗi kịch bản. Thanh sai số là CI 95%. |
| 6.2 | [bottleneck_seed101.png](figures/report/bottleneck_seed101.png) | Mạng 50 node, seed 101. Mũi tên là các hop tiến gần sink hơn. 14 nguồn chỉ có thể tiến về sink qua node 26. |
| 6.2 | [bottleneck_trend.png](figures/report/bottleneck_trend.png) | FND của GEAR và số nguồn bị buộc qua cùng một node, 30 mạng 50 node. Tương quan hạng Spearman là −0,67. |
| 6.3 | [fnd_nodes.png](figures/report/fnd_nodes.png) | FND theo số node. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.3 | [energy_nodes.png](figures/report/energy_nodes.png) | Năng lượng trên mỗi gói tin được phân phát theo số node, cửa sổ chung. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.3 | [fnd_sink.png](figures/report/fnd_sink.png) | FND theo vị trí sink. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.3 | [delay_sink.png](figures/report/delay_sink.png) | Độ trễ đầu-cuối trung bình theo vị trí sink, cửa sổ chung. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.3 | [pdr_sink.png](figures/report/pdr_sink.png) | Tỷ lệ phân phát gói tin theo vị trí sink, cửa sổ chung. Trung bình 30 seed, thanh sai số là CI 95%. Trục tung không bắt đầu từ 0. |
| 6.3 | [fnd_interval.png](figures/report/fnd_interval.png) | FND tính theo vòng với T = 1, 5 và 10 s. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.3 | [fnd_battery.png](figures/report/fnd_battery.png) | FND theo pin ban đầu. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.4 | [residual_map.png](figures/report/residual_map.png) | Pin còn lại trung bình trong từng ô 20 × 20 m tại cửa sổ chung, kịch bản mặc định, 30 seed. Hình thoi là sink. Thang màu bắt đầu từ 0,3 J. |
| 6.4 | [jain.png](figures/report/jain.png) | Chỉ số công bằng Jain của năng lượng đã tiêu, cửa sổ chung. Trung bình 30 seed, thanh sai số là CI 95%. |
| 6.5 | [control_share.png](figures/report/control_share.png) | Tổng năng lượng điều khiển chia cho tổng năng lượng của AODV, gộp 30 seed, cửa sổ chung. |
| 6.6 | [alpha_fnd.png](figures/report/alpha_fnd.png) | FND của GEAR theo α, kịch bản mặc định. Trung bình 30 seed, vùng tô là CI 95%. Ngôi sao: mức có FND cao nhất. Nét đứt: mức dùng trong so sánh chính. |
| 6.6 | [alpha_delay.png](figures/report/alpha_delay.png) | Độ trễ trung bình của GEAR theo α, cửa sổ chung của khảo sát α. Trung bình 30 seed, vùng tô là CI 95%. Ngôi sao: mức có FND cao nhất. Nét đứt: mức dùng trong so sánh chính. |
| 6.6 | [ablation.png](figures/report/ablation.png) | FND của GEAR khi bật hoặc tắt hai cơ chế xét pin, kịch bản mặc định. α = 1 bỏ pin khỏi hàm chi phí, θ = 0 tắt ngưỡng pin. Trung bình 30 seed, thanh sai số là CI 95%. Nét đứt: FND trung bình của MTE. |
| 7 | [dead_end_seed108.png](figures/report/dead_end_seed108.png) | Sink ngoài vùng, seed 108. Node 30 bị đánh dấu ngõ cụt vì gói tin đã đi qua cả 11 node kề, dù vẫn còn đường tới sink. |

**Ghi chú về 9 hình Sprint 7** (vẽ lại ngày 12/12/2026 từ CSV có sẵn):
- Nhãn đã theo quy ước thuật ngữ ở B.0 (CI, giao thức cơ sở, Shortest-hop, node, gói tin, hop).
- Panel tỷ lệ phân phát gói tin trong `nodes.png`, `sink.png`, `interval.png`, `battery.png` được vẽ bằng điểm và CI trên trục co theo dữ liệu, nên thấy được chênh lệch 0,1–1 điểm %.
- `routing.png` đã bỏ panel HND (toàn bằng 0) và ghi đơn vị "gói tin/lượt" cho các panel gói tin rơi. Mọi thanh sai số đều dừng tại 0.
- **`residual_energy.png`:** chụp ở cutoff chung, lúc mạng mới chết node đầu tiên, nên chênh lệch màu giữa các giao thức khá nhẹ trên thang 0–0,5 J. Khi viết cần chỉ rõ ô nào để đọc, đừng kỳ vọng hình tự nói lên hố năng lượng.

## B.2. Phân bổ độ sâu (tóm tắt)

| Đào sâu 🔍 | Viết gọn ✂️ |
|---|---|
| Mô hình năng lượng và lý do multi-hop (2.2–2.3) | Định tuyến multi-hop chung (2.1) |
| Hàm chi phí và thuật toán GEAR, HELLO (3.5) | Shortest-hop (3.2) |
| AODV: chuẩn so với rút gọn, chi phí flooding (3.4) | Lý do tự viết mô phỏng (4.1) |
| Vòng đời gói tin, ghi nhận năng lượng (4.5–4.6) | Thứ tự sự kiện (4.7, đưa vào phụ lục) |
| Hai cửa sổ đo, so sánh theo cặp (5.3–5.4) | Tinh chỉnh Sprint 6 (5.2), quy mô chạy (5.6) |
| Cơ chế "chia lại tải vòng sink → FND dài" (6.1), ablation α và θ (6.6) | Từng kịch bản phụ (6.3, mỗi cái một đoạn) |
