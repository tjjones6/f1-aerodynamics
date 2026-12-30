"""Where drag and lift come from: contribution of each part, averaged over the window.

  python3 plot_components.py ../cases/baseline_coarse ../cases/baseline_coarse_slots

Writes component_breakdown (bars) and, for one case, component_history (against iteration).
"Other" is the whole car minus the named groups: suspension, mirrors, helmet, ducts, etc.
"""
from aero_data import *


def load(case):
    d = {n: forces(case, k) for k, n in COMPONENTS.items()}
    car = forces(case)
    n = min(len(car["Time"]), *(len(v["Time"]) for v in d.values()))     # a live run may be mid-write
    d = {k: {c: v[c][:n] for c in ("Time", "Cd", "Cl")} for k, v in d.items()}
    d["Other"] = {"Time": car["Time"][:n], **{c: car[c][:n] - sum(v[c] for v in d.values()) for c in ("Cd", "Cl")}}
    return d


def main(args):
    data = [load(c) for c in args.cases]
    parts = list(data[0])
    fig, axes = plt.subplots(1, 2, figsize=(DOUBLE, 1.5 + 0.22 * len(parts) * (len(data) + 0.6)), sharey=True)
    h = 0.8 / len(data)
    for i, (ax, k) in enumerate(zip(axes, ("Cd", "Cl"))):
        ends = [0]
        for j, (d, c) in enumerate(zip(data, args.cases)):
            v = [d[p][k][-args.window:].mean() for p in parts]
            y = np.arange(len(parts)) + (j - (len(data) - 1) / 2) * h
            ax.barh(y, v, h * 0.88, color=COLORS[j], label=case_label(c))
            for a, b in zip(y, v):
                ax.annotate(f"{b:.3f}".replace("-", "\u2212"), (b, a), (3 if b >= 0 else -3, 0), textcoords="offset points",
                            va="center", ha="left" if b >= 0 else "right", fontsize=7)
            ends += v
        span = max(ends) - min(ends)
        ax.set_xlim(min(ends) - (0.2 * span if min(ends) < 0 else 0), max(ends) + 0.2 * span)
        ax.axvline(0, color=INK, lw=0.6)
        ax.set_xlabel(f"Contribution to {LABEL[k]}")
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", length=0)
        panel(ax, i)
    axes[0].set_yticks(range(len(parts)), parts)
    axes[0].invert_yaxis()
    if len(data) > 1:
        fig.legend(*axes[0].get_legend_handles_labels(), loc="outside upper center", ncols=2)
    save(fig, args.out, "component_breakdown")

    if len(data) == 1:
        fig, axes = plt.subplots(1, 2, figsize=(DOUBLE, 3.0), sharex=True)
        for i, (ax, k) in enumerate(zip(axes, ("Cd", "Cl"))):
            seen = []
            for p, col, ls in zip(parts, COLORS, STYLES):
                t, m = data[0][p]["Time"], rolling(data[0][p][k], 50)
                ax.plot(t, m, color=col, ls=ls, label=p)
                seen += [m[t > min(100, t[-1] / 2)].min(), m[t > min(100, t[-1] / 2)].max()]
            pad = 0.1 * (max(seen) - min(seen))
            ax.set_ylim(min(seen) - pad, max(seen) + pad)
            ax.set_xlim(0, t[-1])
            ax.set_xlabel("Iteration")
            ax.set_ylabel(f"{LABEL[k]}, 50-iteration mean")
            panel(ax, i)
        fig.legend(*axes[0].get_legend_handles_labels(), loc="outside upper center", ncols=len(parts))
        save(fig, args.out, "component_history")


if __name__ == "__main__":
    main(prepare(cli(__doc__).parse_args()))
