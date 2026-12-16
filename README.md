# Định tuyến đa chặng trong mạng cảm biến không dây

Đồ án cuối kỳ môn Mạng máy tính dùng mô phỏng để nghiên cứu cách chọn đường truyền từ các node cảm biến đến sink khi pin dần cạn. Đồ án so sánh bốn phương pháp định tuyến (đường đi Shortest-hop, MTE, AODV rút gọn và phương pháp dựa trên GEAR) theo tỷ lệ phân phát gói tin thành công (PDR), độ trễ, năng lượng tiêu thụ và thời gian đến khi node đầu tiên hết pin.

[Báo cáo](REPORT.md) - [Bản in PDF](REPORT.pdf) - [Slide PDF](slides.pdf) - [PowerPoint có ghi chú](slides.pptx) - [Kịch bản bảo vệ](DEFENSE.md) - [Rà soát Sprint 1–7](SPRINT_REVIEW.md)

## Kế hoạch và tiến độ

**Đã hoàn thành 8/8 sprint.** Cả 181 kiểm thử đều đạt. Lần chạy từ môi trường sạch đã tái lập 2.750 lượt đo và cả chín hình. [Kế hoạch chi tiết theo sprint](plan.md#9-sprint-plan-d1-to-d16) - [Kết quả kiểm chứng](SPRINT_REVIEW.md#verification-after-corrections)

- [x] **Sprint 1 (ngày 1–2) — Mô hình năng lượng và cấu hình.** Thiết lập môi trường, cài đặt mô hình năng lượng vô tuyến và bộ đọc cấu hình YAML, chạy kiểm thử và in bảng năng lượng phát theo khoảng cách.
- [x] **Sprint 2 (ngày 3–4) — Sinh cấu trúc mạng.** Tạo mạng liên thông có thể tái lập theo seed, kiểm thử 100 mạng ở mỗi quy mô 50, 100 và 200 node, rồi vẽ một mạng mẫu.
- [x] **Sprint 3 (ngày 5–6) — Mô phỏng và định tuyến Shortest-hop.** Xây dựng bộ mô phỏng SimPy, ghi nhận chỉ số và năng lượng, kiểm tra đường đi và xuất CSV cho một lượt chạy 100 node. [Lệnh tái lập và kết quả](plan.md#s3-d5-6-engine-and-shortest-hop)
- [x] **Sprint 4 (ngày 7–8) — MTE và AODV rút gọn.** Cài đặt và kiểm thử hai giao thức, ghi riêng năng lượng điều khiển của AODV và so sánh ba giao thức cơ sở (baseline) trên cùng mạng. [Lệnh tái lập và kết quả](plan.md#s4-d7-8-mte-and-aodv)
- [x] **Sprint 5 (ngày 9–10) — Định tuyến dựa trên GEAR.** Chọn node chuyển tiếp theo khoảng cách và năng lượng còn lại, xử lý đường cụt, ngăn vòng lặp và ghi lý do mất gói tin. [Lệnh tái lập và kết quả](plan.md#s5-d9-10-gear-based-core-highest-risk)
- [x] **Sprint 6 (ngày 11–12) — HELLO và tinh chỉnh.** Trao đổi pin bằng HELLO có thời gian truyền, kiểm thử cutoff và năng lượng, chạy 320 lượt đo trên năm seed và chốt tham số. [Kết quả và lệnh tái lập](#kết-quả-và-cách-tái-lập-sprint-6)
- [x] **Sprint 7 (ngày 13–14) — Thực nghiệm và phân tích.** Hoàn thành 2.430 phép đo trên 30 seed, 21 đối chiếu FND theo cặp, 11 mức α và 9 hình. [Bảng kết quả và dữ liệu](results/sprint7/README.md)
- [x] **Sprint 8 (ngày 15–16) — Báo cáo và bảo vệ.** Hoàn tất [báo cáo 16 trang](REPORT.pdf), [10 slide có ghi chú](slides.pptx) và [13 câu hỏi bảo vệ](DEFENSE.md). Đã tập thử bằng giọng đọc tiếng Việt tổng hợp và kiểm chứng lệnh tái lập trong môi trường mới.

### Tái lập toàn bộ thực nghiệm bằng một lệnh

Từ thư mục gốc trên Linux, macOS hoặc WSL, dùng Bash, GNU Make và Python 3.11 trở lên có `venv` và `ensurepip`.

```sh
make -j2 reproduce
```

Lệnh này tạo hoặc dùng lại `.venv`, cài các package trong `requirements.txt`, chạy `pip check` và toàn bộ kiểm thử. Khi các bước kiểm tra đạt, Make chạy hai nhóm thí nghiệm song song. Nếu cần chọn trình thông dịch, thêm `PYTHON=python3.13`. Sprint 7 mặc định dùng bốn tiến trình, có thể chỉnh bằng `SPRINT7_WORKERS=10`.

| Kết quả mới | Nội dung |
| --- | --- |
| `reproduced/sprint6_*.csv` | 320 lượt đo trên seed 0–4 qua bốn giai đoạn tinh chỉnh. |
| `reproduced/sprint7/` | 2.430 lượt đo trên seed 100–129, 12.000 quan sát pin, các bảng thống kê, báo cáo và hai tệp manifest. |
| `reproduced/sprint7/figures/` | Chín hình, gồm chênh lệch FND theo cặp, đường cong α và bản đồ pin. |

Tổng cộng có **2.750 lượt đo**. Chọn `REPRO_DIR` trỏ đến một thư mục mới để chạy từ đầu. Nếu bị gián đoạn, chạy lại cùng lệnh và cùng thư mục. Sprint 6 chạy lại bốn giai đoạn. Sprint 7 kiểm tra từng checkpoint trước khi dùng lại. Có thể dựng lại riêng các bảng và hình bằng `.venv/bin/python -m src.sprint7 analyze --output-dir reproduced/sprint7`.

Các bản đã công bố được giữ trong `results/` và `figures/`. Mã mô phỏng thay đổi làm đổi mã nhận dạng lượt chạy Sprint 7. Khi trừ hai thời điểm chính xác trước khi đổi sang số thực, độ trễ trung bình mỗi lượt lệch dưới 5 × 10⁻¹⁴ s so với bản đã công bố. Các trường đo còn lại khớp hoàn toàn. Chạy lại từ checkpoint tạo đủ 18 tệp Sprint 7 giống từng byte. [Cách đối chiếu với bản đã công bố](SPRINT_REVIEW.md#verification-after-corrections)

Các ví dụ lịch sử dùng mã và cấu hình tại thời điểm kết thúc [Sprint 4](plan.md#s4-d7-8-mte-and-aodv) và [Sprint 5](plan.md#s5-d9-10-gear-based-core-highest-risk).

### Tái lập thực nghiệm Sprint 7

Trên 30 seed mặc định, FND trung bình của GEAR là **1.127,3 s**, của MTE là **457,4 s**. Chênh lệch theo cặp đạt **669,9 s** (CI 95% từ 579,6 đến 760,2 s). GEAR đạt PDR 99,13% và độ trễ 96,8 ms trên cửa sổ chung. Khảo sát riêng chọn α = 0,1. [Hiệu số FND](results/sprint7/paired_fnd.csv) - [Lưới α](results/sprint7/alpha_selection.csv) - [Bản đồ pin](figures/sprint7/residual_energy.png)

Hình dùng trong báo cáo nằm ở [figures/report/](figures/report/), mỗi hình một ý. Lệnh `make report-figures` chạy lại dữ liệu phụ trong [results/report/](results/report/) rồi vẽ lại các hình này từ kết quả Sprint 7 đã công bố.

Để cập nhật trực tiếp bộ kết quả Sprint 7 trong `results/sprint7/` và `figures/sprint7/`, chạy lệnh sau từ thư mục gốc.

```sh
make sprint7
```

Lệnh này chạy so sánh chính, khảo sát α, phân tích theo cặp và dựng hình. Runner mặc định dùng tối đa bốn tiến trình. Có thể xem trước ma trận, chỉ chạy mô phỏng với số tiến trình tùy chọn, hoặc dựng lại thống kê và hình từ CSV:

```sh
.venv/bin/python -m src.sprint7 plan
.venv/bin/python -m src.sprint7 run --workers 4
.venv/bin/python -m src.sprint7 analyze
```

Bảy kịch bản thay lần lượt số node (50, 100, 200), vị trí sink (tâm hoặc (110, 50) m), chu kỳ phát (1, 5, 10 s) và pin ban đầu (0,5 hoặc 2 J). Mỗi kịch bản dùng 30 seed 100–129 cho cả bốn giao thức, R = 25 m và α chính = 0,25. Khảo sát độ nhạy riêng dùng 11 mức α cách nhau 0,1. Mỗi tập so sánh có cutoff riêng theo seed: FND sớm nhất của bốn giao thức chính, hoặc của 11 cấu hình GEAR và ba giao thức cơ sở trong khảo sát. Cutoff được lưu cả tử số và mẫu số.

Nếu bị ngắt, chạy lại cùng lệnh. Mỗi phép đo hoàn tất có checkpoint kèm checksum trong `results/sprint7/.checkpoints/`. Runner kiểm tra cấu hình, phiên bản mã, seed và cutoff trước khi tái dùng. Để chạy thử trên một seed mà vẫn giữ nguyên bộ kết quả đã công bố, dùng lệnh dưới đây.

```sh
.venv/bin/python -m src.sprint7 all --seeds 100 --scenarios default outside --output-dir reproduced/pilot
```

Lần chạy thử này tạo 41 dòng đo và 400 quan sát cảm biến. Một seed chưa đủ để ước lượng khoảng tin cậy hay kiểm định theo cặp nên các ô tương ứng để trống. Khi thay đổi tập kịch bản, bước phân tích chỉ xóa báo cáo và hình không còn áp dụng nếu checksum khớp bản đã tạo lần trước. Tệp đã sửa, liên kết tượng trưng và tệp không xác minh được vẫn được giữ khi dọn kết quả cũ.

Bộ đầy đủ gồm 840 lượt tuổi thọ chính, 330 lượt tuổi thọ khảo sát α, 840 lượt đo chung chính và 420 lượt đo chung khảo sát. Các lượt giao thức cơ sở có cùng cấu hình, seed và cutoff có thể dùng chung một phép mô phỏng. Tệp `manifest.json` ghi cấu hình, phiên bản bộ mô phỏng và checksum của hai bảng đo; bước phân tích kiểm tra các checksum trước khi dựng hình.

### Kết quả và cách tái lập Sprint 6

Chạy trên 5 seed **0–4**, mỗi seed dùng cùng topology cho mọi cấu hình: 100 cảm biến, vùng 100 × 100 m, sink ở tâm, R = 25 m, T = 5 s, E0 = 0,5 J, bitrate 250 kbps. Lượt đầu chạy mỗi cấu hình đến FND riêng. Lượt sau dựng lại mạng và giao thức rồi đo trên cửa sổ chung, kết thúc tại FND sớm nhất trong tập so sánh. Cutoff theo seed lần lượt là **310,032; 385,048; 340,096; 345,048; 345,048 s**. Các bảng là trung bình theo seed; chỉ FND lấy từ lượt tuổi thọ riêng, các chỉ số còn lại đều lấy từ cửa sổ chung. Gói tin đang chờ hoặc truyền dở vẫn nằm trong mẫu số PDR.

| Giao thức | FND riêng (s) | PDR chung | Trễ (ms) | Năng lượng/gói tin được phân phát (mJ) | Tổng năng lượng (J) | Điều khiển (J) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Shortest-hop | 349,064 | 99,1016% | 100,840 | 0,7369 | 5,0312 | 0 |
| MTE | 458,080 | 99,2418% | 74,740 | 0,7340 | 5,0186 | 0 |
| AODV | 428,042 | 98,8498% | 76,783 | 1,1823 | 8,0636 | 3,0161 |
| GearLite, α = 0,25, H = 5 | 1.000,397 | 98,9818% | 119,301 | 0,9003 | 6,1378 | 0,07036 |

GearLite đạt FND gấp khoảng **2,18 lần MTE**, đổi lại trễ và năng lượng/gói tin cao hơn. Đây là kết quả thử 5 seed; khảo sát 30 seed, khoảng tin cậy 95% và kiểm định theo cặp thuộc Sprint 7.

HELLO được tạo ở vòng H, 2H, … với vòng 1 bắt đầu tại t = T. Mỗi cảm biến sống chụp giá trị pin lúc tạo gói tin, rồi đợi FIFO radio và truyền trong `hello_bits / bitrate_bps`; sink không phát HELLO. Mỗi cảm biến lưu bảng riêng `e_est[i][j]`, khởi tạo bằng E0, và chỉ cập nhật khi nhận xong HELLO của node kề. Cập nhật sớm hơn sẽ dùng thông tin mà bên nhận chưa biết. Bảng có thể cũ giữa hai lần nhận, thêm cả thời gian chờ radio. Cả ngưỡng θ và chi phí relay đều dùng pin ước lượng; trạng thái sống vẫn được kiểm tra trực tiếp. Tỷ lệ pin của sink là 1 và trường hợp pin vô hạn không tạo `NaN`.

Gói tin chưa hoàn tất tại cutoff không đổi bảng pin và chưa bị tính năng lượng. Gói tin hoàn tất đúng cutoff vẫn được xử lý, kể cả gói tin làm cạn pin. Broadcast đi qua helper năng lượng chung: một TX ở R và một RX cho mỗi node kề còn sống; sink không bị trừ pin. Với HELLO 64 bit, R = 25 m và 250 kbps, thời gian phát là **0,256 ms**, TX **3,6 µJ**, mỗi RX **3,2 µJ**, trước khi giới hạn theo pin còn lại.

Quét α đầu tiên với H = 10 chọn α = 0,25: FND 885,2432 s, PDR 99,0084%, trễ 126,405 ms. Sau khi thử từng tham số và đổi H thành 5, đã quét lại đủ năm mức α:

| α, H = 5 | FND riêng (s) | PDR chung | Trễ (ms) | Năng lượng/gói tin được phân phát (mJ) |
| --- | ---: | ---: | ---: | ---: |
| 0 | 954,1728 | 98,9399% | 236,535 | 1,8447 |
| **0,25** | **1.000,3968** | **98,9818%** | **119,301** | **0,9003** |
| 0,5 | 908,1632 | 99,1593% | 81,781 | 0,7753 |
| 0,75 | 813,1249 | 99,2600% | 78,499 | 0,7565 |
| 1 | 704,1665 | 99,2204% | 83,921 | 0,7515 |

MTE có PDR baseline tốt nhất là 99,2418%; ngưỡng chấp nhận là **98,2418%**, thấp hơn tối đa 1 điểm phần trăm. Tất cả mức α đều đạt ngưỡng, α = 0,25 có FND trung bình cao nhất. Cấu hình đã ghi vào [configs/base.yaml](configs/base.yaml):

| Tham số | Các mức đã thử | FND trung bình tương ứng (s) | Giá trị chốt và lý do |
| --- | --- | --- | --- |
| H | 5 / 10 / 20 | 1.000,3968 / 885,2432 / 660,4160 | **5**: thông tin mới hơn giúp tăng FND; điều khiển tăng từ 0,03303 lên 0,07036 J trên cửa sổ chung. |
| θ | 0,1 / 0,2 / 0,3 | 885,2432 / 885,2432 / 883,1728 | **0,2**: 0,1 không tăng FND, 0,3 giảm nhẹ. |
| PENALTY | 0,1 / 0,2 / 0,4 | 885,2432 / 885,2432 / 885,2432 | **0,2**: các mức khác không cải thiện chỉ số trong năm seed này. |
| TTL | 15 / 20 / 25 | 885,2592 / 885,2432 / 885,2432 | **20**: TTL 15 gây 28 gói tin rơi do TTL ở seed 3 trước FND riêng; tăng FND chỉ 0,016 s trung bình. |
| `hello_bits` | 64 | — | **64 bit**: đã đối chiếu đúng thời gian và năng lượng theo công thức. |

Mỗi phép thử ở bảng trên chỉ thay một tham số quanh α = 0,25, H = 10, θ = 0,2, PENALTY = 0,2, TTL = 20. PDR trên cửa sổ chung không đổi khi thay θ, PENALTY hoặc TTL; khác biệt của θ và TTL xuất hiện muộn hơn trong lượt đo tuổi thọ. Giảm H làm thông tin mới hơn nhưng tăng năng lượng điều khiển và thời gian chiếm radio; tăng H tiết kiệm overhead nhưng định tuyến theo pin cũ lâu hơn. Ở phiên bản `2fcd92b`, [đợt thử cuối có HELLO](results/sprint6_trial.csv) cho FND **1.000,3968 s**, PDR **98,9818%** và độ trễ **119,301 ms**.

Đã truy nguyên chi phí AODV: mỗi nguồn discovery đúng hai lần do timeout cố định 300 s, tổng 200 discovery và 20.000 RREQ broadcast trước FND riêng ở mỗi seed. Một đợt discovery cho 100 nguồn tốn 1,55–1,72 J riêng RREQ, cùng bậc với ước lượng 2 J trong kế hoạch; hai đợt cộng RREP tốn trung bình 3,20546 J. Tỷ lệ 4% trong kế hoạch dùng 50 J pin ban đầu làm mẫu số, còn tỷ lệ điều khiển trong năng lượng đã tiêu hao dùng mẫu số nhỏ hơn. Trung bình trên cửa sổ chung là 3,01606 J vì seed 0 chưa hoàn tất đợt flood thứ hai tại cutoff.

Các gói tin AODV rơi `no_route` đã được kiểm tra theo nguồn và thời điểm: 25 / 13 / 16 / 22 / 31 gói tin ở seed 0–4 do route cache hết hạn khi gói tin đang tại relay, quanh t = 305 s. Đây là giới hạn của AODV timeout cố định hiện có, không có cơ chế gia hạn tuyến đang hoạt động. GearLite không có gói tin rơi theo bốn nguyên nhân trên cửa sổ chung; phần thiếu của PDR là các gói tin còn dở tại cutoff. Xem [phân tích và cả hai bảng quét α trong plan.md](plan.md#s6-d11-12-hello-trial-runs-tune-and-freeze).

CSV tách riêng khỏi Sprint 5, tổng cộng **320 lượt đo**, gồm 160 lượt đến FND và 160 lượt trên cửa sổ chung:

- [Quét α ban đầu, H = 10 — 80 dòng](results/sprint6_initial.csv).
- [Thử từng tham số — 120 dòng](results/sprint6_tuning.csv).
- [Quét lại α, H = 5 — 80 dòng](results/sprint6_alpha_h5.csv).
- [So sánh bốn giao thức đã chốt — 40 dòng](results/sprint6_trial.csv).

Mỗi dòng ghi seed, cấu hình thực tế, loại lượt đo, cutoff, FND, PDR, trễ, năng lượng data/control/tổng, năng lượng/gói tin được phân phát, số gói tin theo từng nguyên nhân và số gói tin còn dở. CSV AODV còn ghi số lần tìm tuyến theo nguồn, số lần phát RREQ và chi phí lý thuyết `aodv_one_flood_j`. Chỉ số này tính trung bình cho một lần phát tán RREQ, với trọng số bằng nhau cho mỗi nguồn. Sink chỉ trả lời nên mỗi nguồn chỉ phát tán trong thành phần liên thông của nó khi bỏ sink khỏi đồ thị ban đầu. `fnd_s` để trống nếu lượt cửa sổ chung chưa có node chết; `lifetime_fnd_s` lưu FND từ lượt tuổi thọ riêng. Runner kiểm tra bảo toàn năng lượng ở mỗi lượt. CSV Sprint 5 được giữ nguyên; muốn tái lập hành vi pin tức thời của Sprint 5 cần dùng mã tại `0c5af65`.

Chạy từ thư mục gốc với môi trường dự án đã kích hoạt; các lệnh mặc định dùng đúng seed 0–4. Runner dựng lại cấu hình tham chiếu H = 10 cho hai lệnh đầu dù `base.yaml` đã chốt H = 5.

```sh
python -m src.sprint6 --stage initial --output reproduced/sprint6_initial.csv
python -m src.sprint6 --stage tune --alpha 0.25 --output reproduced/sprint6_tuning.csv
python -m src.sprint6 --stage resweep --hello 5 --output reproduced/sprint6_alpha_h5.csv
python -m src.sprint6 --stage final --alpha 0.25 --hello 5 --output reproduced/sprint6_trial.csv
```

Khi kết thúc Sprint 6 tại `2fcd92b`, cả **102 kiểm thử mục tiêu** và **123 kiểm thử toàn bộ** đều đạt. Lệnh `pip check` không phát hiện xung đột và `git diff --check` cũng đạt. Đã kiểm tra 320 dòng về topology cùng seed, cutoff theo cặp, số gói tin và ledger năng lượng; sai số bảo toàn lớn nhất là **3,35 × 10⁻¹¹ J**. Có 120 lượt đo cấu hình lặp lại giữa các giai đoạn cho kết quả trùng khớp hoàn toàn. Test runner cũng xác nhận hai lần xuất CSV cùng cấu hình/seed có byte giống nhau. Không quan sát test lỗi sẵn có hoặc flaky. Format, lint, typecheck và build: N/A theo quy ước repo. Protocol được chốt sau Sprint 6; từ đây chỉ sửa lỗi. Sprint 7 mở rộng lên 30 seed và quét α với bước 0,1.

```sh
.venv/bin/python -m pytest tests/test_environment.py tests/test_config.py tests/test_gear_hello.py tests/test_gear_lite.py tests/test_mte_aodv.py tests/test_simulation.py tests/test_sprint6.py -q
make check PYTHON=.venv/bin/python
```

Tham số `PYTHON` ở lệnh kiểm tra trên chọn Python 3.13.7 trong `.venv`, cần thiết trên máy chạy Sprint 6 vì `python3` hệ thống là 3.10.12.

### Tiêu chí hoàn thành dự án

- [x] Chạy cả bốn giao thức trên cùng cấu trúc mạng, seed và mô hình năng lượng.
- [x] Vượt qua các kiểm thử ở mục 7.6 của kế hoạch và xác nhận tính bảo toàn năng lượng.
- [x] Dùng 30 seed cho mỗi cấu hình chính và ghi số seed cùng khoảng tin cậy 95% trên mọi biểu đồ.
- [x] Trình bày đầy đủ kết quả khảo sát α và chọn α theo tiêu chí PDR trong kế hoạch.
- [x] Nêu các điểm giản lược của AODV và các giả định về kênh truyền, lớp MAC trong báo cáo.
- [x] Nêu lý do loại ARPEES trong báo cáo.
- [x] Xác minh tài liệu tham khảo được trích dẫn trong báo cáo.
- [x] Kiểm chứng [lệnh tái lập toàn bộ thí nghiệm](#tái-lập-toàn-bộ-thực-nghiệm-bằng-một-lệnh) trong môi trường mới.

## Công nghệ sử dụng

| Tên | Phiên bản |
| --- | --- |
| Python (kèm `venv`) | 3.13.7 |
| SimPy | 4.1.1 |
| NetworkX | 3.5 |
| NumPy | 2.3.5 |
| pandas | 2.3.3 |
| Matplotlib | 3.10.8 |
| PyYAML | 6.0.3 |
| SciPy | 1.16.3 |
| pytest | 9.0.3 |
| GNU Make | 4.4.1 |
| Bash | 5.2.37 |

## Bắt đầu

Cài Python 3.11 trở lên có `venv` và `ensurepip`, rồi chạy từ thư mục gốc của dự án.

```sh
python -m src.bootstrap
```

Trên Windows PowerShell, dùng `py -3 -m src.bootstrap` nếu Python được gọi bằng `py`. Nếu máy dùng tên `python3`, chạy `python3 -m src.bootstrap`.

Lệnh tự tạo hoặc dùng lại `.venv`, cài thư viện, chạy `pip check` và `pytest`, rồi xuất kết quả mô phỏng 100 node với seed 7 vào `results/sprint3_demo.csv`.

Dùng `python -m src.bootstrap --setup-only` để chỉ chuẩn bị môi trường, hoặc `python -m src.bootstrap --check-only` để kiểm tra môi trường và chạy test mà không xuất CSV mẫu.

Trên Linux, macOS hoặc WSL, dùng Bash và GNU Make để mở phiên làm việc tương tác với môi trường ảo đã kích hoạt.

```sh
make up
```

Gõ `exit` để quay lại shell ban đầu.

## Các lệnh Make

| Lệnh | Công dụng |
| --- | --- |
| `make setup` | Tạo môi trường ảo `.venv/` và cài các thư viện trong `requirements.txt`. |
| `make up` | Chạy bước thiết lập nếu cần, sau đó mở Bash với môi trường ảo đã kích hoạt. |
| `make check` | Chuẩn bị môi trường, kiểm tra các package phụ thuộc bằng `pip check` và chạy toàn bộ kiểm thử bằng `pytest`. |
| `make help` hoặc `make` | Hiển thị danh sách lệnh và mô tả ngắn cho từng lệnh. |
| `make sprint7` | Tiếp tục thí nghiệm 30 seed từ checkpoint và cập nhật trực tiếp các bảng, hình đã công bố. |
| `make report-figures` | Tạo lại dữ liệu phụ trong `results/report/` và các hình đơn trong `figures/report/`. Mất vài phút. |
| `make -j2 reproduce` | Kiểm thử, tái lập bốn giai đoạn Sprint 6 và toàn bộ Sprint 7 trong `reproduced/`. |

Để chọn phiên bản Python khi tạo môi trường ảo lần đầu, dùng `make setup PYTHON=python3.11` hoặc chạy `python3.11 -m src.bootstrap` trực tiếp. Trên Windows, dùng `py -3.11 -m src.bootstrap`.

### Khắc phục lỗi thiết lập

- **Thiếu `venv` hoặc `ensurepip`.** Trên Ubuntu hoặc Debian, cài `python3-venv` hoặc package tương ứng với phiên bản Python đang dùng.
- **Môi trường ảo bị lỗi hoặc cần đổi phiên bản Python.** Đổi tên `.venv`, rồi chạy lại lệnh thiết lập bằng phiên bản Python mong muốn.
- **Cài thư viện thất bại.** Kiểm tra lỗi đầu tiên do pip báo và kết nối đến kho package. Nếu cài ngoại tuyến, đặt `PIP_NO_INDEX=1` và trỏ `PIP_FIND_LINKS` đến thư mục chứa các tệp wheel trước khi chạy lại.

## Tài liệu

- [Báo cáo bài tập lớn, bản Word đang viết](report/bao_cao.docx)
- [Đặc tả mô phỏng và kế hoạch thực hiện](plan.md)
- [Hướng dẫn đóng góp](AGENTS.md)
