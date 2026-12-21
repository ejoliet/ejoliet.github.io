"""Draw actual visit times and the conditional color offset from the same rows."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from cadence import OUT, envelope, visits, pair

INK, DIM, RULE = '#172d3d', '#456073', '#d8e2e6'
BLUE, RUST = '#006b85', '#b44321'


def main():
    rows = visits()
    pairs = pair(rows)
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                         'text.color': INK, 'axes.labelcolor': DIM, 'xtick.color': DIM,
                         'ytick.color': DIM, 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.spines.left': False, 'axes.edgecolor': RULE,
                         'xtick.major.size': 0, 'ytick.major.size': 0})
    fig = plt.figure(figsize=(10, 7.8))
    def label(x, y, s, size=11, color=INK, weight='normal', **kw):
        fig.text(x, y, s, fontsize=size, color=color, weight=weight, **kw)
    label(.055, .945, 'ROMAN   /   LARGE MAGELLANIC CLOUD                                      PID 1006     •     9–10 NOV 2026', 11, BLUE, 'bold')
    label(.055, .878, 'The same pointing, over seven hours apart', 23, INK, 'bold')
    label(.055, .828, 'For a two-hour variable, the longer delay would put the two filters closer in phase.', 12)
    label(.055, .753, '01    Observed delay between filter starts', 13, INK, 'bold')
    ax = fig.add_axes([.19, .583, .74, .143])
    ax.set(xlim=(7.19, 8.02), ylim=(.42, 2.58), yticks=[1,2], yticklabels=['Pass 2  ·  44','Pass 1  ·  49'])
    ax.set_xticks([7.25, 7.41666667, 7.58333333, 7.75, 7.91666667],
                  ['7 h 15 m','7 h 25 m','7 h 35 m','7 h 45 m','7 h 55 m'])
    ax.tick_params(pad=8)
    ax.grid(axis='x', color=RULE, lw=.8)
    ax.set_axisbelow(True)
    groups = []
    for sweep, c, style in [(1, BLUE, '-'), (2, RUST, '--')]:
        lag = np.array([p['lag_s']/3600 for p in pairs if p['sweep'] == sweep])
        groups.append((lag, c, style))
        y = 3 - sweep
        ax.vlines(lag, y-.20, y+.20, color=c, lw=.85)
        ax.text(lag.min()-.023 if sweep==1 else lag.max()+.023, y,
                f'{np.median(lag):.2f} h median', ha='right' if sweep==1 else 'left',
                va='center', color=c, fontweight='bold')
    label(.055, .485, '02    Maximum color offset for an illustrative variable', 13, INK, 'bold')
    label(.055, .447, 'Sinusoid with a 0.20 mag peak-to-peak range. Lines show medians, shading spans all pairs.', 10.5, DIM)
    ax = fig.add_axes([.135, .151, .80, .255])
    periods = np.linspace(1.8, 2.2, 801)
    ax.set(xlim=(1.8, 2.2), ylim=(0, 206), yticks=[0,50,100,150,200])
    ax.set_xticks(np.arange(1.8,2.21,.1))
    ax.set_xlabel('Assumed stellar period (hours)', labelpad=8)
    ax.set_ylabel('Offset (millimagnitudes)', labelpad=9)
    ax.tick_params(pad=7)
    ax.grid(axis='y', color=RULE, lw=.8)
    ax.axvline(2, lw=1.1, color=DIM, ls=':')
    for n,(lag,c,style) in enumerate(groups, 1):
        curve = envelope(lag[:,None], periods)*1000
        ax.fill_between(periods, curve.min(0), curve.max(0), color=c, alpha=.15, lw=0)
        ax.plot(periods, np.median(curve,axis=0), color=c, lw=2.4, ls=style)
        y = np.median(envelope(lag,2))*1000
        ax.scatter([2],[y], color=c,s=55,zorder=4,edgecolor='white')
        ax.annotate(f'Pass {n}   {y:.0f} mmag', (2, y), xytext=(-10, -16 if n==2 else 12),
                    textcoords='offset points', ha='right', color=c, fontweight='bold',
                    bbox=dict(fc='white',ec='none',pad=1,alpha=.9))
    label(.055, .028, 'Source   STScI Dataset Q  /  CAR-138     •     93 paired field centers     •     Modeled offsets, not measured stellar colors', 9.5, DIM)
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT/'cadence.png', dpi=190)
    plt.close(fig)


if __name__ == '__main__':
    main()
