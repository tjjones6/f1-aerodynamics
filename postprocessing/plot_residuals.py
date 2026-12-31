"""Solver health: initial residuals, continuity error and time per iteration.

  python3 plot_residuals.py ../cases/baseline_coarse
"""
from aero_data import *


def main(args):
    case = args.cases[0]
    r, s = residuals(case), solver_log(case)
    fig, ax = plt.subplots(2, 2, figsize=(DOUBLE, 4.8), sharex=True)
    ax = ax.ravel()
    names = {"p": r"$p$", "Ux": r"$U_x$", "Uy": r"$U_y$", "Uz": r"$U_z$", "k": r"$k$", "omega": r"$\omega$",
             "nuTilda": r"$\tilde{\nu}$"}
    for i, group in enumerate((("p", "Ux", "Uy", "Uz"), ("k", "omega", "nuTilda"))):
        group = [k for k in group if k in r]        # depends on the turbulence model
        for k, col, ls in zip(group, COLORS, STYLES):
            ax[i].semilogy(r["Time"], r[k], color=col, ls=ls, lw=1, label=names[k])
        ax[i].set_ylabel("Initial residual")
        ax[i].legend(ncols=len(group), loc="upper right")
        lo, hi = ax[i].get_ylim()
        ax[i].set_ylim(lo, hi * 5)                  # room for the legend
    ax[2].semilogy(s["Time"], s["local"], color=COLORS[0], lw=1)
    ax[2].set_ylabel("Local continuity error")
    ok = np.isfinite(s["seconds"])
    ax[3].plot(s["Time"][ok], rolling(s["seconds"][ok], 50), color=COLORS[0], lw=1)
    ax[3].set_ylim(0, np.nanpercentile(s["seconds"], 99) * 1.4 if ok.any() else 1)
    ax[3].set_ylabel("Time per iteration (s),\n50-iteration mean")
    for i, a in enumerate(ax):
        panel(a, i)
    for a in ax[2:]:
        a.set_xlabel("Iteration")
        a.set_xlim(0, r["Time"][-1])
    save(fig, args.out, "residuals")


if __name__ == "__main__":
    main(prepare(cli(__doc__, many=False).parse_args()))
