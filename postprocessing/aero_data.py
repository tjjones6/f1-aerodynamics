"""Shared data loading, statistics and figure style for the scripts in this folder."""
import argparse
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
AIRSHAPER = {"Cd": 0.910, "Cl": -2.437, "Cl(f)": -0.878, "Cl(r)": -1.559, "FB": 36.0}  # Update 2 report, 72.7M cells
LABEL = {"Cd": r"$C_D$", "Cl": r"$C_L$", "Cl(f)": r"$C_{L,\mathrm{front}}$", "Cl(r)": r"$C_{L,\mathrm{rear}}$",
         "FB": "Front balance (%)", "LD": r"$-C_L/C_D$"}
COMPONENTS = {"frontWing": "Front wing", "rearWing": "Rear wing", "bodyFloor": "Body and floor", "wheels": "Wheels"}

# Colour-blind-safe order; use from the start and never cycle
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
STYLES = ["-", "--", "-.", (0, (1, 1)), (0, (5, 1, 1, 1, 1, 1)), (0, (7, 2))]
INK, MUTED, GRID = "#191919", "#666666", "#dddddd"
SINGLE, DOUBLE = 3.5, 7.2          # journal column widths, inches

plt.rcParams.update({
    "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 9,
    "axes.labelsize": 9, "axes.titlesize": 9, "legend.fontsize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.linewidth": 0.6, "axes.edgecolor": INK, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": INK, "ytick.color": INK, "xtick.direction": "in", "ytick.direction": "in",
    "xtick.top": True, "ytick.right": True, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.4, "axes.axisbelow": True,
    "lines.linewidth": 1.2, "legend.frameon": False, "figure.constrained_layout.use": True,
    "savefig.dpi": 300, "pdf.fonttype": 42, "ps.fonttype": 42,
})


def cli(doc, many=True):
    p = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cases", nargs="+" if many else 1, type=Path, help="OpenFOAM case folder(s)")
    p.add_argument("--window", type=int, default=500, help="iterations averaged at the end of the run (default 500)")
    p.add_argument("--out", type=Path, help="output folder (default postprocessing/figures/<case names>)")
    return p


def prepare(args):
    args.cases = [c.resolve() for c in args.cases]
    if len(args.cases) > len(COLORS):
        raise SystemExit(f"At most {len(COLORS)} cases per figure")
    args.out = args.out or ROOT / "figures" / "_vs_".join(c.name for c in args.cases)
    args.out.mkdir(parents=True, exist_ok=True)
    return args


def save(fig, out, name):
    for ext in ("pdf", "png"):
        tmp = out / f".{name}.{ext}"         # swap in finished files, so an open viewer never sees half a figure
        fig.savefig(tmp)
        tmp.replace(out / f"{name}.{ext}")
    plt.close(fig)
    print(f"  {out / name}.pdf / .png")


def panel(ax, i):
    ax.set_title(f"({'abcdefgh'[i]})", loc="left")


def _table(case, obj, pattern):
    """Column names and rows of a function-object table; later restarts replace earlier rows."""
    rows, cols = {}, None
    for f in sorted((case / "postProcessing" / obj).glob(f"*/{pattern}"), key=lambda f: (float(f.parent.name), f.stat().st_mtime)):
        for line in f.read_text().splitlines():
            if line.startswith("#"):
                if "Time" in line:
                    cols = line.lstrip("# ").split()
            else:
                v = line.split()
                if cols and len(v) == len(cols):    # skips a line the solver is still writing
                    rows[float(v[0])] = v
    if not rows:
        raise SystemExit(f"No {obj} data in {case}: has the solver started?")
    return cols, [rows[k] for k in sorted(rows)]


def forces(case, obj="car"):
    cols, rows = _table(case, obj, "coefficient*.dat")
    a = np.array(rows, float)
    d = {c: a[:, i] for i, c in enumerate(cols)}
    with np.errstate(divide="ignore", invalid="ignore"):
        d["FB"] = 100 * d["Cl(f)"] / d["Cl"]
        d["LD"] = -d["Cl"] / d["Cd"]
    return d


def residuals(case):
    cols, rows = _table(case, "residuals", "solverInfo*.dat")
    d = {"Time": np.array([float(r[0]) for r in rows])}
    for i, c in enumerate(cols):
        if c.endswith("_initial"):
            d[c[:-8]] = np.array([float(r[i]) for r in rows])
    return d


def solver_log(case):
    """Per iteration: time, local and cumulative continuity error, seconds per iteration, bounding messages."""
    f = case / "log.simpleFoam"
    if not f.exists():
        raise SystemExit(f"No {f}")
    it, last, rows = None, None, {}
    for line in f.open(errors="replace"):
        if line.startswith("Time = "):
            it = float(line.split()[2].rstrip("s"))
            rows[it] = [np.nan, np.nan, np.nan, 0]
        elif it is None:
            continue
        elif line.startswith("time step continuity"):
            m = re.search(r"sum local = (\S+), global = \S+, cumulative = (\S+)", line)
            if m:
                rows[it][0], rows[it][1] = abs(float(m[1])), float(m[2])
        elif line.startswith("bounding"):
            rows[it][3] += 1
        elif line.startswith("ExecutionTime"):
            t = float(line.split("ClockTime =")[1].split()[0])
            if last is not None and t >= last:
                rows[it][2] = t - last
            last = t
    k = sorted(rows)
    a = np.array([rows[i] for i in k], float).reshape(-1, 4)
    return {"Time": np.array(k), "local": a[:, 0], "cumulative": a[:, 1], "seconds": a[:, 2], "bounding": a[:, 3]}


def yplus(case):
    """Latest iteration and {patch: (min, max, mean)}."""
    last, out = None, {}
    for f in sorted((case / "postProcessing" / "yPlus").glob("*/yPlus*.dat"), key=lambda f: float(f.parent.name)):
        for line in f.read_text().splitlines():
            v = line.split()
            if line.startswith("#") or len(v) != 5:
                continue
            if v[0] != last:
                last, out = v[0], {}
            out[v[1]] = tuple(float(x) for x in v[2:])
    if not out:
        raise SystemExit(f"No y+ data in {case} yet: it is written with each saved iteration")
    return last, out


def end_time(case):
    m = re.search(r"^\s*endTime\s+(\S+);", (case / "system/controlDict").read_text(), re.M)
    return float(m[1])


def cells(case):
    f = case / "log.checkMesh"
    m = re.search(r"^\s*cells:\s+(\d+)", f.read_text(), re.M) if f.exists() else None
    return int(m[1]) if m else None


def case_label(case):
    n = cells(case)
    return case.name.replace("_", " ") + (f" ({n / 1e6:.2f}M cells)" if n else "")


def rolling(x, n=100):
    """Trailing mean over the last n iterations (shorter at the start)."""
    c = np.cumsum(np.insert(x, 0, 0.0))
    i = np.arange(1, len(x) + 1)
    j = np.maximum(0, i - n)
    return (c[i] - c[j]) / (i - j)


def stats(x, window):
    """Mean, std, standard error and drift over the last `window` iterations.

    Neighbouring iterations are strongly correlated, so the standard error comes from
    the scatter of 5 block means, not from std/sqrt(N). Drift is the second half of the
    window minus the first half.
    """
    x = x[-window:]
    b = np.array([p.mean() for p in np.array_split(x, 5)]) if len(x) >= 5 else np.array([np.nan] * 5)
    h = len(x) // 2
    drift = x[h:].mean() - x[:h].mean() if h else np.nan
    return x.mean(), x.std(), b.std(ddof=1) / np.sqrt(5), drift
