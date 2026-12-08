# LAB 22 · Hướng dẫn kiểm tra và tái lập bản nộp

Nguyễn Bình An · MSSV 2A202603606 · nhóm 1 người.

Thực nghiệm đã hoàn thành trên Windows 11, i7-11850H, RAM 15.2 GiB,
NVIDIA T1200 4 GiB; llama.cpp b12977 (commit 1579b0254), bản CUDA 12.4.
Model là **Qwen3-0.6B, tier smoke**, không đại diện cho Qwen3-8B.
Bản kết quả hiện tại chọn **Q8_0, 2 slot**: tải 0.897 req/s, TTFT p95 1.524 s,
ITL p95 42.8 ms, goodput 0.820 req/s. Q8_0 qua gate tương đối nhưng chỉ đạt
22/30 câu tiếng Việt; cửa 2 chưa đo. Đây là khuyến nghị thử nghiệm, chưa phải production.

## 1. Bộ nộp và nguồn thực nghiệm

- `results/kv.json`, `prompt_order.json`, `quant.json`, `sweep.json` và ba SVG tương ứng.
- `submission/gate.json`, `submission/REPORT.md`.
- `submission/day22_plan.json`: dự đoán từ kit và SLO ghi trước khi đo.
- `submission/day22_gate_snapshot.json`: snapshot gate trước khi đo.
- `results/logs/sweep-initial.json`, `sweep-np4-followup.json`: hai JSON gốc cần thiết
  để tái dựng sweep tổng hợp; đây là evidence đầu vào, không phải log console.
- Source tái lập trong `tools/`, cùng `servekit/`, `steps/`, `data/` của repo.

`tools/run_np4_followup.py` được chuyển từ chính script đã chạy: gọi lại
`steps/4_sweep.py`, warm-up tuần tự hai vòng, gán `id_slot` 0..3, `-ngl 24`.
Chỉ bổ sung CLI và chuyển đầu ra sang thư mục mới; không viết lại Poisson,
client, percentile, goodput, knee hoặc gate.

`tools/merge_sweep.py` dùng chính logic tổng hợp đã áp dụng cho bài này:
1/2 slot GPU auto là các đường chính; 4 slot GPU auto giữ ở `diagnostic_curves`;
4 slot `-ngl 24` là đường riêng. Không nối điểm giữa hai cấu hình.
`measurement_runs` và `aborted_attempts` lịch sử được giữ trong JSON đã nộp.
Đường dẫn tuyệt đối trong `argv` lịch sử là metadata của lần đo gốc, được giữ nguyên;
source mới không phụ thuộc vào các đường dẫn đó.

Không đưa lên Git: thư mục agent riêng, runtime ZIP/DLL/EXE, `models/`, GGUF,
base logits `.kld`, backup, cache và raw console/server logs. `.gitignore`
chỉ cho phép hai JSON đầu vào kể trên trong `results/logs/`.

## 2. Chỉ kiểm tra deliverable, KHÔNG chạy benchmark

Chạy tại root repo với Python 3.11+; `pytest` chỉ dùng cho unit tests.

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
python -m py_compile tools/day22_run.py tools/day22_report.py tools/day22_workspace.py tools/run_np4_followup.py tools/merge_sweep.py
python -m pytest -q tests
python verify.py
git diff --check
git status --short
```

`verify.py` kiểm tra deliverable đủ và khớp nhau, không chấm hiệu năng hoặc xác nhận
production readiness. `python tools/day22_report.py` chỉ sinh REPORT từ JSON,
không gọi model. Generator đọc trực tiếp `rows[].kld.ppl_ratio` để tạo cột PPL ratio;
thiếu dữ liệu thì ghi “Chưa đo”, không tự tính bù. Khi sinh lại cùng lần đo,
generator giữ dòng phần cứng đã ghi, không thay bằng máy của người xem.

## 3. Tái dựng sweep đã nộp từ evidence, KHÔNG chạy model

Thư mục đầu ra phải chưa tồn tại. Lệnh này không sửa JSON/SVG đã nộp hay các đầu vào.

```powershell
python tools/merge_sweep.py --initial results/logs/sweep-initial.json --followup results/logs/sweep-np4-followup.json --metadata-template results/sweep.json --output-dir runs/rebuild-001
```

`--metadata-template` chỉ dùng với đúng hai lần đo lịch sử. Merger kiểm tra các
đường kết quả, timestamp và cấu hình trước khi giữ nguyên `measurement_runs`,
`diagnostic_curves`, `aborted_attempts`. Không dùng template lịch sử với số đo mới.
Chạy lại phải chọn tên thư mục mới; merger từ chối ghi đè thư mục đã tồn tại.

## 4. Tái lập benchmark: CHỈ chạy trong workspace mới

**Các lệnh mục này tải/chạy model thật và có thể mất nhiều thời gian.**
Không chạy trực tiếp lên `results/` của bản nộp. Các số trên máy khác hoặc thời điểm
khác có thể khác; không chép số lịch sử vào kết quả mới và không nới gate sau đo.

Cài llama.cpp từ [release b12977](https://github.com/ggml-org/llama.cpp/releases/tag/b12977).
Để so sánh cấu hình GPU đã đo, dùng bản Windows x64 CUDA 12.4 cùng đầy đủ DLL,
GPU/driver phù hợp; không cần Docker, AWS hoặc API key. Chọn thư mục binary thật
trên máy đang chạy, không dùng một đường dẫn cá nhân có sẵn trong script.

Tại root repo đã clone:

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUNBUFFERED = '1'
$env:LLAMA_BIN_DIR = (Resolve-Path (Read-Host 'Thu muc binary llama.cpp b12977')).Path
$env:Path = "$env:LLAMA_BIN_DIR;$env:Path"
python tools/day22_workspace.py runs/replay-001
Set-Location runs/replay-001
```

Workspace chỉ sao chép source, dữ liệu đề và gate. Không sao chép evidence đã đo,
model, runtime hoặc hướng dẫn agent riêng. Lệnh chuẩn bị không chạy model và từ chối
workspace đã tồn tại. Những lệnh tiếp theo **phải chạy trong workspace này**.
Mặc định model tải vào `models/` của workspace; nếu đã đặt `N22_MODELS`, kiểm tra
biến đó trỏ đúng thư mục model dành cho thí nghiệm này.

### 4.1. Chốt protocol và chạy ba task đầu

```powershell
python tools/day22_run.py preflight
python tools/day22_run.py plan --tier smoke
python tools/day22_run.py download --tier smoke
python tools/day22_run.py kv --tier smoke
python tools/day22_run.py prompt --tier smoke
python tools/day22_run.py quant --tier smoke
```

Thông số giữ nguyên: gate 0.05 / 90% / 5 điểm %, SLO TTFT p95 2 s / ITL 100 ms,
20 lượt mỗi biến thể A:0, B:0, B:256, 3 lần benchmark pp512/tg128,
KLD 8 chunk × 512 token. Smoke tải BF16, tự quantize Q8_0/Q4_K_M và tính base logits
cùng model/corpus. Không dùng base logits của model khác.

### 4.2. Sweep GPU auto và bảo toàn lần đo đầu

Lệnh dưới đây gọi trực tiếp đúng starter với Q8_0 như lần đo đã ghi, không phụ thuộc
vào việc helper chọn quant nào trên máy mới. Kiểm tra gate trong `quant.json` trước:
nếu Q8_0 trượt, phép đo Q8_0 chỉ dùng chẩn đoán, không khuyến nghị triển khai.
Không trộn sweep của hai model và không đổi số để khớp bài đã nộp.

```powershell
python steps/4_sweep.py --model models/Qwen3-0.6B-Q8_0.gguf --np 1 2 4 --n 20 --n-predict 32 --seed 22 --slo-ttft 2 --slo-itl 0.1 --port 8792
if (Test-Path results/logs/sweep-initial.json) { throw 'Da co evidence initial; dung thu muc moi' }
Move-Item -LiteralPath results/sweep.json -Destination results/logs/sweep-initial.json
Move-Item -LiteralPath results/sweep.svg -Destination results/logs/sweep-initial.svg
Copy-Item -LiteralPath results/logs/sweep-np4.log -Destination results/logs/sweep-initial-np4.log
```

Starter chạy 1/2/4 slot, rate tự chọn từ thời gian phục vụ, Poisson seed 22,
20 request/rate, output 32 token, `ignore_eos`, context 4096 × số slot.
Lần đo gốc tự chọn rate 0.598, 0.897, 1.196, 1.495, 1.794, 2.392, 2.990, 3.588;
starter có thể dừng sớm khi quá tải. Để cố định đúng lưới thay vì tự chọn,
truyền thêm `--rates 0.598 0.897 1.196 1.495 1.794 2.392 2.990 3.588` vào lệnh sweep
trong một workspace mới. Không lặp lại lệnh trên đầu ra chưa lưu.

### 4.3. Sweep riêng 4 slot, -ngl 24

```powershell
python tools/run_np4_followup.py --model models/Qwen3-0.6B-Q8_0.gguf --output-dir runs/np4-ngl24-001
Copy-Item -LiteralPath runs/np4-ngl24-001/results/sweep.json -Destination results/logs/sweep-np4-followup.json
```

Nếu model nằm ở thư mục khác, truyền đường dẫn thật vào `--model`.
Script yêu cầu đúng Qwen3-0.6B-Q8_0, `--output-dir` mới, giữ `-np 4`, `-ngl 24`,
rate 0.25/0.35/0.45/0.55, 20 request/rate, seed 22, output 32, SLO 2 s/100 ms,
context 16384, timeout/stopping rule của starter. Có thể đổi cổng bằng `--port`.
Không cần thực hiện lại các lần warm-up đã bị dừng trong lịch sử: chúng không có
điểm đo; metadata lịch sử của chúng vẫn giữ ở bản nộp.

### 4.4. Tổng hợp lần tái lập và sinh báo cáo

```powershell
python tools/merge_sweep.py --initial results/logs/sweep-initial.json --followup results/logs/sweep-np4-followup.json --output-dir runs/combined-001
Copy-Item -LiteralPath runs/combined-001/sweep.json -Destination results/sweep.json
Copy-Item -LiteralPath runs/combined-001/sweep.svg -Destination results/sweep.svg
python tools/day22_run.py report
python verify.py
```

Hai đích `results/sweep.*` đã được giải phóng ở bước 4.2; đầu vào gốc vẫn còn nguyên.
Với dữ liệu mới, không truyền `--metadata-template`: `measurement_runs` ghi thời điểm
mới và `aborted_attempts` mặc định rỗng, không bịa lại sự kiện dừng cũ.
Merger từ chối khác model/engine/máy/SLO/load/context hoặc khác cờ ngoài `-ngl 24`;
GPU auto và `-ngl 24` luôn tách riêng. Nếu thiếu 4 rate vì dừng sớm, báo trung thực,
không tạo thêm điểm để qua verify. Không khẳng định chỉ số slot gây ra mọi khác biệt,
vì GPU offload, warm-up và lưới rate cũng khác.

## 5. Trước khi nộp

Kiểm tra diff và danh sách file cụ thể; không `git add .`, không đưa `runs/` hoặc
runtime/model/raw logs lên Git. Bản nộp không phụ thuộc vào thư mục hướng dẫn nội bộ.
Chỉ commit/push khi chủ repository yêu cầu. Nộp GitHub và nộp LMS là hai bước riêng.
