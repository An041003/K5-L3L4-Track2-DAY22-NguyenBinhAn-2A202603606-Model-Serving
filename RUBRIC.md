# LAB 22 · Chấm thế nào

Chấm theo cách đo và cách lập luận, không theo máy ai nhanh hơn. Laptop chậm, model nhỏ hơn đề, phần không kịp chạy: nói rõ trong REPORT thì không bị trừ.

| Nhìn vào | Câu hỏi |
|---|---|
| **Tái lập** | Số tốc độ có lặp ≥ 3 lần, có độ lệch chuẩn không? Engine, phiên bản, cờ, máy có được ghi lại không? Người khác chạy lại có ra gần như vậy không? |
| **KV** | Công thức có đúng cho model đã chọn không? Có đối chiếu với số server cấp phát ở cùng `-c` không? Lệch có được giải thích không? |
| **Thứ tự prompt** | Có dự đoán trước khi đo không? Có đọc `cache_n` / `prompt_n` thay vì chỉ nhìn TTFT không? Kết luận có khớp số không, kể cả khi trái dự đoán? |
| **Gate** | Ngưỡng có được viết trước khi đo không? Có đủ cửa 1 (KLD) và cửa 3 (task tiếng Việt) không? Khuyến nghị có tôn trọng kết quả gate không? |
| **Knee** | Tải có thật là open-loop không? SLO có ghi trước không? Knee có được đọc đúng (rate cao nhất còn dưới SLO) và có nói giá của việc thêm slot (ITL) không? |
| **Khuyến nghị** | Engine + quant + số slot có đi kèm số tại knee và kết quả gate không? Phần "Giới hạn" có nói thật điều có thể làm số sai không? |

Số bịa hoặc lệch với `results/` thì mất điểm nặng. `verify.py` chỉ kiểm tra deliverable đủ và khớp nhau; nó không cho điểm.
Phần tuỳ chọn (`-np 8`, cửa 2, KV q8_0, $/1M token) không chấm. Ngưỡng điểm: TA công bố trước buổi lab.
