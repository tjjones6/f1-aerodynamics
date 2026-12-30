"""Force coefficient histories, with a table of window averages.

  python3 plot_forces.py ../cases/baseline_coarse
  python3 plot_forces.py ../cases/baseline_coarse ../cases/baseline_coarse_slots     (overlay)

Thin lines are raw values, thick lines the trailing 100-iteration mean, the grey band
the averaging window, and the dotted line AirShaper's published result.
"""
import csv
from aero_data import *


def main(args):
    keys = ["Cd", "Cl", "Cl(f)", "Cl(r)", "FB", "LD"]
    data = [forces(c) for c in args.cases]
    ref = dict(AIRSHAPER, LD=-AIRSHAPER["Cl"] / AIRSHAPER["Cd"])
    fig, axes = plt.subplots(3, 2, figsize=(DOUBLE, 6.6), sharex=True)
    for i, (ax, k) in enumerate(zip(axes.flat, keys)):
        seen = [ref[k]]
        for d, col, ls, c in zip(data, COLORS, STYLES, args.cases):
            m = rolling(d[k])
            ax.plot(d["Time"], d[k], color=col, lw=0.4, alpha=0.4)
            ax.plot(d["Time"], m, color=col, ls=ls, lw=1.5, label=case_label(c))
            settled = d[k][d["Time"] > min(100, d["Time"][-1] / 2)]       # start-up spikes would squash the axis
            seen += [np.nanpercentile(settled, 0.5), np.nanpercentile(settled, 99.5)]
        ax.axhline(ref[k], color=INK, ls=":", lw=1, label="AirShaper, Update 2 (72.7M cells)")
        pad = 0.12 * (max(seen) - min(seen) or 1)
        ax.set_ylim(min(seen) - pad, max(seen) + pad)
        ax.set_ylabel(LABEL[k])
        panel(ax, i)
        if len(data) == 1:
            t = data[0]["Time"]
            ax.axvspan(t[max(0, len(t) - args.window)], t[-1], color="#eeeeee", lw=0, zorder=0)
    for ax in axes[-1]:
        ax.set_xlabel("Iteration")
        ax.set_xlim(0, max(d["Time"][-1] for d in data))
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="outside upper center", ncols=2)
    save(fig, args.out, "force_history")

    with open(args.out / "force_summary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "cells", "iterations", "coefficient", "mean", "std", "std_error", "drift", "airshaper"])
        for c, d in zip(args.cases, data):
            for k in keys:
                s = stats(d[k], args.window)
                w.writerow([c.name, cells(c), f"{d['Time'][-args.window:][0]:.0f}-{d['Time'][-1]:.0f}", k,
                            *(f"{v:.5f}" for v in s), f"{ref[k]:.4f}"])
    print(f"  {args.out / 'force_summary.csv'}")


if __name__ == "__main__":
    main(prepare(cli(__doc__).parse_args()))
