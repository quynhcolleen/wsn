# Định tuyến đa chặng trong mạng cảm biến không dây

Bài tập lớn môn Mạng máy tính (ET4230) dùng mô phỏng để nghiên cứu cách chọn đường truyền từ các node cảm biến đến sink khi pin dần cạn. Bộ mô phỏng sự kiện rời rạc được viết bằng Python, có tính năng lượng phát, năng lượng thu và việc mất kết nối khi node hết pin.

Nhóm so sánh năm giao thức trên cùng các mạng ngẫu nhiên:

| Giao thức | Cách chọn đường | Xét pin |
| --- | --- | --- |
| Shortest-hop | Ít hop tới sink nhất | Không |
| MTE | Tổng năng lượng truyền thấp nhất | Không |
| AODV rút gọn | Hỏi đường khi cần, dùng tuyến tới sink sớm nhất | Không |
| GEAR | Kết hợp quãng đường còn lại và pin của node kề | Có |
| ARPEES | Hỏi mức pin của node kề rồi chọn node chuyển tiếp | Có |

GEAR là phiên bản do nhóm dựng dựa trên GEAR gốc. ARPEES chỉ gồm phần chọn node chuyển tiếp, không có phần phân cụm theo sự kiện.

Bốn tiêu chí đánh giá:

- **FND (s):** thời điểm node cảm biến đầu tiên hết pin.
- **PDR (%):** số gói tin tới sink chia cho số gói tin đã tạo.
- **Độ trễ (ms):** thời gian trung bình từ lúc tạo gói tin đến lúc gói tin tới sink.
- **Năng lượng mỗi gói tin (mJ):** tổng năng lượng các node cảm biến đã dùng chia cho số gói tin tới sink.

## Kết quả

Mạng mặc định gồm 100 node trong vùng 100 × 100 m, sink ở tâm, tầm phát 25 m, chu kỳ gửi 5 s và pin ban đầu 0,5 J. Mỗi giao thức chạy trên cùng 30 seed, từ 100 đến 129. Số trong bảng là trung bình của 30 seed, kèm CI 95% trong ngoặc.

FND đo trong lượt chạy riêng của từng giao thức. PDR, độ trễ và năng lượng mỗi gói tin đo trên cửa sổ chung, kết thúc tại FND sớm nhất của năm giao thức trên cùng seed.

| Giao thức | FND (s) | PDR (%) | Độ trễ (ms) | Năng lượng mỗi gói tin (mJ) |
| --- | ---: | ---: | ---: | ---: |
| Shortest-hop | 351,9 (323,7 đến 380,1) | 99,25 (99,03 đến 99,46) | 98,3 (91,7 đến 104,9) | 0,720 (0,705 đến 0,735) |
| MTE | 457,4 (421,0 đến 493,8) | 99,32 (99,10 đến 99,55) | 73,3 (68,6 đến 78,0) | 0,717 (0,702 đến 0,732) |
| AODV rút gọn | 411,3 (371,4 đến 451,2) | 99,32 (99,09 đến 99,55) | 76,7 (71,4 đến 82,0) | 0,971 (0,940 đến 1,001) |
| GEAR | 1127,3 (1022,3 đến 1232,4) | 99,16 (98,97 đến 99,34) | 96,9 (87,7 đến 106,0) | 0,847 (0,807 đến 0,887) |
| ARPEES | 1083,9 (998,4 đến 1169,3) | 99,26 (99,02 đến 99,50) | 82,0 (77,3 đến 86,7) | 1,092 (1,067 đến 1,116) |

Sáu kịch bản còn lại đổi số node, vị trí sink, chu kỳ gửi hoặc pin ban đầu. Mỗi ô dưới đây ghi FND trung bình, rồi tới PDR tính tới FND của chính giao thức đó.

| Kịch bản | Shortest-hop | MTE | AODV rút gọn | GEAR | ARPEES |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mặc định | 351,9 s, 99,34% | 457,4 s, 99,50% | 411,3 s, 99,55% | 1127,3 s, 99,81% | 1083,9 s, 96,69% |
| 50 node | 455,7 s, 99,45% | 543,7 s, 99,54% | 565,2 s, 99,57% | 881,1 s, 99,73% | 924,9 s, 95,02% |
| 200 node | 229,1 s, 98,86% | 344,1 s, 99,24% | 241,8 s, 99,07% | 971,4 s, 99,79% | 1010,7 s, 98,75% |
| Sink ở (110, 50) m | 110,3 s, 97,10% | 139,3 s, 97,29% | 177,4 s, 98,59% | 235,1 s, 98,54% | 302,4 s, 81,58% |
| Chu kỳ gửi 1 s | 70,5 s, 99,34% | 91,5 s, 99,50% | 82,3 s, 99,55% | 226,8 s, 99,81% | 216,8 s, 96,69% |
| Chu kỳ gửi 10 s | 703,8 s, 99,34% | 914,7 s, 99,50% | 822,4 s, 99,55% | 2254,3 s, 99,81% | 2167,7 s, 96,69% |
| Pin ban đầu 2 J | 1400,1 s, 99,86% | 1821,9 s, 99,86% | 1681,2 s, 99,85% | 4671,1 s, 99,95% | 4429,9 s, 96,18% |

Hai giao thức xét pin có FND cao hơn ba giao thức còn lại ở cả bảy kịch bản, với p sau tinh chỉnh Holm dưới 0,05. Đổi lại, gói tin của GEAR tới chậm hơn và tốn nhiều năng lượng hơn so với MTE. ARPEES làm mất nhiều gói tin hơn vì có thể chọn lại node mà gói tin đã đi qua. Khi mọi node kề đều tốn pin để nghe gói tin, thứ hạng đảo lại và Shortest-hop có FND cao nhất.

- [Bảng kết quả đầy đủ và mô tả dữ liệu](results/final/README.md)
- [Từng lượt chạy](results/final/measurements.csv) - [So sánh từng cặp](results/final/pairwise.csv) - [Phép thử độ nhạy](results/final/extended/README.md)
- [Hình của năm giao thức](figures/final/)
- Tham số: [configs/extended.yaml](configs/extended.yaml) cho bộ năm giao thức, [configs/base.yaml](configs/base.yaml) cho thí nghiệm bốn giao thức trước đó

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
| `make final-figures` | Vẽ lại hình của năm giao thức vào `figures/final/` từ các CSV có sẵn. Mất dưới một phút. |
| `make reproduce-final` | Kiểm thử rồi chạy lại mọi thí nghiệm của năm giao thức vào `reproduced/final/`. Mất khoảng 3,5 giờ. |
| `make sprint7` | Chạy tiếp thí nghiệm bốn giao thức từ checkpoint và cập nhật trực tiếp các bảng, hình trong `results/sprint7/` và `figures/sprint7/`. |
| `make report-figures` | Tạo lại dữ liệu phụ trong `results/report/` và các hình đơn trong `figures/report/`. Mất vài phút. |
| `make -j2 reproduce` | Kiểm thử rồi chạy lại thí nghiệm bốn giao thức vào `reproduced/`. Mất khoảng 1 giờ. |
| `make package` | Gom bài nộp vào `nop_bai/` và nén thành zip. Cần `SEMESTER` (mã học kỳ) và `REPORT` (file PDF báo cáo). |
| `make web-data` | Chạy lại bộ mô phỏng để ghi dữ liệu cho web vào `../mophongwsn/src/data/` (đổi thư mục web bằng `WEB_DIR`). Mất vài phút. |

Để chọn phiên bản Python khi tạo môi trường ảo lần đầu, dùng `make setup PYTHON=python3.11` hoặc chạy `python3.11 -m src.bootstrap` trực tiếp. Trên Windows, dùng `py -3.11 -m src.bootstrap`.

## Tái lập thực nghiệm

Kết quả trong báo cáo đã có sẵn ở `results/final/`, nên có thể vẽ lại hình mà không phải chạy lại mô phỏng:

```sh
make final-figures
```

Để chạy lại toàn bộ thí nghiệm của năm giao thức từ đầu:

```sh
make reproduce-final
```

Lệnh này ghi vào `reproduced/final/` và không đụng tới kết quả đã công bố. Thời gian khoảng 3,5 giờ được ước tính từ lần chạy trên máy 12 luồng với 8 tiến trình. Đổi số tiến trình bằng `FINAL_WORKERS=4`.

Thí nghiệm trước đó gồm bốn giao thức, chưa có ARPEES và dùng cấu hình AODV chưa tinh chỉnh, nên số liệu AODV khác bảng ở trên. Chạy lại phần này bằng:

```sh
make -j2 reproduce
```

Để chạy thử nhanh trên một seed:

```sh
.venv/bin/python -m src.progress sprint7 all --seeds 100 --scenarios nodes50 --output-dir reproduced/pilot
```

Một seed chưa đủ để ước lượng khoảng tin cậy nên các ô tương ứng để trống.

### Theo dõi tiến độ

Các lệnh chạy dài hiện progress bar gồm số việc đã xong, thời gian đã chạy và thời gian còn lại ước tính. Lúc đầu, hoặc khi dùng lại checkpoint, phần ước tính có thể lệch nhiều.

```text
  final 1/4 main comparison  ━━━━━━━━━━━━━━━━━━━─────────────   60%  126/210  0:41:10  left ~0:27:30
```

Mỗi lần chạy tạo một file trong `logs/`, ghi lệnh đã dùng, phiên bản Python, thời điểm xong từng việc và lỗi nếu có. Đổi thư mục bằng `LOG_DIR`. Để xem log từ cửa sổ khác:

```sh
tail -f logs/*.log
```

Khi dùng `make -j2`, tiến độ được in thành từng dòng để hai thí nghiệm không ghi đè lên nhau.

Nếu bị ngắt giữa chừng, chạy lại cùng lệnh. Các lượt đã xong được lưu thành checkpoint và được kiểm tra checksum trước khi dùng lại. Riêng phần tinh chỉnh GEAR (`sprint6`) và `report_data` không có checkpoint nên phải chạy lại từ đầu.

## Web mô phỏng

Web nằm ở thư mục `../mophongwsn` và phát lại các lượt chạy do bộ mô phỏng Python ghi sẵn. Dữ liệu đã có sẵn trong `src/data/` của web, nên không phải chạy lại bộ mô phỏng. `make run` tự cài thư viện ở lần đầu rồi mở web trong trình duyệt, còn `make build` dựng thành một file `dist/index.html` mở được khi không có mạng. Máy cần có Node.js 20 trở lên.

```sh
cd ../mophongwsn && make run
```

## Khắc phục lỗi thiết lập

- **Thiếu `venv` hoặc `ensurepip`.** Trên Ubuntu hoặc Debian, cài `python3-venv` hoặc package tương ứng với phiên bản Python đang dùng.
- **Môi trường ảo bị lỗi hoặc cần đổi phiên bản Python.** Đổi tên `.venv`, rồi chạy lại lệnh thiết lập bằng phiên bản Python mong muốn.
- **Cài thư viện thất bại.** Kiểm tra lỗi đầu tiên do pip báo và kết nối đến kho package. Nếu cài ngoại tuyến, đặt `PIP_NO_INDEX=1` và trỏ `PIP_FIND_LINKS` đến thư mục chứa các tệp wheel trước khi chạy lại.
