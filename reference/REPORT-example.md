# LAB 22 · Báo cáo mẫu của GV (Qwen3-0.6B, để xem một báo cáo đủ trông thế nào)

Nhóm: GV · Máy: MacBook Air M4 16 GB, không quạt (nóng dần trong lúc đo) · Engine + phiên bản: llama.cpp b12977 (llama-server)
Model: Qwen3-0.6B (model nhỏ để thử nhanh; đề bài dùng Qwen3-8B) · Ngày đo: 06/12/2026

## Khuyến nghị

Dùng llama-server với **Qwen3-0.6B-Q8_0**, `-np 2`, prompt đặt khối system + tool cố định ở đầu. Ở SLO TTFT p95 ≤ 2 s, knee của `-np 2` là **4.02** req/s (`-np 1`: 2.68, `-np 4`: 2.68), goodput cao nhất 2.84 req/s. Q8_0 qua gate; Q4_K_M nhanh hơn 37 % ở decode nhưng **trượt** cả cửa 1 (top-1 84,98 % < 85 %) lẫn cửa 3 (tụt 6/30 câu), nên không ship Q4_K_M.

| | Giá trị | Lấy từ |
|---|---|---|
| Bản quant khuyến nghị | Qwen3-0.6B-Q8_0 | `results/quant.json` |
| Số slot (-np) | 2 | `results/sweep.json` |
| Knee dưới SLO (req/s) | 4.02 | `results/sweep.json` |
| SLO đã ghi trước khi đo | TTFT p95 ≤ 2 s · ITL ≤ 100 ms | |

## 1 · KV calculator

bytes/token = 2 × layers × kv_heads × head_dim × 2 byte. Qwen3-0.6B và 1.7B: 114.688 B (28 × 8 × 128); 4B và 8B: 147.456 B (36 × 8 × 128); 14B: 163.840 B. Ở `-c 4096` với 0.6B: tính 448,00 MiB, llama-server báo 448,00 MiB; với KV q8_0 238,00 / 238,00, q4_0 126,00 / 126,00. Lệch 0 %: Qwen3 là attention chuẩn (GQA), không có sliding window hay layer tuyến tính, nên công thức đúng nguyên.

## 2 · Thứ tự prompt

Dự đoán trước khi đo: B chậm hơn A khoảng 10 lần, `--cache-reuse 256` cứu được B. Đo 20 lượt, `-np 1`: TTFT trung vị A **70** ms (cache_n 2.990, chỉ tính lại 42 token), B **3528** ms (cache_n 14), B với reuse 256 **3808** ms (cache_n 14). B chậm hơn A khoảng 50 lần, và reuse **không** cứu được: trong b12977, vòng reuse chỉ bỏ qua token trong cache, không bỏ qua token mới của prompt, nên một token giờ đã đổi chặn mọi khớp phía sau. Thí nghiệm `--trim-demo` (bỏ một đoạn đầu thay vì đổi token): reuse 256 đưa TTFT từ 3261 ms xuống 56 ms. Dự đoán của chúng tôi sai ở nửa sau.

![TTFT theo lượt](../results/prompt_order.svg)

## 3 · Quant ladder và gate

Ngưỡng (ghi trong `submission/gate.json` trước khi đo): mean KLD ≤ 0,10; trùng token đầu ≥ 85 %; tụt điểm tiếng Việt ≤ 5 điểm % so với BF16.

| Bản | GiB | tg t/s | pp t/s | mean KLD | top-1 % | VN /30 | Gate |
|---|---|---|---|---|---|---|---|
| Qwen3-0.6B-Q4_K_M | 0.37 | 141.0 ± 11.0 | 1584 | 0.0573 | 84.98 | 16 | trượt |
| Qwen3-0.6B-Q8_0 | 0.60 | 102.9 ± 2.0 | 1897 | 0.0006 | 98.04 | 23 | qua |
| Qwen3-0.6B-BF16 | 1.12 | 67.6 ± 0.9 | 1538 | 0 | 99.95 | 22 | qua |

Quant tăng tốc decode (67,6 → 102,9 → 141,0 t/s), không tăng tốc prefill (1.538–1.897 t/s, chênh trong mức nhiễu do máy nóng). Q8_0 hơn BF16 một câu: 30 câu không đủ phân biệt chênh ±1.

![Quant ladder](../results/quant.svg)

## 4 · Knee

Open-loop Poisson, 20 request mỗi mức, cùng một chuỗi đến cho mọi mức (rate = 0,5 … 2,5 × tốc độ một request chạy một mình), prefix chung đã nằm trong cache mọi slot. Knee (p95 TTFT ≤ 2 s, hàng chờ không dài ra): `-np 1` 2.68, `-np 2` **4.02**, `-np 4` 2.68, `-np 8` 2.01 req/s. Dự đoán trước khi đo: `-np 4` tốt nhất. Sai: trên GPU M4 của laptop, hai slot đã dùng gần hết sức tính; thêm slot chỉ làm mỗi bước decode chậm hơn (ITL p50 11 → 18 → 19–35 → 22–67 ms) mà không xong thêm request nào mỗi giây (goodput max 2,16 / 2,84 / 2,29 / 1,86). Ở `-np 4`, mức 2,01 cho p95 1,16 s còn mức 2,68 cho 0,89 s: răng cưa của 20 request, không phải xu hướng.

![Knee](../results/sweep.svg)

## Giới hạn

Model 0,6B, không phải 8B của đề; với 8B mỗi request lâu hơn ~8 lần nên knee thấp hơn nhiều, và thứ tự các `-np` có thể khác. Máy không quạt nóng dần: prefill tụt từ ~2.230 xuống ~1.580 t/s giữa các lần đo, nên chỉ so trong cùng một lượt đo. 20 request mỗi mức rate là ít; p95 của 20 giá trị là giá trị thứ 19. Tập văn bản KLD nhỏ (16 chunk × 512 token, văn bản LogiX tự sinh). 30 task tiếng Việt chỉ đủ thấy chênh lệch lớn. Cửa 2 (context dài) chưa đo.
