# Bảo vệ đề tài 15 - Định tuyến đa chặng trong mạng cảm biến không dây

[Bản trình chiếu PDF](slides.pdf) - [PowerPoint có ghi chú](slides.pptx) - [Báo cáo](REPORT.md) - [Bảng kết quả](results/sprint7/README.md)

## Kịch bản trình bày trong khoảng 7 phút

Thời lượng dưới đây là mốc tập nói. Các trang 2 và 4 dùng một mạng cụ thể để giải thích cơ chế. Từ trang 5, các kết quả so sánh chính được tính trên 30 seed chung.

**Tập thử bằng giọng đọc tiếng Việt tổng hợp.** Ở tốc độ chậm, mười đoạn nói hết khoảng 6 phút 15 giây. Nếu dành 3 giây cho mỗi lần chuyển trang, tổng thời gian vào khoảng 6 phút 42 giây. Có thể dùng phần còn lại để chỉ vào node 21 ở trang 2 và khoảng tin cậy ở trang 5. Thời lượng thực tế còn tùy người trình bày.

### 01 - Mở đầu - 25 giây

Khi một trăm cảm biến gửi dữ liệu về cùng trạm thu, một số node phải chuyển tiếp gói tin của rất nhiều nguồn. Một node như vậy có thể hết pin dù cả mạng còn nhiều năng lượng. Nếu chọn đường dựa trên lượng pin còn lại, ta trì hoãn được lần cạn pin đầu tiên bao lâu và mỗi gói tin phải trả thêm bao nhiêu?

### 02 - Node chuyển tiếp chịu tải lớn - 40 giây

Hai sơ đồ dùng đúng một mạng ở seed 7. Hãy nhìn node 21. Với định tuyến Shortest-hop, nó chuyển tiếp cho 26 nguồn khác. Với MTE, con số đó là 14. Cả 100 nguồn đều giữ nguyên số hop ban đầu nhưng 40 nguồn đổi đường đi. Ở cả hai lượt chạy, node 21 vẫn cạn pin đầu tiên. Chỉ nhìn số hop trung bình sẽ bỏ qua cách phân tải cho từng cảm biến.

### 03 - Bốn cách chọn đường - 50 giây

Đường Shortest-hop dùng BFS. MTE dùng Dijkstra để giảm tổng chi phí phát và thu. Hai giao thức cơ sở (baseline) này được tính tuyến miễn phí. AODV chỉ tìm đường khi cần, phải trả năng lượng và thời gian cho yêu cầu và phản hồi. GEAR dùng khoảng cách đến sink, pin ước lượng từ gói tin HELLO và chi phí đã học khi phải đi vòng. Trong so sánh chính, trọng số khoảng cách là 0,25. Thông tin pin có thể cũ vì năm vòng mới gửi một lần và gói tin còn phải chờ phát.

### 04 - So sánh công bằng - 50 giây

Mỗi seed tạo một mạng dùng chung cho bốn giao thức. Ở lượt đầu, mỗi giao thức chạy đến khi node đầu tiên hết pin, gọi là FND. Ở lượt sau, ta dựng lại đúng mạng đó và dừng cả bốn tại FND sớm nhất. Chẳng hạn, ở seed 100, cả bốn cùng được đo đến 385,016 giây. Nhờ vậy tỷ lệ phân phát gói tin, độ trễ và chi phí mỗi gói tin đều phản ánh cùng khoảng phục vụ. Gói tin còn chờ vẫn tính trong tổng số gói tin đã tạo.

### 05 - Kết quả tuổi thọ - 45 giây

Ở cấu hình mặc định, MTE là giao thức cơ sở có FND trung bình cao nhất, khoảng 457 giây. Với GEAR, con số này khoảng 1.127 giây. Lấy hiệu GEAR trừ MTE riêng trên từng seed rồi tính trung bình cho kết quả tăng 669,9 giây. Khoảng tin cậy 95% cho hiệu từ 579,6 đến 760,2 giây. Trên cả 30 mạng mặc định, GEAR đều trì hoãn lần cạn pin đầu tiên so với MTE.

### 06 - Cái giá của tuổi thọ - 45 giây

Trên cửa sổ chung, GEAR đạt tỷ lệ phân phát gói tin 99,13%, thấp hơn MTE 0,165 điểm phần trăm. Mỗi gói tin được phân phát đến sink chậm hơn trung bình 23,5 mili giây và tốn thêm 0,129 mili jun. Chỉ số công bằng Jain của năng lượng đã tiêu tăng từ 0,333 lên 0,600. Mức tiêu hao phân bố đều hơn giữa các node. Điều này giải thích vì sao một mạng có thể dùng nhiều năng lượng cho mỗi gói tin mà vẫn kéo dài thời gian đến lần cạn pin đầu tiên.

### 07 - Bảy kịch bản - 45 giây

Mỗi dòng so với giao thức cơ sở có FND trung bình cao nhất của riêng kịch bản đó. Hiệu số trung bình đều dương. Tuy nhiên ở mạng 50 node, AODV thắng GEAR trên hai seed. Khi đặt sink ngoài vùng cảm biến, GEAR chỉ tăng 57,7 giây so với AODV và giảm 1,122 điểm phần trăm tỷ lệ phân phát gói tin. Đường đi dồn về mép vùng đo khiến việc san tải khó hơn. Vì thế cần xét cả vị trí trạm thu khi chọn giao thức.

### 08 - Chọn trọng số khoảng cách - 45 giây

Đợt thử năm seed đã chốt α bằng 0,25 trước khi so sánh chính. Trong khảo sát riêng trên 30 seed, cả 11 mức đều đạt ngưỡng tỷ lệ phân phát gói tin 98,29%. Mức 0,1 có FND trung bình cao nhất, khoảng 1.159 giây. So với mức 0,2, lợi thêm khoảng 11 giây nhưng độ trễ tăng từ 109,3 lên 143,1 mili giây. Quy tắc chọn chưa đặt trần độ trễ. Cần thêm seed độc lập để xác nhận lựa chọn này.

### 09 - Giới hạn mô hình - 45 giây

Mạng tĩnh và kênh lý tưởng bỏ qua va chạm, nhiễu và truyền lại. Ngoài ra, ở seed 108 với sink bên ngoài, một gói tin đã qua cả 11 node kề của node 30 nên không còn bước đi hợp lệ. Dù còn đường tới sink, GEAR đánh dấu node này với chi phí vô hạn, làm thay đổi quyết định của gói tin sau. Cuối cùng, cả 840 lượt tuổi thọ chính đều dừng trước khi quan sát được một nửa số node chết. Kết quả chỉ trả lời về FND.

### 10 - Kết luận - 30 giây

Nếu ưu tiên giữ mọi cảm biến hoạt động lâu hơn trong mạng mặc định, GEAR là lựa chọn có lợi nhất trong bốn phương án đã thử. Nếu ứng dụng nhạy với độ trễ hoặc chi phí mỗi gói tin, MTE có lợi thế. Bước tiếp theo là chốt trọng số, chạy lại trên mạng mới, thêm va chạm và theo dõi sau lần cạn pin đầu tiên. Các phép đo và hình đều có thể dựng lại bằng một lệnh.

## Hỏi đáp mô phỏng

Chín câu đầu bám theo [mục 12.2 của kế hoạch](plan.md#122-likely-questions-and-short-answers). Phần sau tập trung vào những kết luận dễ bị diễn giải quá mức.

### 1. Vì sao chọn GEAR?

Vị trí node và sink đã biết. Khoảng cách giúp gói tin tiến về đích, còn pin ước lượng giúp tránh dồn tải lên một số node. Bản cài đặt dùng ý tưởng đó cho một sink cố định. GEAR gốc còn có bước phân phối bên trong vùng đích. [Tiêu chí chọn hop kế tiếp](REPORT.md#3-bốn-giao-thức-định-tuyến)

### 2. Vì sao bỏ ARPEES?

Đề bài chỉ cho phép dùng khi có tài liệu rõ ràng và kiểm chứng được. Trong tài liệu đã đối chiếu, nhóm chưa có đủ đặc tả để cài đặt ARPEES rồi kiểm tra độc lập hành vi của nó. Nhóm chọn phương án dựa trên GEAR và nêu rõ các quy tắc đã dùng.

### 3. Tại sao lấy FND khi mạng có thể hoạt động sau khi một node chết?

Đề bài yêu cầu thời gian tới node chết đầu tiên. FND nhạy với node chịu tải lớn nhất nên phù hợp với câu hỏi về phân tải. HND đo khi ít nhất một nửa cảm biến đã chết. HND để trống trong cả 840 lượt chính có nghĩa là chưa quan sát được, vì mô phỏng dừng tại FND. Muốn kết luận về khả năng phục vụ sau sự cố, phải tiếp tục chạy và đo cả độ liên thông.

### 4. Mô hình năng lượng đến từ đâu?

Mô hình vô tuyến bậc nhất trong nghiên cứu LEACH tách năng lượng điện tử và khuếch đại. Một gói tin 4.000 bit truyền ở 30 m cần 236 µJ để phát và 200 µJ để nhận theo phép tính tay. Đây là phép thử công thức. Bán kính thí nghiệm chính là 25 m, nhỏ hơn ngưỡng chuyển nhánh khoảng 87,7 m. [Công thức, đơn vị và tài liệu gốc](REPORT.md#2-mô-hình-vô-tuyến-và-tuổi-thọ)

### 5. Vì sao MTE gần với đường Shortest-hop?

Ở 25 m, mạch phát gói tin dữ liệu tốn 200 µJ, còn khuếch đại chỉ tốn 25 µJ. Thêm một hop cũng thêm lần phát và thu. Trên đường thẳng 100 m, bốn hop 25 m tốn 1,50 mJ mỗi gói tin, còn năm hop 20 m tốn 1,88 mJ. Giữa các tuyến cùng số hop, khoảng cách vẫn có thể thay đổi thứ tự ưu tiên và tải trên từng node. [Cách tính](plan.md#43-optimal-hop-count-analysis) - [Ví dụ seed 7](plan.md#s4-d7-8-mte-and-aodv)

### 6. AODV rút gọn khác gì so với RFC 3561?

Sink trả lời theo RREQ đến trước. Nguồn lưu đường đi trong 300 s, không tự gia hạn khi đang dùng. Mô hình giản lược số thứ tự đích, bỏ sửa tuyến cục bộ và HELLO duy trì liên kết. Khi một node chết, tuyến liên quan bị vô hiệu hóa trực tiếp, không có gói tin RERR trên kênh. RREQ 192 bit và RREP 160 bit vẫn chiếm radio và được tính vào năng lượng điều khiển. Trên 21 trong 30 mạng mặc định, mỗi nguồn đã tìm tuyến hai lần trong cửa sổ chung. Chi điều khiển chiếm 35,8% năng lượng AODV tiêu hao trên cả 30 mạng. [Cài đặt](src/protocols/aodv.py)

### 7. Kết quả có ý nghĩa thống kê không?

Đơn vị độc lập là seed. Mỗi kịch bản dùng 30 cặp trên cùng mạng. Hiệu FND giữa GEAR và MTE ở cấu hình mặc định có CI 95% từ 579,6 đến 760,2 s. Giá trị p sau tinh chỉnh Holm là khoảng 1,99 × 10⁻¹⁴. Holm áp dụng cho 21 kiểm định, còn CI là khoảng riêng từng đối chiếu. Ba trường hợp có độ lệch tuyệt đối lớn hơn 1 được kiểm tra thêm bằng Wilcoxon. [Toàn bộ đối chiếu](results/sprint7/paired_fnd.csv)

### 8. Làm sao tin được bộ mô phỏng tự viết?

Nhóm đối chiếu từng nhánh vô tuyến bằng tay và kiểm tra chuỗi bốn hop hết 64 ms khi không phải chờ. Trên chuỗi có năng lượng vô hạn và đủ thời gian phân phát hết gói tin, PDR bằng 1. Mỗi lượt phải bảo toàn số gói tin và khớp mức giảm pin với tổng chi dữ liệu cùng điều khiển trong sai số 10⁻⁹ J. Bộ kiểm thử cũng kiểm tra sự kiện đúng thời điểm dừng và việc khôi phục từ checkpoint. [Kiểm chứng](REPORT.md#8-kiểm-chứng-và-tái-lập)

### 9. Nếu có thêm thời gian, nhóm sẽ mở rộng theo hướng nào?

Trước hết, giữ cố định α đã chọn và chạy trên seed mới để tách chọn tham số khỏi xác nhận. Tiếp theo, bổ sung tranh chấp kênh, năng lượng radio rỗi, truyền lại và theo dõi HND sau FND. Có thể thêm GPSR và LEACH multi-hop làm giao thức cơ sở rồi tinh chỉnh thông số bằng số đo phần cứng.

### 10. Có thay α sau khi xem kết quả chính không?

Không. α = 0,25 đến từ nhóm seed 0–4. Cả bảy kịch bản chính dùng giá trị đó. α = 0,1 đứng đầu lưới riêng trên seed 100–129 với bước 0,1. Giá trị 0,25 nằm ngoài lưới này. So sánh chính và khảo sát dùng quy tắc dừng chung trên hai tập cấu hình khác nhau. [Bảng khảo sát](results/sprint7/alpha_selection.csv)

### 11. Kênh lý tưởng thì vì sao PDR thấp hơn 100%?

Mẫu số gồm tất cả gói tin đã tạo. Gói tin đang chờ hoặc đang phát tại thời điểm dừng chưa được phân phát. Gói tin cũng có thể hết TTL, gặp node chết, thiếu tuyến hoặc không còn node kề hợp lệ. Ví dụ GEAR ở seed 108 với sink ngoài, đến 95,48 s có 1.900 gói tin tạo, 1.822 được phân phát, 68 dở dang, 8 rơi do đường cụt và 2 hết TTL. Tổng bốn nhóm bằng 1.900.

### 12. Số gói tin rơi vì đường cụt có chứng minh mạng bị phân mảnh không?

Không. Ở thời điểm 75,272256 s của ví dụ trên, node 30 vẫn có đường 30 → 14 → 43 → 87 → 12 → 100. Gói tin từ nguồn 22 đã qua node 14 và cả mười node kề còn lại nên không được quay lại. Việc đánh dấu chi phí vô hạn cho node 30 còn ảnh hưởng đến gói tin khác. Đây là hạn chế của quy tắc học đã chốt trước đợt đo. [Phân tích đường đi](SPRINT_REVIEW.md#gear-model-limitation-observed-in-a-published-run)

### 13. Vì sao tăng tuổi thọ lại đi kèm tiêu hao cao hơn?

MTE giảm chi phí từng đường đi. GEAR có thể chấp nhận thêm hop để nhiều cảm biến chia sẻ việc chuyển tiếp. Trong mạng mặc định, GEAR đi trung bình 2,49 hop, MTE đi 2,21 hop. FND được quyết định bởi node cạn pin sớm nhất, còn năng lượng mỗi gói tin tính tổng chi trên toàn bộ cảm biến rồi chia cho số gói tin được phân phát. Hai chỉ số trả lời hai câu hỏi khác nhau.

## Khi cần mở dữ liệu ngay tại buổi bảo vệ

- Mở [bảng kết quả theo kịch bản](results/sprint7/README.md) để tìm nhanh hiệu số và ngưỡng PDR.
- Trong [bảng phép đo](results/sprint7/measurements.csv), lọc `family=main`, `scenario=outside`, `seed=108`, `protocol=gear_lite`, `run_kind=common_window` để kiểm tra ví dụ đếm gói tin.
- Mở [bản đồ pin](figures/sprint7/residual_energy.png) khi cần giải thích cách lấy trung bình trong từng ô theo seed. Số seed đóng góp có thể nhỏ hơn 30 nếu ô trống ở một số mạng.
- Lệnh `make -j2 reproduce` chạy đủ kiểm thử và mô phỏng. Khi chỉ cần xem số liệu, dùng các tệp có sẵn hoặc [hướng dẫn dựng lại phần phân tích](README.md#tái-lập-toàn-bộ-thực-nghiệm-bằng-một-lệnh).
