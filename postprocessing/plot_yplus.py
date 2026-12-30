"""Near-wall resolution: mean and range of y+ on every surface at the last saved iteration.

  python3 plot_yplus.py ../cases/baseline_coarse

The band marks 30 < y+ < 300, where wall functions based on the log law are normally valid.
"""
from aero_data import *


def main(args):
    it, d = yplus(args.cases[0])
    names = sorted(d, key=lambda n: d[n][2])
    lo, hi, mean = np.array([d[n] for n in names]).T
    y = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(DOUBLE * 0.75, 0.9 + 0.2 * len(names)))
    ax.axvspan(30, 300, color="#e6e6e6", lw=0, zorder=0, label=r"$30 < y^+ < 300$")
    ax.hlines(y, np.maximum(lo, 1e-2), hi, color=MUTED, lw=0.8, label="Minimum to maximum")
    ax.plot(mean, y, "o", ms=5, color=COLORS[0], mec="white", mew=0.6, label="Mean over faces")
    ax.set_xscale("log")
    ax.set_yticks(y, [n.replace("_", " ").capitalize() for n in names])
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel(rf"$y^+$ at iteration {float(it):.0f}")
    fig.legend(*ax.get_legend_handles_labels(), loc="outside upper center", ncols=3)
    save(fig, args.out, "yplus")


if __name__ == "__main__":
    main(prepare(cli(__doc__, many=False).parse_args()))
