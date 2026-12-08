"""Replay the recorded np4/-ngl 24 experiment using the official sweep code.

Only output routing and CLI safeguards were added to the actual experiment source.
No server starts when this module is imported or --help is requested.
"""
import argparse
import importlib.util
from functools import partial
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'steps'), str(ROOT)]
from servekit.client import complete

async def sequential_warm_up(url, make, slots):
    results = []
    for rnd in range(2):
        for slot in range(slots):
            print(f'Warm-up sequential round {rnd + 1}, explicit slot {slot}', flush=True)
            result = await complete(url, {**make(10_000 + rnd * 100 + slot), 'id_slot': slot}, 600)
            results.append(result)
            print(f'  ok={result.ok}, ttft={result.ttft}, e2e={result.e2e}, error={result.error}', flush=True)
            if not result.ok:
                raise SystemExit('Sequential warm-up failed; no measurement points fabricated.')
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, default=Path('models/Qwen3-0.6B-Q8_0.gguf'))
    parser.add_argument('--output-dir', type=Path, required=True, help='New experiment folder; must not exist.')
    parser.add_argument('--port', type=int, default=8792)
    args = parser.parse_args()
    model = args.model.resolve()
    if not model.is_file():
        parser.error(f'Model not found: {args.model}')
    output = args.output_dir.resolve()
    if output.exists():
        parser.error('Output folder already exists. Choose a NEW folder; original evidence is never overwritten.')
    if model.name != 'Qwen3-0.6B-Q8_0.gguf':
        parser.error('This replay is specifically for the recorded Qwen3-0.6B-Q8_0 experiment.')
    os.chdir(ROOT)
    from servekit.server import find
    find('llama-server')
    output.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location('_day22_followup_sweep', ROOT / 'steps/4_sweep.py')
    sweep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sweep)
    import _common
    # Redirect only paths. The official Poisson generator, client, SLO and knee are unchanged.
    _common.RESULTS = output / 'results'
    sweep.ROOT = output
    sweep.warm_up = sequential_warm_up
    sweep.llama_server = partial(sweep.llama_server, extra=['-ngl', '24'])
    model_arg = model.relative_to(ROOT).as_posix() if model.is_relative_to(ROOT) else model.as_posix()
    sys.argv = [str(ROOT / 'steps/4_sweep.py'), '--model', model_arg,
                '--np', '4', '--rates', '0.25', '0.35', '0.45', '0.55', '--n', '20',
                '--n-predict', '32', '--seed', '22', '--slo-ttft', '2', '--slo-itl', '0.1', '--port', str(args.port)]
    sweep.main()
    path = output / 'results/sweep.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    data['warmup_method'] = '2 rounds, sequential requests with explicit id_slot 0..3; official measurement unchanged'
    data['runtime_variant'] = 'np4 with -ngl 24 for additional VRAM margin; compare separately from automatic GPU offload'
    data['curves'][0]['variant'] = 'np4-ngl24'
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')

if __name__ == '__main__':
    main()
