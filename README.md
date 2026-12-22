# Định tuyến đa chặng trong mạng cảm biến không dây

Đồ án cuối kỳ môn Mạng máy tính dùng mô phỏng để nghiên cứu cách chọn đường truyền từ các node cảm biến đến sink khi pin dần cạn. Đồ án so sánh bốn phương pháp định tuyến (đường đi Shortest-hop, MTE, AODV rút gọn và phương pháp dựa trên GEAR) theo tỷ lệ phân phát gói tin thành công (PDR), độ trễ, năng lượng tiêu thụ và thời gian đến khi node đầu tiên hết pin (FND).

## Benchmark

Kịch bản mặc định gồm 100 node trong vùng 100 × 100 m, sink ở tâm, R = 25 m, chu kỳ phát 5 s, pin ban đầu 0,5 J và GEAR dùng α = 0,25. Mỗi giao thức chạy trên cùng 30 seed (100–129). Số trong bảng là trung bình, kèm CI 95% trong ngoặc. FND đo trong lượt chạy riêng của từng giao thức. Các chỉ số còn lại đo trên cửa sổ chung, kết thúc tại FND sớm nhất của bốn giao thức trên cùng seed.

| Giao thức | FND (s) | PDR (%) | Độ trễ (ms) | Năng lượng/gói tin được phân phát (mJ) | Năng lượng điều khiển (J) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shortest-hop | 351,9 (323,7–380,1) | 99,21 (99,00–99,43) | 98,3 (91,7–104,9) | 0,720 (0,705–0,735) | 0 |
| MTE | 457,4 (421,0–493,8) | **99,29** (99,07–99,51) | **73,3** (68,6–78,0) | **0,717** (0,702–0,732) | 0 |
| AODV rút gọn | 399,3 (362,3–436,2) | 99,08 (98,86–99,31) | 77,2 (71,9–82,4) | 1,119 (1,092–1,145) | 2,626 (2,329–2,923) |
| GEAR | **1.127,3** (1.022,3–1.232,4) | 99,13 (98,94–99,31) | 96,8 (87,6–106,0) | 0,846 (0,806–0,886) | 0,068 (0,062–0,073) |

GEAR kéo dài FND gấp khoảng 2,5 lần MTE. So theo cặp trên cùng seed, chênh lệch FND là **+669,9 s** (CI 95% từ 579,6 đến 760,2 s) và GEAR thắng cả 30/30 seed. Đổi lại, độ trễ của GEAR cao hơn MTE 23,5 ms và năng lượng mỗi gói tin cao hơn 0,129 mJ. PDR của bốn giao thức chênh nhau dưới 0,3 điểm phần trăm.

Ở mọi kịch bản còn lại, GEAR có FND cao hơn giao thức cơ sở tốt nhất. Đây là chênh lệch theo cặp so với giao thức cơ sở có FND trung bình cao nhất:

| Kịch bản | Giao thức cơ sở | Δ FND (s) | CI 95% (s) | Thắng/hòa/thua | Δ PDR (điểm %) |
| --- | --- | ---: | ---: | ---: | ---: |
| Mặc định | MTE | +669,9 | 579,6 … 760,2 | 30/0/0 | −0,17 |
| 50 node | AODV | +321,0 | 229,4 … 412,6 | 28/0/2 | +0,22 |
| 200 node | MTE | +627,3 | 558,5 … 696,1 | 30/0/0 | −0,21 |
| Sink ở (110, 50) m | AODV | +57,7 | 39,3 … 76,0 | 30/0/0 | −1,12 |
| Chu kỳ phát 1 s | MTE | +135,2 | 117,5 … 152,9 | 30/0/0 | −0,17 |
| Chu kỳ phát 10 s | MTE | +1.339,6 | 1.159,0 … 1.520,1 | 30/0/0 | −0,15 |
| Pin ban đầu 2 J | MTE | +2.849,3 | 2.514,7 … 3.183,8 | 30/0/0 | −0,05 |

Mọi đối chiếu đều có ý nghĩa thống kê sau khi tinh chỉnh Holm (p ≤ 5 × 10⁻⁷). Khảo sát độ nhạy chọn α = 0,1, có FND 1.159,0 s và PDR 99,04%. Cả 11 mức α đều đạt ngưỡng PDR.

- [Bảng kết quả và mô tả dữ liệu](results/sprint7/README.md)
- [Hiệu số FND theo cặp](results/sprint7/paired_fnd.csv) - [Lưới α](results/sprint7/alpha_selection.csv) - [Bản đồ pin](figures/sprint7/residual_energy.png)
- Hình dùng trong báo cáo: [figures/report/](figures/report/), mỗi hình một ý.

Tham số đã chốt nằm trong [configs/base.yaml](configs/base.yaml).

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
| `make sprint7` | Chạy tiếp thí nghiệm chính 30 seed từ checkpoint và cập nhật trực tiếp các bảng, hình trong `results/sprint7/` và `figures/sprint7/`. |
| `make report-figures` | Tạo lại dữ liệu phụ trong `results/report/` và các hình đơn trong `figures/report/`. Mất vài phút. |
| `make -j2 reproduce` | Kiểm thử rồi tái lập toàn bộ thực nghiệm vào `reproduced/`. |

Để chọn phiên bản Python khi tạo môi trường ảo lần đầu, dùng `make setup PYTHON=python3.11` hoặc chạy `python3.11 -m src.bootstrap` trực tiếp. Trên Windows, dùng `py -3.11 -m src.bootstrap`.

## Tái lập thực nghiệm

Từ thư mục gốc trên Linux, macOS hoặc WSL, chạy:

```sh
make -j2 reproduce
```

Lệnh này chuẩn bị môi trường, chạy `pip check` và toàn bộ kiểm thử, rồi chạy song song hai nhóm thí nghiệm: các lượt tinh chỉnh tham số trên seed 0–4 và thí nghiệm chính trên seed 100–129. Tổng cộng có **2.750 lượt đo**, ghi vào `reproduced/` (đổi bằng `REPRO_DIR`). Thí nghiệm chính mặc định dùng bốn tiến trình, chỉnh bằng `SPRINT7_WORKERS=10`. Nếu bị gián đoạn, chạy lại cùng lệnh và cùng thư mục; các lượt đã xong có checkpoint kèm checksum và được kiểm tra trước khi dùng lại.

Có thể chạy riêng từng bước của thí nghiệm chính:

```sh
.venv/bin/python -m src.sprint7 plan
.venv/bin/python -m src.sprint7 run --workers 4
.venv/bin/python -m src.sprint7 analyze --output-dir reproduced/sprint7
```

`plan` in ma trận thí nghiệm, `run` chỉ chạy mô phỏng, `analyze` dựng lại bảng thống kê và hình từ CSV. Để chạy thử nhanh trên một seed mà không đụng vào bộ kết quả đã công bố:

```sh
.venv/bin/python -m src.sprint7 all --seeds 100 --scenarios default outside --output-dir reproduced/pilot
```

Một seed chưa đủ để ước lượng khoảng tin cậy nên các ô tương ứng để trống.

## Khắc phục lỗi thiết lập

- **Thiếu `venv` hoặc `ensurepip`.** Trên Ubuntu hoặc Debian, cài `python3-venv` hoặc package tương ứng với phiên bản Python đang dùng.
- **Môi trường ảo bị lỗi hoặc cần đổi phiên bản Python.** Đổi tên `.venv`, rồi chạy lại lệnh thiết lập bằng phiên bản Python mong muốn.
- **Cài thư viện thất bại.** Kiểm tra lỗi đầu tiên do pip báo và kết nối đến kho package. Nếu cài ngoại tuyến, đặt `PIP_NO_INDEX=1` và trỏ `PIP_FIND_LINKS` đến thư mục chứa các tệp wheel trước khi chạy lại.

## Tài liệu

- [Đặc tả mô phỏng và kế hoạch thực hiện](docs/plan.md)
- [Dàn ý báo cáo](docs/REPORT_OUTLINE.md)
- [Kịch bản bảo vệ](docs/DEFENSE.md)
- [Hướng dẫn đóng góp](AGENTS.md)
