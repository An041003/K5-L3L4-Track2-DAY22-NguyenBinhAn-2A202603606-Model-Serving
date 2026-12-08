"""Combine the actual recorded sweep runs without changing measured values.

This is the original experiment merger with explicit immutable inputs/output.
GPU auto and np4/-ngl 24 remain distinct curves. No benchmark is run.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from servekit import svgplot


def canonical_argv(argv):
    # Only compare executable/model basenames across checkout locations; keep stored argv intact.
    out = list(argv)
    out[0] = out[0].replace('\\', '/').rsplit('/', 1)[-1].lower()
    if '-m' in out:
        i = out.index('-m') + 1
        out[i] = out[i].replace('\\', '/').rsplit('/', 1)[-1]
    return out


def merge_runs(original, followup, initial_source, followup_source, template=None):
    for key in ('model', 'engine', 'machine', 'slo', 'load'):
        assert original[key] == followup[key], f'Experimental conditions differ: {key}'
    assert [c['np'] for c in followup['curves']] == [4]
    new = followup['curves'][0]
    old = next(c for c in original['curves'] if c['np'] == 4)
    assert old['ctx'] == new['ctx'] and canonical_argv(old['argv']) == canonical_argv(new['argv'][:-2])
    assert new['argv'][-2:] == ['-ngl', '24']
    # A rate may occur in both runtime configurations; their curves remain separate.
    assert len(new['points']) >= 4, 'Follow-up stopped early; preserve it before choosing further measurements.'
    merged = deepcopy(original)
    merged['created'] = followup['created']
    merged['measurement_runs'] = [
        {'id': 'initial', 'created': original['created'], 'source': initial_source,
         'slots': [1, 2, 4], 'rates': original['rates'], 'warmup_method': 'official concurrent 2 rounds'},
        {'id': 'np4-followup', 'created': followup['created'], 'source': followup_source,
         'slots': [4], 'rates': followup['rates'], 'warmup_method': followup.get('warmup_method'),
         'runtime_variant': followup.get('runtime_variant')},
    ]
    merged['aborted_attempts'] = []  # Fresh replay has no historical aborted attempts.
    merged['diagnostic_curves'] = [deepcopy(old)]
    merged['diagnostic_curves'][0]['variant'] = 'np4-auto'
    merged['curves'] = [c for c in merged['curves'] if c['np'] != 4]
    for curve in merged['curves'] + merged['diagnostic_curves']:
        curve['variant'] = curve.get('variant', f"np{curve['np']}-auto")
        for point in curve['points']:
            point['measurement_run'] = 'initial'
    extra_curve = deepcopy(new)
    for point in extra_curve['points']:
        point['measurement_run'] = 'np4-followup'
    merged['curves'].append(extra_curve)
    merged['diagnostic_note'] = 'Original np4-auto curve stopped early after two overloaded levels; retained separately. New np4-ngl24 curve is a distinct runtime configuration, not additional points on np4-auto.'
    if len(old['points']) != 2 or old['knee_rate'] is not None:
        merged['diagnostic_note'] = 'Original np4-auto is retained separately. New np4-ngl24 is a distinct runtime configuration, not additional points on np4-auto.'
    merged['rates'] = sorted({p['rate'] for c in merged['curves'] for p in c['points']})
    merged['rates_by_np'] = {str(c['np']): [p['rate'] for p in c['points']] for c in merged['curves']}

    if template is not None:
        # Historical metadata is reused only with its exact original runs, never with new timings.
        for key in ('model', 'engine', 'machine', 'slo', 'load'):
            assert template[key] == merged[key], f'Template conditions differ: {key}'
        assert template['created'] == followup['created'], 'Template is from a different experiment.'
        assert merged['curves'] == template['curves'], 'Template primary measurements differ.'
        assert merged['diagnostic_curves'] == template['diagnostic_curves'], 'Template diagnostics differ.'
        by_id = {run['id']: run for run in template['measurement_runs']}
        assert by_id['initial']['created'] == original['created']
        assert by_id['np4-followup']['created'] == followup['created']
        merged['measurement_runs'] = deepcopy(template['measurement_runs'])
        merged['aborted_attempts'] = deepcopy(template['aborted_attempts'])
    return merged


def write_outputs(merged, output):
    marks = [(c['knee_rate'], next(p['ttft_p95_s'] for p in c['points'] if p['rate'] == c['knee_rate']),
              f"knee np{c['np']}") for c in merged['curves'] if c['knee_rate'] is not None]
    svgplot.lines(output / 'sweep.svg',
        [{'name': c['variant'], 'pts': [(p['rate'], p['ttft_p95_s']) for p in c['points']]} for c in merged['curves']] +
        [{'name': c['variant'], 'dash': True, 'pts': [(p['rate'], p['ttft_p95_s']) for p in c['points']]} for c in merged['diagnostic_curves']],
        title='p95 TTFT open-loop: các cấu hình runtime đã đo',
        xlabel='request/giây', ylabel='p95 TTFT (s)',
        hline=(merged['slo']['ttft_p95_s'], 'SLO 2 s'), marks=marks)

    (output / 'sweep.json').write_text(json.dumps(merged, ensure_ascii=False, indent=1), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--initial', type=Path, required=True)
    parser.add_argument('--followup', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True, help='NEW directory; never overwrite evidence.')
    parser.add_argument('--metadata-template', type=Path, help='Optional historical final JSON, only for its exact raw runs.')
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output.exists():
        parser.error('Output folder already exists. Choose a NEW folder.')
    read = lambda path: json.loads(path.read_text(encoding='utf-8'))
    template = read(args.metadata_template) if args.metadata_template else None
    merged = merge_runs(read(args.initial), read(args.followup), args.initial.as_posix(), args.followup.as_posix(), template)
    output.mkdir(parents=True, exist_ok=False)
    write_outputs(merged, output)
    print(f'Wrote {output / "sweep.json"} and sweep.svg. Inputs are unchanged.')
    for curve in merged['curves']:
        print(curve['variant'], 'levels', len(curve['points']), 'knee', curve['knee_rate'])

if __name__ == '__main__':
    main()
