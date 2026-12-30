# Monitoring and report figures

Run these from this folder with `python3`. They only read the case, so they are safe to use during a run.
Figures go to `figures/<case>/` as PDF (vector, for the report) and PNG (300 dpi).

| Script | Use it for |
|---|---|
| `monitor.py CASE [--watch 60]` | Live status, time left, steadiness check, and all figures below for one case |
| `plot_forces.py CASE [CASE ...]` | Cd, Cl, front/rear split, balance and efficiency; several cases overlay. Also writes `force_summary.csv` |
| `plot_components.py CASE [CASE ...]` | Drag and lift of the wings, body and floor, and wheels |
| `plot_residuals.py CASE` | Residuals, continuity error, speed |
| `plot_yplus.py CASE` | Near-wall resolution on each surface |
| `plot_wing_slots.py CASE [CASE ...]` | Wing slots as meshed against the original geometry (run with `/usr/bin/python3`) |
| `blender_geometry.py` | Renders of the car or a design variant (run with `blender -b -P`) |
| `grid_study.py COARSE MEDIUM FINE` | Richardson extrapolation and Grid Convergence Index |

Averages use the last 500 iterations; change this with `--window N`, and use the same value for every case you compare.
Figure widths (3.5 and 7.2 in), fonts, colours and AirShaper's reference values are set at the top of `aero_data.py`.

In `force_summary.csv`, `std` is the iteration-to-iteration scatter, `std_error` the uncertainty of the mean
(from 5 block means), and `drift` the second half of the window minus the first half.
