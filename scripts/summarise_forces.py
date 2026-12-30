"""Average force coefficients over the last N iterations and compare with AirShaper.

Usage: python3 scripts/summarise_forces.py cases/baseline [N=1000]
"""
import sys
from pathlib import Path
import numpy as np

AIRSHAPER = {"Cd": 0.910, "Cl": -2.437, "Cl(f)": -0.878, "Cl(r)": -1.559}   # Update 2 report, 72.7M cells
case, n = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1000


def load(name):
    """All restarts of one forceCoeffs object, later runs overriding earlier ones."""
    rows = {}
    for f in sorted((case / "postProcessing" / name).glob("*/coefficient*.dat"), key=lambda f: float(f.parent.name)):
        lines = f.read_text().splitlines()
        cols = [l for l in lines if l.startswith("#")][-1].lstrip("# ").split()
        for l in lines:
            if l and l[0] != "#":
                v = [float(x) for x in l.split()]
                rows[v[0]] = v
    return cols, np.array([rows[k] for k in sorted(rows)])


cols, d = load("car")
last = d[-n:]
print(f"{case}: iterations {last[0, 0]:.0f}-{last[-1, 0]:.0f}")
print(f"{'':8s}{'mean':>9s}{'std':>9s}{'AirShaper':>11s}")
for c, ref in AIRSHAPER.items():
    x = last[:, cols.index(c)]
    print(f"{c:8s}{x.mean():9.3f}{x.std():9.3f}{ref:11.3f}")
print(f"front balance {100 * last[:, cols.index('Cl(f)')].mean() / last[:, cols.index('Cl')].mean():.1f} %  (AirShaper 36.0 %)")
print("\nbreakdown      Cd       Cl")
for g in ("frontWing", "rearWing", "bodyFloor", "wheels"):
    k, e = load(g); e = e[-n:]
    print(f"{g:10s}{e[:, k.index('Cd')].mean():8.3f}{e[:, k.index('Cl')].mean():9.3f}")
