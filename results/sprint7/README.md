# Kết quả Sprint 7

2,430 phép đo trên 30 seed dùng chung (100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 123, 124, 125, 126, 127, 128, 129). So sánh chính dùng GEAR với α = 0,25 và bán kính vô tuyến 25 m.
FND đo đến node chết đầu tiên của mỗi giao thức. PDR, độ trễ và năng lượng mỗi gói tin được phân phát được so sánh tại FND sớm nhất trên cùng cấu hình và seed.

## Kịch bản mặc định

| Giao thức | FND (s) | PDR (%) | Độ trễ (ms) | Năng lượng/gói tin được phân phát (mJ) | Điều khiển (J) |
|---|---:|---:|---:|---:|---:|
| shortest_hop | 351.94 | 99.21 | 98.31 | 0.720 | 0.0000 |
| mte | 457.42 | 99.29 | 73.27 | 0.717 | 0.0000 |
| aodv | 399.28 | 99.08 | 77.16 | 1.119 | 2.6257 |
| gear_lite | 1127.31 | 99.13 | 96.79 | 0.846 | 0.0677 |

So với mte trên cùng seed, chênh lệch FND trung bình của GEAR là +669.90 s. Trên cửa sổ chung, chênh lệch độ trễ là +23.51 ms và chênh lệch năng lượng mỗi gói tin được phân phát là +0.129 mJ.

## Chênh lệch theo cặp so với giao thức cơ sở (baseline) có FND trung bình cao nhất

Dấu dương biểu thị FND hoặc PDR của GEAR cao hơn. Chênh lệch PDR tính bằng điểm phần trăm.

| Kịch bản | Giao thức cơ sở | Δ FND (s) | CI 95% (s) | Thắng/hòa/thua | p Holm | Δ PDR |
|---|---|---:|---:|---:|---:|---:|
| battery2 | mte | 2849.25 | 2514.69 … 3183.80 | 30/0/0 | 1.005e-15 | -0.052 |
| default | mte | 669.90 | 579.61 … 760.18 | 30/0/0 | 1.99e-14 | -0.165 |
| fast | mte | 135.21 | 117.50 … 152.91 | 30/0/0 | 1.068e-14 | -0.168 |
| nodes200 | mte | 627.34 | 558.53 … 696.14 | 30/0/0 | 1.844e-16 | -0.214 |
| nodes50 | aodv | 321.03 | 229.42 … 412.64 | 28/0/2 | 1.377e-07 | +0.224 |
| outside | aodv | 57.67 | 39.34 … 76.00 | 30/0/0 | 4.86e-07 | -1.122 |
| slow | mte | 1339.56 | 1158.99 … 1520.14 | 30/0/0 | 1.99e-14 | -0.153 |

## Khảo sát α

Ngưỡng PDR trung bình là 98.290%, thấp hơn giao thức cơ sở tốt nhất một điểm phần trăm ở cửa sổ chung của khảo sát. Có 11/11 mức đạt ngưỡng.
α = 0.1 có FND lớn nhất trong các mức đạt ngưỡng (1158.99 s, PDR 99.038%).

## Diễn giải và tái lập

HND được quan sát trong 0 lượt tuổi thọ của so sánh chính. Các lượt còn lại dừng tại FND; ô HND trống biểu thị chưa quan sát.
Bảng thống kê ghi số seed đóng góp và CI t 95% cho từng chỉ số. Bảng FND ghi đủ 21 đối chiếu, với p gốc và p tinh chỉnh Holm. Kiểm tra Wilcoxon bổ sung dành cho các cặp có hệ số lệch tuyệt đối lớn hơn 1, với giả định các chênh lệch có phân bố đối xứng.
Các hình thể hiện mô hình MAC lý tưởng, node tĩnh và AODV rút gọn. Ảnh nhiệt dùng cùng thang màu giữa các giao thức và cùng cutoff trong từng seed.

### Dữ liệu cho báo cáo

- Kết quả từng lượt và pin từng cảm biến ở thời điểm so sánh. [Phép đo](measurements.csv) - [Pin còn lại](residual_energy.csv)
- Trung bình, CI và kiểm định giữa các giao thức. [Thống kê](summary.csv) - [Chênh lệch FND](paired_fnd.csv)
- Độ nhạy theo α và năng lượng còn lại theo vị trí. [Toàn bộ lưới α](alpha_selection.csv) - [Lưới không gian](spatial.csv)
- Cấu hình, phiên bản mã và checksum. [Mô phỏng](manifest.json) - [Phân tích và hình](analysis_manifest.json)

Chạy `make sprint7` từ thư mục gốc để tái lập bộ kết quả chính. Lệnh `.venv/bin/python -m src.sprint7 analyze` dựng lại bảng và hình từ dữ liệu đo.
