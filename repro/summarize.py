"""Print paired timings and independent recall medians from the archived measurements."""
import json
import statistics as st
from pathlib import Path

root = Path(__file__).resolve().parent.parent / 'raw'
scenes = {'12K Irregular Sleeve': 'Sleeve', '10K Unstructured Fold': 'Unstructured', 'Coarse-on-Fine Contact': 'Coarse-on-Fine'}
def rows(name):
    return json.loads((root / (name + '.json')).read_text())['rows']
def quality(host, scene, stride, metric):
    data = [r for r in rows(f'{host}-release-quality') if r['scene'] == scene and r['stride'] == stride]
    return tuple(st.median(r['scores'][metric] for r in data if r['variant'] == arm) for arm in ['base', 'gated'])
def paired(host, kind, stride):
    data = [r for r in rows(f'{host}-release-{kind}') if r['stride'] == stride]
    groups = [{r['scene']: list(map(st.mean, r['times'])) for r in data if r['variant'] == arm} for arm in ['base', 'gated']]
    assert groups[0].keys() == groups[1].keys()
    return tuple([sum(values) for values in zip(*[g[n] for n in sorted(g)])] for g in groups)
def change(a, b):
    return st.median(100 * (y / x - 1) for x, y in zip(a, b))
def table():
    lines = ['| GPU | Scene | Hash stride | Edge Top-4 | Critical edge recall | GPU time change |',
             '|---|---|---:|---:|---:|---:|']
    for host, gpu in [('numi','M6'),('macmini','M4 Pro')]:
        for scene, short in scenes.items():
            for stride in [2,1]:
                top = quality(host, scene, stride, 3)
                crit = quality(host, scene, stride, 1)
                cost = change(*paired(host, short, stride))
                lines.append(f'| {gpu} | {scene} | {stride} | {top[0]:.2f}% → {top[1]:.2f}% | {crit[0]:.2f}% → {crit[1]:.2f}% | {cost:+.2f}% |')
    return '\n'.join(lines)
if __name__ == '__main__':
    print(table())
    for host in ['numi', 'macmini']:
        for stride in [2,1]:
            for block in ['time','repeat']:
                if (root/f'{host}-release-{block}.json').is_file():
                    print(host, 'sum of 12 scene times', stride, block, change(*paired(host,block,stride)))
        q = rows(f'{host}-release-quality')
        assert max(r['invalid'] for r in q) == 0
        assert max(r['scores'][4] for r in q) < 2.5
        for arm in ['base','release']:
            trace = rows(f'{host}-coverage-{arm}-trace')
            print(host, arm, 'proposed / emitted recall',
                  [st.mean(100*r[k]/r['slots'] for r in trace) for k in ['proposed','emitted']])
