"""Standalone publication-style paired-cost curves; plotting runtime is separate."""
import json
from pathlib import Path
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/prefix-checkpoint-v1/2026-12-04'
rows = json.loads((OUT / 'measured/summary.json').read_text(encoding='utf-8'))['per_family_k']
fig, axes = plt.subplots(2, 2, figsize=(9, 6), constrained_layout=True)
for ax, family in zip(axes.flat, ['server_prefix', 'stale_parent', 'rebind_freeze', 'local_chain']):
    selected = [r for r in rows if r['family'] == family]
    for mode, color in [('baseline', '#444444'), ('cold', '#228833'), ('growth', '#4477aa')]:
        ax.plot([r['k'] for r in selected], [r['median_ms'][mode] for r in selected],
                marker='o', label=mode, color=color)
    ax.set(xscale='log', yscale='log', xlabel='Events k', ylabel='Complete call (ms)', title=family)
    ax.set_xticks([8, 16, 32, 64, 128], labels=['8', '16', '32', '64', '128'])
    ax.grid(alpha=.2)
axes[0, 0].legend()
fig.suptitle('IS1: 3 fixed streams per family, 3 repeats; median of 9 calls')
fig.savefig(OUT / 'paired-cost.svg')
fig.savefig(OUT / 'paired-cost.png', dpi=160)
(OUT / 'plot-environment.json').write_text(json.dumps(dict(python=sys.version, matplotlib=matplotlib.__version__)) + '\n')
