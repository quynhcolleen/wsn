# Định tuyến đa chặng trong mạng cảm biến không dây

Đồ án cuối kỳ môn Mạng máy tính dùng mô phỏng để nghiên cứu cách chọn đường truyền từ các nút cảm biến đến nút thu khi pin dần cạn. Đồ án so sánh bốn phương pháp định tuyến (đường đi ít chặng nhất, MTE, AODV rút gọn và phương pháp dựa trên GEAR) theo tỷ lệ giao gói thành công (PDR), độ trễ, năng lượng tiêu thụ và thời gian đến khi nút đầu tiên hết pin.

## Kế hoạch và tiến độ

**Đã hoàn thành 5/8 sprint. Tiếp theo là Sprint 6.** [Kế hoạch chi tiết theo sprint](plan.md#9-sprint-plan-d1-to-d16)

- [x] **Sprint 1 (ngày 1–2) — Mô hình năng lượng và cấu hình.** Thiết lập môi trường, cài đặt mô hình năng lượng vô tuyến và bộ đọc cấu hình YAML, chạy kiểm thử và in bảng năng lượng phát theo khoảng cách.
- [x] **Sprint 2 (ngày 3–4) — Sinh cấu trúc mạng.** Tạo mạng liên thông có thể tái lập theo seed, kiểm thử 100 mạng ở mỗi quy mô 50, 100 và 200 nút, rồi vẽ một mạng mẫu.
- [x] **Sprint 3 (ngày 5–6) — Mô phỏng và định tuyến ít chặng nhất.** Xây dựng bộ mô phỏng SimPy, ghi nhận chỉ số và năng lượng, kiểm tra đường đi và xuất CSV cho một lượt chạy 100 nút. [Lệnh tái lập và kết quả](plan.md#s3-d5-6-engine-and-shortest-hop)
- [x] **Sprint 4 (ngày 7–8) — MTE và AODV rút gọn.** Cài đặt và kiểm thử hai giao thức, ghi riêng năng lượng điều khiển của AODV và so sánh ba phương pháp đối chứng trên cùng mạng. [Lệnh tái lập và kết quả](plan.md#s4-d7-8-mte-and-aodv)
- [x] **Sprint 5 (ngày 9–10) — Định tuyến dựa trên GEAR.** Chọn nút chuyển tiếp theo khoảng cách và năng lượng còn lại, xử lý đường cụt, ngăn vòng lặp và ghi lý do mất gói. [Lệnh tái lập và kết quả](plan.md#s5-d9-10-gear-based-core-highest-risk)
- [ ] **Sprint 6 (ngày 11–12) — HELLO và hiệu chỉnh.** Trao đổi thông tin năng lượng qua gói HELLO, chạy thử bốn giao thức, khảo sát sơ bộ α và chốt tham số.
- [ ] **Sprint 7 (ngày 13–14) — Thực nghiệm và phân tích.** Chạy 840 lượt đo tuổi thọ và 330 lượt khảo sát α. Đo PDR và độ trễ trên cùng khoảng thời gian, xuất CSV, vẽ biểu đồ và kiểm định theo cặp cùng seed.
- [ ] **Sprint 8 (ngày 15–16) — Báo cáo và bảo vệ.** Viết báo cáo, làm slide, luyện trả lời câu hỏi và xác nhận có thể tái lập toàn bộ kết quả bằng một lệnh.

### Tiêu chí hoàn thành dự án

- [ ] Chạy cả bốn giao thức trên cùng cấu trúc mạng, seed và mô hình năng lượng.
- [ ] Vượt qua các kiểm thử ở mục 7.6 của kế hoạch và xác nhận tính bảo toàn năng lượng.
- [ ] Dùng 30 seed cho mỗi cấu hình chính và ghi số seed cùng khoảng tin cậy 95% trên mọi biểu đồ.
- [ ] Trình bày đầy đủ kết quả khảo sát α và chọn α theo tiêu chí PDR trong kế hoạch.
- [ ] Nêu các điểm giản lược của AODV và các giả định về kênh truyền, lớp MAC trong báo cáo.
- [ ] Nêu lý do loại ARPEES trong báo cáo.
- [ ] Xác minh tài liệu tham khảo hoặc ghi rõ mục nào chưa được xác minh.
- [ ] Ghi lệnh tái lập toàn bộ kết quả trong README.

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

Lệnh tự tạo hoặc dùng lại `.venv`, cài thư viện, chạy `pip check` và `pytest`, rồi xuất kết quả mô phỏng 100 nút với seed 7 vào `results/sprint3_demo.csv`.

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
| `make check` | Chuẩn bị môi trường, kiểm tra các gói phụ thuộc bằng `pip check` và chạy toàn bộ kiểm thử bằng `pytest`. |
| `make help` hoặc `make` | Hiển thị danh sách lệnh và mô tả ngắn cho từng lệnh. |

Để chọn phiên bản Python khi tạo môi trường ảo lần đầu, dùng `make setup PYTHON=python3.11` hoặc chạy `python3.11 -m src.bootstrap` trực tiếp. Trên Windows, dùng `py -3.11 -m src.bootstrap`.

### Khắc phục lỗi thiết lập

- **Thiếu `venv` hoặc `ensurepip`.** Trên Ubuntu hoặc Debian, cài `python3-venv` hoặc gói tương ứng với phiên bản Python đang dùng.
- **Môi trường ảo bị lỗi hoặc cần đổi phiên bản Python.** Đổi tên `.venv`, rồi chạy lại lệnh thiết lập bằng phiên bản Python mong muốn.
- **Cài thư viện thất bại.** Kiểm tra lỗi đầu tiên do pip báo và kết nối đến kho gói. Nếu cài ngoại tuyến, đặt `PIP_NO_INDEX=1` và trỏ `PIP_FIND_LINKS` đến thư mục chứa các tệp wheel trước khi chạy lại.

## Tài liệu

- [Đặc tả mô phỏng và kế hoạch thực hiện](plan.md)
- [Hướng dẫn đóng góp](AGENTS.md)
