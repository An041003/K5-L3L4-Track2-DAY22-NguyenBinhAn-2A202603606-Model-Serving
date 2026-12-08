#!/usr/bin/env python3
"""Generate a report from actual JSON; missing evidence is always explicit."""
from pathlib import Path
from collections import Counter
import json
import subprocess
import platform
import os

ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'results'; S=ROOT/'submission'

def load(p):
    return json.loads(p.read_text(encoding='utf-8-sig')) if p.exists() else {}

def fmt(x,d=2):
    if x is None: return 'Chưa đo'
    return f'{x:.{d}f}' if isinstance(x,(float,int)) and not isinstance(x,bool) else str(x)

def ms(x): return fmt(x*1000,1) if x is not None else 'Chưa đo'
def row(*xs): return '| '+' | '.join(str(x).replace('|','/').replace('\n',' ') for x in xs)+' |'
def ok(x): return 'Qua' if x is True else 'Trượt' if x is False else 'Chưa đo'

def runtime_flags(c):
    argv = c.get('argv', [])
    return f" -ngl {argv[argv.index('-ngl') + 1]}" if '-ngl' in argv else ''

def slot_label(c): return f"{c['np']}{runtime_flags(c)}"

def main():
    kv,po,qu,sw=[load(R/(n+'.json')) for n in ('kv','prompt_order','quant','sweep')]
    gate=load(S/'gate.json'); plan=load(S/'day22_plan.json')
    sl=sw.get('slo',plan); st=sl.get('ttft_p95_s',2); si=sl.get('itl_s',0.1)
    qr=qu.get('rows',[]); curves=sw.get('curves',[])
    valid=[r for r in qr if r.get('gate',{}).get('pass') is True and r['gate'].get('door1_kld') is True and r['gate'].get('door3_vi_tasks') is True]
    selected=max(valid,key=lambda r:r['tg128_tok_s']) if valid else None
    matching=bool(selected and sw.get('model')==selected.get('model'))
    # Official knee is TTFT-only. Conservative extra gate requires ITL p95 as well.
    knees=[]; combined=[]
    for c in curves:
        points=sorted(c.get('points',[]),key=lambda p:p['rate'])
        official=next((p for p in points if p['rate']==c.get('knee_rate')),None)
        if official: knees.append((c,official))
        dual=None
        for p in points:
            if p.get('stable') is not True or p.get('n_err',0) or p.get('ttft_p95_s') is None or p['ttft_p95_s']>st or p.get('itl_p95_s') is None or p['itl_p95_s']>si:
                break
            dual=p
        if dual: combined.append((c,dual))
    best=max(combined,key=lambda cp:(cp[1].get('goodput_rps') or 0,cp[1]['rate'],-cp[0]['np'])) if combined and matching else None
    m=next((d.get('machine',{}) for d in (sw,qu,po,kv) if d.get('machine')), {})
    engine=next((d.get('engine') for d in (sw,qu,po) if d.get('engine')),'Chưa chạy engine')
    created=next((d['created'] for d in (sw,qu,po,kv) if d.get('created')),'chưa đo')
    existing=(S/'REPORT.md').read_text(encoding='utf-8') if (S/'REPORT.md').exists() else ''
    # Regenerating a measured report on another computer must not relabel its hardware.
    recorded_machine=next((line for line in existing.splitlines() if line.startswith('Máy: ')),None) if f'Ngày đo: {created}' in existing else None
    if os.name=='nt' and not m.get('ram_gb') and not recorded_machine:
        try:
            raw=subprocess.check_output(['powershell','-NoProfile','-Command',"$c=Get-CimInstance Win32_ComputerSystem; $p=Get-CimInstance Win32_Processor | Select-Object -First 1; $g=Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name; [pscustomobject]@{chip=$p.Name;ram_gb=[math]::Round($c.TotalPhysicalMemory/1GB,1);gpu=($g -join ', ')} | ConvertTo-Json -Compress"],text=True,timeout=20)
            m.update(json.loads(raw))
        except (OSError,ValueError,subprocess.SubprocessError): pass
    L=['# LAB 22 · Báo cáo Model Serving & Inference Optimisation','', 'Học viên: Nguyễn Bình An · MSSV: 2A202603606 · Nhóm: 1 người',f"Máy: {m.get('chip','Chưa xác nhận')} · RAM: {m.get('ram_gb','Chưa xác nhận')} GiB · GPU: {m.get('gpu','Chưa xác nhận')} · OS: {m.get('os','Chưa xác nhận')}",f"Engine: {engine} · Tier: {plan.get('tier','chưa chốt')} · Ngày đo: {next((d['created'] for d in (sw,qu,po,kv) if d.get('created')),'chưa đo')}",'','## Khuyến nghị','']
    if recorded_machine:
        L[3]=recorded_machine
    if best:
        c,p=best
        L += [f"Khuyến nghị thử nghiệm {selected['model']} với -np {c['np']}{runtime_flags(c)} và khối system/tool cố định ở đầu. Bản này qua cửa 1 và cửa 3; tại điểm tải {fmt(p['rate'],3)} req/s, TTFT p95 {fmt(p['ttft_p95_s'],3)} s, ITL p95 {ms(p['itl_p95_s'])} ms, goodput {fmt(p.get('goodput_rps'),3)} req/s. Chọn điểm đạt cả hai SLO, ưu tiên goodput, chưa đủ điều kiện ship production vì chưa đo cửa 2 và còn các lỗi tác vụ dưới đây."]
    elif not qr: L += ['Chưa đo quant và sweep; không kết luận engine/quant/slot tối ưu. Kỳ vọng llama.cpp, prefix ổn định và 1–4 slot, cần xác minh bằng số.']
    elif not selected: L += ['Không có bản quant qua cả hai cửa bắt buộc; không khuyến nghị ship. Sweep (nếu có) chỉ để chẩn đoán.']
    else: L += [f"{selected['model']} qua gate, nhưng chưa có sweep đúng model đạt cả hai SLO. Không chốt cấu hình serving."]
    L += ['',row('Chỉ số','Giá trị','Nguồn'),row('---','---','---'),row('Bản quant khuyến nghị',selected['model'] if best else 'Chưa đủ bằng chứng','quant.json + sweep.json'),row('Số slot (-np)',best[0]['np'] if best else 'Chưa chốt','sweep.json'),row('Knee dưới cả hai SLO (req/s)',fmt(best[1]['rate'],3) if best else 'Chưa chốt','sweep.json'),row('SLO ghi trước khi đo',f'TTFT p95 ≤ {st} s; ITL ≤ {si*1000:g} ms','day22_plan.json'),'','## 1 · KV calculator','','Công thức FP16: 2 × layers × kv_heads × head_dim × 2 byte. Chỉ áp dụng attention chuẩn, không áp dụng trực tiếp cho MLA, hybrid hoặc sliding window.','',row('Config','B/token','MiB tại context','MiB tại 32K'),row('---','---','---','---')]
    for r in kv.get('calc',[]):
        L.append(row(r.get('config'),fmt(r.get('bytes_per_token_f16'),0),fmt(r.get('mib_at_ctx_f16')),fmt(r.get('mib_at_32k_f16'))))
    L += ['',row('Model','Cache','MiB tính','MiB server','Lệch %'),row('---','---','---','---','---')]
    for c in kv.get('server_checks',[]): L.append(row(c.get('model'),c.get('cache_type'),fmt(c.get('calc_mib')),fmt(c.get('server_mib')),fmt(c.get('diff_pct'))))
    if not kv.get('server_checks'): L+=['Chưa đối chiếu server.']
    else: L+=['Sai lệch phải ≤ 2%; nếu vượt ngưỡng, kiểm tra context/cells, kiểu KV và log cấp phát thực (không lấy dòng dry fit 0 MiB).']
    L += ['','## 2 · Thứ tự prompt','', 'Dự đoán từ lab kit, ghi trước khi đo trong day22_plan.json: A nhanh hơn B do tái sử dụng prefix cố định; B:256 có thể không khôi phục được prefix vì token mới thay đổi ngay đầu prompt. Đây là giả thuyết có sẵn của kit, không phải dự đoán cá nhân độc lập. Đối chiếu cache_n và prompt_n, không chỉ TTFT.', '',row('Biến thể','Lượt','TTFT median (ms)','cache_n median','prompt_n median'),row('---','---','---','---','---')]
    for r in po.get('runs',[]): L.append(row(r.get('variant'),len(r.get('turns',[])),fmt(r['ttft_median_s']*1000,0) if r.get('ttft_median_s') is not None else 'Chưa đo',fmt(r.get('cache_n_median'),0),fmt(r.get('prompt_n_median'),0)))
    if not po.get('runs'): L+=['Chưa chạy Task 2.']
    else:
        a=next((r for r in po['runs'] if r.get('layout')=='A' and r.get('cache_reuse')==0),None)
        b=next((r for r in po['runs'] if r.get('layout')=='B' and r.get('cache_reuse')==0),None)
        b256=next((r for r in po['runs'] if r.get('layout')=='B' and r.get('cache_reuse')==256),None)
        if a and b and a.get('ttft_median_s'):
            L += [f"B/A = {fmt(b['ttft_median_s']/a['ttft_median_s'])} lần theo TTFT trung vị. Dự đoán A nhanh hơn {'phù hợp' if a['ttft_median_s']<b['ttft_median_s'] else 'không phù hợp'} số đo."]
        if b and b256: L += [f"B:256 cache_n trung vị {fmt(b256.get('cache_n_median'),0)} so với B:0 {fmt(b.get('cache_n_median'),0)}; TTFT tương ứng {ms(b256.get('ttft_median_s'))} và {ms(b.get('ttft_median_s'))} ms. Không suy diễn cache hit từ TTFT đơn lẻ."]
    if (R/'prompt_order.svg').exists(): L+=['','![TTFT](../results/prompt_order.svg)']
    L += ['','## 3 · Quant ladder và gate','',f"Ngưỡng từ lab kit, cố định trước khi đo: mean KLD ≤ {gate.get('max_mean_kld')}; same-top ≥ {gate.get('min_same_top_pct')}%; giảm điểm VI ≤ {gate.get('max_vi_drop_pts')} điểm %. {gate.get('why','')}",f"Mốc gate trong kết quả: {qu.get('gate_thresholds',{}).get('file_edited','chưa đo')}",'',row('Model','GiB','tg128 t/s ± std','pp512 t/s ± std','KLD','Top %','PPL ratio','VN / n','Gate'),row('---','---','---','---','---','---','---','---','---')]
    for r in qr:
        k=r.get('kld',{}); v=r.get('vi',{});g=r.get('gate',{})
        L.append(row(r['model'],fmt(r.get('size_gib')),f"{fmt(r.get('tg128_tok_s'),1)} ± {fmt(r.get('tg128_std'),1)}",f"{fmt(r.get('pp512_tok_s'),1)} ± {fmt(r.get('pp512_std'),1)}",fmt(k.get('mean_kld'),4),fmt(k.get('same_top_pct')),fmt(k.get('ppl_ratio'),6),f"{v.get('correct','?')}/{v.get('n','?')}",ok(g.get('pass'))))
    if qr:
        q4=next((r for r in qr if 'Q4_K_M' in r['model']),None); q8=next((r for r in qr if 'Q8_0' in r['model']),None)
        if q4 and q8 and q8.get('tg128_tok_s') and q8.get('pp512_tok_s'):
            L += [f"Q4/Q8 decode: {fmt(q4['tg128_tok_s']/q8['tg128_tok_s'])}×; prefill: {fmt(q4['pp512_tok_s']/q8['pp512_tok_s'])}×. Weight quant kỳ vọng giảm băng thông decode; prefill phụ thuộc kernel và phần cứng. Không kết luận chênh lệch nhỏ nếu nằm trong nhiễu."]
        L += ['Số lần lặp: '+', '.join(f"{r['model']}: {r.get('repeats')}" for r in qr)+'. Cửa 2 chưa kiểm; không dùng kết quả này để ship thật.']
        if selected:
            vi = selected['vi']
            failures = [item for item in vi.get('items', []) if not item['ok']]
            kinds = ', '.join(f'{kind}: {count}' for kind, count in Counter(item['kind'] for item in failures).items())
            L += [f"Gate cửa 3 chỉ giới hạn mức giảm so với BF16, không đặt ngưỡng chất lượng tuyệt đối. {selected['model']} đạt {vi['correct']}/{vi['n']} ({fmt(vi['score_pct'])}%), còn sai {len(failures)} câu: {kinds or 'không có'}. Qua gate tương đối không chứng minh model đủ tin cậy để vận hành thật."]
            if failures:
                L += ['', row('Case sai của bản được chọn', 'Đáp án', 'Output thực tế'), row('---', '---', '---')]
                L += [row(item['id'], item['answer'], item['output']) for item in failures]
    else: L+=['Chưa có số benchmark, KLD, điểm VI; không ghi PASS giả.']
    if (R/'quant.svg').exists(): L+=['','![Quant](../results/quant.svg)']
    L += ['','## 4 · Knee','','Open-loop Poisson, cùng seed, warm-up mỗi slot, cùng độ dài output 32 token và context 4096/slot. Dự đoán từ lab kit, ghi trước khi đo: 2 slot có thể cải thiện so với 1, 4 slot có thể tăng ITL. Knee chính thức xét TTFT và ổn định; bổ sung kiểm tra ITL p95 để khuyến nghị. ITL p95 ở đây là percentile của ITL trung bình từng request theo starter, không phải percentile của mọi khoảng cách token.','',row('Slots','Rate req/s','TTFT p95 s','ITL p50 ms','ITL p95 ms','Goodput req/s','Ổn định','Lỗi'),row('---','---','---','---','---','---','---','---')]
    for curve_index, c in enumerate(curves):
        if curve_index:
            L += ['',row('Slots','Rate req/s','TTFT p95 s','ITL p50 ms','ITL p95 ms','Goodput req/s','Ổn định','Lỗi'),row('---','---','---','---','---','---','---','---')]
        for p in c.get('points',[]):
            no_success = p.get('n_ok') == 0
            L.append(row(slot_label(c),fmt(p.get('rate'),3),'N/A (0 thành công)' if no_success else fmt(p.get('ttft_p95_s'),3),'N/A' if no_success else ms(p.get('itl_p50_s')),'N/A' if no_success else ms(p.get('itl_p95_s')),fmt(p.get('goodput_rps'),3),p.get('stable'),p.get('n_err')))
        knee_text = f"{fmt(c['knee_rate'],3)} req/s" if c.get('knee_rate') is not None else 'không có mức tải đạt điều kiện trên lưới đã đo'
        L += ['',f"Knee TTFT chính thức -np {slot_label(c)}: {knee_text}."]
        for p in c.get('points', []):
            if p.get('n_err'):
                L += [f"-np {c['np']}, rate {fmt(p['rate'],3)} req/s: {p['n_err']}/{p['n']} request lỗi; {'; '.join(p.get('errors', []))}. Latency chỉ có ý nghĩa cho các request thành công; lỗi không được tính là đạt SLO."]
    for c in sw.get('diagnostic_curves', []):
        L += ['',f"Chẩn đoán ban đầu: -np {c['np']}, GPU auto (dừng sớm, không trộn với -ngl 24).",'',row('Rate req/s','TTFT p95 s','ITL p95 ms','Lỗi'),row('---','---','---','---')]
        for p in c['points']:
            L.append(row(fmt(p['rate'],3),fmt(p.get('ttft_p95_s'),3),ms(p.get('itl_p95_s')),p.get('n_err')))
        if c.get('knee_rate') is None:
            count='hai' if len(c['points']) == 2 else str(len(c['points']))
            L += ['', f'Không có mức tải đạt SLO trong {count} mức đã đo của cấu hình GPU auto này.']
        else:
            L += ['', f"Knee TTFT của cấu hình GPU auto này: {fmt(c['knee_rate'],3)} req/s."]
    by_slots = {c['np']: c for c in curves}
    if 1 in by_slots and 2 in by_slots:
        k1, k2 = by_slots[1].get('knee_rate'), by_slots[2].get('knee_rate')
        if k1 is not None and k2 is not None:
            L += [f"Giả thuyết từ kit rằng 2 slot có thể cải thiện throughput so với 1 {'phù hợp' if k2 > k1 else 'không được xác nhận'} với knee TTFT đã đo: {fmt(k2,3)} so với {fmt(k1,3)} req/s."]
    if 1 in by_slots and 4 in by_slots:
        p1 = {p['rate']: p for p in by_slots[1].get('points', [])}
        compare4 = next((c for c in sw.get('diagnostic_curves', []) if c['np'] == 4), by_slots[4])
        p4 = {p['rate']: p for p in compare4.get('points', [])}
        common = sorted(p1.keys() & p4.keys())
        if common and p1[common[0]].get('itl_p95_s') is not None and p4[common[0]].get('itl_p95_s') is not None:
            rate = common[0]
            L += [f"Ở cùng mức tải thấp nhất được thử cho cả hai cấu hình GPU auto ({fmt(rate,3)} req/s), ITL p95 trung bình-request của 1 slot là {ms(p1[rate]['itl_p95_s'])} ms, của 4 slot là {ms(p4[rate]['itl_p95_s'])} ms. Thêm slot phải được đánh giá đồng thời qua TTFT, ITL và goodput."]
    if curves:
        L += ['Knee là mức tải cao nhất đạt điều kiện trên lưới rate đã thử, không phải ước lượng chính xác một ngưỡng liên tục.']
    if sw.get('measurement_runs') and len(sw.get('aborted_attempts', [])) == 2:
        L += ['Cấu hình 4 slot GPU auto ban đầu dừng ở rate 0.897 req/s khi p95 vượt 5 s, nên chỉ có hai mức tải. Hai lần thử tiếp theo bị dừng trong warm-up vì log không tiến triển, chưa có điểm đo nào. Đã đo thêm một cấu hình riêng: 4 slot, -ngl 24, warm-up tuần tự hai vòng với id_slot rõ ràng. Giữ nguyên model, engine, context, SLO, seed, 20 request/rate và độ dài output; khác GPU offload, cách warm-up và lưới rate nên không quy mọi khác biệt cho số slot. Không ghép điểm của GPU auto vào đường -ngl 24. results/sweep.json giữ cấu hình ban đầu trong diagnostic_curves, cấu hình thử mới trong curves, cùng measurement_runs và aborted_attempts. Bản JSON gốc cùng log lưu tại results/logs/.']
    elif sw.get('measurement_runs'):
        L += [f"GPU auto và -ngl 24 là các cấu hình đo riêng, khác cách warm-up và lưới rate nên không quy mọi khác biệt cho số slot. Không ghép điểm giữa hai cấu hình. measurement_runs ghi nguồn từng lần; diagnostic_curves giữ đường GPU auto ban đầu; aborted_attempts ghi {len(sw.get('aborted_attempts', []))} lần dừng đã được cung cấp. Không kế thừa sự kiện dừng của một thí nghiệm lịch sử vào lần tái lập mới."]
    if not curves: L+=['Chưa có sweep.']
    if sw and not matching: L+=['Sweep chưa khớp model vượt gate được chọn, không gán knee này cho model khác.']
    if (R/'sweep.svg').exists(): L+=['','![Sweep](../results/sweep.svg)']
    L += ['','## Giới hạn','', 'Kết quả phụ thuộc CPU/GPU, RAM, runtime, nhiệt độ, phiên bản engine và tải nền. Model smoke 0.6B không đại diện cho 8B. Bộ 30 câu tiếng Việt và KLD corpus nhỏ chỉ là kiểm tra sơ bộ; p95 trên 20 request có nhiễu. Prefix chung và output ngắn không đại diện mọi traffic. Cửa 2 chưa chạy. Không sao chép số GV vào kết quả cá nhân.']
    missing=[n for n,d in [('KV',kv),('Prompt',po),('Quant',qu),('Sweep',sw)] if not d]
    if missing: L += ['','Chưa có evidence: '+', '.join(missing)+'.']
    if any(len(c.get('points',[]))<4 for c in curves): L += ['Sweep dừng sớm do vượt SLO/hàng chờ: verify có thể báo thiếu mức rate. Không tự tạo thêm điểm.']
    if any(len(r.get('turns',[]))<20 for r in po.get('runs',[])): L += ['Task 2 chạy rút gọn dưới 20 lượt; verify có thể FAIL; ghi rõ giới hạn theo README.']
    S.mkdir(exist_ok=True)
    (S/'REPORT.md').write_text('\n'.join(L)+'\n',encoding='utf-8')
    print('Wrote submission/REPORT.md; review interpretation before submission.')

if __name__=='__main__': main()
