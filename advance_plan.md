# Kế hoạch giao việc cho Sprint 9 đến 13

Lập ngày 2026-12-25. V1 và V2 đã gộp vào `main`. V3 đến V8 đã chạy xong, đang chờ duyệt.

8 sprint đầu đã xong: bộ mô phỏng chạy được và có kết quả so sánh bốn giao thức trên 30 seed. File này chia phần việc bổ sung thành 6 việc, xếp vào 4 nhóm làm nối tiếp. Mục đích là phân tích kỹ hơn các giao thức đang có và xử lý các hạn chế đang ghi trong báo cáo.

**Phạm vi giữ đúng 4 giao thức hiện có:** Shortest-hop, MTE, AODV rút gọn và GEAR. Đợt này không cài thêm giao thức hay biến thể nào. Riêng ARPEES được thêm vào ngày 2026-12-25, sau khi nhóm có ba bài báo gốc, xem mục 4.

Repo trên GitHub không có thư mục `docs/`, nên file này được viết để đọc độc lập. Ai nhận việc chỉ cần file này, `README.md` và `AGENTS.md`. Trong `AGENTS.md` có dẫn tới `plan.md`, file đó cũng không còn trong repo.

## 1. Bảng giao việc

| Nhóm | Việc | Nội dung | Sprint gốc | File chính | Người làm | Người kiểm tra |
| --- | --- | --- | --- | --- | --- | --- |
| 1. Số liệu nền | V1 | Tính lại thống kê từ số đã có | 9 | `src/extended_analysis.py` (mới) | Claude | |
| | V2 | Kiểm tra GEAR bằng cách đổi cấu hình | 12 | `src/gear_checks.py` (mới) | Claude | |
| 2. Lõi mô phỏng | V3 | Chạy tiếp sau node chết đầu tiên, gia hạn tuyến AODV | 10, 11 | `src/run.py`, `src/metrics.py`, `src/protocols/aodv.py` | Claude | |
| 3. Tinh chỉnh AODV | V4 | Tinh chỉnh AODV và chạy thử một seed | 10, 11 | `src/aodv_tuning.py` (mới) | Claude | |
| 4. Tùy chọn mô hình và phép thử | V5 | Thêm các tùy chọn cho mô hình | 12, 13 | `src/run.py`, `src/network.py`, `src/config.py` | Claude | |
| | V6 | Viết bộ chạy và chạy toàn bộ phép thử | 12, 13 | `src/extended.py` (mới) | Claude | |

Các việc làm lần lượt từ V1 đến V6, không làm song song. Nhóm sau chỉ bắt đầu khi nhóm trước đã đạt điểm kiểm tra và đã gộp vào `main`.

### Điểm kiểm tra của từng nhóm

| Nhóm | Điều kiện để sang nhóm sau |
| --- | --- |
| 1 | Số ở mạng mặc định khớp bảng Benchmark trong `README.md`. FND từng seed của GEAR khớp kết quả Sprint 7. |
| 2 | Khi tắt tính năng mới, kết quả giống bản cũ ở cả 7 kịch bản. Cả 4 giao thức chạy được tới lúc dừng. |
| 3 | AODV 300 s không gia hạn cho đúng kết quả cũ. Cấu hình AODV được chốt và không đổi nữa. |
| 4 | Trước khi làm V6, mỗi tùy chọn của V5 phải khớp số tính tay. V6 chạy thử một seed đạt rồi mới chạy cả bộ. |

Người kiểm tra phải khác người làm, và phải tự chạy lại lệnh thay vì chỉ đọc báo cáo. Nếu một nhóm chưa đạt thì sửa ngay trong nhóm đó, không chuyển lỗi sang nhóm sau.

## 2. Quy định chung

### Những thứ không được sửa

- `results/sprint7/`, `figures/sprint7/` và `configs/base.yaml`. Đây là bộ kết quả báo cáo đang dùng.
- Không chạy `make sprint7`, vì lệnh này ghi đè lên bộ kết quả đó.
- File báo cáo Word và slide.
- Các kiểm thử đang có. Nếu thấy một kiểm thử sai thì báo lại, không tự sửa cho qua.

### Cách làm

- Mỗi việc làm trên một nhánh riêng, tách từ `main` sau khi việc trước đã gộp xong, rồi mở pull request. Không đẩy thẳng lên `main`.
- Code, comment và tên biến viết bằng tiếng Anh. README kết quả viết bằng tiếng Việt.
- Đơn vị trong code là joule, mét, giây và bit. Chỉ đổi đơn vị khi in bảng.
- Mọi tính năng mới là một tùy chọn mặc định tắt. Khi tắt, kết quả phải giống hệt bản cũ.

### Vai trò của từng bộ seed

| Seed | Dùng để |
| --- | --- |
| 0-4 | Tinh chỉnh tham số |
| 100-129 | So sánh chính và các phép thử độ nhạy |
| 200-229 | Kiểm tra lại mức α = 0,1, vì mức này được chọn sau khi đã xem kết quả của seed 100-129 |

### Luật đo

Các luật này được chốt trước khi chạy. Kết quả bất lợi cho GEAR vẫn phải giữ và ghi ra.

- **FND** là lúc node đầu tiên hết pin, đo trong lượt chạy riêng của từng giao thức.
- **PDR, độ trễ và năng lượng mỗi gói tin** đo trên cửa sổ chung. Cửa sổ này kết thúc tại FND sớm nhất của các giao thức trên cùng seed.
- **Mạng bị chia cắt** là lần đầu có node còn sống không còn đường tới sink.
- **Lượt chạy sau FND dừng** khi không còn node sống nào có đường tới sink.
- **Gói tin dở dang** là gói tin đã tạo nhưng chưa tới sink và chưa bị rơi khi lượt chạy dừng. Loại này phải tách khỏi gói tin bị rơi.
- CI 95% dùng phân phối t. So sánh luôn theo cặp trên cùng seed, tinh chỉnh Holm khi có nhiều phép so.

### Kiểm tra bắt buộc trước khi mở pull request

1. `make check` đạt toàn bộ.
2. Với mọi lượt chạy, tổng năng lượng các khoản bằng pin đã tiêu (sai số dưới 1e-9 J), và số gói tin tạo ra bằng tổng số tới sink, dở dang và rơi.
3. Với V3, V5 và các việc có sửa code cũ: tắt tùy chọn mới, chạy lại seed 100, 101 và 102 ở cả 7 kịch bản rồi so với `results/sprint7/measurements.csv`. Lệnh `.venv/bin/python -m src.replay_check` làm đúng việc này. Phải chạy đủ, vì có lỗi chỉ lộ ra ở 1 hoặc 2 trong 168 phép đo. Lệnh không kiểm tra α khác 0,25 và giai đoạn sau FND, nên hai phần đó cần kiểm thử riêng. Bỏ qua cột `run_id`. Cột `delay_mean_s` được lệch tới 1e-12 s, vì bản trên GitHub do phiên bản code cũ hơn sinh ra. Các cột còn lại phải giống hệt.
4. Pull request ghi rõ lệnh đã chạy, số kiểm thử đạt, và phần nào chưa kiểm tra được.

## 3. Nội dung từng việc

### V1. Tính lại thống kê từ số đã có

Việc này không chạy mô phỏng. Dữ liệu lấy từ `results/sprint7/measurements.csv` và `summary.csv`.

- [x] So sánh 6 cặp giao thức trên 4 tiêu chí (FND, PDR, độ trễ, năng lượng mỗi gói tin) ở 7 kịch bản. Tổng cộng có 168 phép so, tinh chỉnh Holm trên cả 168.
- [x] Lập bảng 4 tiêu chí × 7 kịch bản cho 4 giao thức, kèm CI 95%.
- [x] Tách tỷ lệ gói tin dở dang và tỷ lệ gói tin rơi, kèm lý do rơi.
- [x] Ghi lại kết luận đúng cho giả thuyết H2 (PDR của các giao thức gần nhau). Khi chu kỳ gửi là 10 s, PDR của AODV thấp hơn MTE 0,55 điểm phần trăm. Báo cáo hiện ghi sai chỗ này.

Dùng lại `interval` và `holm` trong `src/sprint7_analysis.py`. Hàm `paired_contrasts` chỉ so GEAR với giao thức cơ sở nên dùng để đối chiếu. FND lấy từ các dòng `run_kind = lifetime`, ba tiêu chí còn lại lấy từ `common_window`.

**Kết quả nộp:** các bảng CSV và README trong `results/sprint9_11/`.

**Xong khi:** số ở mạng mặc định khớp bảng Benchmark trong `README.md`. Có thể đối chiếu thêm: AODV ở mạng mặc định có 0,71% gói tin dở dang và 0,21% gói tin rơi.

### V2. Kiểm tra GEAR bằng cách đổi cấu hình

Việc này trả lời hai câu hỏi: phần xét pin đóng góp bao nhiêu vào FND của GEAR, và α = 0,1 có thật sự tốt hơn 0,25 hay không. Bộ mô phỏng hiện tại đã đủ để chạy.

- [x] Chạy 4 tổ hợp α ∈ {1; 0,25} và θ ∈ {0; 0,2} ở ba kịch bản `nodes50`, `nodes200` và `outside`, seed 100-129. Tổ hợp α = 1, θ = 0 là GEAR đã tắt hẳn phần xét pin.
- [x] Chạy α = 0,1 và α = 0,25 ở mạng mặc định, seed 200-229, rồi so theo cặp. PDR đo trên cửa sổ chung của hai mức.

Kịch bản mặc định đã có sẵn trong `results/report/ablation.csv`. Cách chạy có thể tham khảo `_ablation_run` trong `src/report_data.py`.

**Kết quả nộp:** CSV từng lượt chạy, bảng tổng hợp và README trong `results/sprint12_13/gear_checks/`.

**Xong khi:** với α = 0,25 và θ = 0,2, FND từng seed khớp `results/sprint7/measurements.csv`. Mức α của so sánh chính vẫn là 0,25 dù kết quả ra sao, phép so này chỉ để ghi vào báo cáo.

Phép tắt phần xét pin cho biết thông tin pin giúp GEAR được bao nhiêu. Nó không thay được việc so GEAR với một giao thức khác cũng xét pin, nên README phải ghi rõ giới hạn này.

### V3. Chạy tiếp sau node chết đầu tiên và gia hạn tuyến AODV

Hiện nay mọi lượt chạy dừng ở FND, nên chưa biết mạng ra sao sau đó.

**Phần chạy tiếp sau FND**

- [x] `simulate` nhận thêm lựa chọn điểm dừng. Mặc định vẫn dừng ở FND.
- [x] `Metrics` ghi thêm `partition_s`. Thời điểm một nửa số node chết đã có sẵn là `hnd_s`.
- [x] AODV dùng chung điều kiện dừng của lượt chạy.

Những chỗ dễ sai:

- FND đang được kiểm tra ở hai nơi trong `src/run.py`: hàm `at_cutoff` và vòng lặp cuối của `simulate`, nơi đặt lại `deadline`. Phải sửa cả hai.
- Trong `src/protocols/aodv.py`, hàm `stopped` trả về đúng ngay khi có node chết. Nếu giữ nguyên, AODV sẽ không tìm được tuyến nào sau FND.
- Trong `forward`, khi việc tìm tuyến trả về `INTERRUPTED` thì hàm thoát mà không ghi gì. Sau FND phải tìm lại tuyến, hoặc ghi rơi với lý do `dead` nếu nguồn đã chết. Nếu không, gói tin đó bị đếm nhầm là dở dang.

**Phần gia hạn tuyến AODV**

- [x] Thêm tùy chọn `aodv.refresh_on_use`, mặc định tắt.

Theo RFC 3561 mục 6.2, mỗi lần tuyến được dùng để chuyển gói tin dữ liệu, hạn của tuyến được đặt không sớm hơn thời điểm hiện tại cộng ACTIVE_ROUTE_TIMEOUT. Trong code, giá trị này là `route_timeout_s`.

**Kiểm thử cần có:** mạng nhỏ tính tay cho lúc chia cắt và lúc dừng, AODV tìm lại được tuyến sau khi một node trên tuyến chết, tuyến đang dùng không hết hạn khi bật gia hạn.

**Xong khi:** cả bốn giao thức chạy được tới lúc dừng, và kiểm tra số 3 ở mục 2 đạt.

### V4. Tinh chỉnh AODV và chạy thử một seed

- [x] Chạy 8 cấu hình trên seed 0-4 ở mạng mặc định: thời hạn tuyến 150, 300, 600 và 1.200 s, mỗi mức có và không gia hạn.
- [x] Chọn cấu hình theo luật bên dưới và ghi vào file mới `configs/extended.yaml`.
- [x] Chạy một seed (100) tới lúc dừng cho 4 giao thức, ghi lại thời gian chạy thật, HND, lúc chia cắt và tổng gói tin tới sink.

Luật chọn: trong các cấu hình có PDR không thấp hơn cấu hình tốt nhất quá 1 điểm phần trăm, lấy cấu hình có FND trung bình cao nhất. Nếu hòa thì lấy PDR cao hơn, rồi thời hạn ngắn hơn. PDR đo trên cửa sổ chung của 8 cấu hình.

Mỗi node gửi gói tin 5 s một lần, nên khi bật gia hạn thì tuyến gần như không bao giờ hết hạn. Bốn mức thời hạn có thể cho kết quả giống nhau, và đó không phải là lỗi.

**Kết quả nộp:** CSV, bảng 8 cấu hình và README, đặt trong `results/sprint9_11/`.

**Xong khi:** cấu hình 300 s không gia hạn cho đúng kết quả AODV cũ. Thời gian chạy thử được báo lại cho người làm V6.

### V5. Thêm các tùy chọn cho mô hình

| Tùy chọn | Cách mô phỏng | Mức thử |
| --- | --- | --- |
| Gửi lệch nhau | Mỗi node có một độ lệch cố định trong [0, T). Các giao thức trên cùng seed dùng chung bộ độ lệch | Bật |
| Mất gói tin | Unicast được gửi lại tối đa 3 lần. Mỗi lần gửi đều trừ pin ở cả hai đầu. Mỗi lần nhận đúng thêm một ACK 88 bit, ghi vào khoản điều khiển | 5%, 10%, 20% |
| Overhearing | Mọi node kề còn sống đều trả năng lượng thu cho mỗi lần unicast | Bật |
| Radio rỗi | Đầu mỗi vòng, trừ pin cho khoảng thời gian của vòng trước | 10, 50, 100 µW |
| Phí thu thập thông tin | Shortest-hop và MTE trả một lượt broadcast 192 bit qua mọi node, lúc đầu và sau mỗi node chết | Bật |

Các quy ước cần ghi trong README:

- Bản tin broadcast (HELLO, RREQ) mất riêng ở từng node nhận và không được gửi lại. ACK được giả định là không bao giờ mất.
- Công suất rỗi là mức trung bình khi radio có lịch ngủ. Mức rỗi thật của radio luôn bật cao hơn nhiều.

Những chỗ dễ sai:

- Số ngẫu nhiên phải lấy từ luồng thứ hai mà `build` trả về (`traffic_rng`), hiện chưa ai dùng. Rút đủ độ lệch trước rồi mới rút phần mất gói tin. Không động vào luồng tạo mạng.
- Thời gian trong bộ mô phỏng là `Fraction`. Độ lệch phải được làm tròn tới micro giây rồi đổi sang `Fraction`.
- Năng lượng rỗi là khoản thứ ba, bên cạnh dữ liệu và điều khiển. Khoản này chỉ xuất hiện khi bật tùy chọn.
- Gói tin mất sau 3 lần gửi lại cần một lý do rơi mới. Thêm lý do này vào `DROP_REASONS` sẽ thêm cột vào CSV của Sprint 7, nên chỉ ghi cột mới trong bộ chạy mới.

**Kiểm thử cần có:** mỗi tùy chọn có một mạng nhỏ tính tay. Số để đối chiếu với gói tin 4.000 bit: thu tốn 200 µJ, phát ở 25 m tốn 225 µJ, rỗi 100 µW trong 5 s tốn 500 µJ.

### V6. Viết bộ chạy và chạy toàn bộ phép thử

Mỗi phép thử chạy cả 5 giao thức trên seed 100-129, gồm 4 giao thức cũ và phần chọn node chuyển tiếp của ARPEES. Đo FND riêng và cửa sổ chung. AODV dùng cấu hình đã chốt ở V4, ARPEES dùng cấu hình chốt ở V7.

- [x] Mạng mặc định với cấu hình AODV đã chốt, dùng làm mốc để so thứ hạng.
- [x] Hai tổ hợp khó: 50 node với sink ở (110, 50) và 200 node với sink ở (110, 50).
- [x] Tầm phát 20, 35 và 50 m. Mức 25 m là mặc định.
- [x] Giảm `e_elec` 10 lần, còn 5e-9 J/bit.
- [x] Từng tùy chọn ở V5, mỗi lần chỉ bật một tùy chọn ở một mức.
- [x] Lập bảng cho biết thứ hạng các giao thức ở từng tiêu chí có đổi hay không trong mỗi phép thử.

Dùng lại cách lưu checkpoint và ghi file an toàn trong `src/sprint7_batch.py`. Checkpoint của mỗi lượt chạy nên gắn với code lõi và file của riêng giao thức đó, để nếu sau này thêm ARPEES thì không phải chạy lại 4 giao thức cũ.

Với tầm phát 20 m, có thể có seed không tạo được mạng liên thông sau 100 lần thử và `build` sẽ báo lỗi. Khi đó ghi lại seed bị lỗi và báo số seed còn lại, không tự thay bằng seed khác.

**Thời gian chạy:** trên máy 12 luồng, một lượt tới FND mất 1,5 đến 7 s ở 100 node và 3 đến 11 s ở 200 node khi chạy 8 lượt cùng lúc. V6 có 16 thiết lập × 4 giao thức × 30 seed × 2 lượt đo, tức 3.840 lượt. Ước tính mất khoảng 1 giờ với 8 tiến trình. Con số này chưa được kiểm chứng, nên chạy thử một seed trước khi chạy cả bộ.

**Kết quả nộp:** CSV, manifest, bảng thứ hạng và README trong `results/sprint12_13/`.

## 4. Các việc chưa giao

- **ARPEES (V7, V8).** Chỉ lấy phần chọn node chuyển tiếp, vì mạng gửi định kỳ nên không có sự kiện để lập cụm. Công thức lấy từ ba bài: Tran Quang và Miyoshi (URAI 2007, ICCE 2008), Ngo Quynh, Tran Trung và Tran-Quang (ATC 2012). V7 cài và tinh chỉnh chu kỳ chọn lại trên seed 0-4 bằng đúng luật chọn của AODV. V8 gộp với V6 thành một lượt chạy cho cả năm giao thức. Không thêm ARPEES vào `SUPPORTED_PROTOCOLS`, vì bộ chạy Sprint 7 dùng danh sách này và cần đúng 4 giao thức.
- **GEAR cải tiến và các giao thức xét pin khác ngoài ARPEES.** Các phần này nằm ngoài phạm vi. Báo cáo giữ các hạn chế của GEAR ở chương 7: GEAR không đi vòng sớm, GEAR đánh dấu đường cụt vĩnh viễn, và chi phí học được chia sẻ miễn phí.
- **Sprint 14, chạy chốt.** Bắt đầu sau khi các việc V1 đến V8 xong.
- **Sprint 15, viết báo cáo.** Bắt đầu sau khi có số từ Sprint 14.
