# LAB 22 · Báo cáo Model Serving & Inference Optimisation

Học viên: Nguyễn Bình An · MSSV: 2A202603606 · Nhóm: 1 người
Máy: 11th Gen Intel(R) Core(TM) i7-11850H @ 2.50GHz · RAM: 15.2 GiB · GPU: Intel(R) UHD Graphics, NVIDIA T1200 Laptop GPU · OS: Windows 11
Engine: llama.cpp version: 1.1.1-dev (build 12977, commit 1579b0254) built with Clang 22.1.8 for Windows x86_64 · Tier: smoke · Ngày đo: 2026-12-08T17:18:34+0700

## Khuyến nghị

Khuyến nghị thử nghiệm Qwen3-0.6B-Q8_0.gguf với -np 2 và khối system/tool cố định ở đầu. Bản này qua cửa 1 và cửa 3; tại điểm tải 0.897 req/s, TTFT p95 1.524 s, ITL p95 42.8 ms, goodput 0.820 req/s. Chọn điểm đạt cả hai SLO, ưu tiên goodput, chưa đủ điều kiện ship production vì chưa đo cửa 2 và còn các lỗi tác vụ dưới đây.

| Chỉ số | Giá trị | Nguồn |
| --- | --- | --- |
| Bản quant khuyến nghị | Qwen3-0.6B-Q8_0.gguf | quant.json + sweep.json |
| Số slot (-np) | 2 | sweep.json |
| Knee dưới cả hai SLO (req/s) | 0.897 | sweep.json |
| SLO ghi trước khi đo | TTFT p95 ≤ 2.0 s; ITL ≤ 100 ms | day22_plan.json |

## 1 · KV calculator

Công thức FP16: 2 × layers × kv_heads × head_dim × 2 byte. Chỉ áp dụng attention chuẩn, không áp dụng trực tiếp cho MLA, hybrid hoặc sliding window.

| Config | B/token | MiB tại context | MiB tại 32K |
| --- | --- | --- | --- |
| Qwen3-0.6B.json | 114688 | 448.00 | 3584.00 |
| Qwen3-1.7B.json | 114688 | 448.00 | 3584.00 |
| Qwen3-14B.json | 163840 | 640.00 | 5120.00 |
| Qwen3-4B.json | 147456 | 576.00 | 4608.00 |
| Qwen3-8B.json | 147456 | 576.00 | 4608.00 |

| Model | Cache | MiB tính | MiB server | Lệch % |
| --- | --- | --- | --- | --- |
| Qwen3-0.6B-Q4_K_M.gguf | f16 | 448.00 | 448.00 | 0.00 |
| Qwen3-0.6B-Q4_K_M.gguf | q8_0 | 238.00 | 238.00 | 0.00 |
Sai lệch phải ≤ 2%; nếu vượt ngưỡng, kiểm tra context/cells, kiểu KV và log cấp phát thực (không lấy dòng dry fit 0 MiB).

## 2 · Thứ tự prompt

Dự đoán từ lab kit, ghi trước khi đo trong day22_plan.json: A nhanh hơn B do tái sử dụng prefix cố định; B:256 có thể không khôi phục được prefix vì token mới thay đổi ngay đầu prompt. Đây là giả thuyết có sẵn của kit, không phải dự đoán cá nhân độc lập. Đối chiếu cache_n và prompt_n, không chỉ TTFT.

| Biến thể | Lượt | TTFT median (ms) | cache_n median | prompt_n median |
| --- | --- | --- | --- | --- |
| A·reuse 0 | 20 | 535 | 2990 | 42 |
| B·reuse 0 | 20 | 6377 | 14 | 3018 |
| B·reuse 256 | 20 | 6011 | 14 | 3018 |
B/A = 11.92 lần theo TTFT trung vị. Dự đoán A nhanh hơn phù hợp số đo.
B:256 cache_n trung vị 14 so với B:0 14; TTFT tương ứng 6011.3 và 6377.4 ms. Không suy diễn cache hit từ TTFT đơn lẻ.

![TTFT](../results/prompt_order.svg)

## 3 · Quant ladder và gate

Ngưỡng từ lab kit, cố định trước khi đo: mean KLD ≤ 0.05; same-top ≥ 90%; giảm điểm VI ≤ 5 điểm %. Giới hạn sai lệch phân phối so với BF16, yêu cầu ít nhất 90% token top-1 trùng và không chấp nhận giảm quá 5 điểm phần trăm trên tác vụ tiếng Việt so với bản lớn nhất trong ladder. Chốt trước khi đo; không nới ngưỡng sau khi xem kết quả.
Mốc gate trong kết quả: 2026-12-08T16:02:35

| Model | GiB | tg128 t/s ± std | pp512 t/s ± std | KLD | Top % | PPL ratio | VN / n | Gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3-0.6B-Q4_K_M.gguf | 0.37 | 119.3 ± 1.5 | 801.4 ± 29.1 | 0.0572 | 85.64 | 1.040807 | 17/30 | Trượt |
| Qwen3-0.6B-Q8_0.gguf | 0.60 | 104.8 ± 1.4 | 870.7 ± 12.7 | 0.0014 | 97.50 | 0.999347 | 22/30 | Qua |
| Qwen3-0.6B-BF16.gguf | 1.12 | 51.6 ± 0.2 | 1058.6 ± 29.7 | 0.0000 | 100.00 | 0.999999 | 22/30 | Qua |
Q4/Q8 decode: 1.14×; prefill: 0.92×. Weight quant kỳ vọng giảm băng thông decode; prefill phụ thuộc kernel và phần cứng. Không kết luận chênh lệch nhỏ nếu nằm trong nhiễu.
Số lần lặp: Qwen3-0.6B-Q4_K_M.gguf: 3, Qwen3-0.6B-Q8_0.gguf: 3, Qwen3-0.6B-BF16.gguf: 3. Cửa 2 chưa kiểm; không dùng kết quả này để ship thật.
Gate cửa 3 chỉ giới hạn mức giảm so với BF16, không đặt ngưỡng chất lượng tuyệt đối. Qwen3-0.6B-Q8_0.gguf đạt 22/30 (73.33%), còn sai 8 câu: overload: 2, time_add: 2, phone3: 1, medical: 2, status: 1. Qua gate tương đối không chứng minh model đủ tin cậy để vận hành thật.

| Case sai của bản được chọn | Đáp án | Output thực tế |
| --- | --- | --- |
| vi05 | có | Không. |
| vi08 | 16:45 | 15:15 + 90 phút = 16:05 |
| vi17 | 083 | Ba số cuối điện thoại của khách là 9083. |
| vi19 | không | Có. |
| vi24 | giao thất bại | Điều này không ghi trạng thái. |
| vi25 | có | Không. |
| vi28 | 11:30 | 10:00 + 90 phút = 19:00 |
| vi29 | không | Có. |

![Quant](../results/quant.svg)

## 4 · Knee

Open-loop Poisson, cùng seed, warm-up mỗi slot, cùng độ dài output 32 token và context 4096/slot. Dự đoán từ lab kit, ghi trước khi đo: 2 slot có thể cải thiện so với 1, 4 slot có thể tăng ITL. Knee chính thức xét TTFT và ổn định; bổ sung kiểm tra ITL p95 để khuyến nghị. ITL p95 ở đây là percentile của ITL trung bình từng request theo starter, không phải percentile của mọi khoảng cách token.

| Slots | Rate req/s | TTFT p95 s | ITL p50 ms | ITL p95 ms | Goodput req/s | Ổn định | Lỗi |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0.598 | 1.629 | 22.1 | 24.2 | 0.581 | True | 0 |
| 1 | 0.897 | 2.208 | 22.5 | 23.8 | 0.723 | True | 0 |
| 1 | 1.196 | 2.920 | 21.4 | 24.0 | 0.397 | True | 0 |
| 1 | 1.495 | 4.411 | 21.7 | 22.7 | 0.319 | True | 0 |
| 1 | 1.794 | 5.620 | 20.3 | 27.2 | 0.328 | False | 0 |

Knee TTFT chính thức -np 1: 0.598 req/s.

| Slots | Rate req/s | TTFT p95 s | ITL p50 ms | ITL p95 ms | Goodput req/s | Ổn định | Lỗi |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 0.598 | 1.428 | 29.7 | 43.3 | 0.582 | True | 0 |
| 2 | 0.897 | 1.524 | 33.5 | 42.8 | 0.820 | True | 0 |
| 2 | 1.196 | 2.060 | 38.8 | 44.5 | 0.979 | True | 0 |
| 2 | 1.495 | 2.558 | 36.2 | 40.9 | 0.602 | True | 0 |
| 2 | 1.794 | N/A (0 thành công) | N/A | N/A | 0.000 | False | 20 |
| 2 | 2.392 | 10.650 | 26.1 | 28.7 | 0.252 | False | 0 |

Knee TTFT chính thức -np 2: 0.897 req/s.
-np 2, rate 1.794 req/s: 20/20 request lỗi; timeout after 30s. Latency chỉ có ý nghĩa cho các request thành công; lỗi không được tính là đạt SLO.

| Slots | Rate req/s | TTFT p95 s | ITL p50 ms | ITL p95 ms | Goodput req/s | Ổn định | Lỗi |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4 -ngl 24 | 0.250 | 3.129 | 109.6 | 209.8 | 0.105 | True | 0 |
| 4 -ngl 24 | 0.350 | 2.784 | 134.7 | 171.0 | 0.101 | True | 0 |
| 4 -ngl 24 | 0.450 | 2.854 | 140.5 | 190.7 | 0.042 | True | 0 |
| 4 -ngl 24 | 0.550 | 5.393 | 173.8 | 210.1 | 0.000 | True | 0 |

Knee TTFT chính thức -np 4 -ngl 24: không có mức tải đạt điều kiện trên lưới đã đo.

Chẩn đoán ban đầu: -np 4, GPU auto (dừng sớm, không trộn với -ngl 24).

| Rate req/s | TTFT p95 s | ITL p95 ms | Lỗi |
| --- | --- | --- | --- |
| 0.598 | 2.207 | 159.7 | 0 |
| 0.897 | 9.836 | 183.5 | 0 |

Không có mức tải đạt SLO trong hai mức đã đo của cấu hình GPU auto này.
Giả thuyết từ kit rằng 2 slot có thể cải thiện throughput so với 1 phù hợp với knee TTFT đã đo: 0.897 so với 0.598 req/s.
Ở cùng mức tải thấp nhất được thử cho cả hai cấu hình GPU auto (0.598 req/s), ITL p95 trung bình-request của 1 slot là 24.2 ms, của 4 slot là 159.7 ms. Thêm slot phải được đánh giá đồng thời qua TTFT, ITL và goodput.
Knee là mức tải cao nhất đạt điều kiện trên lưới rate đã thử, không phải ước lượng chính xác một ngưỡng liên tục.
Cấu hình 4 slot GPU auto ban đầu dừng ở rate 0.897 req/s khi p95 vượt 5 s, nên chỉ có hai mức tải. Hai lần thử tiếp theo bị dừng trong warm-up vì log không tiến triển, chưa có điểm đo nào. Đã đo thêm một cấu hình riêng: 4 slot, -ngl 24, warm-up tuần tự hai vòng với id_slot rõ ràng. Giữ nguyên model, engine, context, SLO, seed, 20 request/rate và độ dài output; khác GPU offload, cách warm-up và lưới rate nên không quy mọi khác biệt cho số slot. Không ghép điểm của GPU auto vào đường -ngl 24. results/sweep.json giữ cấu hình ban đầu trong diagnostic_curves, cấu hình thử mới trong curves, cùng measurement_runs và aborted_attempts. Bản JSON gốc cùng log lưu tại results/logs/.

![Sweep](../results/sweep.svg)

## Giới hạn

Kết quả phụ thuộc CPU/GPU, RAM, runtime, nhiệt độ, phiên bản engine và tải nền. Model smoke 0.6B không đại diện cho 8B. Bộ 30 câu tiếng Việt và KLD corpus nhỏ chỉ là kiểm tra sơ bộ; p95 trên 20 request có nhiễu. Prefix chung và output ngắn không đại diện mọi traffic. Cửa 2 chưa chạy. Không sao chép số GV vào kết quả cá nhân.
