#!/usr/bin/env python3
"""Local orchestration for the official Day22 starter. Never fabricates results."""
from __future__ import annotations
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
S = ROOT / 'submission'
R = ROOT / 'results'
MODELS = Path(os.environ.get('N22_MODELS', ROOT / 'models')).resolve()
TIERS = {'smoke':'0.6B','8gb':'1.7B','16gb':'8B'}


def run(*args):
    def argument(value):
        if isinstance(value, Path):
            return value.relative_to(ROOT).as_posix() if value.is_relative_to(ROOT) else value.as_posix()
        return str(value)
    cmd = [sys.executable, *map(argument,args)]
    print('\n>>>', subprocess.list2cmdline(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def read(name):
    p = R / (name + '.json')
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else None


def preflight():
    if not (ROOT/'steps/1_kv.py').is_file():
        raise SystemExit('Run this tool inside the original Day22 repository.')
    if sys.version_info < (3,11):
        raise SystemExit('Python 3.11+ required.')
    d = os.environ.get('LLAMA_BIN_DIR')
    if d:
        os.environ['PATH'] = d + os.pathsep + os.environ.get('PATH','')
    missing = [x for x in ('llama-server','llama-bench','llama-perplexity','llama-quantize') if not shutil.which(x)]
    if missing:
        raise SystemExit('Missing binaries: '+', '.join(missing)+'; set LLAMA_BIN_DIR to the folder containing executables.')
    # Upstream uses Unix SIGINT; Windows Popen only supports limited signals.
    if os.name == 'nt':
        p = ROOT/'servekit/server.py'
        source = p.read_text(encoding='utf-8')
        old = '        proc.send_signal(signal.SIGINT)'
        if old in source:
            backup = p.with_suffix('.py.day22-backup')
            if not backup.exists():
                shutil.copy2(p, backup)
            p.write_text(source.replace(old, '        if proc.poll() is None:\n            proc.terminate() if os.name == "nt" else proc.send_signal(signal.SIGINT)'), encoding='utf-8')
            print('Applied Windows process shutdown compatibility patch; backup:', backup)
    print('Python:',sys.version.split()[0])
    result = subprocess.run([shutil.which('llama-server'), '--version'], check=True, capture_output=True, text=True)
    print(result.stdout + result.stderr, end='')


def model(tier, quant):
    return MODELS / f'Qwen3-{TIERS[tier]}-{quant}.gguf'


def model_args(a):
    q4, q8, bf = [model(a.tier,q) for q in ('Q4_K_M','Q8_0','BF16')]
    return q4,q8,bf


def require(*paths):
    for p in paths:
        if not p.is_file():
            raise SystemExit(f'Missing: {p}')


def freeze(a):
    p = S/'day22_plan.json'
    plan = {'tier':a.tier, 'ttft_p95_s':a.slo_ttft, 'itl_s':a.slo_itl, 'turns':a.turns,'repeats':a.repeats,'chunks':a.chunks,'seed':22, 'prediction_source':'Supplied Day22 lab kit; hypotheses recorded before local model measurements, not an independent personal prediction.', 'prediction_prompt':'A faster than B because fixed prefix is reused; B:256 may not recover a changed first token.', 'prediction_slots':'2 slots may improve throughput over 1; 4 may hurt ITL. Actual knee unknown.'}
    new_plan = not p.exists()
    if p.exists():
        prev=json.loads(p.read_text(encoding='utf-8'))
        if prev!=plan:
            raise SystemExit('Plan differs from recorded plan. Do not alter it after measuring. Use a fresh experiment folder for a different plan.')
    else:
        S.mkdir(exist_ok=True)
        p.write_text(json.dumps(plan,indent=2),encoding='utf-8')
    gate = json.loads((S/'gate.json').read_text(encoding='utf-8-sig'))
    if any(gate.get(k) is None for k in ('max_mean_kld','min_same_top_pct','max_vi_drop_pts')) or not gate.get('why'):
        raise SystemExit('Fill gate.json before measurements.')
    snapshot=S/'day22_gate_snapshot.json'
    if snapshot.exists() and json.loads(snapshot.read_text(encoding='utf-8'))!=gate:
        raise SystemExit('Gate changed since plan was frozen; keep the original gate.')
    if not snapshot.exists():
        snapshot.write_text(json.dumps(gate,ensure_ascii=False,indent=2),encoding='utf-8')
    if new_plan and not any((R / f'{n}.json').exists() for n in ('prompt_order','quant','sweep')):
        run('tools/day22_report.py')  # put predictions in REPORT before any model measurements


def select_quant(d, tier):
    if not d or not d.get('rows'):
        raise SystemExit('Run quant first; sweep must use the actual selected quant.')
    rows=[r for r in d['rows'] if r.get('model','').startswith('Qwen3-'+TIERS[tier]+'-')]
    if not rows:
        raise SystemExit('quant.json model tier differs from plan.')
    complete=[r for r in rows if r.get('gate',{}).get('pass') is True and r.get('gate',{}).get('door1_kld') is True and r.get('gate',{}).get('door3_vi_tasks') is True]
    if complete:
        return max(complete,key=lambda r:r['tg128_tok_s']),True
    return max(rows,key=lambda r:r['size_gib']),False


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['preflight','plan','download','calc','kv','prompt','quant','sweep','report','verify','all'])
    p.add_argument('--tier',choices=TIERS,default='smoke')
    p.add_argument('--kld-base',type=Path)
    p.add_argument('--base-model',type=Path)
    p.add_argument('--turns',type=int,choices=[10,20],default=20)
    p.add_argument('--repeats',type=int,default=3)
    p.add_argument('--chunks',type=int,default=8)
    p.add_argument('--slo-ttft',type=float,default=2.0)
    p.add_argument('--slo-itl',type=float,default=0.1)
    p.add_argument('--rates',type=float,nargs='+')
    p.add_argument('--n',type=int,default=20)
    p.add_argument('--port',type=int,default=8792)
    a=p.parse_args()
    if a.repeats<3 or a.chunks<1 or a.n<1 or min(a.slo_ttft,a.slo_itl)<=0 or (a.rates and (len(a.rates)<4 or min(a.rates)<=0)):
        p.error('Require >=3 repeats, positive chunks/n/SLO and >=4 positive explicit rates.')
    if a.stage=='report':
        run('tools/day22_report.py'); return
    if a.stage=='verify':
        run('verify.py'); return
    if a.stage=='calc':
        run('steps/1_kv.py'); return
    if a.stage=='plan':
        freeze(a); return
    preflight()
    if a.stage=='preflight': return
    freeze(a)
    q4,q8,bf=model_args(a)
    stages=['download','kv','prompt','quant','sweep','report','verify'] if a.stage=='all' else [a.stage]
    if 'quant' in stages and a.tier!='smoke' and not (a.kld_base or a.base_model):
        p.error('For 8gb/16gb supply a matching --kld-base or --base-model; 8B BF16 usually exceeds laptop RAM.')
    for stage in stages:
        if stage=='download':
            run('tools/get_models.py','--tier',a.tier)
        elif stage=='kv':
            require(q4)
            run('steps/1_kv.py','--model',q4,'--config',f'data/configs/Qwen3-{TIERS[a.tier]}.json','--cache-types','f16','q8_0','--port',a.port)
        elif stage=='prompt':
            require(q4)
            run('steps/2_prompt_order.py','--model',q4,'--turns',a.turns,'--variants','A:0','B:0','B:256','--port',a.port)
        elif stage=='quant':
            require(q4,q8)
            ladder=[q4,q8]
            if a.kld_base:
                require(a.kld_base); base=['--kld-base',a.kld_base]
            else:
                b=a.base_model or bf; require(b); base=['--base-model',b]
                if a.tier=='smoke' and b==bf: ladder.append(bf)
            run('steps/3_quant.py','--models',*ladder,*base,'--chunks',a.chunks,'--ctx',512,'--repeats',a.repeats,'--port',a.port)
        elif stage=='sweep':
            selected,passed=select_quant(read('quant'),a.tier)
            if not passed: print('No quant passed gate; measuring largest model for diagnostics only, NOT deployment.')
            m=MODELS/selected['model'];require(m)
            run('steps/4_sweep.py','--model',m,'--np',1,2,4,'--n',a.n,'--n-predict',32,'--seed',22,'--slo-ttft',a.slo_ttft,'--slo-itl',a.slo_itl,'--port',a.port,*( ['--rates',*a.rates] if a.rates else []))
        elif stage=='report': run('tools/day22_report.py')
        elif stage=='verify': run('verify.py')

if __name__=='__main__': main()
