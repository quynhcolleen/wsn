# Kiểm tra GEAR bằng cách đổi cấu hình

Hai phép thử dưới đây chỉ đổi tham số của GEAR, không sửa code mô phỏng. Phép thứ nhất đo phần xét pin giúp GEAR kéo dài FND bao nhiêu. Phép thứ hai kiểm tra lại mức α = 0,1 trên seed mới. FND là lúc node đầu tiên hết pin.

## Phép tắt phần xét pin

GEAR chọn hop kế tiếp trong các node kề gần sink hơn node đang gửi, và lấy node có chi phí thấp nhất. Mỗi node biết pin của node kề qua bản tin HELLO được broadcast định kỳ. GEAR dùng thông tin này ở hai chỗ:

- Trong hàm chi phí, α là trọng số của khoảng cách tới sink, còn 1 − α là trọng số của pin. Khi α = 1, chi phí không xét pin.
- Ngưỡng θ = 0,2 loại các node kề có pin dưới 20% pin ban đầu. Nếu mọi node kề gần sink hơn đều dưới ngưỡng thì GEAR vẫn xét tất cả. Khi θ = 0, ngưỡng này tắt.

Mỗi tổ hợp chạy trên seed 100-129, tới lúc node đầu tiên của chính lượt đó hết pin.

### FND trung bình (s)

Số trong ngoặc là CI 95%.

| Kịch bản | α = 1, θ = 0 (tắt cả hai) | α = 0,25, θ = 0 | α = 1, θ = 0,2 | α = 0,25, θ = 0,2 (GEAR) |
| --- | ---: | ---: | ---: | ---: |
| Mặc định | 421,3 (373,7 đến 468,9) | 1.091,1 (1.000,3 đến 1.181,8) | 915,5 (799,2 đến 1.031,8) | 1.127,3 (1.022,3 đến 1.232,4) |
| 50 node | 495,6 (448,8 đến 542,4) | 876,9 (764,1 đến 989,8) | 746,3 (646,2 đến 846,4) | 881,1 (766,0 đến 996,2) |
| 200 node | 315,9 (290,2 đến 341,7) | 969,9 (898,3 đến 1.041,5) | 955,4 (886,2 đến 1.024,5) | 971,4 (898,7 đến 1.044,1) |
| Sink ngoài | 128,2 (111,7 đến 144,6) | 234,8 (202,5 đến 267,0) | 200,2 (167,6 đến 232,7) | 235,1 (202,9 đến 267,3) |

### Chênh lệch FND theo cặp

Mỗi dòng lấy FND của cấu hình đứng trước trừ FND của cấu hình đứng sau trên cùng seed. Kiểm định dùng t theo cặp, và p được tinh chỉnh Holm trên cả 24 phép so. CI trong bảng chưa tinh chỉnh cho nhiều phép so, nên có thể có dòng CI không chứa 0 mà vẫn chưa đủ bằng chứng. Chênh lệch được tính từ số chưa làm tròn. Cột cuối ghi số seed có FND cao hơn, bằng và thấp hơn.

| Kịch bản | Phép so | Chênh lệch (s) | CI 95% | p Holm | Kết luận về FND | Cao/bằng/thấp |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| Mặc định | Bật cả hai so với tắt cả hai | +706,0 | 622,9 đến 789,1 | < 0,001 | cao hơn | 30/0/0 |
| Mặc định | Chỉ bật pin trong chi phí so với tắt cả hai | +669,8 | 599,7 đến 739,8 | < 0,001 | cao hơn | 30/0/0 |
| Mặc định | Chỉ bật ngưỡng pin so với tắt cả hai | +494,2 | 406,0 đến 582,4 | < 0,001 | cao hơn | 30/0/0 |
| Mặc định | Bật cả hai so với chỉ bật ngưỡng pin | +211,8 | 161,5 đến 262,1 | < 0,001 | cao hơn | 29/0/1 |
| Mặc định | Bật cả hai so với chỉ bật pin trong chi phí | +36,3 | 11,6 đến 60,9 | 0,049 | cao hơn | 20/2/8 |
| Mặc định | GEAR tắt cả hai so với MTE | −36,1 | −84,9 đến 12,7 | 0,947 | chưa đủ bằng chứng | 10/0/20 |
| 50 node | Bật cả hai so với tắt cả hai | +385,5 | 294,4 đến 476,6 | < 0,001 | cao hơn | 30/0/0 |
| 50 node | Chỉ bật pin trong chi phí so với tắt cả hai | +381,3 | 292,5 đến 470,1 | < 0,001 | cao hơn | 30/0/0 |
| 50 node | Chỉ bật ngưỡng pin so với tắt cả hai | +250,7 | 177,5 đến 323,8 | < 0,001 | cao hơn | 29/1/0 |
| 50 node | Bật cả hai so với chỉ bật ngưỡng pin | +134,8 | 94,9 đến 174,8 | < 0,001 | cao hơn | 29/0/1 |
| 50 node | Bật cả hai so với chỉ bật pin trong chi phí | +4,2 | −3,1 đến 11,4 | 1,000 | chưa đủ bằng chứng | 10/13/7 |
| 50 node | GEAR tắt cả hai so với MTE | −48,1 | −91,8 đến −4,5 | 0,254 | chưa đủ bằng chứng | 7/1/22 |
| 200 node | Bật cả hai so với tắt cả hai | +655,5 | 590,9 đến 720,1 | < 0,001 | cao hơn | 30/0/0 |
| 200 node | Chỉ bật pin trong chi phí so với tắt cả hai | +653,9 | 589,9 đến 717,9 | < 0,001 | cao hơn | 30/0/0 |
| 200 node | Chỉ bật ngưỡng pin so với tắt cả hai | +639,4 | 578,9 đến 699,9 | < 0,001 | cao hơn | 30/0/0 |
| 200 node | Bật cả hai so với chỉ bật ngưỡng pin | +16,1 | −30,6 đến 62,8 | 1,000 | chưa đủ bằng chứng | 16/0/14 |
| 200 node | Bật cả hai so với chỉ bật pin trong chi phí | +1,5 | −2,8 đến 5,9 | 1,000 | chưa đủ bằng chứng | 2/26/2 |
| 200 node | GEAR tắt cả hai so với MTE | −28,1 | −65,6 đến 9,3 | 0,947 | chưa đủ bằng chứng | 11/0/19 |
| Sink ngoài | Bật cả hai so với tắt cả hai | +107,0 | 81,6 đến 132,3 | < 0,001 | cao hơn | 30/0/0 |
| Sink ngoài | Chỉ bật pin trong chi phí so với tắt cả hai | +106,6 | 81,2 đến 132,0 | < 0,001 | cao hơn | 30/0/0 |
| Sink ngoài | Chỉ bật ngưỡng pin so với tắt cả hai | +72,0 | 46,3 đến 97,7 | < 0,001 | cao hơn | 24/6/0 |
| Sink ngoài | Bật cả hai so với chỉ bật ngưỡng pin | +34,9 | 13,2 đến 56,7 | 0,027 | cao hơn | 19/0/11 |
| Sink ngoài | Bật cả hai so với chỉ bật pin trong chi phí | +0,3 | −0,4 đến 1,0 | 1,000 | chưa đủ bằng chứng | 1/29/0 |
| Sink ngoài | GEAR tắt cả hai so với MTE | −11,2 | −29,8 đến 7,4 | 1,000 | chưa đủ bằng chứng | 13/1/16 |

### Thay đổi FND khi tắt phần xét pin

Bảng dưới cho biết FND trung bình thay đổi bao nhiêu khi tắt cả hai chỗ xét pin, so với GEAR đầy đủ.

| Kịch bản | Thay đổi (s) | Thay đổi (%) |
| --- | ---: | ---: |
| Mặc định | −706,0 | −62,6 |
| 50 node | −385,5 | −43,8 |
| 200 node | −655,5 | −67,5 |
| Sink ngoài | −107,0 | −45,5 |

### Nhận xét

- So với lúc tắt cả hai chỗ xét pin, GEAR đầy đủ có FND cao hơn ở 4 kịch bản (Mặc định, 50 node, 200 node, Sink ngoài).
- So với lúc chỉ xét pin trong chi phí, GEAR đầy đủ có FND cao hơn ở 1 kịch bản (Mặc định) và chưa khác rõ rệt ở 3 kịch bản (50 node, 200 node, Sink ngoài). Số seed có FND giống hệt nhau là 2/30 (Mặc định), 13/30 (50 node), 26/30 (200 node) và 29/30 (Sink ngoài). Mức tăng ở kịch bản Mặc định không lặp lại rõ rệt ở 3 kịch bản còn lại.
- So với lúc chỉ dùng ngưỡng θ, GEAR đầy đủ có FND cao hơn ở 3 kịch bản (Mặc định, 50 node, Sink ngoài) và chưa khác rõ rệt ở 1 kịch bản (200 node).
- So với MTE, GEAR đã tắt cả hai chỗ xét pin có FND chưa khác rõ rệt ở 4 kịch bản (Mặc định, 50 node, 200 node, Sink ngoài). Mọi chênh lệch trung bình đều nghiêng về phía MTE nhưng chưa đủ bằng chứng, nên chưa thể kết luận hai giao thức như nhau hay khác nhau.
- Ở mọi kịch bản, tổng mức tăng khi bật riêng từng chỗ lớn hơn mức tăng khi bật cả hai. Vì vậy không cộng hai mức tăng riêng lại được.

## So α = 0,1 với α = 0,25 trên seed mới

Đợt khảo sát trước chọn α = 0,1 sau khi đã xem kết quả của seed 100-129, nên phép so này dùng seed 200-229 chưa từng dùng để chọn tham số. Mạng ở cấu hình mặc định, θ = 0,2. FND đo trong lượt chạy riêng của từng mức. PDR, độ trễ và năng lượng mỗi gói tin đo trên cửa sổ chung, kết thúc tại FND sớm hơn của hai mức trên cùng seed. FND là tiêu chí chính. Chênh lệch được tính từ số chưa làm tròn.

| Tiêu chí | α = 0,1 | α = 0,25 | Chênh lệch | CI 95% | p Holm | α = 0,1 so với 0,25 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| FND (s) | 1.134,6 | 1.093,6 | +40,9 | 23,0 đến 58,8 | < 0,001 | cao hơn |
| PDR (%) | 99,82 | 99,80 | +0,01 | −0,01 đến 0,03 | 0,218 | chưa đủ bằng chứng |
| Độ trễ (ms) | 174,1 | 149,9 | +24,1 | 20,9 đến 27,4 | < 0,001 | cao hơn |
| Năng lượng mỗi gói tin (mJ) | 1,487 | 1,294 | +0,193 | 0,167 đến 0,218 | < 0,001 | cao hơn |

Trên seed mới, chênh lệch FND là +40,9 s và α = 0,1 có FND cao hơn ở 24 trên 30 seed. Trên seed 100-129, chênh lệch này là +31,7 s (CI 95% từ 12,9 đến 50,5).

PDR, độ trễ và năng lượng mỗi gói tin của hai bộ seed không so trực tiếp được, vì cửa sổ chung của đợt trước còn tính cả ba giao thức cơ sở nên ngắn hơn nhiều.

Kết quả trên seed mới ủng hộ việc α = 0,1 cho FND cao hơn 0,25. Đổi lại, khi dùng α = 0,1 thì độ trễ tăng 24,1 ms (16,1%) và năng lượng mỗi gói tin tăng 0,193 mJ (14,9%). Mức α của so sánh chính vẫn là 0,25 như đã chốt trước khi chạy.

## Kiểm tra bằng Wilcoxon

Các kết luận ở trên dùng kiểm định t theo cặp. Có 6 trên 28 phép so có chênh lệch phân bố lệch nhiều (hệ số lệch có trị tuyệt đối trên 1). Khi chỉ thay 6 phép so này bằng kiểm định Wilcoxon, không kết luận nào thay đổi.

Khi dùng Wilcoxon cho cả 28 phép so, 3 kết luận thay đổi:

- FND ở kịch bản Mặc định, bật cả hai so với chỉ bật pin trong chi phí: p Holm từ 0,049 thành 0,079.
- FND ở kịch bản Sink ngoài, bật cả hai so với chỉ bật ngưỡng pin: p Holm từ 0,027 thành 0,062.
- PDR giữa hai mức α: p Holm từ 0,218 thành 0,042, với chênh lệch +0,01 điểm phần trăm.

Các kết luận này nên coi là chưa chắc chắn.

Cách kiểm tra trên cả 28 phép so được thêm sau khi đã xem số liệu, nên không thay cho kết luận trong bảng.

## Giới hạn

- Phép tắt phần xét pin cho biết thông tin pin giúp GEAR được bao nhiêu. Nó không thay được việc so GEAR với một giao thức khác cũng xét pin, và đợt này không có phép so đó.
- Khi tắt phần xét pin, node vẫn gửi HELLO và vẫn tốn pin cho HELLO, còn MTE không có khoản này. Phép so chưa tính phần pin tiết kiệm được nếu bỏ hẳn HELLO.
- Kịch bản Mặc định lấy từ [ablation.csv](../../report/ablation.csv) và đã được xem từ trước. Ở ba kịch bản còn lại, FND của GEAR đầy đủ và MTE cũng đã có từ Sprint 7, chỉ ba tổ hợp tắt bớt là số đo mới.
- Phép so α chỉ chạy ở mạng mặc định và chỉ so hai mức, nên chưa cho biết 0,1 có phải mức tốt nhất hay không.

## Tệp dữ liệu

- [Từng lượt chạy của phép tắt phần xét pin](ablation.csv). PDR, độ trễ và năng lượng trong file này đo tới FND riêng của từng lượt, nên không dùng để so các tổ hợp.
- [FND trung bình theo tổ hợp](ablation_summary.csv)
- [Chênh lệch FND theo cặp](ablation_contrasts.csv)
- [Từng lượt chạy của phép so α](alpha_runs.csv)
- [So α theo bốn tiêu chí](alpha_comparison.csv). Cột `mean_diff` là giá trị ở α = 0,1 trừ giá trị ở 0,25.
- [Nguồn dữ liệu và mã băm](manifest.json)

Chạy lại bằng lệnh `.venv/bin/python -m src.gear_checks`.
