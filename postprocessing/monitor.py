"""Watch a run: print its status and redraw every figure.

  python3 monitor.py ../cases/baseline_coarse_slots                 once
  python3 monitor.py ../cases/baseline_coarse_slots --watch 60      every 60 s, until the run ends or Ctrl+C

Keep a PNG from figures/<case>/ open in VS Code and it refreshes by itself.
"""
import sys
import time
import plot_components
import plot_forces
import plot_residuals
import plot_yplus
from aero_data import *


def status(case, window):
    d, s, end = forces(case), solver_log(case), end_time(case)
    timed = s["seconds"][np.isfinite(s["seconds"])][-50:]
    if len(timed) < 5:
        raise SystemExit("the solver has only just started")
    now, sec = s["Time"][-1], timed.mean()
    left = max(0, end - now) * sec / 60
    print(f"\n{time.strftime('%H:%M:%S')}  {case_label(case)}: iteration {now:.0f} of {end:.0f}, "
          f"{sec:.2f} s/iteration, {int(left // 60)} h {left % 60:.0f} min of iterations left")
    n = min(window, len(d["Time"]))
    print(f"  last {n} iterations     mean      std    drift  AirShaper")
    steady = n >= window
    for k in ("Cd", "Cl", "Cl(f)", "Cl(r)", "FB"):
        m, sd, _, dr = stats(d[k], window)
        steady &= k == "FB" or abs(dr) < 0.01 * abs(m)
        print(f"  {k:18s}{m:10.3f}{sd:9.3f}{dr:+9.3f}{AIRSHAPER[k]:11.3f}")
    print("  averages steady: " + ("yes, all four coefficients drift by less than 1 %" if steady else
          f"no (needs {window} iterations with under 1 % drift in all four coefficients)"))
    b = int(s["bounding"][-window:].sum())
    if b:
        print(f"  note: {b} turbulence 'bounding' messages in the last {n} iterations")
    return now >= end


def main():
    p = cli(__doc__, many=False)
    p.add_argument("--watch", type=float, metavar="SECONDS", help="repeat at this interval")
    args = prepare(p.parse_args())
    while True:
        done = False
        try:
            done = status(args.cases[0], args.window)
        except SystemExit as e:
            if not args.watch:
                raise
            print(f"  waiting: {e}")
        else:
            for m in (plot_forces, plot_residuals, plot_components, plot_yplus):
                try:
                    m.main(args)
                except SystemExit as e:
                    print(f"  skipped {m.__name__}: {e}")
        sys.stdout.flush()
        if done or not args.watch:
            break
        time.sleep(args.watch)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
