"""Grid refinement study: Richardson extrapolation and Grid Convergence Index (GCI).

  python3 grid_study.py ../cases/COARSE ../cases/MEDIUM ../cases/FINE

Follows Celik et al., J. Fluids Eng. 130 (2008) 078001, with safety factor 1.25. The cell
size is the base cell from blockMeshDict, because all other sizes scale with it.
Writes grid_convergence.pdf/.png and grid_convergence.csv.
"""
import csv
from aero_data import *


def base_cell(case):
    s = (case / "system/blockMeshDict").read_text()
    return 42.0 / int(re.search(r"^nx\s+(\d+);", s, re.M)[1])       # domain is 42 m long


def gci(h, f):
    """h and f ordered fine, medium, coarse. Returns kind, order p, extrapolated value, GCI (%) fine and medium."""
    r21, r32 = h[1] / h[0], h[2] / h[1]
    e21, e32 = f[1] - f[0], f[2] - f[1]
    if e21 == 0 or e32 == 0:
        return "no change", np.nan, f[0], np.nan, np.nan
    kind = "oscillatory" if e32 / e21 < 0 else "monotonic" if abs(e21) < abs(e32) else "diverging"
    if kind == "diverging":
        return kind, np.nan, np.nan, np.nan, np.nan
    s, p = np.sign(e32 / e21), 2.0
    for _ in range(500):
        num, den = r21**p - s, r32**p - s
        new = abs(np.log(abs(e32 / e21)) + (np.log(num / den) if num / den > 0 else 0.0)) / np.log(r21)
        if abs(new - p) < 1e-10:
            break
        p = 0.5 * (p + new)
    else:
        return "no fit", np.nan, np.nan, np.nan, np.nan
    if p < 1e-3:
        return "no fit", np.nan, np.nan, np.nan, np.nan
    ext = f[0] + (f[0] - f[1]) / (r21**p - 1)
    return (kind, p, ext, 125 * abs(e21 / f[0]) / (r21**p - 1), 125 * abs(e32 / f[1]) / (r32**p - 1))


def main(args):
    if len(args.cases) != 3:
        raise SystemExit("Give exactly three cases")
    cases = sorted(args.cases, key=base_cell)
    h = np.array([base_cell(c) for c in cases])
    if h[1] / h[0] < 1.05 or h[2] / h[1] < 1.05:
        raise SystemExit(f"The three meshes need different base cells; found {h}")
    if len({(c / "system/snappyHexMeshDict").read_text() for c in cases}) > 1:
        print("  WARNING: snappyHexMeshDict differs between these cases, so they are not one mesh family")
    data = [forces(c) for c in cases]
    keys = ["Cd", "Cl", "FB"]
    fig, axes = plt.subplots(1, 3, figsize=(DOUBLE, 2.7))
    rows = []
    for i, (ax, k) in enumerate(zip(axes, keys)):
        st = [stats(d[k], args.window) for d in data]
        f = np.array([s[0] for s in st])
        kind, p, ext, g21, g32 = gci(h, f)
        ax.errorbar(h, f, yerr=[s[1] for s in st], color=COLORS[0], marker="o", ms=5, capsize=2, elinewidth=0.8,
                    label="Simulation (± 1 std)")
        if np.isfinite(ext):
            ax.plot([0, h[0]], [ext, f[0]], color=COLORS[0], ls="--", lw=0.9)
            ax.plot(0, ext, "D", ms=5, mfc="white", mec=COLORS[0], clip_on=False, zorder=5, label="Richardson extrapolation")
        ax.axhline(AIRSHAPER[k], color=INK, ls=":", lw=1, label="AirShaper, Update 2")
        ax.set_xlim(-0.08 * h[-1], h[-1] * 1.08)
        ax.set_xlabel("Base cell size (m)")
        ax.set_ylabel(LABEL[k])
        panel(ax, i)
        rows.append([k, *f[::-1], kind, p, ext, g21, g32])
        print(f"  {k:3s} coarse/medium/fine {f[2]:.3f} / {f[1]:.3f} / {f[0]:.3f}  {kind}, order {p:.2f}, "
              f"extrapolated {ext:.3f}, fine-mesh GCI {g21:.1f} %")
        if max(abs(s[3]) for s in st) > 0.5 * abs(f[1] - f[0]):
            print(f"      WARNING: {k} is still drifting by a large part of the medium-fine difference; run longer")
        if np.isfinite(p) and not 0.5 <= p <= 3:
            print(f"      WARNING: observed order {p:.2f} is far from 1-2, so treat this GCI with caution")
    hs = {}
    for ax in axes:
        hs.update({l: x for x, l in zip(*ax.get_legend_handles_labels())})
    fig.legend(hs.values(), hs.keys(), loc="outside upper center", ncols=3)
    save(fig, args.out, "grid_convergence")
    with open(args.out / "grid_convergence.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["quantity", "coarse", "medium", "fine", "convergence", "order", "extrapolated", "GCI_fine_%", "GCI_medium_%"])
        w.writerows(rows)


if __name__ == "__main__":
    main(prepare(cli(__doc__).parse_args()))
